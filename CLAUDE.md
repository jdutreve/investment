# CLAUDE.md — Investment Agent (MVP Core)

Local single-user agent that builds retirement capital (Phase 1: accumulation).
V1 = portfolio ranking + weekly digest (Telegram, local outbox, and a Gmail
draft — ADR-015) + paper-mode proposals (switch defender / reallocate).
**V1 never executes a trade**; cognition is fully autonomous (no
user-validation gate — ADR-006), the owner alone places orders. V2 adds
auto-execution and learning from real performance.

> **ADR-007 pivot (accepted 2026-07-20) — read `docs/V1_STRATEGY.md`.** V1's
> ADOPTED allocation strategy is now the **market-signal monthly countercyclical
> stack** (market-priced credit-spread/slope regime → 4 concentrated books +
> trend overlay, MONTHLY cadence), not the seeded Dalio 4-quadrant
> portfolio rotation. **The non-negotiables below that describe the weekly
> chain, FAVORS and the ranking rule still hold, but as the RETAINED BRIDGE**,
> NOT the live allocation path. Where a rule below governs allocation, the
> market-signal stack path in V1_STRATEGY supersedes it; where it governs the caps,
> the caps still bind (stricter-of enforcement is unchanged).
>
> **ADR-014 (2026-08-15) — the bridge is PERMANENT, demoted and never retired.**
> The earlier wording ("not deleted until forward paper-mode earns the switch")
> promised a deletion that will not come: the three grounds for it all dissolved
> (the Worker's lever with ADR-012, the calendar dependency when the stack got
> its own clock, the benchmark role when `ms-trend-baseline` took it), and what
> keeps the bridge is a reason nobody had written down — it is the FAVORS PEER
> SET that makes `outcomes.strategy_probation_check` a measurement instead of a
> comparison with one rival. Its scenario-driven UC8 and cognitive reallocation
> blend are gone regardless (ADR-012); the 0.4/0.6 blend survives as pure
> mechanics inside `replay.py`. The `defender` flag stays on
> `4s-balanced-defender`, because `replay.load_inputs` reads that flag to build
> M6's B arm.

## Documentation map — load on demand

| File | Load it when you need |
|---|---|
| `docs/V1_STRATEGY.md` | **THE ADOPTED STRATEGY (ADR-007)** — the market-signal monthly stack, the migration plan, impact map, roadmap Step 0→7, open owner decisions. Read alongside MILESTONES. |
| `docs/MILESTONES.md` | **EXECUTION ORDER** — 13 increments, STOP points, incremental-seed map. Read before starting any work. |
| `docs/TASKS.md` | Full build spec, phase by phase — the implementation source of truth (DDL, seed data, job specs, CLI/dashboard spec). |
| `docs/DATA_MODELS.md` | Complete schema (13 entities, 11 relations, 3 TS, 15 doc tables), pinned calculation conventions, units, EventLog ordering semantics. |
| `docs/ARCHITECTURE.md` | Regime detection algorithm, Planner/Worker cycle, invariant confrontation & birth maturation, unified improvement cycle, replay harness. |
| `docs/USE_CASES.md` | UC0–UC9 step by step, proposal gates detail, Event Watch. |
| `docs/REVISION_NOTES.md` | V1 scope, core concepts, ranking rule, the 3 validations and their honest bounds. |
| `docs/DECISIONS.md` | ADRs (SQLite, local Mac, vintage discipline, ops layer, no-user-gate). Never contradict an accepted ADR silently. |
| `docs/IMPROVEMENTS.md` | Deferred features (I-N) and the triggers to revisit them. |
| `docs/EXAMPLE.md` | One full weekly cycle traced end to end (stagflation 2026). |
| `docs/INVARIANT_AUDIT_BRIEF.md` | Invariants and reference notes for an external auditor: birth, valuation, verdict, lifecycle, and the open points to audit (figures as of 2026-10-03). |
| `docs/INVARIANT_IMPROVEMENT_PLAN.md` | The lessons and the ordered actions drawn from the 2026-10-03 internal review and the external audit of the invariant mechanism — what is verified, what is only reported, what waits on an owner decision. |
| `docs/INVARIANT_TASKS.md` | The execution checklist of that plan, lot by lot — CLOSED 2026-10-10: what was done, what is parked and what would reopen it, what was decided against, and what five measurements said of the corpus as a source of signals. |
| `docs/WORKER_COMPETITION.md` | The production Worker against a shadow model on the same weekly context: protocol, fates scored by measurement, tally, forecasts due. Update it each session after a chain. |

Read TASKS + DATA_MODELS + ARCHITECTURE sections for an area before writing
its code.

## Working principles

- **Ask when in doubt** — if an ADR/spec doesn't settle it, ask the owner
  instead of guessing. But a *found bug* during review is not a doubt: fix it
  immediately, then report what was fixed.
- **Simple by default** — smallest implementation that satisfies the current
  milestone's Definition of Verified; no speculative abstractions or knobs.
- **Comment intent and execution context, not mechanics** — which
  ADR/Task/UC a block serves, what edge case it protects; reference specs
  from code (`# ADR-004`, `# see DATA_MODELS.md 'Ordering semantics'`).
- **Human-readable first**; prefer proven/boring over clever.
- **No dead code, no speculative stubs** — deferred work goes to
  docs/IMPROVEMENTS.md, not inert code. Delete obsolete code, don't disable.
- **State assumptions explicitly** when the spec is silent (comment + commit
  message); any non-obvious judgment call gets a one-line "why" in the commit.
- **Confirm before anything hard to reverse or system-wide** (deps, dotfiles,
  launchd, data deletion).
- **WHEN A SECOND ONE ARRIVES, FIND WHAT NAMED THE FIRST.** The most productive
  review question this project has: a constant, a set or a sentence that named
  the only thing existing when it was written, and a second thing arrives
  without the rule following. Five occurrences in the week of 2026-08-08 —
  `COGNITIVE_BOOK_ID` (one book id, then two, so gate 6 recorded on one and
  refused on the other), `HAVEN_EXEMPT` (IEF, then a cash fallback the
  exemption did not follow, freezing the stack through the 2022 drawdown), a
  hand-written `describe_rule` sentence, a hand-listed "every reachable state"
  test that stopped covering them, and a digest line saying "redirected to IEF"
  when the target was cash. Two more on 2026-09-20, both in the debt leg:
  `MONTHLY_OBSERVATION_TICKERS` named the only CADENCE that needed a
  one-observation lookback until a quarterly series arrived (now
  `OBSERVATION_LOOKBACK_TICKERS`, which states the rule instead of one of its
  cases), and `supports` held the only KIND of passage-to-invariant edge that
  existed — cosine similarity — until the curator's citations became a second
  kind, sharing its primary key, distinguishable only by `excerpt IS NULL`, and
  therefore destroyed unnoticed on every re-ingestion (13,411 of them; now a
  `cited` column that declares itself). Grep for the singular name; ask what
  else is now of its kind.
- **A RESEARCH RESULT THAT IS NOT IN `research_findings.FINDINGS` DOES NOT EXIST
  FOR THE WORKER.** On 2026-10-11 it called the month's book selection "the weak
  link" and its slope margin "boundary fragility" the morning two pre-registered
  tests had refused both: the results were in `docs/research/`, which the
  repository ignores, and nothing carried them to its context.
  `revision_measurement` holds what is a VALUE OF A KNOB; a structural variant
  of the rule, or a fact about the corpus, is not one. So the last step of an
  experiment — protocol written before its figures, run once — is an entry in
  `mechanical/research_findings.FINDINGS` (question, answer, figures,
  consequence) pointing at the TRACKED document that records it. It is rendered
  into the Worker's context beside the measured settings.
- **A DECIDED SYSTEM PROPOSAL GOES IN `planner/system_decisions.DECISIONS`.** The Worker's
  `data`/`process` ideas are only recorded; each session reviews the new ones, Claude
  proposes implement-and-measure or refuse, the owner decides (a new data series is never
  added without their approval), and the decision is an entry in the same commit — the
  Worker reads it in its context and on each idea it filed, and stops re-proposing it.
- **A bound whose consumption is not logged cannot be re-derived.** The Worker's
  12-tool-call budget was undiagnosable for a day — refused calls raised before
  the log line, so the budget counted fifteen and the log showed seven, and
  three successive theories were built on the missing eight. When you add a
  limit, log what spends it.

## Architecture in one screen

Three cognitive roles, strictly separated (full spec: docs/ARCHITECTURE.md):

**Which MODEL runs each role is `.env`'s business alone** — `PLANNER_MODEL`,
`WORKER_MODEL` and `CURATOR_MODEL` (the curator and both event triages), each
with its `*_REASONING_EFFORT` beside it, have NO default in the code (the agent
refuses to start without them) and no source file may name a model or an
effort. Each role states the CAPABILITIES it requires; a swap is a `.env` edit
plus a smoke test, never a code change — and for the curator, a re-run on
windows that produced candidates before (a planner swap lost that on
2026-11-15, which is why the curator has its own model).

- **PLANNER** (`PLANNER_MODEL` via OpenRouter, thinking mode) — assembles Worker
  context: mechanical baseline queries + LLM-chosen margin (corpus searches,
  ≤3 whitelisted zooms — never raw SQL). Post-Worker Call 2 = guardrail +
  knowledge extraction. Direct DB access in Python, no tool_call.
- **WORKER** (`WORKER_MODEL` via OpenRouter — every role routes there, owner
  decision 2026-07-21; needs structured output AND function tools in the SAME
  run) — investment expert; interprets,
  never calculates (indicators are already in the DB). DB access via 3
  bridged tools ONLY: `db_query` (FORBIDDEN_SQL whitelist, ≤20 rows),
  `market_fetch` (ALLOWED_TICKERS, ≤30 rows), `portfolio_check`. Unaware of
  Planner/Writeback/storage — never mention them in Worker prompts.
  `WorkerResult` always includes `innovations_proposed: list`; it carries NO
  allocation — the Worker does not allocate (ADR-012). Its reading of the
  mechanical decision is IN PARTS (`MarketSignalReading`, 2026-10-11): the
  bottom line first, then what the decision saw, what the tape did since, its
  judgement and its forecasts, each in a list of its own with the heading the
  owner reads it under.
- **MECHANICAL JOBS** (APScheduler, pure Python, no LLM) — everything else.

Scheduling (Europe/Zurich; laptop sleeps — ADR-002, so NO nightly cron):
- **Event-driven**: inbox watcher (60s poll, 5-min quiet) → ingestion batch →
  curator (LLM, knowledge extraction only); backup after every chain/batch.
- **Weekly chain, SUNDAY 08:00** (moved from Monday, owner 2026-08-12: the
  digest carries an order placed by hand, and Sunday morning is before the week
  opens. `chain.CHAIN_START_WEEKDAY` is the single anchor the cron and the
  due-check both read.) (ADR-007: the ALLOCATION DECISION runs MONTHLY, not weekly —
  the market-signal regime and market-signal books move slowly by design; the catch-up
  /NAV/regime-step/curation jobs below keep their natural weekly frequency,
  only the UC8 decision + digest gate on the monthly cadence. Indicative times,
  strictly sequential, abort +
  Telegram alert on failure; DUE-ON-START at launch/wake if the last success
  predates the most recent Sunday 08:00; A FAILURE RESTARTS WHAT FAILED,
  NOT THE CHAIN (owner, 2026-11-29): never redo, repay or write twice. Each step
  is journalled under the run's id and a same-day retry continues that run at
  its first uncompleted step, inside UC8 at the first paid answer not yet
  journalled; a step that calls a model stops after 3 failures in a run, and when
  it is UC8 the digest still goes out, saying "Worker analysis missing"; a later
  day, or a chain the owner asks for, is a new run from the top): 08:00 catch-up (market TS, regime
  step per new monthly print, NAV, expiry sweep) → 08:02
  **market-signal monthly decision** (`market_signal_cycle.py` — ADR-007's LIVE
  allocation: PIT inputs → credit-spread/slope signal → book → trend overlay →
  binding caps → EventLog → `Proposal(proposal_type='market-signal')`; runs on
  every week but is a no-op unless the month is new — decided by the first run
  after the month it reads is complete, ahead of its session — so the
  monthly cadence needs no separate schedule. It refreshes the stack's
  `portfolio_nav` on EVERY run, before that monthly check — the NAV is a weekly
  artefact feeding the ranking and the drawdown alert, only the DECISION is
  monthly) → 08:03 AAAF-R NAV refresh → 08:04 benchmark valuations + derived
  signals (the series every invariant is measured on; seed-only until
  2026-10-04) → 08:05 UC3 event watch → 08:06 world events (`watch/world_events.py`:
  Wikipedia's Current events portal, one triage per day, so elections, wars,
  energy and fiscal shocks reach the Worker — owner 2026-11-08) →
  08:10 UC4 curation sweep → 08:30 backtests→FAVORS → 08:35 scenario
  probabilities → 08:38 invariant forward sweep (`source='forward'`: every
  moment whose 12-week window has completed since the last sweep, confronted
  once) → 08:40 invariant weights → 08:45 UC6 valuations → 08:50 UC7
  ranking → 08:52 outcomes (verdicts +12w, calibration, probation, the Worker's
  forecasts that came due) → 08:54
  signal attribution (`mechanical/attribution.py` — the ADOPTED strategy's own
  measurement: the stack against its CONTROL ARM `ms-trend-baseline` and against
  every enabled portfolio, over 1y/3y/5y/10y/full, on one common as-of. It
  exists because `outcomes.strategy_probation_check` judges
  `source='agent-discovery'` strategies only, so `market-signal-stack` — the one
  that allocates — is the one the improvement cycle cannot reach. It REPORTS and
  never acts: a digest line every week and nothing else — the `warn` alert it
  raised when something Pareto-dominated the stack restated a standing fact
  every week and was removed by the owner on 2026-10-17) → plain words
  (`planner/plain_words.py`: the Planner explains the board's "What stands out"
  in very simple English; the code keeps the facts, an explanation shows only
  beside the exact line it explains, and a failure never stops the chain,
  owner 2026-11-29) → 09:00
  UC8 decision cycle (Planner Pre → Worker → Planner Post → Writeback gates;
  the Worker READS the market-signal decision as context and nuances it, it
  never re-picks the book) → 09:30 digest, sent on THREE channels
  (`delivery.py`'s Telegram/local-file pair, plus a Gmail draft the agent
  creates itself via IMAP — ADR-015; the Gmail step is additional and
  best-effort, never able to abort the chain). Full annotated timeline:
  docs/USE_CASES.md.
  **THE REFRESH BLOCK IS THE FIRST THREE STEPS, and the order is load-bearing.**
  (A fourth step closes the block since 2026-10-04 — `benchmark-valuations`,
  which reads the NAV and must follow all three.)
  catch-up rebuilds the STATIC portfolios' NAV and deliberately skips
  `seed_data.TIME_VARYING_PORTFOLIOS`; the market-signal and AAAF-R steps are the
  producers of those three series (`ms-stack`, `ms-trend-baseline`,
  `aaaf-r-USD`). Every reader of `portfolio_nav` — backtests→FAVORS, UC6, UC7 —
  must follow ALL THREE. Until 2026-08-30 the two producers ran after UC7,
  so the sentence above ("feeding the ranking") was false for exactly the
  portfolios it mattered for: the 2026-08-30 ranking scored `ms-stack` on its
  NAV row of 2026-08-21 while every static portfolio was scored on 2026-08-28,
  and ranks 3 and 4 swapped on the difference. `value_portfolios` now WARNS when
  the enabled portfolios do not all value on one date.
- UC9 (user chat) may trigger one ad-hoc UC8 re-run per day.

## Stack

Python 3.13 (uv) · SQLite WAL single file `~/data/investment/investment.db`
(ADR-004) · PydanticAI (the LLM abstraction — no homemade wrapper) ·
sentence-transformers in-process (384 dims) · APScheduler single process ·
launchd on a MacBook Pro M5 (ADR-002) · Yahoo+FRED (ALFRED first-release
vintages — ADR-003; 35y backfill →1991 via HISTORY_PROXIES splice) ·
Telegram bot + `invest` CLI + local dashboard 127.0.0.1:8765 — three fronts
of ONE command layer `ops/commands.py` (ADR-005): reads direct on SQLite,
writes only through the running agent. All indicators USD (rf = ^IRX);
USD end to end — display, NAV and performance (owner, 2026-08-08); CHFUSD=X is
tracked but unused. Full table: docs/TASKS.md Phase 0.

## Non-negotiable rules

**SQLite (ADR-004)** — agent = sole writer, ONE connection opened in
`main.py` and injected everywhere; writes serialized via one asyncio executor
path, always inside explicit transactions. `trace` mandatory on every vertex
(`ValueError` if empty); exempt: `passage`, `regime_type`, `event_log`.

**EventLog** — append-only; monotonic ULID id = THE canonical append order
(a hard guarantee, enforced in `InvestmentDB`). **Every UC side-effect is
appended to EventLog BEFORE its vertex/edge commit**, same transaction.
Exempt: UC0 seed (closing SeedEvent) and pure TS writes.

**No user gate (ADR-006)** — invariants, strategies, scenario probabilities
and thresholds all mature MECHANICALLY: measure → propose → maturation window
→ adopt/reject. Invariant verdict (three outcomes, ADR-006 amendments), JUDGED
AT FIXED CHECKPOINTS — every 10 decided moments, on the record's first moments
in date order, and nowhere between (owner decision D5, 2026-10-05):
`integrated` iff the count reaches the checkpoint's bar, the bars being computed
so that a claim which knows nothing is integrated AT LEAST ONCE over its whole
life ≤ 5% of the time, and never below θ of the count; `rejected` iff the count
falls to the checkpoint's rejection bar, computed the same way on the other
side — a claim exactly at θ, the weakest worth integrating, is rejected at
least once over its life ≤ 5% of the time (owner, 2026-10-06; the per-look
"refuted" and "inadequate" branches it replaces rejected such a claim in 21.6%
of lives); else `proposed` = INSUFFICIENT EVIDENCE only. **A THRESHOLD PER LOOK IS NOT A THRESHOLD PER
LIFE**: 5% at every confrontation integrated a fair coin in 20% of lives, and
the corpus's own conditions moved to dates where they mean nothing in 9%.
**THE NULL IS MEASURED, NOT ASSERTED**: each invariant is judged against the
every-date confirmation rate of its own protocol
(`invariant.null_confirmation_rate`) — near 0.50 for an asset class against the
others, 0.41 to 0.68 for one strategy against the others. **5% IS PER INVARIANT,
NOT PER CORPUS**, and that is a choice (owner, 2026-10-06): measured on a joint
placebo of 247 conditions, 0.2 invariant is integrated by chance at any one
time and at least one is 16% of the time. Effect size and
evidence are BOTH required: θ asks "worth acting on?", the bar asks "do we
know it at all?". Belief does not grant integration, history does. When little
or nothing is integrated the Worker reads the judged CANDIDATES, each labelled
"not established" with its record — it decides nothing. Nothing
stays proposed forever; nothing is adopted without measurement. The unified
improvement cycle (docs/ARCHITECTURE.md) covers Proposals (verdict at +12w),
strategies (12w probation), scenarios (calibration scoring).

**Invariant weight model** —
`weight_effective = max((weight_initial × 4 + confirmations) / (4 + N), floor_weight)`,
N = confirmations + infirmations. **BELIEF IS A PRIOR THE EVIDENCE REPLACES**
(owner, 2026-10-03): `weight_initial` counts as 4 confrontations at that rate
(`invariants.PRIOR_CONFRONTATIONS`), so an unmeasured claim weighs what it was
born with and a measured one converges on its record, from above OR below. It
was `weight_initial × market_score` until then, which made the starting weight
a CEILING — measurement could only take weight away, an unmeasured claim
outweighed the same claim confirmed 65% of the time, and reference notes
averaged 0.656 against 0.562 for the integrated invariants.
**NOTORIETY SETS WHERE A CLAIM STARTS, NOT WHERE IT STOPS** (owner,
2026-09-21): the `author` tier fixes the STARTING band — dalio 0.80-0.90 ·
marks 0.75-0.85 · null/other 0.40-0.70 · system 0.15-0.25 — and
`floor_weight` is **0.05 for every tier**, a visibility floor, not a
reputation. It used to rank authors (dalio 0.40 · marks 0.35 · other 0.20) and
that floor BOUND 78% of Dalio's invariants, so reputation was the weight four
times out of five; measured over 4,452 confrontations the corpus's four books
confirm at 0.506-0.536 and are pairwise indistinguishable, Dalio's rate being
the closest to chance and the best measured. Belief buys the head start,
history is free to take it back.
**A LITERATURE CLAIM IS NOT A VERDICT** (ADR-006 amendment, 2026-11-15, made
automatic 2026-11-17): status `literature` holds a long-horizon idea this engine
cannot measure, stated by TWO OR MORE AUTHORS of the corpus. The curator's model
reads each note once, groups the claims by idea, and factors each idea into one
statement (`invariant.factored_into`); nobody files or approves one. The engine
never confronts, weighs or re-judges it; the Worker reads it when the week's
retrieval finds it relevant, labelled as the literature's, never as integrated.
"Established" in this project still means INTEGRATED.
**A REFERENCE NOTE CARRIES NO WEIGHT** (owner, 2026-10-04): it has no condition
and no effect, so nothing can ever measure it, and a weight on what is not
measured is the author's reputation under another name. `weight_effective` is
NULL for `status='reference'`; retrieval orders measured invariants by weight
and places the notes after them, by relevance; the Planner and the Worker read
"reference note, not measured" where a number used to be.
`market_score = confirmations / (confirmations + infirmations)` (1.0
until first confrontation). **AN INVARIANT IS TIMELESS** (owner, 2026-10-03):
no date enters its weight. Whether its condition holds TODAY is applicability
(ACTIVE, `active_invariant_ids`), never weight. A `recency_factor` multiplied
in here until then; the spec said a dormant invariant "must NOT decay" and
pinned `days_since = today − last_active_day`, which decayed it — 114 of 250
measurable weights were halved because their condition slept. The intent was
right and the formula was not, so the factor is gone rather than repaired:
applied as intended it is 1 in both cases. **ONE WRITER OF AN INVARIANT'S
STANDING**: `invariants.restate_invariant` writes score, weight AND verdict
together, from the MEASURED confrontations alone — the birth sweep and its
weekly forward continuation. **A WORKER EVALUATION IS A READING, NOT EVIDENCE**
(owner, 2026-10-04: decisions rest on measurements only): it is recorded and
counted nowhere. It used to count like a measured moment and moved the score
while leaving `status` as the last weekly restatement wrote it.
Weight-like fields are 0–1 fractions everywhere. Every invariant matures over
35y at birth, whoever wrote it — the seed, the Worker's innovation commit, or
the curator, whose every sweep ends with the maturation. **A RECORD IS
RE-MEASURED WHEN ITS DATA IS REPAIRED** (owner, 2026-11-14): the fingerprint
that decides "already matured" knows what was asked, not what it was measured
on, so the seed compares what a sweep reads before and after it rewrites the
data, and re-measures every invariant reading a value that existed and
changed. The 2026-10-17 year-on-year repair had left every record reading
inflation, growth or a real rate measured on the misread series for four
weeks, and nothing said so. Details: docs/ARCHITECTURE.md "Birth maturation".

**Ranking rule** — all enabled portfolios ranked together, defender included,
never privileged. Sort: `sortino_rolling` DESC, with Sortino ties GROUPED, not
compared pairwise: a row joins the current group while within 0.02 of that
group's LEADER (highest Sortino), else opens a new group and leads it. Within
a group: `calmar_rolling` DESC, then `max_drawdown` (less negative wins).
A *pairwise* "tied within 0.02" test is NOT transitive (1.00/1.015/1.03: A ties
B, B ties C, C beats A) — it admits no consistent order and the result follows
row order; grouping makes the key `(group, −calmar, −max_drawdown)`, a total
order (M4).
A record shorter than the 756-day window is NOT COMPARABLE and is ranked after
every other portfolio (`snapshots.is_comparable`). NO CALMAR FLOOR (owner,
2026-11-29): a Calmar below 1.0 used to send a row to the bottom, which ranked
spy-USD last at 0.98. TWO things keep a row ranked while
barring it from the defender role and proposal candidacy, and they are separate
rules with separate mechanisms: breaching the user DRAWDOWN rule (stamped on the
snapshot as `excluded_from_candidacy`, `snapshots.breaches_drawdown_rule`), and
being a BENCHMARK (`seed_data.BENCHMARK_PORTFOLIOS` = `all-weather-USD`,
`spy-USD` — refused by kind in the challenger search, and carrying no flag,
since the flag means the drawdown one). A yardstick is ranked so it is seen and
never proposed so it cannot be bought.

**Binding caps** — `user_profile.max_single_asset_pct` (**60%** since 2026-08-14
for the tight-flat book's SPY 60, where the equity dial's Sortino peaks; 50 by
the ADR-007 addendum, 40 before it. It binds the largest ASSET CLASS of an
allocation, not the largest ticker — `SPY 50 / VTI 20` is 70% of one exposure —
and `/cap <pct>` moves it) and
`max_drawdown_pct` (**-25%**, raised from -15% by ADR-007 for the
accumulation-horizon market-signal stack; it bounds the STACK's realized drawdown,
not each book standalone) bind the defender role and ALL proposal candidacy;
per-portfolio rules may only be STRICTER. Writeback enforces the stricter of
the two and blocks any violating proposal — **on the ranking/bridge paths.
ADR-009 scopes the DRAWDOWN leg out of the market-signal path**: it is measured
there on the stack's 36-month rolling drawdown and raises a digest ALERT,
because refusing a proposal cannot exit a position, only freeze one — and the
proposal blocked during a drawdown is the trend overlay's flight to safety. The
concentration cap still binds, EXCEPT on the haven chain — `HAVEN_EXEMPT` =
IEF **and the cash fallback** (ADR-007's second addendum, extended 2026-08-08
after the cap froze the stack in its stale book on four of the seven 2022 dates
of the M8b run). Same reason as the drawdown leg: a refusal cannot exit a
position, and the target being refused was the flight to safety itself.
`reallocation_gates` takes the same exemption for the bridge's mechanical
blend, which is now its only cognitive-free caller (ADR-012).

**Trading costs (ADR-010)** — ONE rate, `ratios.TRADING_COST_BPS` = **23 bps
per order** (Saxo actual; no FX leg, every portfolio is USD in a USD account),
charged to EVERY NAV — the BENCHMARKS included (both of them since 2026-08-15),
the temporary NAVs that score a proposal at +12w included (I-45), and the
monthly drift-rebalance included. `system_thresholds.replay_cost_bps` must equal
it: a replay that validates a strategy and a ranking that compares it have to
charge the same rate.

**THE WORKER DOES NOT ALLOCATE THE STACK (ADR-012)** — it READS the
market-signal decision and contributes a qualitative reading, invariants, rule
revisions and process critiques. It proposes no allocation for any book the
owner holds: `dispose_reallocation` and its gates are gone, and the two M8b
measurement books with them. **EXCEPT ITS OWN BOOK (ADR-016, 2026-11-19)**:
`worker-portfolio`, which it allocates freely each cycle (`my_book`), held
from the next session, measured and ranked like every portfolio, never
touching what the owner holds (`mechanical/worker_book.py`). A disagreement with the RULE goes through
`innovations_proposed` (`strategy_revision`), where ADR-006's maturation
MEASURES it instead of applying it once on conviction.

This subsumes ADR-011 rather than contradicting it: its gate 0 refused cognitive
reallocations aimed at the stack, and there are none left to refuse, so the
property holds by construction. The retained bridge's defender is now purely
mechanical (`replay.py` applies the 0.4/0.6 blend through `blend_allocation` +
`reallocation_gates`), which makes it the cleaner benchmark — two mechanical
policies compared, no LLM variance inside either. Two days of M8b runs are the
evidence, and ADR-012 records both what they show and what they do not.

**Mechanical calculations** — Sharpe/Sortino/Calmar in numpy/pandas, no LLM;
rolling window 756 trading days; cumulative `return_3m/6m/1y/3y/5y` on
calendar windows; all formulas pinned in docs/DATA_MODELS.md "Calculation
conventions" — two implementations must produce the same numbers. Indicator
(never "ratio") is the canonical generic term.

**Regimes** — 5 seeded `RegimeType`s (stagflation = alias of
falling-growth-rising-inflation); deflation is a TAG on Regime instances,
never a type. Detection on level/speed/acceleration (direction classified on a
speed smoothed over `regime_speed_smoothing_months`), with
`regime_confirm_prints`-print hysteresis (M3-calibrated: 3);
growth axis = GROWTH_COMPOSITE. FAVORS/DESIGNED_FOR point to RegimeType;
IN_REGIME to Regime instances. Algorithm: docs/ARCHITECTURE.md.

**Vintage discipline (ADR-003)** — a MarketData row's `ts` is the date the
value became KNOWABLE (publication-dated, ALFRED first-release); replay and
maturation are point-in-time by construction (`ts ≤ t`).

**Entities** — 13 vertices, 11 relations (5 M:N tables + 6 FK columns),
3 time-series, 15 document tables (10 in the spec + `curated_passage` the M7
curation checkpoint, `innovation` the recurrence ledger, `revision_measurement`
the measured-verdict ledger, `forecast` the Worker's scored forecasts,
`literature_reading` which notes state a long-horizon claim). These counts named what existed when they were
written and drifted three times; the schema is the authority
(`db/schema.py` section headers carry the same counts). Complete schema:
docs/DATA_MODELS.md.

## Dev standards (essentials)

- **Zen of Python governs judgment calls**: explicit, simple, flat, readable.
- `uv` + committed `uv.lock` + `.python-version` (3.13). `ruff` with
  `E,F,I,UP,B,SIM,RUF` (line 100) + `ruff format`; `mypy --strict` on
  `src/investment/` (inline `# type: ignore[code]` + reason only).
- Full type hints (PEP 604); `pydantic` models at every I/O boundary (DB
  rows, LLM outputs, HTTP), frozen for read-many value objects.
- All persisted timestamps UTC; Europe/Zurich only at the presentation edge.
- Indicators are `float` (numpy/pandas vectorized) — no `Decimal` reflex.
- Asyncio single-writer: never block the loop; CPU-bound via
  `run_in_executor`; external calls behind a per-provider `Semaphore` +
  timeout + exponential backoff; no fire-and-forget tasks without a handle.
- Every mechanical job idempotent (UPSERT, check-before-append).
- `pydantic-settings` fails at startup on missing keys; SIGTERM/SIGINT →
  finish transaction, checkpoint WAL, close. No bare `except`; unhandled
  errors surface (chain aborts + Telegram alert). Stdlib `logging` with
  `run_id` per scheduled run; `print` only in CLI output.
- Tests: `pytest` + `pytest-asyncio` under `tests/`, real throwaway SQLite
  (no mocks); one integration test per mechanical job; `hypothesis` for
  numeric invariants that must hold at the edges.
- Secrets in `.env` (never committed; `.env.example` documents keys); no
  secret in logs or EventLog payloads. Pre-commit: ruff, mypy, secret scan.
- Schema: `CREATE TABLE IF NOT EXISTS` for V1; first post-go-live change
  starts a numbered migration convention.
- Dashboard (`ops/dashboard/`): **Vite + React + TypeScript, built to static
  assets served by the agent's own aiohttp process** (ADR-005 amendment
  2026-08-15 — the "no build step / no new framework" clause is retired, the
  no-CDN and one-runtime-process clauses are not). Same-origin, so the
  `X-Ops-Token` model is unchanged; no dev server in the shipped path; escape
  all rendered text; errors surfaced, never swallowed. Spec: docs/Dashboard.md
  (features + success criteria, phased) and docs/TASKS.md Phase 6ter (API and
  command-layer contract).

## Git

Public repo, solo dev, no PR — commit straight to `main`, one commit per
milestone (`feat: M<N> — description`), push with `gh`/https. English is the
sole language of the project: code, comments, docs, commits, identifiers.

## Definition of Done

Per-milestone "Definition of Verified" lives in docs/MILESTONES.md (the
execution checklist); the V1-wide 13-point Definition of Done lives in
docs/TASKS.md and docs/USE_CASES.md UC0 (seed inventory, weekly cycle,
maturation, replay gate, outcome scoreboard).
