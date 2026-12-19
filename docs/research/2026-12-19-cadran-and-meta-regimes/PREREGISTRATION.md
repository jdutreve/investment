# Pre-registration — the newsletter's dial, reproduced; and the two halves as a meta-regime

Written 2026-12-19, before any figure below was computed.

## Study 1 — the "cadran", reproduced from its published axes

Source: blackswanportfolio.com (cadran-boursier, cadran-dynamique-boursier-
charles-gave), read 2026-12-19. Growth axis: S&P 500 / oil against its 7-year
average (above = strong growth). Money axis: US 7-10y Treasuries / gold against
its 7-year average (below = "printed money"). The confirmers (gold above its
200-day average, real rate falling) can only lower a score whose formula is not
published: they are left out, which is stated as a limit.

Here: SPY / WTI (DCOILWTICO) and IEF / GLD, each against its trailing 1,764-
session mean (7 years), read on the last session of each month, held from the
next session (the same fill as the stack), 23 bps per order (ADR-010). Window:
from the first month both axes exist (WTI starts 1991-12, so about 1999-01) to
2026-11.

Books — Charles Gave's asset map as the site states it, made concrete HERE,
before the run:
- strong growth + printed money ("Surchauffe"): SPY 60 / GLD 40 (the site's own
  "Boussole" for this season);
- strong growth + solid money ("Prospérité"): SPY 60 / IEF 40;
- weak growth + printed money ("Stagflation"): GLD 40 / cash 60;
- weak growth + solid money ("Déflation"): IEF 100.

Compared, on the common window, with `ms-stack` and `ms-trend-baseline` as the
database holds them, and with SPY. Paired daily returns; Sortino difference with
a 90% CI by moving-block bootstrap (63-session blocks, 2,000 draws, seed
20261219); halves split at 2013-01-01.

Verdict: the dial BEATS the stack iff its Sortino minus the stack's has a 90% CI
above 0 and is positive on both halves; LOSES TO it iff the CI is below 0 and
negative on both halves; otherwise NOT DISTINGUISHABLE. Reported beside it: the
same against ms-trend-baseline; the share of months the dial's label is the same
12 months later (its slowness, against the detector's 8-13%).

## Study 2 — is "before 2009 / after 2009" a meta-regime we can read live?

The halves that reorder the detector's rankings are a date nobody knew in
advance. Two point-in-time readings could stand for them:
- M1: the sign of the trailing 3-year (756-session) correlation of SPY and IEF
  daily returns (bonds hedging equities, or not);
- M2: the policy rate (`fed_funds_policy`) below 1% (the zero-rate era).

Same data, labels, walk-forward and books as Study B of
docs/research/2026-12-19-regime-seasons (SPY / IEF / GLD / cash, from 2001-01,
expanding history, 12-month minimum, 23 bps), except that the past months used
to rank the assets are those with the same detector label AND the same meta
state (FOLLOW-META), and also those with the same meta state alone, ignoring the
label (FOLLOW-META-ONLY).

Verdict per meta reading: USABLE iff FOLLOW-META or FOLLOW-META-ONLY beats
EQUAL (25% each) on Sortino with a 90% CI above 0 and is positive on both
sub-periods (2001-2013, 2014-2026). Otherwise NOT USABLE.

Both run once; figures to `results/`, answers to `research_findings.FINDINGS`.
