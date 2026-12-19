# The newsletter's dial, reproduced; and the halves as a meta-regime

Protocol: PREREGISTRATION.md. Script: `cadran_meta_study.py`, run once on
2026-12-19. Figures: `results/cadran_meta.json`.

## Study 1 — the dial (S&P/oil and Treasuries/gold against 7-year averages)

Fidelity check: the reproduction reads "strong growth + printed money"
(Surchauffe) today, since 2023-11 (the site says since 2024-05; the
unpublished confirmers can only delay it). The same label 12 months later in
70% of months (the site: 62%; the detector: 8-13% for a quadrant) — the
slowness is the 7-year average, by construction.

    1999-2026, same fill, 23 bps   CAGR    Sortino   maxDD
    dial (Gave's map, 4 books)     9.38%   1.032     -22.6%
    ms-stack                      10.18%   1.154     -15.3%
    ms-trend-baseline              9.51%   1.055     -15.3%
    SPY                            8.49%   0.585     -55.2%

Dial minus stack, Sortino −0.123 [90%: −0.444, +0.311], halves −0.33 / +0.10:
NOT DISTINGUISHABLE. Against ms-trend-baseline −0.023, not distinguishable.
Against SPY +0.439 [+0.088, +0.875]: it beats holding the market, as every
allocation that leaves equities part of the time does here.

## Study 2 — the two halves as a meta-regime read live

    meta reading                        variant           Sortino   vs EQUAL 1.252   90% CI            verdict
    M1 stock-bond correlation > 0       label + meta       0.761    −0.49            [−1.12, +0.03]    NOT USABLE
                                        meta alone         0.775    −0.48            [−1.13, +0.04]
    M2 policy rate below 1%             label + meta       0.598    −0.65            [−1.21, −0.11]    NOT USABLE
                                        meta alone         0.458    −0.79            [−1.30, −0.29]

Ranking the assets on the past months of the same era does not help: holding
SPY / IEF / GLD / cash equally still beats it, on both sub-periods.
