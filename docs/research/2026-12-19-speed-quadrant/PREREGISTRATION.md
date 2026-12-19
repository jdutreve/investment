# Pre-registration — a quadrant read on the economy's speed, against the stack

Written 2026-12-19, before any figure below was computed. Owner: "we could use
the speed to decide the quadrant and compare its relevance against our
strategy". The detector reads each axis's ACCELERATION (the change of a growth
rate, of an inflation rate) and names no quadrant when one barely moves: 41% of
months. The SPEED is the rate itself: how fast the economy grows, how fast
prices rise. A quadrant on speed is never uncertain.

## The speed quadrant (point in time, read on the last session of each month)

- Growth fast iff GROWTH_COMPOSITE's latest knowable level is above 100 (the
  composite is industrial production's annual growth and the change in
  unemployment, each against its own trailing ten years; 100 is its decade's
  norm).
- Inflation high iff CPI year-on-year (CPIAUCSL's latest knowable level) is
  above 2.5%, the detector's own stagflation level (`regime_cpi_stagflation`).
- fast + high = overheating; fast + low = prosperity; slow + high = stagflation;
  slow + low = deflation.

## Books and comparators

Each quadrant holds Charles Gave's asset map, exactly as the cadran study of the
same day fixed it: overheating SPY 60 / GLD 40; prosperity SPY 60 / IEF 40;
stagflation GLD 40 / cash 60; deflation IEF 100. Held from the session after the
reading, 23 bps per order (ADR-010), cash at ^IRX.

Three dials on that same map, so only the quadrant differs:
- SPEED: the quadrant above;
- ACCELERATION: the detector's regime in force at the month's end (point in
  time, last committed); Uncertain holds 25% each of SPY, IEF, GLD and cash;
- MARKET: the newsletter's dial (S&P/oil and IEF/gold against 7-year averages),
  as reproduced in docs/research/2026-12-19-cadran-and-meta-regimes.

Window: from the first month every input exists, about 1993, to 2026-11; the
market dial from 1999. Compared with `ms-stack` and `ms-trend-baseline` from
the database, each on the common window of the pair.

## Statistics and verdicts

Per dial: CAGR, Sortino (daily, rf = cash), maximum drawdown, the share of
months whose label is the same 12 months later. Sortino difference against the
stack, 90% CI by moving-block bootstrap (63-session blocks, 2,000 draws, seed
20261219), halves split at 2010-01-01.

- The SPEED dial BEATS the stack iff the CI is above 0 and both halves are
  positive; LOSES TO it iff the CI is below 0 and both halves negative;
  otherwise NOT DISTINGUISHABLE. The same verdict is reported for the two other
  dials, and SPEED against ACCELERATION (does reading the speed beat reading
  the acceleration?).

Run once; figures to `results/`, the answer to `research_findings.FINDINGS`.
