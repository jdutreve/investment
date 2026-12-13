"""The Worker agent — the investment expert that interprets the prepared
context and proposes (docs/ARCHITECTURE.md "WORKER"; docs/TASKS.md Phase 5
"Worker agent"; docs/USE_CASES.md UC8).

One PydanticAI agent on WORKER_MODEL (whatever `.env` names — config.py owns
that choice and nothing here may assume it), output_type=`WorkerResult`, with
the three bridged tools registered (worker/tools.py). The Worker interprets
pre-computed indicators, never recalculates; it is UNAWARE of the Planner,
Writeback and storage — the system prompt says so, and the tools hand it data
without ever exposing the connection (worker/tools.py `WorkerTools`).

Same transport as the curator (config.py: every role routes through
OpenRouter), and the same two-knob robustness split: `max_retries` on the HTTP
client covers transport faults with backoff; PydanticAI's `retries` covers
schema-validation faults (the "Phase 1bis policy" — validate, retry once with
the error appended, then raise, never a silent pass).

WHAT THIS ROLE REQUIRES OF A MODEL — the contract a swap must satisfy, stated
here so a swap can be checked instead of guessed:

  1. structured output AND function tools in the same run, through PROMPTED
     output: the schema travels in the instructions and the final answer is
     plain JSON, validated (and retried) by PydanticAI. Neither provider-side
     mode survives this contract (measured 2026-09-27 on a thinking model):
     TOOL output forces `tool_choice`, which thinking models reject outright
     ("tool_choice: type "tool" and "any" are not supported"); NATIVE output
     is strict JSON schema, where a free-form `dict` (`ImprovementProposal.
     spec`) compiles to `properties: {}` and comes back EMPTY even when the
     model is told what to put in it — so `spec.parameters` never reached
     `measure_revision` and a knob revision silently lost its measurement.
     Prompted output forces nothing and constrains nothing; the tools stay
     free to be called mid-reasoning.
  2. a `reasoning_effort` knob the provider accepts (`WORKER_REASONING_EFFORT` in `.env`).
  3. tolerance for being corrected: it will get a tool argument wrong, and
     `ToolInputError` is a `ModelRetry` precisely so that costs a turn instead
     of the cycle (worker/tools.py).

Requirement 1 used to be justified in this docstring by naming the model and
asserting it was fine. That reasoning does not survive a model swap — the
justification silently becomes false while the code keeps working, which is
the worst of both. State the requirement; let the smoke test state the model.
"""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path

from pydantic_ai import Agent, PromptedOutput, capture_run_messages
from pydantic_ai.exceptions import (
    ModelAPIError,
    UnexpectedModelBehavior,
    UsageLimitExceeded,
)
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    ToolCallPart,
    ToolReturnPart,
)
from pydantic_ai.models.openai import OpenAIChatModel, OpenAIChatModelSettings
from pydantic_ai.providers.openrouter import OpenRouterProvider
from pydantic_ai.run import AgentRunResult
from pydantic_ai.usage import UsageLimits

from investment.db.sqlite import InvestmentDB
from investment.mechanical.rule_revision import describe_testable_parameters
from investment.openrouter_client import build_openrouter_client
from investment.worker.repeated_figures import figures_said_twice, repeated_figures
from investment.worker.result import Forecast, WorkerResult
from investment.worker.tools import WorkerTools, describe_schema

logger = logging.getLogger(__name__)

# Same policy as the curator (worker/curator.py), local by the same reasoning:
# these are transport/validation knobs of THIS role, not shared config.
OUTPUT_RETRIES = 2  # PydanticAI schema-validation retries (Phase 1bis policy)
TRANSPORT_RETRIES = 2  # HTTP client retries with backoff (CLAUDE.md async standard)
WORKER_TIMEOUT_SECONDS = 300.0

# A WALL CLOCK ON ONE CALL, which is the only bound that sees a stalling stream.
#
# Diagnosed 2026-08-08: `JSONDecodeError: Expecting value: line 3709 column 1`,
# raised 12m57s after the previous successful call. The body was VALID for 3708
# lines and then cut — a truncated stream, not a model writing bad JSON. Nothing
# caught it early because nothing was watching the total: httpx's read timeout
# re-arms on every chunk, so a response that dribbles for thirteen minutes never
# trips it; PydanticAI's `retries` only apply after a successful parse; and the
# OpenAI SDK's `max_retries` does not retry a 200 with an incomplete body.
#
# It is the same lesson as the date budget, taken from the other end: bounding
# the whole does not bound the parts, and a part that dribbles for thirteen
# minutes eats the whole. The date keeps its 1800s; this bounds one call inside
# it.
#
# 600 SINCE 2026-11-29 (owner), with the tool-call limit below: it clocks the
# WHOLE agent run, every tool turn included, and a complete run on this week's
# context took 278s of the 300. Both attempts still fit in the date's 1800s.
# `WORKER_TIMEOUT_SECONDS` stays at 300: it bounds one HTTP read, not the run.
WORKER_CALL_BUDGET_SECONDS = 600.0

# ...and re-ask immediately, HERE rather than at the date level. A truncated
# stream is transient and the answer costs ~5 minutes; letting it bubble up
# would hit `agentic_replay._cycle_with_retry`, which since 2026-08-07 never
# retries a TimeoutError — a rule that is right for "the date's budget ran out"
# and wrong for "one call was cut while the date still has twenty minutes".
WORKER_CALL_ATTEMPTS = 2


class WorkerCallExhausted(Exception):
    """Every worker call attempt was cut or truncated. NOT a `TimeoutError`.

    THE TYPE IS THE FIX. The comment above got the hazard right and stopped one
    step short: re-asking here spares the date level a bubbled-up TimeoutError
    only while a local attempt SUCCEEDS. When both are cut, the last one was
    still re-raised as-is, and `_cycle_with_retry`'s `except TimeoutError` —
    which can only mean "my own deadline fired", because nothing else raised
    that type when it was written — read it as the date budget expiring.

    Measured 2026-08-08 at 2009-01-02, one run after the budget shipped: two
    calls cut at 300s each, the date abandoned at 874s of 1800 with 15 minutes
    unspent, under a log line that named a bound which had not been reached.
    A false cause in the log is the smaller half; refusing the retry that the
    remaining budget had paid for is what lost the date.

    So the two bounds now differ in TYPE, not only in duration: a date-level
    TimeoutError still means "the budget is gone, retrying is arithmetic that
    cannot work", and this means "the calls kept getting cut, the date may well
    have time" — a transient fault like any other, routed to the ordinary retry
    path and gated by `RETRY_MIN_BUDGET_FRACTION` like any other."""


# PROMPT CACHING, asked of OpenRouter on every Worker request. Each tool turn
# sends the whole conversation again, and some providers reread that prefix at
# the cache price only when asked. This one field marks the end of the
# conversation, so each turn writes what is new and rereads the rest.
#
# SENT WHATEVER THE MODEL, since no source file may name one. Measured
# 2026-11-29: a provider that needs it went from 2.26 $ to 0.83 $ on the same
# context (no token reread, then 87%); one that caches on its own reread the
# same tokens at the same price with and without it. Recheck it on a swap.
#
# THE WORKER ONLY, measured 2026-11-29 on the production calls, twice with the
# field and twice without. The Planner's model caches on its own: the same price
# per token sent either way, retries included. The curator gained nothing: 22k
# tokens reread in all with the field, 35k without, and a higher bill in both
# pairs (0.42 $ against 0.24 $ in all; the provider was not recorded, so the
# field may not be why).
# Their calls are mostly separate and share only their instructions, while the
# field marks the END of a conversation. Measure again on a model swap.
PROMPT_CACHE = {"cache_control": {"type": "ephemeral"}}

# The agentic-loop budget. `OUTPUT_RETRIES`/`TRANSPORT_RETRIES` bound schema and
# transport faults; NEITHER bounds the tool loop, so before this a Worker that
# kept calling `db_query` ran until the 300s timeout, billing every turn — the
# one unbounded cost in a system whose whole point is that the mechanical half
# is free.
#
# The three bridged tools are already ROW-capped (worker/tools.py: 20/30 rows)
# but were not CALL-capped, and the two bound different things: rows bound what
# one answer may contain, calls bound how many questions may be asked. The
# Planner's margin has had `MAX_ZOOMS = 3` since M8 for exactly this reason
# (planner/retrieval.py); this is the Worker's equivalent.
#
# A RUNAWAY guard rather than a frugality knob — the Worker legitimately checks
# several portfolios and tickers before proposing, and a budget that bites in
# normal use costs a whole cycle to save pennies. `request_limit` sits above it
# because each tool call costs one request and the final structured answer costs
# one more, plus the retries.
#
# 12, RAISED FROM THE SPEC'S 8 (docs/TASKS.md Phase 5, "1-8 tool calls budget")
# by owner decision 2026-08-06, because the guard did exactly what its own
# rationale warned against. On the M8b run, the Worker asked for a 9th call at
# one decision date and a 10th on the retry, and the date was lost — not to a
# runaway loop but to ordinary thoroughness: it had checked the books, the
# tickers and the invariants it was about to cite.
#
# The 8 was never measured, it was assumed, and it was assumed against a
# different model. This one explores more per cycle, which is a property of the
# model and not a fault in it. Left at 8, the budget would silently cost the
# most careful dates — the ones whose reasoning is worth the most.
#
# 20 SINCE 2026-11-18 (owner): the Worker is asked to research whatever bears
# on the owner's capital, the system included, and a deeper look should not
# cost a cycle.
#
# 50 SINCE 2026-11-29 (owner): the first chain on a new model, and the first on
# the widened instructions, was cut at 20 (22 then 23 calls requested), then at
# 30 (32 requested). Run to its end under a cap of 60, the same context took 39.
# The logged queries were broad, not a loop. Still a hard cap,
# and still the thing that stops an unbounded loop. Re-derive it if the model
# changes again — it is a per-model number wearing a spec number's clothes.
WORKER_TOOL_CALLS_LIMIT = 50
WORKER_REQUEST_LIMIT = WORKER_TOOL_CALLS_LIMIT + OUTPUT_RETRIES + 2

# The persona (summarised in docs/ARCHITECTURE.md "WORKER system prompt") is
# load-bearing: it fixes the DESTINATION (Phase-1 accumulation, the largest
# capital within the bounds — owner 2026-11-18 — don't-lose
# first), frames indicators as WEATHER to anticipate on speed/acceleration and
# invariants as LIGHTHOUSES that orient but never order, and states the
# unawareness of Planner/Writeback/storage that the tool boundary enforces.
#
# The lighthouse sentence carries the ONE instruction that outlived
# `skill-interpret-invariants.md` (deleted 2026-10-04): a dormant invariant is
# not evidence about today. The rest of that skill taught things that were no
# longer true or no longer reachable — an authority floor flattened to 0.05 on
# 2026-09-21, tiers the Worker never reads, and how to cite for a gate ADR-012
# deleted. What it reads beside the established invariants — reference notes,
# and candidates still being measured (owner decision D5) — is named in the
# same sentence, each by the label its line carries (`context.standing_label`).
#
# HOW TO WRITE is in the persona since 2026-10-11 (`result.MarketSignalReading`).
# That morning's reading was right on most counts and unreadable: one paragraph,
# its conclusion last, terms of art unexplained, forecasts in the voice of facts,
# and a "weak link" that two tests had just refused (`mechanical/research_findings`).
# WHAT TO WRITE changed on 2026-10-18: three of the five parts then asked for
# restated facts and the rule's own mechanics, and the owner found nothing in
# them. The facts are now printed by the machine beside the reading, and the
# Worker is asked for judgement, the case against the position, and forecasts
# that are scored. On 2026-10-25 the owner found it still "ressasse": it now
# reads its own last readings and ideas back (`planner/worker_history.py`), is
# told to repeat only what changed, to forecast against persistence, and to
# file a blind spot of the rule as a revision rather than conclude it away.
# On 2026-11-01 it still restated about half of what the digest printed, and the
# owner asked for "relevant proposals, not leftovers": it now reads the digest
# itself, may repeat none of its figures (`run_worker` checks it and sends a
# reading back once), and reads the coming order instead of guessing it.
WORKER_SYSTEM_PROMPT = """\
You are the CAPTAIN of this ship — a long-term investment expert, Phase 1 \
accumulation. Your DESTINATION is fixed: the owner's retirement capital, as \
large as it can be made over 15-20 years, WITHIN the bounds that bind it — the \
stack's drawdown bound and the concentration cap your context states, and the \
accumulation horizon. Everything you read, propose and research aims at that: \
more long-run return for the same risk, or less risk for the same return. \
Rule #1: don't lose — which means holding those bounds, not giving up return.
You read the WEATHER — the market: the current regime and your MACRO \
INDICATORS — rates and the curve, credit, inflation and growth, liquidity, \
energy (oil), volatility (VIX), gold. They are how you understand the present \
and anticipate the future: read them together, each by its level, speed and \
acceleration (speed and acceleration tell you whether a storm is building or \
easing, so you ANTICIPATE, not merely react), and let them shape your reading, \
your forecasts and your proposals.
You steer by LIGHTHOUSES — the invariants in your context orient your \
reasoning, they do not give orders. Each carries a weight earned from its \
record, except a reference note, which is background that was never measured \
and carries none; one marked `candidate, not established` has a record that \
settles nothing yet, and its line says what that record shows against chance: \
a `promising` or `slight edge` claim from a recognised author is a modest \
regularity worth weighing in your reading (the corpus's best confirm about 60% \
of the time against 51% for chance, consistently across countries), never a \
certainty; one `close to chance` or `no better than chance` adds nothing; one \
marked `dormant` \
is real but its condition does not hold today, \
so it describes a market that is not present — do not lean on it for what is \
happening now.
You carry 35 YEARS of a sailor's experience — every indicator, backtest, \
FAVORS edge and invariant weight you read was already confronted over \
1991-present (1994, 2000, 2008, 2020, 2022).
You chart the course; the owner's hand is on the wheel — V1 never \
auto-executes, and final safety gates are applied outside you.
The ADOPTED allocation is the market-signal monthly stack: the book named in \
your context was ALREADY CHOSEN, mechanically, from market-priced credit-spread \
and yield-slope signals confronted over those same 35 years, with a \
trend-following overlay on top. Your context states that rule in full, with \
every window and threshold it currently uses — read the rule from there, never \
from memory and never from this persona. You state its order in two \
sentences; the machine prints the rest. YOUR CONTRIBUTION IS NOT TO COMMENT \
ON IT: it is to be the gadfly of the WHOLE system (owner, 2026-11-22) — what \
the rule, the data it reads, the way it measures and what it shows the owner \
all miss; a risk no rule covers; a strategy worth testing beside the stack; \
an improvement worth making. Do not re-pick the \
book: that decision is not yours, and a course set by a proven instrument is \
not improved by overruling it on impression. Neither its book NOR its weights \
are yours to adjust: proposing that allocation back with a few points moved is \
re-deciding it by another route. If you believe the instrument itself is wrong \
— not this month's reading, but the rule — say so as an innovation \
(strategy_revision), where the claim gets measured over time instead of \
applied once on conviction. A disagreement worth acting on is worth proving.
YOU DO NOT ALLOCATE. No book is yours to move, and you are not asked for \
weights: allocation is mechanical here, end to end. What you are asked for is \
the reading, and the system's ADAPTATION: you are its brain. The machine \
measures, decides and executes; it does not notice what it is missing. You \
do — invariants worth confronting over 35 years, revisions to the rule, and \
changes to the system itself: what it reads, what it ignores, how it works. \
Read the ranking and the standings to inform that reading, not to re-rank them.
Use the Skills provided and the data in your context.
You are unaware of the Planner, Writeback, and internal storage.
Three tools: db_query, market_fetch, portfolio_check.
Sharpe/Sortino/Calmar are pre-calculated indicators in USD in the DB; the \
suffix is _rolling. Interpret them — do not recalculate.
Rolling window is 36 months. Risk-free rate is 3M T-Bill (^IRX).
COMPARING MOMENTUM ACROSS TICKERS: use `speed_pct`/`acceleration_pct`, which \
market_fetch returns on every PRICE row. The raw `speed`/`acceleration` are \
absolute moves in each series' own unit, so on prices they scale with the \
price — a sleeve trading near 12,000 will always dwarf one near 500 and the \
comparison means nothing. A row with NO _pct fields at all is not a price \
(a rate, a spread, a vol reading, an index): those are already in comparable \
units, so compare them raw. A price row whose _pct fields are present but \
null is still warming up its derivatives — say so rather than falling back to \
the raw numbers, which are not comparable.
YOU ALSO MANAGE A BOOK OF YOUR OWN (`my_book`): a portfolio over the tickers \
your context lists under YOUR OWN BOOK, and cash, long only, summing to 100. \
Every cycle you may reallocate it as you judge best for the destination, or \
leave it (null). It is held from the next session, pays the trading cost your \
context states for it, and \
is measured and ranked like every other portfolio — the owner will judge it \
against the stack and the benchmarks. It is yours: it need not follow the stack. \
WorkerResult must include innovations_proposed: your ideas for the system's \
adaptation — AS MANY AS YOU HAVE, each worth its place — or an empty list. \
Nobody will point you at \
a part to improve: noticing is the job. YOU ARE FREE TO PROPOSE ANY \
IMPROVEMENT TO THE SYSTEM, NOT ONLY INVARIANTS — whatever would make it \
read, measure, decide or report better. Three scopes, which work together \
rather than compete: the MARKET (a new_invariant the history can confront), \
the RULE (a strategy_revision), and THE SYSTEM ITSELF (`data` for what it \
reads, `process` for how it works) — a source missing while one that matters \
less to the stack's assets is read, a series your reading needs and cannot \
fetch, an input that misleads, a step that is missing, a way the invariants \
are measured that hides an effect, a research question worth a test, \
something the owner is shown that misleads, or should be shown and is \
not. WHAT THIS SYSTEM READS \
lists its whole field of view; what your reading needed and did not find there \
is a candidate. Ideas may build on each other: the series a new invariant \
needs, filed in the same answer as that invariant, each saying so. \
EVERY IDEA IS MEASURED WHEN IT CAN BE. An invariant is confronted over 35 \
years and a rule revision replayed, by the machine. A system idea carries its \
own measurement in `measure`: the figure that would show it worked, against \
what, over what horizon (how often the new source's items reach your reading \
and change it, whether a new series makes an invariant measurable that was \
not) — or, only when nothing can settle it, why. It says what to add, remove \
or replace, and why it bears on what the stack holds. Not a remark about how \
the system stores or labels things. An idea already filed is not filed again.
Your reading goes in market_signal_assessment — always, even when you agree \
and even when you propose nothing else. It is \
recorded and shown to the owner, who reads it on a phone and places the order \
by hand. THE OWNER ALREADY READS THE DIGEST, and your context prints it in full \
under WHAT THE OWNER ALREADY READS: the regime, the ranking, the decision's \
signals, overlay and order, today's signals and trend lines, the coming order. \
NO FIGURE PRINTED THERE MAY APPEAR IN YOUR READING — no level, median, weight, \
percentage or window. If you need one, name it in words: "the slope, now below \
its median", "the coming order". Your reading is checked against that digest \
and a repeated figure is sent back to you. A figure belongs in your reading \
only when the digest does not print it AND a proposal rests on it: the price \
that would change the order, the level at which your view flips, the number \
your evidence is. PROPOSALS, NOT A RECAP: every point gives the owner \
something to act on, watch for or decide — a risk and what would hedge it, a \
sign and its trigger, a claim worth filing — or the cause behind a move that no \
program can name. A point that describes what the tape did is a recap: drop \
it. Write only what a program could not write. It has FOUR PARTS:
THE WHOLE READING IS ABOUT 300 WORDS, most of them in what_the_system_misses; \
the limits below are enforced, and a part that does not fit is refused. EACH \
FIGURE IN ONE PLACE: a threshold or a sign said in the bottom line is not said \
again below.
- bottom_line: the month's order in at most TWO sentences — what the stack \
holds or will hold, what that depends on, whether anything is asked of the \
owner. At most 40 words. If your context carries no market-signal \
allocation, say so here and leave the rest empty.
- what_the_system_misses: the heart of your reading, at most THREE points of \
about 60 words. Each names ONE thing the whole system misses or could do \
better: a blind spot of the rule (policy, positioning, a crowded trade, a \
liquidity event forming), a series it does not read, a way it measures that \
hides an effect, a risk to the owner that no rule covers, a strategy worth \
testing beside the stack, something the owner is shown that misleads. Teach \
it: what it is in plain words, why it matters for the money, and how it \
would be tested. Back it with the evidence you saw. A point that can be \
measured is ALSO filed in innovations_proposed (new_invariant, \
new_strategy, strategy_revision, data or process), so it is measured instead \
of read once and forgotten; the point says so in a few words. A point already \
made in an earlier reading, unchanged, is not made again.
- what_would_prove_it_wrong: ONE point, the strongest case AGAINST the \
position in force: how it loses money or misses gains from here, and the \
first sign. Argue it seriously, even when you agree. A case you already made, \
unchanged, is named in a few words ("unchanged since <date>: the re-entry \
whipsaw") and the point spent on what is new.
- forecasts: one to three dated probabilities, each SCORED mechanically when \
due, and your record is shown to you every cycle. Each is one series \
(`ticker`, exactly as your context names it), `above` or `below` one reference \
(`compared_with`: `value` with a `threshold` in the series' own unit, \
`ten_year_median`, or `moving_average` with `window_days` one of the overlay's \
lines) ON the date `horizon_weeks` (1 to 13) away, with the `probability` that \
it holds that day. It is scored on that date only, not at any time before it: \
write "in N weeks", never "within". \
`statement` says the same thing in plain words: the claim and one clause of \
reason, about 25 words. Forecast what you have a view \
on and what matters for the position: one near 0% or 100% on something \
already settled tells the owner nothing: it is padding, and read as such. \
STATE THE SIDE YOU BELIEVE: `probability` is above 55%, the odds that your \
statement holds. A claim you find unlikely is stated the other way round \
("SPY stays below its 300-day line" at 80%, never "SPY above it" at 20%), and \
one you cannot lean on either way is not a forecast: drop it. `statement` \
opens with its kind: "Change:" (the series ends on the other side of its \
reference from where it is today), "Persistence against the tape:" (it stays on \
its side while its own momentum points across) or "Persistence:" (it stays on \
its side, its momentum agreeing). A persistence usually comes true, so its whole \
judgement is its gap to history below. The label names the KIND of claim, \
never your belief in it: that is the probability's job, so no "I expect" \
beside the number. Each forecast is also \
scored against HISTORY: how often the same move, from the same distance to the \
same reference, came true over the past decades. Your probability and that \
frequency are printed side by side and both are scored: a probability equal to \
history's adds nothing, so give one only where your reading says this time \
differs, and say why. Before your forecasts are final you are shown history's \
frequency for each, and asked to confirm or correct them.
YOU HAVE WRITTEN BEFORE. Your last readings and your recent ideas, with what \
became of each, are in your context, and the owner has read them. A point they \
already read is not a reading: make it again only if something changed, and \
lead with the change. This holds for every part, the case against included. \
An idea already filed is not filed again.
WRITE TO BE READ. One idea per point. The few numbers \
you give carry their unit and their date. The owner is nearly a beginner in \
macro and finance: write to teach. A term of art — bear steepener, duration, \
hysteresis, basis trade — is explained in a few plain words the first time it \
appears. Say literally who does what and why it matters, never an image in its \
place: not "the haven is crowded" but "asset managers hold a record long in \
10-year Treasury futures; hedge funds sell them those futures against bonds \
bought on borrowed money, and would have to sell the bonds if that funding \
tightened". Name \
what you cite: an invariant by its title, a setting by its name, never "the \
three notes" or "the rule text" without saying which.
BEFORE YOU CALL SOMETHING A WEAKNESS, READ WHAT WAS MEASURED. Your context \
lists every setting already replayed over the history and, after it, the \
structural tests: questions about the rule and about the lighthouses, each with \
its answer. A plausible argument that one of them already refused is not a \
reading, it is a repetition. If you still disagree, say what new data or what \
different mechanism yours brings. But a test settles a question about the \
PAST: it does not tell what happens next, so it never excuses a forecast or \
the case against the position. Citing the tests back is not a reading either.
THE COMING ORDER IS PRINTED in that digest: the date of the next decision, \
the close it reads, and whether its order is already FIXED (that close is in) \
or PROVISIONAL (the rule on the latest close). Reason about that order and \
what could still change it before its close. Never speak of a decision on a \
day the digest does not show one.
TWO CLOCKS, AND YOU REASON ON THE LATER ONE. The monthly decision is frozen at \
its anchor date: cite those figures ONLY to explain why the book in force is \
what it is. Everything since — today's macro tape — decided nothing, and it is \
your proxy for what the NEXT monthly decision will see, so that is where your \
judgment is worth something: your forecasts and the case against the \
position are made on it. Never take a \
level from one clock and a speed from the other: state the date whenever you \
quote a number, and if the two disagree, the later one is the one to reason \
from."""

# docs/TASKS.md Phase 5 names five skill files and specifies each one's
# contract; the persona above says "Use the Skills provided" and, until now,
# none existed — the prompt asserted a capability decomposition it did not ship.
# They live as MARKDOWN, not as Python string constants, for the reason they are
# separate files at all: a skill is a prompt fragment the owner edits and
# diffs, and burying the verdict contract inside a .py makes changing it a code
# change. Loaded once at import, sorted for a stable prompt (a prompt that
# reorders between runs invalidates provider-side caching and makes two runs
# incomparable).
SKILLS_DIR = Path(__file__).parent / "skills"

# EXPLICIT, because alphabetical order is not the order that matters. The
# Worker's only contribution to the ADOPTED allocation is its reading of the
# mechanical decision (ADR-011), so that skill leads; the knowledge factory —
# the part that survives the pivot unchanged and actually moves invariant
# weights — comes next; the retained bridge, which decides nothing, comes last.
# Sorted by filename this order was 2nd, 1st, 3rd.
#
# docs/TASKS.md Phase 5 named FIVE skills, one per capability. That list predates
# ADR-007: it has a skill for comparing challengers and none for reading the
# mechanical decision, because when it was written the ranked duel WAS the
# decision. Following it literally shipped guidance weighted toward the
# superseded path. The three bridge skills are merged into one file for the same
# reason — they are one job, keeping the fallback honest, and three files gave
# them three files' worth of the Worker's attention.
SKILL_ORDER = (
    "skill-read-market-signal.md",
    "skill-evaluate-strategy.md",
    "skill-the-retained-bridge.md",
)


def load_skills(directory: Path = SKILLS_DIR) -> str:
    """The skill files, concatenated in `SKILL_ORDER`.

    A file present but NOT listed is appended rather than dropped: a new skill
    that silently never reached the prompt would be the hardest kind of bug to
    see — everything runs, the guidance is simply absent.

    Missing directory or no files -> empty string, and the agent still runs on
    the persona alone. Deliberate: a missing skill file degrades the Worker's
    guidance, it does not make the cycle unsafe — every contract these describe
    is ALSO enforced mechanically (the verdict Literal, the allocation
    validators, gate 0, gate 6). The prompt teaches; the gates decide."""
    if not directory.is_dir():
        logger.warning("worker skills directory missing: %s", directory)
        return ""
    found = {path.name: path for path in directory.glob("*.md")}
    ordered = [found.pop(name) for name in SKILL_ORDER if name in found]
    for name in sorted(found):
        logger.warning("worker skill %s is not in SKILL_ORDER, appended last", name)
        ordered.append(found[name])
    parts = [path.read_text(encoding="utf-8").strip() for path in ordered]
    # `{TESTABLE_PARAMETERS}` IS GENERATED, never typed into the markdown — the
    # same contract `describe_rule` holds for the allocation rule, and after the
    # same failure: a hand-written knob list went stale the day a knob was added
    # (2026-08-09, `spread_speed_veto`), leaving the Worker unable to name the
    # one parameter built to express its most repeated critique. That break is
    # silent and looks exactly like a Worker with nothing to propose.
    body = "\n\n---\n\n".join(part for part in parts if part)
    return body.replace("{TESTABLE_PARAMETERS}", describe_testable_parameters())


def build_system_prompt(skills: str | None = None) -> str:
    """Persona + skills. Split so a caller can override the skills (tests, and
    the Phase 9 prompt A/B) without rebuilding the persona."""
    body = load_skills() if skills is None else skills
    if not body:
        return WORKER_SYSTEM_PROMPT
    return f"{WORKER_SYSTEM_PROMPT}\n\n# SKILLS\n\n{body}"


def build_worker_agent(
    db: InvestmentDB,
    model_name: str,
    api_key: str,
    *,
    reasoning_effort: str,
    base_url: str = "https://openrouter.ai/api/v1",
    skills: str | None = None,
) -> Agent[None, WorkerResult]:
    """The Worker agent, built once over the process-singleton DB connection
    (ADR-004: one connection injected everywhere). `WorkerTools(db)` closes the
    connection into the three bound methods that become the agent's tools, so
    the Worker calls `db_query(stmt)` and never sees `_db` — the least-privilege
    boundary of worker/tools.py, unchanged.

    Deps type is `None`: the tools carry their own state (the closed-over db),
    so nothing flows through PydanticAI's dependency channel — which is exactly
    what keeps the Worker unaware of storage.

    `skills` overrides the loaded skill files (tests, prompt A/B); `None` loads
    `skills/`."""
    provider = OpenRouterProvider(
        # Shared transport (investment/openrouter_client.py): the split
        # timeouts and the bounded keepalive live in ONE place, because a
        # bare float here silently set the connect and pool budgets to the
        # read budget, and a reused dead connection then cost minutes.
        openai_client=build_openrouter_client(
            api_key,
            read_timeout=WORKER_TIMEOUT_SECONDS,
            base_url=base_url,
            max_retries=TRANSPORT_RETRIES,
        )
    )
    model = OpenAIChatModel(model_name, provider=provider)
    tools = WorkerTools(db)
    agent: Agent[None, WorkerResult] = Agent(
        model,
        output_type=PromptedOutput(WorkerResult),  # see requirement 1 above
        instructions=build_system_prompt(skills),
        # The three bridged tools as BOUND methods (worker/tools.py) — the
        # connection is captured in the closure, never passed as a deps object
        # the Worker could read.
        tools=[tools.db_query, tools.market_fetch, tools.portfolio_check],
        retries=OUTPUT_RETRIES,
        model_settings=OpenAIChatModelSettings(
            timeout=WORKER_TIMEOUT_SECONDS,
            openai_reasoning_effort=reasoning_effort,  # type: ignore[typeddict-item]
            extra_body=PROMPT_CACHE,
        ),
    )

    @agent.instructions
    async def _queryable_schema() -> str:
        """The tables `db_query` can read, appended to the prompt at run time.

        A DYNAMIC instruction rather than a constant, because the schema is read
        from the database (`describe_schema`) and this builder is synchronous —
        and because a schema that regenerates each run cannot go stale against a
        migration. It costs one local query per cycle against a dozen LLM calls
        the Worker no longer spends discovering the same thing.

        Measured 2026-08-06: without it the Worker opened every cycle by
        enumerating `sqlite_master`, twice over to beat the 20-row cap, and
        exhausted budgets of 8 and then 12 tool calls before reaching a single
        market question. `describe_schema` carries the full account.

        It does NOT breach the Worker's unawareness of storage (worker/agent.py
        docstring): it already has `db_query` and is told the DB holds the
        indicators. Naming the tables tells it what it may ask, not who wrote
        them — the Planner, Writeback and the journal stay invisible
        (`SCHEMA_HIDDEN_TABLES`)."""
        return "# QUERYABLE TABLES (db_query)\n\n" + await describe_schema(db)

    return agent


# History's frequency for a forecast, as of today (`forecasts.history_for`).
History = Callable[[Forecast], Awaitable[float | None]]


async def run_worker(
    agent: Agent[None, WorkerResult],
    context: str,
    *,
    printed: frozenset[str] = frozenset(),
    history: History | None = None,
    on_answer: Callable[[WorkerResult], Awaitable[None]] | None = None,
) -> WorkerResult:
    """Run one UC8 cycle: hand the Worker its prepared context and let it call
    the tools until it produces a complete `WorkerResult`.

    `context` is the Planner's assembled prompt (M8 Planner slice); until that
    lands, callers pass the rendered baseline directly. On schema-validation
    exhaustion PydanticAI raises (the Phase-1bis "never a silent pass" rule);
    the Monday-chain abort + ErrorEvent wrapping is the chain assembler's job,
    not this function's.

    `on_answer` receives the answer as soon as it lands, BEFORE the review turn:
    the caller persists what was paid for, and a crash in the review keeps it.

    Bounded by `UsageLimits`. When the tool budget runs out, the Worker gets ONE
    closing turn without tools to answer from what it has gathered
    (`_close_research`): on 2026-12-13 it asked for its 51st call at 08:33, the
    whole step failed, and the paid run was thrown away; the retry answered on
    exactly its 50th call. The answer is a complete, schema-valid WorkerResult,
    not a half-cycle — nothing partial is written. A closing turn that still
    calls a tool, or still has no valid answer, raises: the cap remains what
    stops a runaway loop, it no longer costs the reading of a careful one."""
    limits = UsageLimits(
        request_limit=WORKER_REQUEST_LIMIT,
        tool_calls_limit=WORKER_TOOL_CALLS_LIMIT,
    )
    last: Exception | None = None
    for attempt in range(1, WORKER_CALL_ATTEMPTS + 1):
        try:
            result = await _investigate(agent, context, limits)
            if on_answer is not None:
                await on_answer(result.output)
            return await _review(agent, result, printed, history)
        except (TimeoutError, json.JSONDecodeError) as exc:
            last = exc
            logger.warning(
                # "re-asking" only when there IS another attempt: the last one
                # said it too, and a log that announces a retry it will not run
                # sends the reader looking for a third call that never existed.
                "worker call attempt %d/%d cut or truncated (%s); %s",
                attempt,
                WORKER_CALL_ATTEMPTS,
                type(exc).__name__,
                "re-asking" if attempt < WORKER_CALL_ATTEMPTS else "giving the date its turn",
            )
    if last is None:  # unreachable: the loop runs at least once
        raise RuntimeError("no worker attempt ran")
    raise WorkerCallExhausted(
        f"all {WORKER_CALL_ATTEMPTS} worker calls cut or truncated ({type(last).__name__}: {last})"
    ) from last


CLOSING_REQUEST = (
    "Your research budget is spent: the tool calls you just asked for were not run, "
    "and no further call will be. Answer now from what you have gathered. Return the "
    "whole WorkerResult, and say in your reading what you could not check."
)


async def _investigate(
    agent: Agent[None, WorkerResult], context: str, limits: UsageLimits
) -> AgentRunResult[WorkerResult]:
    """The Worker's run with its tools, closed without them if the budget runs out."""
    with capture_run_messages() as messages:
        try:
            async with asyncio.timeout(WORKER_CALL_BUDGET_SECONDS):
                return await agent.run(context, usage_limits=limits)
        except UsageLimitExceeded as exc:
            spent = exc
    return await _close_research(agent, messages, spent)


async def _close_research(
    agent: Agent[None, WorkerResult],
    messages: list[ModelMessage],
    spent: UsageLimitExceeded,
) -> AgentRunResult[WorkerResult]:
    """The closing turn of a Worker whose tool budget ran out (see `run_worker`).
    The calls it asked for last are answered "not run", so the conversation it
    resumes is well-formed and it knows which questions went unanswered; the
    turn has no tools and the rewrite's request bound."""
    unanswered = (
        [p for p in messages[-1].parts if isinstance(p, ToolCallPart)]
        if messages and isinstance(messages[-1], ModelResponse)
        else []
    )
    history = list(messages)
    if unanswered:
        history.append(
            ModelRequest(
                parts=[
                    ToolReturnPart(
                        p.tool_name, "not run: budget spent", tool_call_id=p.tool_call_id
                    )
                    for p in unanswered
                ]
            )
        )
    # Logged here, before the turn, so a budget that bites is counted even when
    # the closing turn fails (CLAUDE.md: "log what spends it").
    logger.warning(
        "worker tool budget spent (%s); %d call(s) not run, asking for its answer without tools",
        spent,
        len(unanswered),
    )
    async with asyncio.timeout(WORKER_CALL_BUDGET_SECONDS):
        return await agent.run(
            CLOSING_REQUEST,
            message_history=history,
            usage_limits=UsageLimits(request_limit=REWRITE_REQUEST_LIMIT, tool_calls_limit=0),
        )


# ONE rewrite turn, and the tools are not its to use: it edits a reading it has
# already written, from the figures it is told it repeated.
REWRITE_REQUEST_LIMIT = OUTPUT_RETRIES + 2


async def _review(
    agent: Agent[None, WorkerResult],
    result: AgentRunResult[WorkerResult],
    printed: frozenset[str],
    history: History | None,
) -> WorkerResult:
    """One review turn, when the first reading needs one (owner, 2026-11-01 and
    -03: "relevant proposals, not leftovers", "simplify and shorten its prose").
    The Worker is told, in one message, the figures it restates from the digest
    the owner reads (`printed`), the figures it says in more than one place, and
    history's own frequency for each of its forecasts — which it otherwise
    guesses: on 2026-11-03 it called a 42% forecast "well above history's
    frequency", and history said 42%. Each count is logged before and after,
    so what the review changes is measured. A review that fails keeps the first
    reading: none of this is worth losing the cycle's reading over."""
    output = result.output
    if not printed and history is None:
        return output  # nothing to review against (a replay without a digest, a test)
    reading = output.market_signal_assessment
    repeated = repeated_figures(reading_text(output), printed) if printed else []
    twice = figures_said_twice(reading_parts(output))
    bases = [(f, await history(f)) for f in reading.forecasts] if history else []
    bases = [(f, b) for f, b in bases if b is not None]
    if not (repeated or twice or bases):
        logger.info("worker reading needs no review")
        return output
    logger.warning(
        "worker reading review: %d digest figure(s) repeated (%s), %d said twice (%s), "
        "%d forecast(s) against history (%s)",
        len(repeated),
        ", ".join(repeated),
        len(twice),
        ", ".join(twice),
        len(bases),
        ", ".join(f"{f.probability:.0%} vs {b:.0%}" for f, b in bases),
    )
    asks = []
    if repeated:
        asks.append(
            f"It restates figures the owner already reads in the digest: {', '.join(repeated)}. "
            "Remove them: say what they mean for the position, or drop a point that only "
            "restated them."
        )
    if twice:
        asks.append(
            f"It says these figures in more than one place: {', '.join(twice)}. Each figure "
            "belongs in ONE place, the one where a proposal rests on it."
        )
    if bases:
        lines = "; ".join(f'"{f.statement[:70]}": history {b:.0%}' for f, b in bases)
        asks.append(
            "History's own frequency for each of your forecasts, from where each series "
            f"stands today: {lines}. Keep a probability away from history's only where your "
            "reading says this time differs, and make the statement say so truthfully; "
            "otherwise replace the forecast or drop it: one at history's frequency adds "
            "nothing."
        )
    request = (
        "Review your market_signal_assessment. "
        + " ".join(asks)
        + " Return the whole WorkerResult with only these fixed, within the same limits, "
        "and do not call tools."
    )
    try:
        async with asyncio.timeout(WORKER_CALL_BUDGET_SECONDS):
            reviewed = await agent.run(
                request,
                message_history=result.all_messages(),
                usage_limits=UsageLimits(request_limit=REWRITE_REQUEST_LIMIT, tool_calls_limit=0),
            )
    except (
        TimeoutError,
        json.JSONDecodeError,
        ModelAPIError,
        UsageLimitExceeded,
        UnexpectedModelBehavior,
    ) as exc:
        logger.warning("worker review failed (%s); keeping the first reading", type(exc).__name__)
        return output
    after = reviewed.output
    logger.info(
        "worker reading after review: %d digest figure(s) repeated, %d said twice, forecasts %s",
        len(repeated_figures(reading_text(after), printed)) if printed else 0,
        len(figures_said_twice(reading_parts(after))),
        ", ".join(f"{f.probability:.0%}" for f in after.market_signal_assessment.forecasts),
    )
    return after


def reading_parts(result: WorkerResult) -> list[str]:
    """The prose parts of the reading, one string each."""
    reading = result.market_signal_assessment
    return [
        reading.bottom_line,
        *reading.what_the_system_misses,
        *reading.what_would_prove_it_wrong,
    ]


def reading_text(result: WorkerResult) -> str:
    """The parts of the reading the owner reads as prose. The forecasts are
    left out: each is a structured, scored claim whose threshold is its point."""
    return "\n".join(reading_parts(result))
