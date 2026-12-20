# Pre-registration — does the US oil bill, as a share of GDP, foretell growth?

Written 2026-12-20, before any figure below was computed.

Follows docs/research/2026-12-20-spy-oil-growth (S&P/oil is not a growth
indicator). Literature: Fizaine & Court 2016 (energy spending above ~11% of GDP
stops US growth), the "5% rule" for oil spending and its critique (speed of the
rise matters more than the level), Hamilton's net oil price increase (an oil
price above its 3-year high).

Share, read on the last session of each month, point in time (`ts <= t`):
S_t = mean WTI (DCOILWTICO) over the month x 20 million barrels a day x 365 /
(last nominal GDP print known at t, $bn annualised x 1e9). The volume is a
constant (US consumption stayed near 19-21 mb/d since 1990) and crude stands for
all petroleum products: both are stated limits. No new data series.

Flags (expected: flag = weaker growth ahead):
- H1 level: S above 5%;
- H2 speed: S up more than 1 point of GDP over the last 12 months;
- H3 Hamilton analogue: S at its highest of the last 36 months.

Control C2: WTI above its 7-year median (oil alone, as in the previous study).

Outcomes, same as the previous study: INDPRO y/y now and 12 months later,
UNRATE change over the next 12 months, GROWTH_COMPOSITE now and 12 months later.
Measure: mean when flag minus mean when not; 90% CI by moving-block bootstrap
(12-month blocks, 2,000 draws, seed 20261220); halves split at 2013-01-01;
number of episodes (runs of flagged months) reported per half. Window: from
1993-01 (GDP from 1992) to the last month whose outcome is known.

Verdict per flag: LEADING INDICATOR iff INDPRO y/y 12 months later is LOWER and
the unemployment change HIGHER when flagged, both CIs excluding 0 on that side,
and the same signs on both halves; a half with fewer than 2 episodes cannot
confirm, so the verdict is then NOT ESTABLISHED. Otherwise NOT AN INDICATOR.

Run once; figures to `results/`, the answer to `research_findings.FINDINGS`.
