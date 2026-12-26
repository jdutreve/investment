# Commodities or oil in the tight-flat book, and what an oil shock is followed by

Protocol: PREREGISTRATION.md. Script: `experiment.py` on a copy of the live
database, data to 2026-12-18. Figures: `summary.json`. The script failed twice
at import (modules renamed since ADR-017) before its single run.

## Part 1 - SPY 60 / GLD 30 / X 10 instead of SPY 60 / GLD 40

    X           from     Sortino, X - stack [90%]    draws <= 0   halves           CAGR X / stack   max drawdown
    DJP         1993-11  -0.040 [-0.079, -0.001]     96%          -0.052 / -0.028  9.91 / 10.30     -14.7 / -15.3
    USO         2007-07  -0.071 [-0.174, +0.021]     90%          -0.019 / -0.132  8.90 / 9.39      -15.7 / -15.3
    XLE         2000-04  -0.019 [-0.084, +0.048]     68%          -0.016 / -0.022  10.16 / 10.23    -15.0 / -15.3
    DJP-SHOCK   1993-11  -0.003 [-0.016, +0.010]     62%          -0.012 / +0.007  10.29 / 10.30    -15.3 / -15.3
    DJP-CARRY   1993-11  -0.037 [-0.076, +0.001]     95%          -0.046 / -0.028  9.94 / 10.30     -14.7 / -15.3

All NOT DISTINGUISHABLE at the 0.05/4 bar. Every arm is behind; DJP leans worse.
DJP-SHOCK held DJP on 9 decisions only: it has no power. Gold stays at 40.

## Part 2 - after WTI is up 40% over 126 prints (9 episodes, 1994-2026)

Mean return %, against the asset's usual, 63 | 252 sessions:
SPY +1.5 (2.8) | +13.5 (12.1); IEF +1.3 (1.2) | +6.4 (4.9); GLD +4.2 (2.0) |
+6.1 (8.8); DJP +1.8 (0.8) | +11.6 (3.6); USO +5.0 (0.8) | +34.8 (2.9), four
episodes; XLE +1.4 (3.0) | +14.3 (11.7). DJP's year is made by 2007 (+21) and
2020 (+51), against 2011 (-12) and 2016 (-8). Most episodes are rebounds or demand, not
geopolitics. No interval was computed: too few.

The 2026 Gulf shock, closes 2026-02-27 to 2026-12-18: Brent +24%, DJP +7%,
SPY +7%, IEF -4%, copper -9%, GLD -31%. The day the 40% rule fired (2026-03-19)
Brent had already made most of its move; DJP lost 5% over the next 63 sessions.

## Part 3 - monthly correlation with SPY, 2006-05 to 2026-12

    GLD +0.09   IEF -0.07   DJP +0.43   USO +0.33   XLE +0.61

SPY's worst tenth of months: SPY -7.8%, GLD +1.8, IEF +1.0, DJP -4.6, USO -9.9,
XLE -8.5. Over the window DJP returned -0.5% a year and USO -6.6%, against +8.3%
for GLD.

## Reading

Commodities and oil move with equities more than gold does and fall when they
fall: swapping gold for them raises correlation. No 1973 or 1979 in the data.
