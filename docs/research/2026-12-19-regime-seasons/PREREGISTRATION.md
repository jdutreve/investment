# Pre-registration — what the detector's quadrant knows about the next season and the next winner

Written 2026-12-19, before the figures below were computed. Prompted by a
newsletter whose regime dial is "Overheating since May 2024" and publishes
"62% chance of still being in overheating in a year", and by the owner's
question on V1_STRATEGY.md's line "all four quadrants invert their asset
ranking between the halves": can the inversion be exploited?

Disclosed before the run: on the same day, an exploratory 12-month transition
table was read off the persisted `regime` episodes (backdated start dates,
in sample): the regime 12 months on equals today's in 7-13% of months for the
four quadrants, 44% for uncertain. That table is NOT the test below; the test
uses point-in-time labels and an out-of-half score.

## Labels (both studies)

The detector's regime IN FORCE at each month's first day, point in time:
`regime.step` replayed over the database's growth and inflation prints, the
label being the last COMMITTED regime at or before that date (a commit is known
at its confirming print, not at its backdated start). Five labels: the four
quadrants and uncertain. Window: every month from the first committed regime to
2026-11.

## Study A — does today's label forecast the label at +3, +6, +12 months?

Forecast 1 (conditional): P(label at t+h | label at t), frequencies counted on
the training half, add-one smoothing. Forecast 0 (unconditional): P(label at
t+h), same half, same smoothing. Score: mean log loss on the OTHER half. Run
both ways: fit 1991-2008 → score 2009-2026, and fit 2009-2026 → score
1991-2008 (split at 2009-01-01 by the month t).

Verdict per horizon: INFORMATIVE iff the conditional forecast's log loss is
lower than the unconditional one in BOTH directions; otherwise NOT INFORMATIVE.
Reported alongside: the persistence rate P(same label at t+h) per label, whole
window.

## Study B — does a quadrant's past winner win again, lose, or neither?

Assets: SPY, IEF, GLD, cash (the ^IRX bill rate). Monthly total returns from
the database's adjusted closes; cash accrues ^IRX/12.

Walk-forward from 2001-01 (ten years of labels first). Each month t, read the
label in force at t; over all PAST months with the same label (expanding,
ending at t-1), each asset's mean monthly return. Three books, held for month t:
- FOLLOW: 100% the asset with the highest past mean in this label;
- CONTRARIAN: 100% the asset with the lowest past mean in this label (the
  "inversion" bet);
- EQUAL: 25% each, rebalanced monthly (the null: no label information).
Fewer than 12 past months in the label → that month all books hold EQUAL.
Cost: 23 bps (ADR-010) times the share of the book traded at each change.

Statistics, 2001-01 to 2026-11 and on 2001-2013 / 2014-2026: annualised return,
Sortino (monthly, rf = cash), max drawdown. Paired differences CONTRARIAN −
EQUAL, CONTRARIAN − FOLLOW, FOLLOW − EQUAL, Sortino and annual return, 90% CI
by stationary block bootstrap (12-month mean block, 5,000 draws, seed 20261219).

Descriptive, no verdict: per label, the Spearman rank correlation between the
four assets' mean monthly returns in 1991-2008 and in 2009-2026 (the
"inversion" as stated).

Verdict:
- EXPLOITABLE INVERSION iff CONTRARIAN − EQUAL Sortino has its 90% CI above 0 on
  the whole window AND its point estimate is positive on both sub-periods, and
  the same holds for CONTRARIAN − FOLLOW.
- PERSISTENT RANKING iff the same holds for FOLLOW against EQUAL and CONTRARIAN.
- Otherwise NEITHER: the label carries no exploitable information on which of
  the four assets wins, either way.

Run once; the figures go to `results/` and the answer to
`mechanical/research_findings.FINDINGS`, whatever it is.
