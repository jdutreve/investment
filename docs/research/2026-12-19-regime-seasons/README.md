# The detector's quadrant: what it knows about the next season and the next winner

Protocol: PREREGISTRATION.md (written before the run). Script:
`regime_seasons_study.py`, run once on a copy of the database on 2026-12-19.
Figures: `results/regime_seasons.json`. Labels: the regime in force at each
month's first day, point in time (last committed regime), 1992-03 to 2026-11;
uncertain 41.7% of months.

## Study A — does today's label forecast the label later? (I-14)

Mean log loss on the other half (lower is better), conditional vs unconditional:

    horizon  fit 1991-2008 → 2009-2026   fit 2009-2026 → 1991-2008   verdict
    3m       1.331 vs 1.472               1.485 vs 1.604               INFORMATIVE
    6m       1.453 vs 1.462               1.553 vs 1.602               INFORMATIVE (barely)
    12m      1.582 vs 1.462               1.884 vs 1.626               NOT INFORMATIVE

Persistence, P(same label 12 months on): quadrants 8-13%, uncertain 46%.
At 3 months: 38-53% for the quadrants, 59% for uncertain.

Reading: the label says something about the next quarter and almost nothing
about the next half-year; a one-year transition probability read off it is
WORSE than the plain frequency of each season. I-14 is answered: do not build
`regime_transition_probabilities` for a 12-month horizon.

## Study B — does a quadrant's past winner win again, lose, or neither?

SPY / IEF / GLD / cash, walk-forward from 2001, 23 bps per order.

    2001-2026         return   Sortino   maxDD
    FOLLOW (best)      8.11%    0.697    -45.9%
    CONTRARIAN (worst) 5.09%    0.483    -37.4%
    EQUAL 25% each     6.64%    1.252    -13.2%

Sortino differences, 90% CI (block bootstrap):
CONTRARIAN − EQUAL −0.77 [−1.46, −0.10]; CONTRARIAN − FOLLOW −0.21
[−0.97, +0.57]; FOLLOW − EQUAL −0.56 [−1.12, −0.03]. Sub-periods 2001-2013 /
2014-2026: CONTRARIAN − EQUAL −0.77 / −0.74.

Verdict: NEITHER. Betting on the inversion costs, following the past winner
costs, and holding the four equally — no label at all — beats both on risk.

Descriptive: Spearman between the four assets' mean monthly return in
1991-2008 and 2009-2026, per label: rising-growth-falling-inflation 1.0,
uncertain 0.4, stagflation 0.2, overheating 0.0, falling-growth-falling-inflation
−0.4. On these four assets the ranking is unstable rather than inverted; the
V1_STRATEGY.md sentence ("all four quadrants invert") came from a protocol
this study did not reproduce; either way, an inversion bet loses here.
