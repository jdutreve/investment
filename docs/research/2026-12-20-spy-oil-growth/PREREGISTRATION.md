# Pre-registration — is SPY/WTI against its 7-year median a growth indicator?

Written 2026-12-20, before any figure below was computed.

The 2026-12-19 dial study measured S&P/oil (7-year MEAN) as an ALLOCATION axis.
This asks the narrower question: does the ratio say anything about GROWTH itself.

Signal, read on the last session of each month (point in time, `ts <= t`):
STRONG iff SPY / DCOILWTICO is above its trailing 1,764-session median, else
WEAK. Window: first month with a full 7-year median (about 1999-01) to the last
month whose outcome is known.

Growth outcomes, first-release values as the database holds them, the last
print known at t (for the present) and the last print known at t + h:
- G1: INDPRO year-on-year % now (coincident) and 12 months later (leading);
- G2: change in UNRATE over the next 12 months (rising = weakening);
- G3: GROWTH_COMPOSITE now and 12 months later.

Measure: mean outcome when STRONG minus mean when WEAK; 90% CI by moving-block
bootstrap of the months (12-month blocks, 2,000 draws, seed 20261220); halves
split at 2013-01-01.

Controls, reported beside it with the same measure:
- C1 SPY alone against its 7-year median (does oil add anything to equities?);
- C2 the inverse of WTI alone against its 7-year median (is it only oil?);
- C3 for the leading outcomes, INDPRO year-on-year now > 0 (persistence: what
  growth already says about itself).

Verdict: SPY/WTI IS A GROWTH INDICATOR (leading) iff on G1-12m AND G2 the
difference has the expected sign (STRONG = more output growth, falling
unemployment), its 90% CI excludes 0, and it holds on both halves. COINCIDENT
ONLY iff that holds for G1-now and G3-now but not for the leading outcomes.
Otherwise NOT A GROWTH INDICATOR. Reported: share of months the 7-year median
and the 7-year mean give the same label; number of label switches.

Run once; figures to `results/`, the answer to `research_findings.FINDINGS`.
