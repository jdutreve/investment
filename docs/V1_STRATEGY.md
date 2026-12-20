# V1_STRATEGY.md — the adopted strategy + migration plan

> **THE PINNED PAIR IS NOT IN THIS FILE.** It lives in
> `mechanical/market_signal.py` (`PINNED_CAGR` / `PINNED_MAX_DRAWDOWN`), which
> `drift_violations` confronts on every weekly run. This banner used to carry it
> and was two supersessions behind when the owner caught it on 2026-08-14 — the
> FIFTH time a copy in this file went stale. Every figure below any heading here
> is history with a date on it; nothing in this file states the current pair.
>
> **What the stack IS, in one line:** the two market signals name a 2x2 state,
> the state selects one of four concentrated books, a graduated trend overlay
> moves each checked sleeve out by the fraction of its moving averages it has
> fallen below, and the haven chain ends in cash. The constants are the
> authority; `describe_rule()` generates the prose from them.

**Status: ADOPTED as the V1 candidate (owner decision, 2026-07-19).**
Backtest-validated only. "Adopted" means it is the strategy the code will be
wired to and that FORWARD PAPER-MODE will validate — NOT that it is proven.
The M6 premise-gate philosophy still governs: real evidence is forward, not
backtest. This pivots the project's operating strategy away from the seeded
Dalio 4-quadrant portfolio-rotation toward a Verdad-style countercyclical
market-signal stack (docs/Countercyclical+Investing; full comparison
docs/STRATEGY_COMPARISON.md).

## The adopted stack

**Regime signal (market-priced, contemporaneous — replaces the lagged CPI/GDP
detector for allocation):**
The two indicators are read INDEPENDENTLY and their 2x2 names the state (since
2026-08-14; the wide branch used to return before consulting the slope):
- credit spread `BAA10Y` vs its 10y trailing median → WIDE or TIGHT;
- slope `T10Y2Y` vs its own 10y trailing median → STEEP or FLAT.

Books are named after the SIGNAL STATE that selects them, never after a macro
regime (ADR-007 third addendum, 2026-07-20 — renamed from
growth/inflation/slowdown). Measured, the signal is orthogonal to CPI: the book
formerly called "inflation" averages CPI YoY 2.99 vs 2.23 for the one formerly
called "growth" (docs/IMPROVEMENTS.md I-39). The seeded entity IDs keep their
original spelling because EventLog is append-only.

**Books (concentrated pure-asset tilts). The single-asset cap was raised 40→50
for that concentration (ADR-007 addendum) and 50→60 on 2026-08-14 for the
tight-flat book; it binds an ASSET CLASS, not a ticker.** Restate these only
from `mechanical/market_signal.py BOOKS`, which is the authority:
- `credit-spread-wide-yield-curve-flat`: IWN 50 / SPY 50
- `credit-spread-wide-yield-curve-steep`: SPY 50 / IWN 40 / GLD 10
- `credit-spread-tight-yield-curve-flat`: SPY 60 / GLD 40
- `credit-spread-tight-yield-curve-steep`: VCIT 50 / IEF 50 (VCIT 50 / IEF 40 / IWN 10
  until 2026-10-17 — see "The bond book's 10% equity sleeve")

**Trend-following overlay:** every CHECKED sleeve — SPY, GLD, IWN, and VCIT
since 2026-08-14 — is redirected to IEF by the FRACTION of its moving averages
it has fallen below (GRADUATED since 2026-08-14: two lines, so a sleeve is held
in full, half out, or fully out), and IEF is checked too: when the haven is
below ALL of its own lines the destination becomes cash. This is the drawdown
control, and it is what carries the stack's -16.50% against the -51.80% the same
book runs unhedged. In risk-off several sleeves can redirect at once,
concentrating the haven to ~90-100%; the haven CHAIN — IEF and the cash fallback
— is therefore EXEMPT from the single-asset cap (ADR-007 addendum choice (a),
extended to cash 2026-08-08 — it is a deliberate safety redirect, not a
conviction bet).

The WINDOWS are deliberately not named here. They are a measured knob
(`MA_WINDOWS`, two lines since 2026-08-14; one 300-day line from 2026-08-11 and
200 before it), and every copy of the value in prose has gone stale within a day
of it moving; `mechanical/market_signal.py` holds it and `describe_rule()`
states it to the Worker.

**Cadence: MONTHLY.** No VIX crisis overlay (measured to hurt at monthly
cadence: 7.57%/-25%).

**Backtest performance. EVERY FIGURE BELOW PREDATES THE 2026-08-13 LOOK-AHEAD
FIX and is optimistic by roughly a point a year** — see "The look-ahead" at the
foot of this file. They are not comparable to anything measured after that date.
Read "The attribution" too before quoting the "+3.80 vs B" as the strategy's
edge: B is a PASSIVE benchmark with zero turnover, so it never earned any of the
bias the stack did, and the margin absorbs the whole of it.

The pinned pair is in `mechanical/market_signal.py` and nowhere else — see the
banner at the top of this file. That module carries every supersession with its
date, its measurement and its owner signature, and `drift_violations` checks the
live stack against it every week.

Do not restate it here. This file has quoted a superseded pair as "the"
performance FIVE times, most recently on 2026-08-14 when the owner found it two
supersessions behind in the header banner AND in this paragraph. The standing
instruction not to copy it has been in this file since August and has not worked
once; the fix that did work was making a machine read the number.

The table below is the **2026-08-02 state, kept as history** (live DB, 1991-2026,
net of Saxo's real 23 bps per order, vs B = risk-parity All Weather, B net of the
same cost, ADR-010). Three changes have landed since — the overlay completion
(2026-08-07), the two trajectory knobs and the 300-day window (both 2026-08-11):

| | value (2026-08-02, SUPERSEDED) |
|---|---|
| CAGR | 11.14%/yr (+3.80 vs B, both sides net — both halves of the split independently) |
| Sortino | 1.09 (B: 0.92) |
| Max drawdown (daily) | **-23.8%** (breached the -15% rule then in force; the cap is -25% since ADR-007 and the stack has been compliant since; for TODAY's drawdown read the module, not this history row) |
| Changes | 2.8/yr |
| Fee drag | **0.66 pt/yr** measured (gross 11.80% → net 11.14%) |

Those were the post-hysteresis numbers (ADR-007 fourth addendum, 2026-08-01:
`CONFIRM_DECISIONS = 3` — a book switch waits for 3 confirming monthly
decisions), restated under ADR-010's single cost rate. The pivot was signed on
the un-damped **9.85% / 0.94 / -24% / 3.4 changes-a-year** and the hysteresis
addendum on **11.26% / 1.11**, and the interim 10 bps/side estimate on
**11.51% / 1.14**; all are history, not targets. As of that date neither the
books, the signals, the overlay nor the caps had changed — and that sentence
stopped being true five days later: the OVERLAY has changed twice since
(2026-08-07 completion, 2026-08-11 window) and the CAPS once (-15% → -25%,
40% → 50%). The books and the two signals are still exactly as ADR-007 signed
them.

The "~1.5 pt/yr fee drag" this table used to claim was wrong by a factor of ~2:
the measured drag at the REAL rate is **0.66 pt/yr**. The rate is no longer an
assumption — 23 bps is the owner's actual Saxo per-order commission, with no FX
leg, since every portfolio here is USD held in a USD account. The stack trades
~4.6x more than the static books (1.21 vs ~0.26 sum|dW|/yr), so it carries ~10x
their fee drag; that asymmetry is real and now fully priced in, and the +3.80
edge survives it.

## Why monthly

Weekly and monthly give the SAME return (9.83 vs 9.85) and drawdown (-24%),
but monthly cuts changes 8.2 → 3.4/yr and quadruples the median holding period
(14 → 61 days). This serves three pressures at once, at ~no return cost:
- **fees** — fewer round-trips (Saxo per-order commissions hit small trades);
- **Swiss tax status** — longer holdings move toward the 6-month private-
  investor safe harbor (Circular 36) that protects the 0% capital-gains
  exemption; see OPEN #2;
- **manual execution** — ~3-4 order events/year instead of ~8 with clusters.

## What changes (projected) — by area

Legend: [done] already deployed · [new] to build · [decide] owner call.

- **A. Data / signals — [done].** BAA10Y (credit spread), T10Y2Y (slope), IWN
  (small value), VCIT (IG credit) are seeded and in the live DB. Trailing
  medians and the trend moving averages are computed at decision time (no new
  series).
- **B. Regime classification — [new].** A market-signal regime module
  (credit-spread + slope → growth/inflation/slowdown). Replaces the macro
  detector *for allocation*. The existing CPI/GDP detector can stay for the
  regime graph / invariant conditions, but the allocation decision keys off
  the market signal. (This is I-38, now committed.)
- **C. Strategies / Portfolios (seed) — [new].** Seed the 3 market-signal books as
  Strategy/Portfolio entities. The 7 seeded books are retained as BENCHMARKS
  (B, SPY-proxy, etc.) or retired — [decide].
- **D. Trend-following overlay — [new].** A mechanical module: SPY/GLD sleeve
  → IEF below its moving average, evaluated monthly.
- **E. Cadence weekly → monthly — [new] + [decide-ADR].** CLAUDE.md pins a
  weekly Monday chain (ARCHITECTURE.md). Moving the DECISION cadence to
  monthly is a scheduling change that needs an ADR amendment. Note: the
  catch-up / regime-step / NAV jobs can stay at their natural frequency; only
  the allocation DECISION goes monthly.
- **F. Decision logic (UC8) — [new].** regime → book selection + trend
  overlay, run through the EXISTING binding-cap gates (max_single_asset_pct,
  drawdown rule) in `mechanical/gates.py`. The switch/reallocation-blend path
  is superseded for this stack.
- **G. Docs / ADRs — [decide].** An ADR recording the framework pivot (Dalio
  4-quadrant macro → market-signal countercyclical), CLAUDE.md update,
  MILESTONES revision. "Never contradict an accepted ADR silently" — this
  needs explicit sign-off, not a silent rewrite.

## Impact map — the crossroads is at STRATEGY level, not INFRASTRUCTURE

**KEPT intact (the plumbing — reused unchanged):** market-data pipeline
(Yahoo/FRED + ALFRED vintages + splices, M2), SQLite/EventLog/InvestmentDB
(M1), NAV synthesis `ratios.py` (M4), the replay + calibration harness
(M6 — now used to validate the wired stack against the scratchpad numbers),
the binding-cap gates `mechanical/gates.py`, the corpus/invariant factory
(M7), the Planner/Worker architecture (M8). ADR-002/003/004/005/006 are all
unaffected. M6's mechanical premise-gate verdict is unchanged.

**DEMOTED / superseded (the OLD cognitive core — kept as fallback + benchmark,
NOT deleted until forward paper-mode earns the switch):**
- **Macro regime detector (M3, STOP point).** Its CPI/GDP quadrant output no
  longer drives ALLOCATION — the market-signal regime does. It survives for
  invariant `condition` evaluation and as a monitoring/regime-graph view.
- **FAVORS (M5).** Not used by the new stack at all — consistent with I-35
  (FAVORS' per-regime ranking is noise). Retire from the decision; keep only
  if still wanted for invariant confrontation.
- **UC7 portfolio ranking / `portfolio_weekly_snapshot`.** The new stack
  selects a book by regime, it does not rank-and-switch. Ranking becomes a
  monitoring instrument, out of the decision path.
- **UC8 switch gates + the 0.4·scenario + 0.6·favors reallocation blend.**
  Superseded by regime→book + trend overlay (still run through the SAME
  binding-cap gates).
- **Scenarios (bull/base/bear per strategy) + scenario probabilities.** Out of
  the decision; the credit-spread/slope regime replaces the scenario read.
- **The 7 seeded Dalio portfolios.** Demoted to BENCHMARKS (B, etc.).
- **Weekly Monday decision cadence.** → monthly for the ALLOCATION decision
  (catch-up/NAV/regime-step jobs keep their natural frequency).

**NEW to build:** the market-signal regime module (credit-spread + slope), the
3 market-signal books (seed), the trend-following overlay, the monthly decision
path. (Data for all of it is already deployed — area A.)

**DOC / ADR surface (needs explicit owner sign-off — "never contradict an
accepted ADR silently"):** a new ADR recording the framework pivot (Dalio
4-quadrant macro → market-signal countercyclical market-signal) + monthly cadence;
then revisions to CLAUDE.md (the weekly-chain, FAVORS, ranking-rule, regimes
sections), ARCHITECTURE.md, USE_CASES.md (UC7/UC8), DATA_MODELS.md, and the
MILESTONES roadmap. The knowledge factory (corpus/invariants/Worker) is
FRAMEWORK-AGNOSTIC — it validates market beliefs mechanically — so it survives
the pivot; only what it ORIENTS changes.

## Future steps (roadmap) — ordered, with the crossroads discipline

**Step 0 — record the decision FIRST.** Write the framework-pivot ADR + the
CLAUDE.md/docs revisions before touching code (an accepted ADR must not be
contradicted silently). This is where OPEN #3 is signed off.

**Step 1 — M6-bis: wire the stack, keep the bridge.** Move it from scratchpad
to production: seed the 3 books, build the market-signal regime module + the
trend overlay + the monthly decision path through the existing gates.
**Replay-validate it reproduces 11.14%/-23.8%** (anti-drift check — the same
guarantee that caught the M6 rebalance bug; 9.85% was the pre-hysteresis pair,
ADR-007 fourth addendum). Ship an inspection view.
CRUCIAL: **do NOT delete M3/M5/UC7-8** — keep the old design wired as
fallback + benchmark until forward paper-mode earns the full switch. Passing a
crossroads ≠ burning the bridge.

**Step 2 — resolve the two owner constraints (OPEN #1, #2)** before go-live:
the -15% rule and the Swiss tax status. If -15% must hold, the drawdown brake
that survives MONTHLY cadence is TBD — tested in PAPER-MODE, not more backtest.

**Step 3 — M7 corpus + invariant factory** (build unchanged; re-pointed): the
factory is framework-agnostic; its invariants now orient the credit/slope
signals instead of the 4 quadrants.

**Step 4 — M8 Planner + Worker + gates.** The Worker nuances the monthly
regime/book decision (qualitative reading of the credit-spread/slope state).
**Wired 2026-08-02:** the decision itself runs MECHANICALLY
(`market_signal_cycle.py`, 08:02, in the refresh block and before UC8) and its
full record — signal
values vs their trailing medians, the dates each input became knowable, the
hysteresis position, the sleeves below their moving average — is passed into the
Planner baseline and rendered into the Worker's context.

**"Nuances" is defined by ADR-011, and it is narrower than the word suggests.**
The mechanical allocation is SOVEREIGN: the Worker can neither cancel it (no
data path exists back into the cycle), nor delay it, nor adjust its weights.
ADR-011 held that line with gate 0 of `dispose_reallocation`, which refused any
cognitive reallocation aimed at a `TIME_VARYING_PORTFOLIOS` row — and until
2026-08-02 the separation held only because `ms-stack.defender` happens to be
False, which **this Step 6 was scheduled to flip**. ADR-012 then made the point
moot by deleting the cognitive allocation path itself: there is no reallocation
to refuse, so the property holds by construction and the gate is gone with the
function that carried it. What the Worker contributes is the qualitative reading —
where the decision looks wrong, what the signal cannot see, which lighthouses
argue against it — journalled and rendered, never applied. A disagreement with
the INSTRUMENT rather than with the month goes through `innovations_proposed`
(`strategy_revision`), the audited channel that matures mechanically under
ADR-006. Letting an LLM alter a mechanically-validated allocation is exactly
the drift `mechanical/market_signal.py` exists to prevent.

**Step 5 — M8b agentic replay** (best-case screen), same harness.

**Step 6 — M9 go live in PAPER-MODE (forward). THE real gate.** Accumulate
forward evidence over ~6-18 months, each proposal scored at +12w. The +2.5
edge either reproduces on unseen data or it was in-sample. Only here does the
stack stop being a hypothesis. **The build work of this step is DONE
(2026-08-15); what remains is time.** The stack has its own trading calendar and
no longer needs the bridge to run, and the pinned pair was re-validated in the
same commit — see "The calendar, and the frozen sleeve" below, which is also
where the two defects that work uncovered are recorded.

**The bridge is NOT retired here — ADR-014 makes it permanent**, demoted rather
than deleted. The three grounds this step assumed would decide it had all
dissolved (the Worker's lever with ADR-012, the calendar dependency with the
stack's own clock, the benchmark role with `ms-trend-baseline`), and the reason
it stays turned out to be one nobody had written down: it is the FAVORS peer set
that makes `strategy_probation_check` a measurement rather than a comparison
with one rival.

**The defender flag stays on `4s-balanced-defender`**, and that is a mechanical
constraint rather than nostalgia: `replay.load_inputs` picks the defender BY the
flag and makes it the B arm, so moving it to the stack would turn M6's A/B into
stack-versus-stack. The harness needs an explicit "bridge defender" parameter
before that flag can move (ADR-014).

I-45 (+12w scoring was gross of the window's rebalances) was the other
pre-condition and is **CLOSED 2026-08-14** — from here the outcome ledger stops
being fixtures and becomes the go-live evidence, so its numbers had to be net
without a footnote.

**What Step 6 now waits on is only evidence**: ~6-18 months of forward
decisions, each scored at +12w, judged against `ms-trend-baseline` on the
SORTINO margin (+0.15 to +0.20, clear of the noise floor) rather than on the
~0.2pp CAGR gap, which no such horizon can resolve.

**Step 7 — V2 auto-execution**, only after forward validation earns it.

## OPEN owner decisions

1. **The -15% drawdown rule.** The stack is -24% (breaches it). For a 10-15y
   ACCUMULATION horizon a deep-but-recovering trough is tolerable (drawdowns
   are buying opportunities with time to recover), which argues for accepting
   it — but it conflicts with the binding cap in `user_profile`. Keep the rule
   (→ needs a monthly-compatible brake, TBD) or relax it for accumulation.
2. **Swiss tax (CTO Saxo).** Median 61-day holding still < the 6-month private-
   investor safe harbor (Circular 36), so a quasi-professional reclassification
   risk remains (would tax all gains as income + AVS vs 0%). Confirm with a
   Swiss fiduciaire; if strict, go quarterly or regime-only (holds longer) or
   use a PEA-equivalent wrapper (tax-free internal rebalancing).
3. **Framework-pivot ADR** (area G) — sign off before the doc rewrites.

## Honest caveats

Everything above is BACKTEST on 1991-2026, a window consulted heavily this
session. The +2.5 edge leans on small-cap value (IWN), a factor that can
underperform for a decade. Real drawdowns exceed backtested minima. The only
validation that counts is forward paper-mode (step 6). Adopting the stack sets
the target; it does not prove it.

**Timeline is SLOW by design (owner note, 2026-07-20).** Forward paper-mode
takes ~6-18 months to yield a statistically meaningful verdict (each proposal
scored at +12w; a monthly-cadence stack generates few proposals). Expect
nothing quickly — and that is the right pace for a 10-15y accumulation-horizon
project. There is no urgency to reach a verdict; the discipline is to let real
unseen data accumulate rather than to conclude fast. The build work (M6-bis →
M8b) proceeds meanwhile, but the go-live verdict waits on time it cannot rush.

---

## What the knowledge factory proposed, and what measuring it said (2026-08-09)

Two days of M8b runs produced **25 distinct innovations** across ~40 readings,
each one appearing twice or more from independent dates and runs. Nine named
knobs `rule_revision.TESTABLE_PARAMETERS` can move, which reduce to **five
distinct experiments** once deduplicated on the override set — five differently
worded proposals resolving to the same constants are one experiment, and paying
for the 35y walk five times would not make the answer truer.

Measured over 1991-2026 by `measure_revision`, judged by the acceptance test the
proposing Worker itself wrote (adopt only if Sortino does not degrade AND max
drawdown improves). Baseline: sortino +1.173, maxDD -20.61%, CAGR +10.72%.

    override                                 sortino   maxDD delta   verdict
    trend_haven=GLD, fallback=IEF             -0.154        -2.92pp  reject
    trend_haven=GLD, fallback=cash            -0.238        -5.11pp  reject
    confirm_decisions=2 (was 3)               -0.010         0.00pp  reject
    trend_sleeves += VCIT                     -0.010         0.00pp  reject
    trend_haven=cash                          not expressible: the primary
                                              haven is trend-CHECKED, so it
                                              needs a price series

**ALL FOUR REJECTED.** The gold-haven family — the Worker's most persistent
allocation intuition, proposed five ways across independent dates — makes the
35-year drawdown three to five points DEEPER. This is ADR-006 doing exactly what
it exists for: belief does not grant integration, history does. It cost minutes
of compute, no LLM call, and no capital.

**The pattern worth carrying forward**, and it is the same one ADR-012 acted on
from the cost side: the Worker's DIAGNOSTIC readings are excellent — one of them
found `max_single_asset_pct` freezing the stack in a stale book through the
whole 2022 drawdown, a real defect the mechanical half could not see about
itself — while its PRESCRIPTIVE allocation intuitions do not survive
measurement. Read it for what the instrument cannot see; measure anything it
proposes before believing it.

**The most repeated critique is not in the table**, because no knob expressed it
until `spread_speed_veto` (below): six distinct formulations of "the book is
selected on the LEVEL of the spread against its trailing median, and should be
selected on its TRAJECTORY" — *"the level-vs-median read stays 'tight' longest
precisely when widening is fastest, because the median trails and the level
starts low"* (2008-08-01, and again independently at 2020-03-02).

Raw output: `~/data/investment/agentic-replay/rule-revisions-measured-*.txt`.

### A free measurement of the stack against the bridge

The on-stack run of 2026-08-09 priced its walk on the stack's own monthly
target and accepted no cognitive tilt, so its A' curve IS the stack. Over
global-financial-crisis (2008-07 .. 2009-01):

    market-signal stack   CAGR +16.95%   sortino  2.48   maxDD  -4.60%
    the bridge's rules    CAGR  -4.05%   sortino -0.51   maxDD -10.38%
    All Weather held      CAGR -17.00%   sortino -1.74   maxDD -15.14%

ONE seven-month episode, so a datapoint and not a verdict — but it is a clean
one, and it bears directly on Step 6 (retiring the bridge): the 200d overlay cut
the drawdown by two thirds against All Weather in the worst equity quarter since
1929. Recorded because it came free and would otherwise be lost in a run log.

### The most repeated critique, measured — and what its failure revealed

`SPREAD_SPEED_VETO` (2026-08-09) makes it testable: defer the risk-on
`credit-spread-wide` book while the spread is still widening faster than a
threshold. OFF by default, so ADR-007's validated numbers are untouched until
something earns a change. Swept over 1991-2026:

    veto (pp/30d)   sortino            maxDD                cagr     verdict
    0.00            +1.173 -> +1.056   -20.61% -> -20.61%   +9.35%   reject
    0.05            +1.173 -> +1.145   -20.61% -> -20.61%  +10.11%   reject
    0.10            +1.173 -> +1.229   -20.61% -> -20.61%  +10.95%   ADOPT
    0.20            +1.173 -> +1.244   -20.61% -> -20.61%  +11.10%   ADOPT
    0.40            +1.173 -> +1.232   -20.61% -> -20.61%  +11.11%   ADOPT

It is the ONLY proposal of the five families that improves anything: at 0.20,
Sortino +0.071 and CAGR +0.38pp for an unchanged drawdown. Under the ORIGINAL
acceptance test it was refused at every threshold, because that test required
the drawdown to IMPROVE and the drawdown does not move — not by a basis point.
Under the Pareto rule that replaced it (below) it is adopted from 0.10 up, and
still refused at 0.00 and 0.05 where it genuinely degrades.

**THAT IMMOBILITY IS THE FINDING.** The stack's worst drawdown is 2020-03-20,
and through the whole covid crash the book in force was already
`credit-spread-tight-yield-curve-flat`; it switched to `credit-spread-wide` only
in June, after the bottom. The veto defers a WIDE reading, so it is inert
exactly where the drawdown is set. The -20.61% is not a property of BOOK
SELECTION at all — it is the 200d overlay's latency, SPY still reading
above-trend on the 2020-03-02 decision and below only by 04-01, nine days after
the trough.

So the acceptance test — "Sortino not degraded AND max drawdown improved" — is
structurally an OVERLAY-ONLY filter. No book-selection revision can ever pass
it, whatever its merit, because book selection does not touch the number the
test is keyed on. Both revisions it has ever adopted (2026-08-07: IWN
trend-checked, the haven trend-checked) were overlay changes, which is now
explained rather than coincidental.

**Settled the same day (owner decision 2026-08-09): the acceptance test is now
PARETO** over the four indicators — adopt iff at least one improves and none
degrades. Rule #1 is intact, since nothing may get worse and a revision buying
return with drawdown is still refused on the spot; what changes is that a
revision improving return at UNCHANGED risk becomes expressible as an adoption
instead of being refused without the test being able to say why. The
generalisation is the owner's: it holds for ANY indicator that does not degrade,
not only for the drawdown.

Implementing it needed a measured noise floor, and the number is measured
rather than chosen. Two things move these indicators without the strategy
changing: float noise (the veto reached the SAME covid trough by a different
arithmetic path — a delta of -2.2e-16, which an exact comparison called a
degradation) and, much larger, the ground itself. Shifting the replay's start
date across 1991 changes nothing about the strategy and moves it this much over
twelve starts:

    indicator      spread   stdev
    sortino         0.71%   0.20%
    cagr            0.54%   0.15%
    calmar          0.54%   0.15%
    max_drawdown    0.00%   0.00%

Corroborated independently: the 2026-08-03 re-seed moved CAGR 0.36% with 418
IDENTICAL decisions (I-48). `NOISE_REL_TOL = 0.0071` is the worst observed
spread. Verified to change no verdict on the day it shipped — it only stops the
system ever calling a shift of the ground an improvement.

**A 1% band was considered and refused.** It would have tolerated the 125-day
overlay's Sortino loss (0.94%) and so adopted its 2.75pp drawdown gain — but it
sits inside the 8-basis-point corridor between the measured floor (0.71%) and
the smallest improvement the sweep calls real (+1.02% of Sortino at
ma_window_days=225). 0.011 down and 0.012 up are the same movement; a number
chosen in that corridor decides one case rather than measuring anything.
Whether a small Sortino loss buys a large drawdown gain is a TRADE-OFF, and it
belongs to the owner stated as one, not laundered through a tolerance.

**What is NOT decided: turning the veto on.** `SPREAD_SPEED_VETO` remains None.
The measurement says adopt at 0.10-0.40, best at 0.20; flipping the constant
changes ADR-007's live allocation, and the gate there is git and an owner
signature, not ADR-006 (`rule_revision` module docstring). The evidence is
recorded; the switch is not thrown.


### The overlay's own windows, swept (2026-08-09)

Today's finding said the drawdown belongs to the overlay, so the overlay's
parameters are where a drawdown improvement could come from. `MA_WINDOW_DAYS`
(as the single-window knob was then called)
(200) had never been confronted with an alternative.

    ma_window_days   sortino            maxDD                cagr    turnover  verdict
    100              +1.173 -> +1.105   -20.61% -> -18.10%   10.09%      98.8  reject
    125              +1.173 -> +1.162   -20.61% -> -17.86%   10.56%      82.9  reject
    150              +1.173 -> +1.167   -20.61% -> -20.61%   10.79%      71.8  reject
    175              +1.173 -> +1.190   -20.61% -> -20.61%   10.85%      63.1  ADOPT
    200 (current)                                            10.72%      61.1
    225              +1.173 -> +1.185   -20.61% -> -20.61%   10.92%      54.2  ADOPT
    250              +1.173 -> +1.162   -20.61% -> -21.08%   10.86%      52.2  reject
    300              +1.173 -> +1.191   -20.61% -> -20.61%   11.10%      43.6  ADOPT

`median_window_days` at 1260 / 1890 / 3150: all reject, all degrade Sortino.

Best of the adoptions is **300 days** — same drawdown, +0.38pp CAGR, and
turnover down 29% (61.1 -> 43.6), which is a robustness gain as much as a cost
one.

**The refusal is more interesting than the adoptions.** 125 days is the only
setting that materially improves the drawdown: -20.61% -> **-17.86%**, 2.75
points, exactly what rule #1 wants. It is refused because Sortino gives up
0.94%. The ORIGINAL acceptance test refused it too, for the same reason. So no
test in this system can adopt a TRADE-OFF, by construction — and the one change
that would have bought real safety is the one no rule can take. That is a
doctrine question for the owner, not a defect.

Nothing here is adopted. Both the veto and the 300-day window are fitted on a
single 35-year sample and would need an out-of-sample check before the constant
is touched.

### Out-of-sample: which of them were found, and which were fitted (2026-08-09)

Every candidate above was judged on the same 35 years it was fitted on. Split at
2009 — roughly equal halves, and the break falls between two monetary worlds
rather than inside one — `measure_revision(start=, end=)` re-runs the identical
comparison on each.

    candidate               full 1991-2026   first 1991-2008   second 2009-2026
    spread_speed_veto 0.10  ADOPT            ADOPT             ADOPT
    spread_speed_veto 0.20  ADOPT            ADOPT             ADOPT
    spread_speed_veto 0.40  ADOPT            ADOPT             ADOPT
    ma_window_days 175      ADOPT            reject            ADOPT
    ma_window_days 225      ADOPT            ADOPT             reject
    ma_window_days 300      ADOPT            ADOPT             ADOPT

**175 and 225 are sample artefacts** — each adopts on the whole and fails on one
half, fitted to the other. This is what the split exists to catch, and it caught
two of three on its first use.

**The veto survives everywhere**, and the halves say something the full sample
could not: on 1991-2008 it improves the max drawdown by **+2.96pp**. Its risk
benefit is real; it was invisible over 35 years only because the full-sample trough
is covid, where the veto is inert. At 0.20: Sortino +0.180 on the first half,
+0.105 on the second, CAGR +0.76pp and +0.75pp.

**300 days survives too**, thinly — +0.010 of Sortino on the second half, barely
above the 0.71% noise floor.

So the Worker's most repeated critique is the one solid finding of the screen:
proposed six ways from independent dates, mechanically measurable once given a
knob, robust in and out of sample, and worth three points of drawdown in 2008.
Still not switched on — that is git and an owner signature (ADR-007).

### The velocity theme holds three mechanisms, not one (2026-08-11)

Reading the six wordings rather than counting them: they are one INTUITION —
the spread's trajectory carries information its level does not — proposed
through at least three different mechanisms, which are not interchangeable.

    (a) defer the risk-on wide book while the spread is still widening
    (b) ENTER the wide book on speed alone, whatever the level says
    (c) redirect the equity sleeves on spread direction, without waiting for
        the 200d price trend

`SPREAD_SPEED_VETO` expresses (a). `SPREAD_SPEED_WIDE_TRIGGER` expresses (b),
using the Worker's own candidate value. (c) is sleeve-level and still not
expressible.

    mechanism                     full        1991-2008    2009-2026
    (a) veto        0.10          ADOPT       ADOPT        ADOPT
    (a) veto        0.20          ADOPT       ADOPT        ADOPT
    (a) veto        0.40          ADOPT       ADOPT        ADOPT
    (b) trigger     0.10          reject      reject       ADOPT
    (b) trigger     0.20          reject      reject       reject
    (b) trigger     0.40          reject      reject       reject

(b) is dead: nil at 0.20 and 0.40 — by the time the spread widens that fast the
level is already above its median, so entering on speed adds nothing the rule
does not already do — and at 0.10 it contradicts itself across the halves, the
same sample artefact the 175/225-day windows showed.

**The intuition was right and one of its two directions was wrong**, which is
the whole case for measuring rather than debating. The trajectory should DELAY
taking risk, not anticipate it. Nobody could have called that from the prose:
both readings are defensible, the Worker proposed both, and only the 35-year
walk separates them.

**What 0.20 means.** Spread speed is in points of BAA10Y per 30 days — 2.30% to
2.50% in a month. Measured over the 8722 days of history it is essentially the
p90: the veto bites on 8.7% of days (31.9% at 0.05, 20.9% at 0.10, 2.6% at
0.40), and the extremes of the record are 2020-03-24 (+2.22), 2008-10-22
(+1.83) and 2020-04-01 (+1.55). It isolates real credit events and is idle the
rest of the time, which is why the sweep degrades at 0.00 — there the stack sits
in the lighter books permanently.

### Mechanism (c), built and measured — and what switching it on would change

`SPREAD_STRESS_SLEEVE_GATE` expresses what four separate critiques asked for:
the book is SELECTED because credit is impaired and then holds 90% equities,
with nothing but each sleeve's own price trend between the stack and that bet.
When the spread is wide AND widening faster than the threshold, the equity
sleeves go to the haven without waiting for their own 200d.

    gate    full                1991-2008           2009-2026
    0.00    reject (turn 99)    reject              reject
    0.05    reject              reject              reject
    0.10    reject              ADOPT               reject
    0.20    ADOPT +0.052        ADOPT +0.054        ADOPT +0.010
    0.40    ADOPT               reject (nil)        ADOPT

0.20 again — the same p90 the veto settled on, which is coherent: both fire on
genuine credit events and are idle otherwise. Below it the gate is too eager
(turnover 61 -> 99); above it, nothing in the first half.

**The two robust mechanisms are largely additive** (sortino delta):

                        full      1991-2008   2009-2026
    (a) veto only       +0.071    +0.180      +0.105
    (c) sleeve only     +0.052    +0.054      +0.010
    (a) + (c)           +0.098    +0.230      +0.085

On the first half the pair is +0.230 Sortino, +0.97pp CAGR AND +2.96pp of
drawdown — return and safety together, not a trade-off. On the second half the
sum is sub-additive (+0.085 against +0.115 expected), which is what two
mechanisms reading one signal should do.

So the Worker's most repeated critique was right on TWO of its three
mechanisms, and wrong on the third. No reading of the prose could have
separated them.

**What switching both on would change**, measured decision by decision: 25 of
418 monthly decisions (6.0%), all in credit-stress years — 1998, 2000-01,
2008-10, 2012, 2020. Two of them:

    2008-02 .. 2008-06   now IEF 90 / GLD 10      on: IEF 50 / VCIT 50
    2020-06-01           now SPY 50 / IEF 40 / GLD 10
                         on: SPY 50 / GLD 40 / IEF 10

94% of months are untouched, so the validated rule is intact almost everywhere;
the 6% that move are the months that decide a decade.

**One thing not to over-read.** In 2008 the change goes from 90% Treasuries to
50% investment-grade credit — LESS defensive inside a credit crisis. It measures
better because VCIT was on the floor in late 2008 and rallied hard, so that leg
is one more countercyclical bet, not added protection. The safety shows up
separately, as the +2.96pp of drawdown on 1991-2008.

**Still off.** Both constants are None. Switching them changes ADR-007's live
allocation in exactly the months that matter, and that gate is git and an owner
signature — not ADR-006.

### Switched on (2026-08-11, owner signature)

    SPREAD_SPEED_VETO         = 0.20   defer the risk-on book while spreads widen
    SPREAD_STRESS_SLEEVE_GATE = 0.20   empty that book's equity on the same signal
    SPREAD_SPEED_WIDE_TRIGGER = None   measured nil or unstable — stays off

                     CAGR     Sortino   Calmar   maxDD      turnover
    before          10.72%    1.17      0.52     -20.61%    61.1
    after           11.22%    1.27      0.54     -20.61%    67.7

The pinned pair becomes **11.22% / -20.61%**. This is an amendment to ADR-007,
not a bypass of it: ADR-006 matures invariants and strategies mechanically, and
says so explicitly of the module constants — the gate there is git and an owner
signature. The measurement earned the recommendation; the signature made it live.

Reproducing the rejection of the third mechanism is a command, not a rewrite:
`measure_revision(db, {"spread_speed_wide_trigger": 0.20})`.

### The haven family, closed (2026-08-11)

Every alternative haven the Worker proposed is now measured. Two of them had
been refused by a validation message that was simply WRONG — "not a tradable
sleeve with a price series" — when SHY is active in the catalog with 8755 points
back to 1991. The real constraint was that `run_market_signal` loaded prices for
the five book sleeves only, so a haven outside that set had no series at
runtime. One `LOADABLE_TICKERS` set now serves both the loader and the knob
validation, so "the knob accepts it" and "the run has prices for it" cannot
disagree.

    proposal                          full        1991-2008   2009-2026
    haven = GLD, fallback IEF         reject      —           —
    haven = GLD, fallback cash        reject      —           —
    haven = SHY                       reject      reject      reject
    haven = TLT                       ADOPT       reject      reject
    fallback = SHY                    reject      reject      reject
    haven = cash                      not expressible (the primary haven is
                                      trend-CHECKED, so it needs a series)
    fallback = TIP                    not expressible (series starts 2003)

**TLT is the cleanest out-of-sample kill yet**: it adopts on the full 35 years
and fails BOTH halves — better evidence than the 175/225-day windows, which
each failed only one. Without the split it would have been switched on.

The haven stays IEF, with the cash fallback. The family is closed: the Worker
proposed five alternatives across independent dates, and the history refused all
five.

### The credit-sleeve gate: right premise, wrong conclusion (2026-08-11)

The Worker's fourth and fifth wordings of one theme found a hole the veto ITSELF
opened: deferring the wide reading routes the stack to the slope-decided
tight-steep book, which holds VCIT 50 — investment-grade CREDIT — while the
stress gate emptied the equities beside it. Verbatim: "On 2008-11-03 BAA10Y is
5.53 vs median 2.33 with speed 1.43; that is exactly the condition under which
investment-grade credit should not be treated as a tight-spread carry sleeve."

The critique could not have existed two days earlier: before the veto shipped,
the stack rarely reached that book during credit stress. It reads the rule it is
given, not a memorised one.

`STRESS_GATED_SLEEVES` makes the gated set a knob. Measured:

    gated set              full      1991-2008              2009-2026
    SPY IWN VCIT           reject    reject -0.177 sortino  reject
                                     drawdown 2.96pp DEEPER
    SPY IWN VCIT GLD       ADOPT     reject                 reject

**Gating the credit sleeve destroys exactly the gain the veto bought** — the
same 2.96pp of drawdown, with the sign flipped. The reason is the stack's own
doctrine: the veto's escape route holds investment-grade credit at the bottom of
2008, and the 2009 recovery in that sleeve is what pays. Stress that is PRICED
precedes strong forward returns, and that premise covers credit as much as
equities.

So the premise was right and the conclusion inverted. Nothing to adopt, and the
knob stays at its default (equities only) with the verdict recorded so the
question is not re-opened a sixth time.

**A measurement bug this exposed, worth recording.** The first implementation
measured EXACTLY zero on all three windows — which is not a market fact, and the
implausibility is what exposed it. The gate rewrote entries of the trend-read
map, built only for the 200d-checked set, so gating VCIT did nothing; and
`apply_trend_overlay` separately ignored any sleeve outside that set. One
implausible number, two layers of the same constraint.

---

## CORRECTION (2026-08-11): the out-of-sample first halves were mismeasured

`run_market_signal(start=, end=)` bounds the DECISION dates and not the pricing.
A run asked for 1991-2008 takes its 207 decisions and then holds the last book
FROZEN to the end of the calendar, so its NAV spans 8674 days exactly like a
full run. Every "first half" figure above was therefore measuring "trade through
2008, then sit still for eighteen years": **8.09% CAGR and -20.97% drawdown for a
window that actually contains 13.05% and -13.32%**.

Second halves were never affected — a walk starting in 2009 prices from 2009 —
nor were the full-sample numbers.

**What changes in the conclusions: nothing, and that was luck.** Re-measured
with the pricing bounded to its window, 2 of 12 first-half verdicts flip (TLT as
haven, and the speed-only entry trigger, both reject -> ADOPT), and neither
changes an outcome: both still fail the second half, so both remain MIXED and
unadopted. The 300-day overlay window still adopts on all three windows. The two
live knobs still adopt on all three.

**One published number was wrong and is withdrawn.** "+2.96pp of drawdown on
1991-2008", stated repeatedly for the veto and used to argue that the pair buys
"return and safety together", is an artefact of the frozen tail. Correctly
measured the drawdown is UNCHANGED on every window, for every arm:

    window            arm             CAGR      sortino   maxDD
    full 1991-2026    off             10.75%    +1.176    -20.61%
                      both (live)     11.26%    +1.274    -20.61%
    first 1991-2008   off             12.66%    +1.343    -13.32%
                      both (live)     13.05%    +1.464    -13.32%
    second 2009-2026  off              9.03%    +1.051    -20.61%
                      both (live)      9.62%    +1.136    -20.61%

The activation still holds under Pareto — Sortino and CAGR improve on all three
windows, nothing degrades — but on RETURN at unchanged risk, which is precisely
the trade the acceptance test was widened to express on 2026-08-09. It was never
a drawdown improvement.

**And a better argument appears that the contaminated measurement hid**: the two
mechanisms carry different eras. The sleeve gate dominates the first half
(+0.113 Sortino against the veto's +0.031) and the veto dominates the second
(+0.106 against +0.010). Each covers where the other is weak, which is a
robustness claim the pair could not make before.

`stack_metrics(..., until=)` now bounds the measurement, with a test.

### The trend window, switched to 300 days (2026-08-11, owner signature)

200 was never measured. It came from the scratchpad backtest, where it is the
convention every trend-following study uses, and it survived the whole ADR-007
validation unexamined — swept for the first time on 2026-08-09, and only because
that day's finding said the drawdown belongs to the OVERLAY, so the overlay's
own parameters are where an improvement could come from.

Re-measured against the CURRENT rule (both trajectory knobs live) with the
pricing bounded to each window:

    window            sortino   cagr      calmar   maxDD       turnover
    full 1991-2026     +0.027   +0.36pp   +0.017   unchanged   68 -> 54
    first 1991-2008    +0.011   +0.18pp   +0.013   unchanged   28 -> 22
    second 2009-2026   +0.042   +0.53pp   +0.026   unchanged   39 -> 31

Adopts on all three. The turnover fall of 21% is not a side benefit: fourteen
fewer round trips a year at ADR-010's 23 bps is the cheapest part of the CAGR
gain, and a slower signal is a less fitted one.

    pinned pair    11.22% / -20.61%   ->   11.57% / -20.61%
    sortino        1.27               ->   1.30
    turnover       67.7               ->   53.7

175 and 225 days also adopted on the full sample and were REFUSED, each failing
the half it was not fitted to. The out-of-sample split earned its keep on its
first outing, and would have let two fitted windows through without it.

---

## The attribution: what the SIGNAL earns over the TREND (2026-08-13)

> **Measured BEFORE the look-ahead fix of the same day** (see the section
> below). Every figure here is optimistic, and unevenly so — the stack trades
> more than its control and collected more of the bias. The finding holds in
> DIRECTION and its size roughly halves: the signal's margin is +0.56pp of CAGR,
> not +1.11pp, and Sortino 1.237 vs 1.089 rather than 1.311 vs 1.150. The
> conclusion the section draws — the overlay carries the strategy, the signal
> adds a little — is strengthened by the correction, not weakened.

Every number this file has ever published compares the stack to a PASSIVE
portfolio — All Weather, +3.80pp/yr, the figure ADR-007 was signed on. That
answers "is this better than holding a static balanced book". It does not answer
the question that decides whether the credit/slope read is worth its complexity:

> is it better than the SAME 300d overlay on a book that never rotates?

That arm had never been built. It could not even be asked of the measurement
machinery — `rule_revision.TESTABLE_PARAMETERS` moves knobs INSIDE the rule, and
`BOOKS` is not a knob, so "delete the signal layer" was not expressible. Built
and measured on 2026-08-13, with the two layers switched independently:

    SIGNAL = spread level vs 10y median + slope + CONFIRM_DECISIONS hysteresis
             + SPREAD_SPEED_VETO + SPREAD_STRESS_SLEEVE_GATE
    TREND  = the MA_WINDOW_DAYS overlay per sleeve + the IEF/cash haven chain
             (a single 300-day line at the time; two graduated lines since 2026-08-14)

    D  signal ON,  trend ON    the live stack
    C  signal ON,  trend OFF   book rotation alone
    B  signal OFF, trend ON    trend-following on a FIXED book  <- the missing arm
    A  signal OFF, trend OFF   buy and hold

All arms are priced by `shadow_book_nav` on ONE `load_series` load, one vintage,
one calendar, at ADR-010's 23 bps — and the measurement is bounded with
`nav.loc[:end]`, so the half-windows do not repeat the frozen-tail error of
2026-08-11. The harness self-checks: arm D over `PINNED_WINDOW` reproduces
11.616% / -20.612%, the pinned pair, before any other arm is reported.

### The finding

Starting from the `credit-spread-wide` book and adding one layer at a time,
1991-2026:

    arm                                  CAGR   sortino    maxDD
    A  buy & hold                      10.60%     0.76   -51.80%
    B  + the trend overlay alone       11.38%     1.10   -21.59%
    D  + the credit/slope signal       11.62%     1.30   -20.61%

**THE OVERLAY BUYS 30 POINTS OF DRAWDOWN; THE SIGNAL BUYS 1.** The signal
layer's entire marginal contribution over the strongest fixed-book competitor is
**+0.24pp of CAGR and +0.20 of Sortino**. Real — Sortino's move is ~28x the
0.71% noise floor — and an order of magnitude smaller than the number this file
has been quoting, because that number was measured against the wrong opponent.

Full decomposition, all three windows:

    arm                                CAGR   sort   calm    maxDD    turn
    --- full 1991-2026 -------------------------------------------------
    D  signal + trend  (LIVE)        11.62%   1.30   0.56  -20.61%    53.7
    C  signal only, no overlay       12.04%   1.10   0.40  -29.85%    39.4
    B  trend only — wide book        11.38%   1.10   0.53  -21.59%    36.0
    B  trend only — flat book        10.71%   1.15   0.52  -20.61%    40.5
    B  trend only — static 60/40      9.52%   1.14   0.50  -18.90%    28.5
    B  trend only — static SPY       12.30%   1.00   0.36  -33.72%    28.0
    A  buy & hold — wide book        10.60%   0.76   0.20  -51.80%     0.0
    A  buy & hold — static SPY       11.00%   0.75   0.20  -55.19%     0.0
    --- first 1991-2008 ------------------------------------------------
    D  signal + trend  (LIVE)        13.23%   1.47   0.99  -13.32%    22.3
    C  signal only, no overlay       10.03%   0.80   0.34  -29.85%    16.8
    B  trend only — wide book        13.04%   1.26   1.17  -11.11%    12.3
    B  trend only — static 60/40     11.25%   1.24   1.55   -7.25%    10.5
    A  buy & hold — wide book         8.03%   0.47   0.17  -46.99%     0.0
    --- second 2009-2026 -----------------------------------------------
    D  signal + trend  (LIVE)        10.15%   1.18   0.49  -20.61%    30.9
    C  signal only, no overlay       12.93%   1.21   0.46  -28.32%    21.6
    B  trend only — flat book         9.90%   1.15   0.48  -20.61%    24.0
    A  buy & hold — flat book        12.56%   1.22   0.53  -23.78%     0.0
    A  buy & hold — static 60/40      9.85%   1.20   0.46  -21.32%     0.0

### Three things this settles

**The -20.61% belongs to the overlay, mechanically and no longer by inference.**
The flat book FROZEN under the same overlay reaches -20.61% — the stack's own
drawdown, to four decimals. `rule_revision.adopt` reasoned its way to this in
August ("the stack's worst drawdown is 2020-03-20, the book in force through the
covid crash was already the tight one"); here it is measured. Book selection
does not move the number the -25% cap binds, and now a test fails if it starts
to (`test_the_stack_still_beats_its_own_control_arm`).

**Rotation alone is not admissible.** Arm C is -29.85%, past the -25% cap. The
stack needs its overlay to clear its own binding constraint; the overlay does
not need the stack.

**The edge is not evenly distributed, and the second half is uncomfortable.** On
1991-2008 the stack is overwhelming (13.23%/1.47/-13.32% against buy & hold's
8.03%/0.47/-46.99%). On 2009-2026 the whole apparatus — 74 target changes, 30.9
turnover — returns 10.15% at Sortino 1.18, while buying the flat book in 2009
and never trading again returns **12.56% at Sortino 1.22 and -23.78%, inside the
cap**. Seventeen years is partly a regime artefact (a bull market punishes every
de-risking rule) and it is also the length of the owner's horizon. It is
recorded here rather than explained away.

### What NOT to conclude

The signal still wins. Against every fixed-book arm on the full sample it is
Pareto-dominant — better or equal on all four indicators — except static SPY,
which wins CAGR by 0.68pp and loses Sortino, Calmar and 13 points of drawdown,
breaching the -25% cap by a wide margin and so inadmissible under the owner's
own rule. Nothing here argues for deleting the signal layer. It argues that its
measured worth is ~0.2-0.9pp of CAGR and ~0.15-0.20 of Sortino, and that every
claim about it should be stated against a fixed book from now on.

### What changed as a result

**The control arm is now a SEEDED, PERSISTED portfolio** (`ms-trend-baseline`),
not a study: `market_signal.run_trend_baseline` prices it, the weekly cycle
refreshes its `portfolio_nav` beside the stack's, and the UC7 ranking and the
digest compare them every week with nobody remembering to. The argument is
verbatim the one that created `ms-stack` — a strategy with no NAV cannot be
measured — applied to the thing the stack has to beat. It freezes
`credit-spread-tight-yield-curve-flat`, chosen by measurement rather than taste:
the signal itself holds that book 197 of 418 monthly decisions (47.1%).

**Forward paper-mode's question changes.** Step 6 must now judge D against
`ms-trend-baseline`, not against a passive benchmark — otherwise it will
confirm the overlay and credit the signal. And the margin being ~0.2pp of CAGR
says what forward evidence can and cannot settle: 6-18 months will never resolve
a return gap that small. What is falsifiable on that horizon is the SORTINO
margin (+0.15 to +0.20, well clear of the noise floor), so that is what the
+12w scoring should watch.

**Where to look next is the overlay, not the signal.** Every knob switched on in
August — the veto, the stress gate, their 0.20 thresholds — lives in the layer
worth +0.24pp, and each was fitted on these same 35 years. The layer that
carries the result has been swept exactly once (200 -> 300 days, 2026-08-09).
The ±band around the moving average, a graduated sleeve instead of a 100/0
switch, and the 125-day window that is still the only setting ever measured to
improve the drawdown materially (-17.86%, refused for 0.94% of Sortino) all live
there — and all three are TRADE-OFFS, which the Pareto test cannot adopt by
construction. That doctrine question is open above and is now blocking the one
layer that demonstrably pays.


---

## The look-ahead, removed (2026-08-13, owner signature)

Found while testing whether the overlay should re-read faster than the monthly
decision. The daily variant measured Sortino 2.38 / CAGR 17.5% / maxDD -8.7%,
which is not a discovery but a symptom: results that improve monotonically with
decision frequency are the signature of same-day information.

**The mechanism.** `shadow_book_nav` applies a target dated t BEFORE day t's
return — `synthesize_nav`'s pinned sequencing, "the portfolio enters the period
already rebalanced" — while the trend read used the CLOSE of day t. The rule set
weights from a price it then earned. No implementer can do that: at the moment
the order goes in, that close does not exist.

**Why it is not noise.** The rule is momentum-shaped, so an asset that ROSE
today is likelier to sit above its moving average today. The rule was therefore
systematically positioned for the very day it was reading — a free move, in one
direction, on every decision date, worth most precisely on the days the
allocation swings hardest.

**It survived from M4 because it is harmless for a static book.** A portfolio
that never decides cannot exploit it, which is why the NAV engine's convention
was validated against Portfolio Visualizer and stayed correct. What was wrong
was feeding it a decision that used same-day data.

**Measured, over 1991-2026 — it scales with turnover exactly as that explanation
predicts:**

    arm                            turnover   as published   lagged 1d   the bias
    market-signal stack (LIVE)         54.3        11.82%      10.86%    0.96pp/yr
    ms-trend-baseline (control)        40.5        10.71%      10.30%    0.41pp/yr
    a static book                       0.0             —           —    0.00pp/yr

...and with frequency: monthly 11.82% -> 10.86%, daily 14.50% -> 8.19%. The
daily overlay was better than monthly ONLY through the bias; honestly measured
it is worse on every indicator, which closes the cadence question.

**What was fixed, and where.** The lag goes on the DECISION read
(`StackSeries.decision_prices`), not on the NAV engine: the engine's convention
is right and is shared with every static portfolio and the M4 golden numbers.
Decide on yesterday's close, trade at today's open, earn today. The two FRED
signals are NOT lagged — ADR-003 already defines a `ts` as the date the value
became knowable, so a second lag would double-count the data model's. Doing so
anyway would cost a further ~0.4pp/yr, recorded so that stays a vintage question
rather than being rediscovered as a new one.

    pinned pair    11.76% / -20.61%   ->   11.21% / -20.61%
    sortino        1.311              ->   1.237
    calmar         0.574              ->   0.547
    turnover       54.3               ->   53.0

**The drawdown does not move**, which is consistent with everything else
measured that day: it belongs to the overlay's latency, and one day either way
does not touch it.

### What this costs, and what it corrects

It is NOT a supersession like the others. The rule did not change and got no
worse; the measurement stopped crediting it with information it never had. Two
consequences the project has to carry:

- **Every stack figure published before this date is optimistic by ~1pp/yr** and
  is not comparable to anything measured after it. That includes the pivot's
  "+3.80 vs B": All Weather has zero turnover and earned none of the bias, so
  the margin absorbs the stack's full 0.96pp.
- **The attribution's headline halves.** The signal layer's margin over its
  frozen-book control was +1.11pp of CAGR and is +0.56pp once both are measured
  honestly; Sortino 1.311 vs 1.150 becomes 1.237 vs 1.089. The finding holds in
  DIRECTION — the signal still earns its place — and its size was overstated by
  about a factor of two, because the stack trades more than the control and so
  collected more of the bias.

Comparisons between arms of SIMILAR turnover are unaffected, which is why the
book search and the overlay sweep stand as measured. The earlier claim that "all
same-cadence comparisons are valid" was too generous and is withdrawn: what
matters is similar TURNOVER, not similar cadence.

### Why now rather than after paper-mode

A backtest promising a point more than the rule can deliver would have surfaced
in eighteen months as the strategy failing — the one misreading Step 6 cannot
afford. It is also the only moment the break in comparability is cheap: no
forward evidence exists yet to be broken.

`test_the_walk_decides_on_the_previous_close_not_the_decision_day` holds the
separation, and it was written because wiring the fix changed the live rule with
the entire suite staying green. Nothing held it; nothing would have noticed it
being undone.


---

## Following the source, checked against it (2026-08-14)

The owner's instruction was to respect Verdad's method rather than search for a
portfolio that works in every era — a regime-conditional allocator is supposed
to be conditional. Re-read against `docs/Countercyclical+Investing`, the
implementation deviates in three places. Two of the deviations are ours and
measure BETTER; the third is a data wall.

**1. The primary indicator — the one real gap, and it is closed by measurement
rather than by preference.** The paper uses the HIGH-YIELD spread. We use
BAA10Y. `BAMLH0A0HYM2` still returns **787 points from 2023-08-15** (verified
2026-08-14; ICE restricted historical redistribution), so the paper's own signal
cannot be backtested at all. The closest obtainable improvement — Baa MINUS Aaa,
a pure credit-quality spread with 10189 points from 1986 — was substituted and
measured WORSE on all three windows (full: CAGR 11.27% -> 10.17%, Sortino
1.237 -> 1.081, reject). The theoretical objection to BAA10Y is sound; removing
the mixture removes information with it. `db/seed_data.py` carries the table.

**2. The trend overlay — ours deviates and wins.** The paper monitors DAILY with
a five-day confirmation ("whenever ETF prices dipped below their 200-day moving
average for five days in a row"). Ours reads once per monthly decision. Measured:

    full 1991-2026                    sortino    maxDD    CAGR   turn
    our monthly overlay, 300d           1.237  -20.61%  11.27%   53.0
    the paper's 200d + 5-day confirm    1.001  -20.17%   9.10%  134.9
    best of that family (300d, 10-day)  1.110  -19.14%  10.06%   99.2

The confirmation filter does its job — daily with NO confirmation scores 0.662 —
but daily monitoring costs 135 of turnover against 53, which is ~2pp/yr at
ADR-010's 23 bps. The paper's backtest is gross of trading costs; ours is not,
and that is the whole difference.

**3. The Dalio regime as a signal — refused by the source itself.** The paper
uses the four quadrants to understand WHICH assets work, never as a trading
signal, and says so: *"These periods are defined in hindsight, according to the
most recent revisions, and are thus useful for understanding the past but would
not have been useful as trading signals at the time."* Our own detector agrees
when measured point-in-time — mean detection lag 34 days, max 63, and all four
quadrants invert their asset ranking between the halves. The credit spread and
the curve ARE the contemporaneous, market-priced proxies for those quadrants;
that substitution is the design, not a shortcut.

**On the 15.8% CAGR.** It is measured over 50 years from 1970; ours is 35 years
from 1991. The paper states that the strategy underperforms a 100% equity
portfolio when the S&P returns more than 15%/yr and outperforms below it — which
describes much of our window and none of the 1970s. Add ADR-010's 0.66pp/yr of
real trading cost and the ~0.6pp of look-ahead removed on 2026-08-13, neither of
which the paper carries. The gap is mostly window and accounting, not
implementation.

**One thing this bought that was not the goal.** Under Baa-Aaa — a credit signal
never used to build it — `wide-flat` still ranks IWN and SPY first on BOTH halves
and gold negative on both, while `wide-steep` still inverts. The 2x2 split of
2026-08-13 reproduces on an independent indicator, which is stronger evidence
than the split-sample test that justified it.


---

## The graduated overlay (2026-08-14, owner signature)

The single moving average was all-or-nothing: it waited for the slow line and
then moved the whole sleeve at once, which is what made it both LATE and
VIOLENT. It now reads each checked sleeve against TWO lines — 150 and 300 days —
and every line breached moves half the sleeve.

    exposure per sleeve      above both lines   below the fast one   below both
                                    held             half out        fully out

    pinned pair    11.21% / -20.61%   ->   11.28% / -15.73%
    sortino        1.237              ->   1.320
    calmar         0.547              ->   0.721
    turnover       53.0               ->   63.2

**4.9 points of drawdown at unchanged return.** It is the only drawdown lever
two days of searching produced, and the search was wide: no book configuration
moves that number at all (seven tested, identical to the basis point), and every
other overlay family measured worse — neutral bands of 1/2/3% (reject on all
three windows), an N-day confirmation (reject, and it makes the drawdown WORSE),
single-window retuning (125 and 150 adopt only on the half they are fitted to),
and the source paper's own daily read with a five-day filter (1.001 Sortino
against our 1.237, drowned by 135 of turnover at ADR-010's 23 bps).

**It is an era bet and it is signed as one.** It adopts on the full sample and on
2009-2026, and REJECTS on 1991-2008 where it costs 0.87pp of CAGR and improves
nothing — the entire drawdown gain is the covid trough. This is not the clean
three-window adoption the project usually requires, and the owner took the trade
knowing which half pays for it.

### Two things deliberately NOT taken

**The equity-heavy tight-flat book.** `SPY 50 / VTI 20 / GLD 30` measured better
still (+0.85pp of CAGR), and VTI is SPY in a second wrapper — 70% US equity
wearing two tickers to satisfy a cap that counts tickers. That is the same
factor-blindness that would have let `TLT 50 / IEF 40` through as 90% duration,
and it is refused for the same reason. Retested with a genuinely different second
sleeve (EFA, international developed), the book change adds nothing over the
overlay alone: 1.327 against 1.321 Sortino, inside the noise floor. **The books
are untouched and the universe gains no ticker.**

**A graduated HAVEN.** The overlay reads IEF against both lines, but the
destination stays binary — cash only when IEF is below both. Splitting the
flight by the haven's own share was measured the same day and is a wash:
identical drawdown, Sortino and CAGR inside the 0.71% noise floor, more
turnover. The same answer the haven check itself gave in August ("C ALONE DOES
NOTHING"), for the same reason: the haven's half-state is rare and, over a month
of holding, cash and IEF barely differ. Recorded so the question is answered by
a number rather than re-asked.

### What the rule now produces, state by state

    wide-flat  (IWN 50 / SPY 50)
      calm                          IWN 50 / SPY 50
      SPY below the fast line       IWN 50 / SPY 25 / IEF 25
      SPY below both                IWN 50 / IEF 50
      SPY and IWN both fully out    IEF 100
      everything out, IEF too       cash 100

    tight-flat  (SPY 50 / GLD 40 / IWN 10)
      calm                          SPY 50 / GLD 40 / IWN 10
      SPY below the fast line       GLD 40 / SPY 25 / IEF 25 / IWN 10
      SPY below both                IEF 50 / GLD 40 / IWN 10
      SPY and IWN both fully out    IEF 60 / GLD 40
      everything out, IEF too       cash 100

`test_no_reachable_book_state_can_be_refused` now enumerates 3^4 states per book
instead of 2^4 and derives the count from `MA_WINDOWS` — the same test whose
docstring warns that a hand-listed enumeration stops guarding the day the code
grows, caught by that warning a second time.


---

## The equity dial, turned to 60 (2026-08-14, owner signature)

The tight-flat book — the one the strategy holds 47.1% of the time — goes
`SPY 50 / GLD 40 / IWN 10` to **`SPY 60 / GLD 40`**, which required the
single-asset cap raised 50 -> 60.

    pinned pair  11.28% / -15.73%  ->  11.60% / -16.50%
    sortino      1.320             ->  1.342
    turnover     unchanged at 63.2

**This is a price, not a discovery.** The equity share is a monotone risk dial:

    SPY 50 (was)  sortino 1.321  maxDD -15.73%  CAGR 11.34%
    SPY 60        sortino 1.342  maxDD -16.50%  CAGR 11.66%   <- Sortino peak
    SPY 70        sortino 1.323  maxDD -17.70%  CAGR 11.81%
    SPY 80        sortino 1.289  maxDD -18.98%  CAGR 11.94%
    SPY 90        sortino 1.245  maxDD -20.31%  CAGR 12.07%

Each 10 points of SPY buys ~0.15pp of CAGR and costs ~1 point of drawdown, which
is what equity does and not a signal. **60 is where Sortino turns**: past it the
drawdown is paid for with no gain in return quality, so "more equity is better"
is measurably false and 60 is the one point the data supports.

It gives back 0.77 of the 4.9 points the graduated overlay had just bought.

**Why not SPY 50 + VTI 20, which measured better still.** VTI is SPY in a second
wrapper — 70% US equity wearing two tickers to satisfy a cap that counts
tickers, the same factor-blindness that would have let `TLT 50 / IEF 40` through
as 90% duration. It was also not equivalent to the honest version: two
near-identical tickers exit on their OWN lines, giving the overlay four steps
instead of two, and the proxy measures -20.00% of drawdown against SPY 70's
-17.70%. The disguise changed the rule, not just the accounting.

**Why the equity is US-only, tested rather than assumed.** MSCI World has no
35-year ETF (URTH 2012, ACWI 2008), so it was reconstituted as SPY + EFA (MSCI
EAFE, developed ex-US, 1991). Diversifying the sleeve DEEPENS the drawdown on
every window:

    SPY 60 / GLD 40  (taken)          sortino 1.342  maxDD -16.50%  CAGR 11.66%
    SPY 45 / EFA 15 / GLD 40 (~World) sortino 1.328  maxDD -17.98%  CAGR 11.47%
    SPY 30 / EFA 30 / GLD 40 (50/50)  sortino 1.287  maxDD -19.47%  CAGR 11.27%
    EFA 60 / GLD 40 (ex-US only)      sortino 1.147  maxDD -22.61%  CAGR 10.81%

Part of that is a window in which US equity beat the rest of the world, and the
backtest cannot settle whether that repeats. But the DRAWDOWN effect is a
correlation property rather than a performance one, and it holds on both halves:
developed equity falls WITH US equity exactly when diversification would pay.
The book's diversification is the 40% gold — across asset classes. A second
equity region diversifies inside the factor that is already the dominant risk.

### The cap is global, and that is the cost

`user_profile.max_single_asset_pct` binds every book and every proposal; a
per-portfolio rule may only be STRICTER. Raising it to 60 gives that headroom
everywhere, so `ms-stack`, `ms-inflation-book` and the control arm move to 60
while the other three books stay at 50 — they hold nothing above it, and leaving
them stricter is the point of the stricter-only rule.

`market_signal_gates` takes the stricter of THREE (user profile, `ms-stack`, the
book), so all three had to move together or the gate would have refused the book
the strategy holds 47% of the time.


## Two gaps the cap change exposed, closed (2026-08-14)

**The cap now binds an ASSET CLASS, not a ticker.** Read per-ticker,
`SPY 50 / VTI 20` is two compliant sleeves under a 60% cap and 70% of one thing
— both are `US_EQUITY`. That candidate measured better during the search and was
better only because the cap could be satisfied by splitting a position across
two wrappers of the same asset. `gates.concentration_ok` sums by
`allowed_tickers.asset_class` now.

Every validated book stays legal, and that is the test of the fix rather than a
lucky outcome: `IWN 50 / SPY 50` is 100% equity, but US_SMALL_VALUE and
US_EQUITY are different exposures deliberately held together and that
concentration IS the countercyclical bet. What the sum refuses is one exposure
wearing two names.

**What it does NOT fix, pinned as a known limit.** A shared risk FACTOR across
different classes: `TLT 50 / IEF 40` is 90% duration and still passes, because
US_LONG_TREASURY and US_TREASURY_7_10 are two classes. A factor taxonomy would
catch it — and would also refuse the 90-100% equity books ADR-007 validated on
purpose, so it is a strictly larger decision and belongs to the owner rather
than to a quiet generalisation inside a gate.

**And the concentration cap is reachable from a chat message.** `/cap 60`
(`commands.set_max_single_asset`) is the missing half of a pair: `/drawdown` has
existed since the command layer shipped, so of the two caps CLAUDE.md calls
binding, one was owner-settable and the other needed a `.env` edit plus a full
re-seed. Found the day the cap actually had to move. It touches the user profile
only — per-portfolio rules may only be stricter, and raising a book's own cap
stays a seed change, which is where that decision belongs.


## VCIT under the overlay — the one call measurement argues against (2026-08-14)

Every other change in this file was adopted because the history endorsed it.
This one was adopted although the history refuses it, and it is recorded that
way on purpose.

    pinned pair  11.60% / -16.50%  ->  11.53% / -16.50%
    sortino      1.342             ->  1.330
    turnover     63.2              ->  63.9

    full 1991-2026   sortino 1.342 -> 1.330   CAGR 11.66% -> 11.58%   reject
    train 1991-2008  sortino 1.367 -> 1.373   CAGR 12.55% -> 12.60%   (positive)
    valid 2009-2026  sortino 1.333 -> 1.321   CAGR 10.87% -> 10.77%   reject

**Why the sample cannot judge it.** VCIT is 50% of `tight-steep` — 90% fixed
income, and the book in force today. That book has been held 61 times across 8
episodes, and SEVEN OF THE EIGHT had FALLING rates (-16bp to -122bp on the
10-year). The eighth is the current one, at +20bp. Its measured 6.99% CAGR, 1.05
Sharpe and -4.87% drawdown were all earned in a falling-rate world.

**What it is insuring against**, measured with the book frozen and the rule
running:

    2022 rate shock (+231bp)   VCIT unguarded   -8.85%   trough -10.1%
                               VCIT checked     -4.66%   trough  -6.2%

Half the loss. At the deepest point the unguarded book sits at `VCIT 50 /
cash 50`: the overlay had moved IEF and IWN out and could not reach the rest.

**And the danger is narrower than "a rate shock".** 1994 (+200bp) and 2013
(+129bp) both leave this book positive, because the flight to quality bids its
Treasuries. It is the 2022 shape specifically — rates up, spreads wider and
equities down together, with no haven bid.

**The doctrine point.** A backtest cannot price insurance against a loss its
sample does not contain. The premium here is ~0.012 of Sortino and 0.08pp of
CAGR — at the measured noise floor of 0.71% — and the payout is 4.2 points in
the one configuration the record lacks. The Pareto test refuses it correctly on
its own terms; its own terms are what the owner overrode, and the fourth verdict
does not rescue it either, since nothing improves inside the sample.

The membership rule for `TREND_SLEEVES` therefore changed. It was "can this
sleeve fall far enough that avoiding it beats the whipsaw" — measured, and
answered NO for VCIT. It is now that OR the sleeve carries a risk the sample
cannot speak to. The second clause is a judgement, not a measurement, and it
should be argued again before a third sleeve is admitted under it.

---

## The calendar, and the frozen sleeve (2026-08-15, owner signature)

**Step 6 item 1** asked for one thing — give the stack its own trading calendar,
so the adopted strategy stops borrowing the retained bridge's clock and can run
without it. Measuring it first, before changing anything, turned up a defect
that had nothing to do with calendars and mattered more.

### What the record actually contained

`replay.shadow_book_nav` applied a sleeve's return only `if pd.notna(r)`. A
sleeve whose price series had not STARTED was therefore carried **frozen** — no
gain, no loss, not even the risk-free rate — while still counting in the NAV.

    17 of 418 monthly decisions   1991-10-29 -> 1993-02-01
    book held                     credit-spread-wide-yield-curve-flat
    frozen weight                 50% (IWN, whose proxy DFSVX starts 1993-03-01)

Sixteen months of the record measured a book nobody could have held, half of it
a constant. `db/seed_data.py` had said of that proxy: "a book holding IWN starts
1993, which the ragged-start NAV synthesis handles" — true of
`ratios.synthesize_nav`, which indexes from the first date ALL constituents are
priced, and false of `shadow_book_nav`, which takes its calendar as an argument.
A sentence that was true of the only engine that existed when it was written.

**The distortion was conservative**, which is luck rather than mitigation:
removing the unpriced period moves CAGR 11.5305% -> 11.7208% and Sortino
1.324 -> 1.333 on the old clock. It understated the stack.

### The calendar swap is not a refactor

The stack's own calendar — every date all five sleeves are priced — opens
1993-11-01 (VCIT's proxy VFICX). After that date it differs from the bridge's by
**16 days out of 8201**, and by ONE decision date (2000-07-05 vs 2000-07-03).

That was enough to move **45 monthly book choices and 0.26pp of CAGR**, because
`MEDIAN_WINDOW_DAYS = 2520` counted ROWS. The 2520th row back is a different
DATE on each clock, so the reference the signal classifies against depended on
which calendar measured it.

### Three changes, in the order they were measured

    A  today: rows, bridge clock, 1991    cagr 11.5305%  sortino 1.324  418 decisions
    B  time-based median, same clock      cagr 11.5305%  sortino 1.324  418 decisions
    C  B + the stack's own clock          cagr 11.4583%  sortino 1.290  393 decisions

**B is bit-identical to A** — same CAGR, same Sortino, same 418 decisions, same
book counts — because a dense daily calendar puts 2520 rows and 3650 days in the
same place. That is what makes the median change safe to ship beside the
calendar it exists to protect.

And it does protect it: with a time window the two clocks agree **exactly**
wherever both hold a full ten years. Median gap from 2004 on is 0.0009 mean /
0.015 max, and book disagreements from 2004 on are **zero**. All 54 of them sit
before 2004, where the stack clock genuinely has less history to take a ten-year
median over. That is history missing, not an artefact — and it is the honest
price of starting the record where the sleeves exist.

`MEDIAN_WINDOW_DAYS = 2520` is therefore now `MEDIAN_WINDOW_YEARS = 10`, and the
rename is deliberate: the knob is `rule_revision`-testable, and a Worker
proposing "5" must mean five years.

### The re-pinned pair

    PINNED_WINDOW      1991-01-01 -> 2026-07-01   becomes  1993-11-01 -> 2026-07-01
    PINNED_CAGR        11.582%                    becomes  11.513%
    PINNED_MAX_DRAWDOWN -16.500%                  unchanged to five digits
    decisions          418                        becomes  393
    sortino 1.296, turnover 66.2

The record is 32 years rather than 35, and **the three it loses are the three it
never really had**. Requesting an earlier start is harmless — the calendar
truncates it, and 1991-01-01 and 1993-11-01 produce the identical 393 decisions
— but the constant should state what is measured.

### The second instance, found by the refusal itself

`shadow_book_nav` now REFUSES a target holding a sleeve whose series has not
begun, rather than freezing it. Run against the retained bridge, it refused
immediately: `compute_context` priced every static reference book from
1991-10-29, and `4s-rising-growth-equities` holds 10% EFA whose proxy starts
1991-12-30. The same defect, in the benchmark this time. Each static book is now
measured over the period it could actually be held.

**The bridge's own numbers did not move** — *for THIS change; I-47/I-49 moved A
by ±0.02pp later the same day, see docs/MILESTONES.md M6* — A 6.7544%/-17.5163%, B
7.2375%/-21.6496%, 15 monthly switches, the same defensive pole
(`barbell-defensive`, w=0.35), the same matched-risk arm (6.3988%/-17.2375%) and
the same best static (`permanent-balanced`) before and after. The affected book
was neither the pole nor the best, so the correction is real and its effect on
the M6 evidence is nil — verified rather than assumed.

### What this does NOT close

I-47 (the replay's caps ignore per-portfolio rules) and I-49 (the replay's
regime as-of is blind to the open regime) both name "the next time the M6 replay
is re-run" as their trigger. The replay WAS re-run here, read-only, to verify
this change moved nothing — and neither item was taken, because closing them
moves the bridge's numbers and this commit's job was to prove they were
untouched. The trigger stands; the next re-run is theirs.


---

## The stay in the bond book, examined piece by piece (2026-10-10 and 11)

Since July 2025 the stack has held `credit-spread-tight-yield-curve-steep`
(VCIT 50 / IEF 40 / IWN 10) without interruption, and on 2026-10-01 the overlay
took it to cash 95 / IWN 5 while SPY stood above both of its lines. Over those
fifteen months the book earned +2.8%, the stack +4.1%, the tight-flat book
across the slope threshold +25.0%. The weekly "Pareto-dominated by its control
arm over 5y and 10y" alert is this stay.

Three repairs suggest themselves. Each was put to a protocol written before its
figures, on the reconstructed 1977-2026 history of `docs/research/pre1993`
(592 monthly decisions), with the project's paired block bootstrap, and each
variant was built from the stack's own journal with production's overlay — the
same construction with the change switched off reproduces the stack's targets
on every decision. **No rule was changed by any of them.** The folders are under
`docs/research/`, which the repository ignores; this section is their record.

### Where the signal's lead comes from (exploratory, 1993-11 to 2026-10)

Stack minus its control arm, +23.1 log points in all, by the book held:

    book held                                  share of time   log points
    spread wide,  curve flat   (SPY 50 IWN 50)        26%        +25.6
    spread wide,  curve steep  (SPY 50 IWN 40 GLD 10) 19%        +18.2
    spread tight, curve flat   (SPY 60 GLD 40)        36%         -3.4
    spread tight, curve steep  (VCIT 50 IEF 40 IWN 10) 19%       -17.2

"Spreads are wide, load equities" earns the lead. The -17.2 is against the
CONTROL, which never leaves SPY 60 / GLD 40 — it is not the measure of the
branch, which the first test below is.

### 1. Does the tight-steep branch cost? No. (`2026-10-10-tight-steep-branch`)

The stack against the same rule holding tight-flat wherever it holds the bond
book.

    window                      Sortino, stack - variant [90%]   P(<=0)   return/yr
    1977-07 .. 2026-10          +0.072  [-0.015, +0.180]          0.091    +0.17pp
    1977-07 .. 1993-10          +0.179  [+0.059, +0.362]          0.004    +1.41pp
    1993-11 .. 2026-10          +0.021  [-0.110, +0.149]          0.392    -0.43pp

Not distinguishable over the whole span, and it does not cost. Where the rule
was never fitted the branch is its best part. It was held in fourteen stays:
the thirteen closed ones sum to +22.2 log points (eight for, five against); the
fourteenth, open since 2025-07, is -14.6 — the worst of 49 years by a factor of
three. This nuances the campaign of 2026-09-16, which found the slope inside
the noise of 1993-2026: that is confirmed for that window, and it is not true
of 1977-1993.

### 2. Should the rule blend near the slope's threshold? No. (`2026-10-11-slope-threshold`)

Half of each same-spread book when the slope is strictly within 0.10 point of
its ten-year median (42 of 592 decisions).

    1977-07 .. 2026-10          -0.005  [-0.027, +0.014]   blend - stack
    stopped 2025-06-30          -0.009  [-0.026, +0.010]
    bands of 0.05 and 0.20      -0.017 and +0.000

It does nothing. The premise was wrong: the slope sat within 0.10 of its median
on ten of the stay's sixteen decisions, but the 22-point gap was earned from
September 2025 to March 2026, when it was 0.13 to 0.28 above it. The choice of
the bond book was the rule's ordinary answer, not a coin flip at an edge.

### 3. Should the flight go to the sleeves in trend rather than to cash? No — it costs. (`2026-10-11-haven-or-trend`)

When IEF is itself fully out, the weight bound for cash is offered to the
sleeves fully in trend, split equally, each asset class held to 60%.

    window                      Sortino, variant - stack [90%]   P(>=0)   return/yr
    1977-07 .. 2026-10          -0.051  [-0.099, -0.013]          0.007    -0.26pp
    stopped 2026-07-31          -0.052  [-0.099, -0.015]          0.004    -0.27pp
    1977-07 .. 1993-10          -0.065  [-0.161, -0.003]          0.035    -0.41pp
    1993-11 .. 2026-10          -0.040  [-0.089, +0.001]          0.059    -0.18pp

The stack ends in cash on 61 decisions; on 29 something else is fully in trend,
in 18 runs — twelve against the variant, six for, -10.8 log points, the largest
losses in 1978 and 1994. The three decisions of August to October 2026 are
among them and the variant loses there too (-0.2). **When the haven is itself
below its trend, cash is the right place.** "The overlay removes and never
replaces" is now a measured property, not an omission. (This is not the haven
family closed on 2026-08-11, which asked WHICH asset the haven should be.)

### Two add-ons measured the week before (2026-10-04 and 05)

Recorded here because their folders are not in the repository either, and
because they are refusals of the same family: something bolted onto the stack
to protect it, measured, and not adopted.

    add-on                                             1993-2026, against the stack
    duration gate: DGS10 up > 20 bp in 30 days sends   CAGR -0.70pp/yr, Sortino -0.086
      IEF and VCIT to cash (`2026-10-04-duration-budget`)  [-0.167, -0.023], max DD unchanged; reject
    credit overlay: credit/GDP up > 10 pp in 3 years   CAGR -0.30pp/yr, Sortino +0.012
      cuts SPY and IWN by a fifth (`2026-10-05-credit-cycle`) [-0.025, +0.053]; not validated

The duration gate's neighbours (10 and 30 bp) do not rescue it. The credit
overlay was on in one episode, 2000-2010; a constant reduction of the same size
does as well, and the equities it cuts are the ones the trend overlay had kept.

### Why the stack stopped beating SPY, and the window of its medians (2026-10-11, `2026-10-11-median-window`)

From January 2007 the stack returns 10.89% a year against 11.00% for SPY. The
break is 2014, not 2007: the 2008 lead (+58 log points) is spent afterwards.

    era                stack    SPY   equity held   wide books   spread > its 10y median
    1993-11..2006-12   11.9%   10.6%     54%           65%            58%
    2007-01..2008-12   16.5%  -18.5%     25%           21%            54%
    2009-01..2013-12   17.3%   17.2%     65%           87%            87%
    2014-01..2019-12    5.9%   12.1%     47%           19%            19%
    2020-01..2026-10    9.4%   15.3%     39%            9%            11%

Since 2014 the spread has sat under its ten-year median four decisions in five,
so "spreads are wide: load equities" — the branch that earns the signal's lead
— has almost never fired. The obvious lever is the window of that median, a
setting of the rule (`median_window_years`) that had never been measured. Swept
at 3, 5, 7 and 15 years with `measure_revision` on 1977-2026 and four
sub-windows, protocol written first:

    2009-2026, CAGR      3y: 10.35 -> 6.50   5y: -> 8.38   7y: -> 8.56   15y: -> 10.92
    1977-2026, verdict   3y: reject          5y: trade-off 7y: insufficient 15y: insufficient

No value is worth a signature, and the expected direction was wrong: a shorter
median catches up with a crisis within a few years, reads the still-falling
spread of 2010 as tight, and takes the stack out of its equity-heavy books in
the middle of the recovery. Five years adopts on 1977-1993 and loses on every
window after. Ten years stays.

What the stack gave up to SPY since 2014 is the price of what it is: over ten
years 9.3% against 15.4%, the same Sortino (1.08 against 1.06), a deepest
drawdown of -16.5% against -33.7%, which is outside the -25% rule.

### The 60% cap and the equity dial, put to the bootstrap (2026-10-11, `2026-10-11-equity-dial`)

The owner's objection: the 60% cap rests on no test. It rests on one — the
Sortino "peak" of the tight-flat book's SPY share on 2026-08-14 (1.321 at 50,
1.342 at 60, 1.323 at 70) — never put to the evidence gate. Turned again on
1977-2026 with the paired bootstrap, the rule against the same rule with that
book at SPY x / GLD (100 - x):

    x     Sortino, variant - rule [90%]    CAGR 2009-2026   max DD 1993-2026
    50    +0.006  [-0.043, +0.052]            10.37%           -15.5%
    60    (the rule)                          10.39%           -16.5%
    70    -0.026  [-0.073, +0.021]            10.39%           -17.7%
    80    -0.070  [-0.166, +0.023]            10.38%           -19.0%
    90    -0.130  [-0.270, +0.007]            10.36%           -20.3%
    100   -0.198  [-0.382, -0.023]            10.33%           -22.0%

**The peak is not real**: on Sortino, 50, 60 and 70 cannot be told apart. They
are not the same portfolio for all that — the drawdown moves with the dial, a
point or so a notch, in the direction of whichever of SPY and gold is falling
(deeper with more SPY since 2009, deeper with more gold over 1993-2008). **And
the cap is not what holds the stack back**: more SPY buys no return since 2009
— gold, the other side of the dial, earned as much inside this book — and costs
1.2 point of drawdown a notch; over 1977-1993 it costs 0.8 point of return a
notch, proven. SPY 100 is the one setting the history refuses. Where the cap
sits is a choice of risk, the owner's; nothing measured argues for raising it,
and it stays at 60.

It also corrects the reading above: the stack trailing SPY since 2014 is not
its share of equity. With this book at 100% SPY the stack still returns 10.33%
over 2009-2026 against about 15% for SPY held; the difference is the trend
overlay leaving at each fall and re-entering after the recovery began, which is
the price of the drawdown it buys.

### What the overlay costs a year, and what it pays (2026-10-11, `2026-10-11-overlay-premium`)

Since 2014 the stack trails SPY by 6.1 points a year: 2.7 from the books the
signal chooses (spreads read tight, so 60% or 10% equity) and 3.3 from the
overlay. A price list, not a verdict — intensity k holds k of the rule's
portfolio and 1 - k of the signal's book unfiltered, 1977-2026:

    k      return/yr vs the rule             max DD      deepest drawdown inside
           1977-2026  1993-2026  2009-2026   1993-2026   2000-02  2007-09  2020   2022
    0      +0.41      -0.03      +4.24 *      -40.9% !    -28.9    -40.9   -22.8  -18.8
    0.25   +0.39      +0.07      +3.26 *      -31.2% !    -22.4    -31.2   -21.1  -16.3
    0.5    +0.31      +0.10      +2.22 *      -20.7%      -17.3    -20.7   -19.5  -14.2
    0.75   +0.18      +0.08      +1.13 *      -17.9%      -13.2    -10.5   -17.9  -12.1
    1      rule       rule       rule         -16.5%       -9.1     -6.0   -16.5  -10.9
    (* proven by the paired bootstrap; ! beyond the -25% rule on the real series)

**Over a whole cycle the overlay costs nothing**: on 1993-2026 the stack
without it returns 11.46% and with it 11.49%, for a drawdown of -40.9% against
-16.5%. **The premium belongs to the years since 2009**, between two crashes,
where it is real: about a point a year per notch. Half the insurance (k = 0.5)
stays inside the -25% rule and keeps 2.2 points a year since 2009, at the price
of taking a 2008 at -20.7% instead of -6.0%. The overlay does nothing for
1980-82 or 1987 on the reconstructed series, and little for 2020 and 2022: what
it pays, it pays in the long bear markets.

**And over an accumulation horizon?** (`2026-10-11-accumulation-horizon`,
the owner's test: "see whether these drawdowns are recovered over that horizon".) One
unit invested every month for 10, 15 or 20 years, from every start month,
1977-2026, each intensity against the rule on the same start:

    horizon    k = 0: starts ahead / median wealth vs rule / worst    k = 0.75
    10 years   49% / 1.00 / 0.59                                      53% / 1.00 / 0.88
    15 years   36% / 0.96 / 0.52                                      43% / 1.00 / 0.86
    20 years   28% / 0.85 / 0.48                                      33% / 0.97 / 0.84

In absolute terms every drawdown is caught up, and fast: with no overlay the
stack was back at its peak 0.8 year after March 2009, and no 15- or 20-year
start ends below 1.5 times what was contributed. **Against the rule it is the
other way: the longer the horizon, the more the overlay is worth.** What it
saves in 2000-02 and 2007-09 compounds for the rest of the horizon and outweighs
the premium paid afterwards; every worst start is one whose horizon ends in
March 2009. Less overlay wins only on horizons that lie wholly in the calm
after 2009 — and no twenty-year span without a long bear market is in the data.

The rule stays at full intensity (owner's test, read 2026-10-11).

### Two exits, a fast one and a slow one (2026-10-11, `2026-10-11-fast-and-slow-exit`)

The owner's proposal: two stacks, one leaving on a six-month line, one on a
four-year line. The overlay already is two stacks — 150 and 300 days, half the
weight each — so this is `ma_windows = [126, 1008]`, a line no measurement had
gone near (the ledger stops at 450 days).

    1977-2026      rule 12.93% / 1.167     [126, 1008] 13.06% / 1.177     Sortino +0.010 [-0.08, +0.10]
    1993-2026      rule 11.49% / 1.310     [126, 1008] 11.30% / 1.270     Sortino -0.040 [-0.16, +0.09]
    contributions  starts ahead of the rule: 56% (10y), 55% (15y), 43% (20y); worst start 0.81-0.84
    falls          2000-02 -5.0% (rule -9.1%)   2007-09 -8.3% (-6.0%)   2022 -16.6% (-10.9%)

Not worth a signature by the protocol (two starts in three on 15 and 20 years,
worst start at 90% of the rule's wealth): the pair is the rule a little
rearranged. The slow line alone sits through the short falls and takes them in
full (2020 -22.8%); the fast line alone leaves too often and is proven worse on
1977-1993; together they cancel. What carries the overlay is having a trend
exit, not where its lines sit.

Worth keeping in view, and not a verdict: `[1008]` alone returns what the rule
does on the whole span with HALF the changes of target (132 against 268), a
maximum drawdown of -22.8% on the real series and a lower Sortino. If the Swiss
tax question on holding periods (open owner decision 2) is ever decided against
the rule's turnover, that is the arm to measure first.

### The bond book's 10% equity sleeve: small-cap value, gold or the S&P 500? (2026-10-17, `2026-10-17-tight-steep-equity-sleeve`)

The tight-steep book's IWN 10 is the Verdad paper's ("Slowdown Portfolio: IG
bonds 50%, 10Y Treasuries 40%, Small Value Stocks 10%"). The paper gives no
reason specific to this book — small value is its house asset class, carried at
10% into both tight-spread books — and 2026-08-13 left it untouched because the
state had no stable ranking. Put to the bootstrap, the sleeve swapped and
everything else equal:

    Sortino, alternative - stack [90%]    1977-2026                  1977-1993          1993-2026
    GLD 10 instead of IWN 10              -0.008 [-0.032, +0.013]     -0.025 (95% IWN)   +0.002
    SPY 10 instead of IWN 10              -0.004 [-0.019, +0.007]     -0.014 (94% IWN)   +0.002
    no sleeve (VCIT 50 / IEF 50)          -0.005 [-0.023, +0.009]     -0.003             -0.007
    return per year                       -0.05, -0.03, -0.03 pp; drawdown identical (-29.0%, -16.5%)

Not distinguishable, by the protocol. IWN leans ahead on the whole span (73-78%
of resamples) and only through 1977-1993, where small value beat the S&P by 2.2
points a quarter from the decisions this book is held on and gold lost 1.7;
since 1993 the four sleeves tie and gold led the forward returns (+2.8% a
quarter against +1.5% for IWN and +1.6% for SPY). The sleeve is 10% of a book
held a fifth of the time — about 2% of the stack's life — and it is
overlay-checked: its whole effect is a few hundredths of a point a year.
Nor does it save fees worth naming: dropping it removes ~1 order a year
(557 against 609 over 49 years, turnover 108.7 against 108.9, about 0.003% a
year) and the NAVs above are already net of the 23 bps.

Every other asset of the project in the same seat, each trend-checked exactly
as IWN is and judged on its own window (second protocol, same folder;
thirteen candidates, so the bar is 0.05 / 13):

    X 10 instead of IWN 10   from     Sortino, X - stack [90%]     resamples <= 0
    VTI                      1981     -0.008 [-0.025, +0.004]       88%
    TLT                      1987     -0.002 [-0.029, +0.020]       61%
    DJP                      1992     +0.011 [-0.026, +0.038]       38%
    SHY / EFA                1993     -0.011 / -0.011               83% / 87%
    QQQ / IWM / IYR          2000-01  -0.008 / -0.019 / +0.007      74% / 97% / 29%
    EEM / TIP                2004-05  -0.003 / -0.003               64% / 68%
    DBC                      2007     +0.061 [+0.005, +0.113]       3.5%
    VCIT 60 / cash 10        1977     -0.006 / -0.014               77% / 95%

Nothing passes the corrected bar. DBC alone passes an uncorrected 5%, and it
does not hold: more than half its lead (+4.3 of ~8 log points) is one stay,
2007-11 to 2008-07, the commodity spike up to its July 2008 peak; and DJP,
the same asset class with three times the history, shows nothing (+0.011,
38%). Small value against small blend (IWM, -0.019, 97%) and against cash
(-0.014, 95%) are the only comparisons that lean clearly for IWN.

**Decision (owner signature, 2026-10-17): the book becomes VCIT 50 / IEF 50.**
The data does not choose, and a measured tie is decided by simplicity, not by
incumbency: two sleeves instead of three, and the 10% follows IEF — to cash
when IEF fails its trend. Cash 10, the owner's first idea, was not taken: it is
the one tie-breaker candidate that leans against IWN (IEF earns the term
premium in the months it is in trend). The bounded pinned CAGR moves 11.513% ->
11.463%, Sortino 1.296 -> 1.288, drawdown unchanged at -16.50% (1993-11 to
2026-07, live data); on 1977-2026, 12.93% -> 12.89%. Restoring IWN 10, or
putting another asset in the seat, is not to be proposed without new data.

### What it comes to

The rule's behaviour over these fifteen months — the bond book, then cash — is
what the rule does, tested piece by piece on 49 years, and none of the three
obvious repairs improves it. The stay is a bad stay, not a defect. It is also
the one counter-example the data holds to a bond book being paid for waiting:
yields fell from 1981 to 2020, and before 1991-1993 both bond sleeves are
synthetic. Fourteen stays and eighteen runs are what the evidence is made of.

Not to be proposed again without new data: dropping the tight-steep book, a band
around the slope's median, and redirecting cash to trending sleeves.

**The Worker is told.** These results, the two add-ons above and what was
measured on the invariant corpus are entries of
`mechanical/research_findings.FINDINGS`, rendered into its context beside the
measured settings. On 2026-10-11 it called the selection of this book "the weak
link" and its slope margin "boundary fragility" the morning the tests refused
both: the results were in ignored folders and nothing carried them to it. A
research result that is not in that list does not exist for the Worker.


## When the order is placed, and what the backtest assumes (2026-11-01, `2026-11-01-execution-delay`)

**The decision no longer waits for its session.** A decision dated D, the
month's first session, reads the close before D. The live walk could not take
it until D had a price, which the Sunday chain loads the week after: the
November 2026 order, fixed by the close of Friday 30 October, would have reached
the owner on 8 November. Since 2026-11-01 the month is decided by the first run
after its last close (`market_signal.next_session`), dated on the coming
session; the month, not the date, is the idempotency key. A test pins that the
early decision equals the one the walk takes once D is priced.

**What the delay costs, put to 49 years.** Every change of target executed k
sessions after D, the rule otherwise unchanged (protocol and figures in the
research folder):

    1977-2026, minus the backtest     Sortino [90%]              log return / year
    1 session                         -0.091 [-0.143, -0.046]    -0.62 pp
    the Sunday path until 11-01       -0.175 [-0.273, -0.090]    -1.17 pp
    the Sunday path since 11-01       -0.066 [-0.125, -0.014]    -0.42 pp

The pre-registered criterion reads "the Sunday publication costs", and that is
not the reading. The NAV engine applies a target dated D to D's own return —
the book trades at the close of D-1, the close the decision reads — and no order
placed by hand can. Read that way (an order placed on session X is the engine's
target dated X+1), the two publication paths tie: Sunday minus a weekday order
placed on D, -0.09 pp a year [-0.42, +0.23], Sortino -0.014 (30% of resamples
at or above zero). **No weekday publication is built.**

**What it says about the backtest.** An order placed by hand on the decision
date earns about 0.6 pp a year less than the backtest (12.19% against 12.88%,
1977-2026), 0.8 pp since 1993 (10.51% against 11.44%, Sortino 1.170 against
1.302). The cost is broad — 34 of 50 years — not one event. The control arm
`ms-trend-baseline` shares the convention, so the signal layer's attribution is
not biased by it in one direction; a static book's rebalance carries no
information about the next session and is not flattered by it. Every
comparison of the stack's backtested figures with SPY, a static portfolio or a
frozen book is optimistic for the stack by about this amount.

**Re-pinned on a realistic fill (owner signature, 2026-11-01).** Every
signal-driven target — the stack, its control arm `ms-trend-baseline`, AAAF-R —
is now priced on the session after its decision (`replay.executed_targets`); the
journal keeps the decision dates. Static books are unchanged: their rebalance
reads nothing. The bounded pinned pair moves 11.463% / -16.50% -> **10.477% /
-15.28%**, Sortino 1.288 -> 1.150 (1993-11 to 2026-07, live data, 393
decisions).

**The owner's bar, measured again on that fill** (stack against SPY and its four
books each held frozen under the same overlay, the books' overlay filled the
same way; `frozen_books.py`, same bootstrap and seed as `pre1993/full_span.py`):

    stack minus the best frozen book (tight-flat)    at the signal close        filled next session
    1977-2026   Sortino                              +0.198 [-0.026, +0.423]    +0.125 [-0.091, +0.340]
                share of resamples <= 0              7%                         16%
                return per year                      +1.36 pp                   +0.85 pp
    1993-2026   Sortino                              +0.150 (14%)               +0.052 (36%)
                return per year                      +0.84 pp                   +0.23 pp
    1977-1993, against the bond book (tight-steep)   -0.181 (60%)               -0.026 (51%)

The stack trades more often than a frozen book — book switches on top of the
overlay — so the fill costs it more, and its lead over the best frozen book
shrinks by a third on 49 years and by two thirds since 1993. The lead is still
positive on the point estimate and established on no window. Against SPY the
stack keeps a clear risk-adjusted lead (Sortino +0.41, 1% of resamples at or
below zero, 1977-2026; max drawdown -29.0% against -55.2%) and since 1993 no
lead in return (10.51% against 10.74% a year).

**The book without its overlay (same day, `2026-11-01-static-tight-flat`).**
The owner asked whether SPY 60 / GLD 40 held and never sold — the ratio steered
with purchases only — would not be cheaper. It is cheaper: the stack turns over
2.0-2.2 times a year and pays 1.06-1.19 points a year for it at 23 bps per
order. It is not better. Never traded, the book returns 10.53% against 12.19%
on 1977-2026 (10.34% against 10.51% since 1993) with a Sortino of 0.629 against
1.071 (0.747 against 1.170; 0 and 2% of resamples at or above the stack), a
maximum drawdown of -47.8% against -29.0% (-47.1% against -15.3% since 1993)
and a worst year of -31.7% against -11.3%. Rebalanced yearly: Sortino 0.719,
drawdown -35.5%. What the overlay sells is the drawdown, and it pays for its
fees. Steering with purchases lies between "never" and "yearly".

**The stack against its best frozen book, in detail (same day, descriptive,
`2026-11-01-stack-vs-frozen-detail`).** Both filled the session after each
decision, 1977-2026. The +41.5 log points the stack gains in all come from the
stress books: holding wide-steep +30.6, wide-flat +20.6, tight-steep +5.0
(+21 before the current stay, which is -16.4, the worst of 31 stays), and
-14.7 on the days it holds tight-flat itself — the cost of switching back into
the frozen book's allocation. 21 stays won, 10 lost; the five best make 81% of
the net. By decade the stack leads in the 1980s, 1990s, 2000s and 2010s on
return and trails in 2020-26 (8.6% against 10.5%). In crises it is better in
2008 (drawdown -6.0% against -13.0%) and 2011, worse in 1987 (-29.0% against
-18.4%) and in the Volcker years (+27% against +39%), identical in 1990, 2020
and 2022. Its edge is return, not protection: over rolling windows it leads on
return in 69% (3 years), 82% (5) and 97% (10) of them, on Sortino in 65%, 76%,
89%, and has the shallower drawdown in only about a third. Saving one unit a
month, it ends richer in 95% of 10-year, 97% of 15- and 20-year start months
(median +7%, +11%, +17%; worst -16%, -15%, -11%). Overlapping windows are not
independent evidence; the bootstrap's 16% is the honest uncertainty.

**The bar's own hindsight, and the bear-steepening veto (same day, pre-registered,
`2026-11-01-frozen-choice-and-bear-veto`).** The best frozen book is chosen
knowing 1993-2026; tight-flat was the worst of the four on 1977-1993. Chosen
with the data of the time — each January from 1987, the frozen book with the
best Sortino since 1977 — the frozen approach returns 7.53% a year against the
stack's 10.61%, Sortino 0.642 against 1.059 (stack minus +0.415 [+0.185,
+0.651], no resample at or below zero; since 1993 +0.454). Picked once and held,
it loses to the stack for every one of the 30 start years 1987-2016, on Sortino
and on return; in eight of them the book picked was the bond book (1-5% a
year). **The signal earns its complexity against any frozen choice that could
have been made at the time**; only the book known in hindsight comes close.

`SLOPE_BEAR_VETO` (a steep reading whose 10-year yield rises fast reads flat),
put to 1977-2025.06 with the 2025 stay excluded: Sortino between -0.010 and
+0.018 at every threshold (32-56% of resamples at or below zero), since 1993
between -0.018 and +0.008. **Refused.** The bear steepener is detectable — the
long end drove this steepening — but over 48 years acting on it is noise; its
gain is the one episode that prompts it (+8.2 points a year since 2025-07 at
0.10).

## A clearance band on the haven's trend test (2026-12-06, `2026-12-06-haven-band`)

The Worker's proposal (`inn-01M954Y00KVK4AXFAZKEY5K0CA`): on 2026-11-30 IEF
closed 0.10% over its 150-day line, the haven read in trend, the 2026-12-01
decision moved the redirected share from cash to IEF, and IEF fell 1.2% the
next session. Would a small band, or a second session's confirmation, avoid
such hairline entries? No knob expresses either, so `measure_revision` could
not measure it; it was measured by hand.

Protocol, written before any figure: IEF counts as above a line only when its
price is at least (1 + b) times it, b in {0.5%, 1%}; everything else as the
rule. Windows 1993-11-01..2026-07-01, 1993-11-01..2008-12-31 and
2009-01-02..2026-07-01; verdict by `rule_revision`'s own Pareto and bootstrap;
adopt only if `adopt` on the whole window and no half rejects. The
confirmation variant was not run: the stack decides once a month on one close
and has no second session to confirm on. Run once (re-run unchanged only to
print the bootstrap interval the first run computed and did not display).

    band   window       verdict       Sortino  [90%]              Calmar  max DD   turnover
    0.5%   1993-2026    insufficient  -0.010   [-0.034, +0.011]   -0.03   -0.6pt   66.5 -> 66.6
    0.5%   1993-2008    reject        -0.030   [-0.069, -0.002]   -0.02    0.0     29.4 -> 30.4
    0.5%   2009-2026    insufficient  +0.007   [-0.022, +0.032]   -0.02   -0.6pt   37.0 -> 36.1
    1%     1993-2026    reject        -0.048   [-0.084, -0.015]   -0.11   -2.3pt   66.5 -> 70.5
    1%     1993-2008    reject        -0.065   [-0.122, -0.020]   -0.04    0.0     29.4 -> 32.6
    1%     2009-2026    insufficient  -0.034   [-0.083, +0.009]   -0.10   -2.3pt   37.0 -> 37.9

**Refused.** A band makes the rule wait for clearance before entering bonds,
which on average sends the flight to cash while bonds are already recovering;
it trades more, not less. The 2026-11-30 entry is the cost of a rule that is
cheaper than its alternatives over 33 years, not a defect of it.

## The haven's one-month round trips, and two stricter entries (2026-12-06, `2026-12-06-haven-round-trips`)

The owner's question, after the 2026-12-01 entry: is it fee-efficient that the
stack buys IEF for one month and sells it at the next decision, above all when
it enters on a hairline? Protocol written before any figure, run once,
1993-11-01..2026-07-01, fees at 23 bps an order.

**Part 1, what the rule does.** A round trip is a decision raising IEF by 25
points or more followed, at the next decision, by a fall of 25 points or more;
its gain is IEF's return between the closes the two decisions trade at, times
the weight moved.

    393 decisions, 19 one-month round trips, 9 gained
    gain +2.31% of capital, fees 3.98%, net -1.67% in 33 years = -0.05% a year
    hairline entries (IEF within 0.5% over the line it cleared): 3, net -0.27%

(A quick count shown to the owner earlier the same day read the prices on the
wrong dates and said net -3.69%; the protocol's figure is the one above.)

**Part 2, two stricter entries**, verdict by `rule_revision` (adopt only if
adopted on the whole window and no half rejects):

    variant                          window       verdict       Sortino [90%]            CAGR     turnover
    A. in trend above BOTH lines     1993-2026    insufficient  -0.018 [-0.061, +0.021]  -0.18pp  66.5 -> 71.6
                                     1993-2008    reject        -0.091 [-0.158, -0.035]  -0.73pp  29.4 -> 36.2
                                     2009-2026    trade-off     +0.041 [-0.011, +0.089]  +0.29pp  37.0 -> 35.4
    B. both lines to enter,          1993-2026    insufficient  +0.015 [-0.012, +0.043]  +0.10pp  66.5 -> 63.8
       both broken to leave          1993-2008    insufficient  -0.023 [-0.062, +0.005]  -0.18pp  29.4 -> 30.1
                                     2009-2026    adopt         +0.045 [+0.011, +0.084]  +0.33pp  37.0 -> 33.7

**Neither is adopted.** The whipsaw the owner saw is real and costs about 0.05%
of capital a year. A is worse before 2009. B is the only variant not worse: it
trades a little less and gains a little after 2009, but its whole-window gain
is inside the noise and the first half leans the other way. The rule stays as
it is (simplicity breaks a measured tie).

## Trend crosses read on the year-end close (2026-12-20, `2026-12-20-year-end-crosses`)

The Opus 5.5 shadow Worker's proposal: the January order reads December's last
close, a thin session distorted by bank window dressing, tax trades and repo
pressure; do crosses read on it reverse at the next decision more often than
crosses read on other month-ends? Not the clearance band refused on
2026-12-06, which asked whether a hairline cross pays on average.

Protocol, written before any figure: the live rule over 1993-11..2026-07,
monthly; a cross is a change of an overlay-checked instrument's share from one
decision to the next, a reversal its return to the earlier share at the
following decision; year-end crosses (January decisions) against all others,
90% interval from 10,000 resamples of years; a rule revision only if the
difference is above zero, interval included, on the whole window and both
halves. Run once.

    window      year-end          other closes      difference [90%]
    1993-2026   25.6% of 43       24.9% of 373      +0.6pt [-11.1, +13.7]
    1993-2009   16.7% of 18       25.0% of 176      -8.3pt [-23.0, +12.7]
    2010-2026   32.0% of 25       24.9% of 197      +7.1pt [-9.3, +24.9]

Quarter-ends (April, July, October decisions) against the rest: -1.6pt
[-10.7, +8.9]. **No.** A year-end cross reverses as often as any other: about
one in four. The two halves point opposite ways and neither excludes zero. The
January order is read on the year-end close like every other.
