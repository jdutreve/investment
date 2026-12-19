# Pre-registration — risk gauges and liquidity gauges, against what follows

Written 2026-12-19, before any figure below was computed. Prompted by a
newsletter's risk gauges ("2.5x the usual risk of a 20% fall") and by the
owner: "re-sweep the liquidity gauges, that is what drives risk-on transfers".
Already in FINDINGS and not re-asked here: net liquidity rising does not precede
better equities; the dollar above its 200-session average weighs on
commodities, not gold. They are re-run below only as members of the sweep, so
the sweep is complete; their earlier verdicts stand whatever this run says.

Data: the agent's database (copy), point in time (`market_data.ts` is the date
a value became knowable, ADR-003). Sampling: every Friday close (or the last
session of the week). Window: from the first week every input of a gauge has
its full lookback, to the last week whose outcome is complete.

## Outcomes (SPY total return)

- CRASH: from the week's close, SPY's lowest close in the next 63 sessions is
  10% or more below it.
- BEAR: the same over 252 sessions, 20% or more.
- RISK-ON: SPY minus IEF total return over the next 60 sessions (continuous).

## Risk gauges (ON should RAISE CRASH and BEAR)

- A. TREND BREADTH — the stack's overlay rule read on SPY, IWN, EFA, VCIT, GLD,
  DJP, TLT, IEF: each average (150, 300 sessions) the price is below moves half
  of the sleeve; the gauge is the mean share moved. ON iff >= 0.5.
- B. OIL SHOCK (the two Charles Gave rules) — WTI (DCOILWTICO) up 40% or more
  over 126 sessions, OR gold/oil (GLD/WTI) down 25% or more over 252 sessions.
  ON iff either.
- C. CONTAGION — of SPY, GLD, IEF, DJP, IYR, how many returned less than cash
  (^IRX accrued) over the last 63 sessions. ON iff >= 4 of 5. (Count 3 reported
  as a secondary, descriptive line.)

## Liquidity gauges (ON should RAISE RISK-ON, and LOWER CRASH)

Each ON iff its 13-week change has the stated sign (level vs 13 weeks earlier):
- L1 GLOBAL_LIQUIDITY rising
- L2 net_liquidity rising
- L3 WALCL (Fed balance sheet) rising
- L4 m2_yoy rising (above its value 13 weeks earlier)
- L5 CREDIT_GROWTH rising
- L6 the dollar (DX-Y.NYB) below its 200-session average (a weak dollar eases
  liquidity outside the US)
- L7 real_yield_10y falling

## Statistics and verdicts

Binary outcomes: P(outcome | ON), P(outcome | OFF), the base rate, and ON/base
("Nx the usual"); the number of distinct ON episodes (runs of consecutive ON
weeks). Difference ON − OFF with a 90% CI by moving-block bootstrap on weeks
(52-week blocks, 5,000 draws, seed 20261219). Continuous outcome: mean ON − OFF,
same CI.

A gauge HOLDS iff, on its primary outcome (A, B, C: CRASH; L1-L7: RISK-ON), the
90% CI excludes 0 in the stated direction AND the difference has the stated
sign on both halves (split 2010-01-01). Ten gauges are tested: at 5% one-sided
about one false HOLDS is expected by chance, so each HOLDS is also reported
against a 99% CI, and only a gauge that holds at 99% is called ESTABLISHED.
Secondary outcomes (BEAR for all; CRASH for L1-L7) are reported, not judged.

Descriptive, for the owner's "drives" against "foretells": the correlation
between each liquidity gauge's 13-week change and SPY minus IEF over the SAME 13
weeks (coincident), beside the predictive figure above. A coincident link that
does not foretell cannot be traded on a monthly decision.

Run once; figures to `results/`, the answers to `research_findings.FINDINGS`.
