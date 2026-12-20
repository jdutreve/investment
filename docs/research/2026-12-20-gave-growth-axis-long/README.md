# Charles Gave's growth axis on 70 years: does it SEE growth?

Protocol: PREREGISTRATION.md. Script: `gave_long_study.py`, run once on
2026-12-20 (an earlier launch was pointed at a data folder not yet assembled
and stopped before computing anything). Figures: `results/gave_long.json`.
Data: Shiller monthly S&P (to 2023-09, then SPY), FRED WTISPLC, USREC, INDPRO,
UNRATE, TB3MS — current vintages, not in the repository.

1953-01 to 2026-11, 887 months, 11 NBER recessions. Today: STRONG.

## A. Coincident — YES

    S&P/WTI below its 7-year mean (WEAK) minus STRONG     gap      90% CI           halves (1953-89 / 1990-2026)
    share of months in recession                         +19.5pp  [+8.0, +32.5]    +24.2 / +16.4
    INDPRO y/y (STRONG minus WEAK)                       +2.6pp   [+0.9, +4.3]     +3.9 / +1.1
    unemployment change over the past 12 months          +0.53pp  [+0.09, +0.99]   +0.81 / +0.28

It does NOT ADD TO THE S&P ALONE: recession gap minus the S&P-alone signal's
−0.04 [−0.22, +0.13], halves −0.18 / +0.07.

## B. False signals — FAILS "almost none"

    signal                  WEAK spells   false   recessions seen
    S&P/WTI 7-year mean     10            4       7 / 11
    S&P/WTI 7-year median    9            2       7 / 11
    S&P/WTI 6-year mean     10            4       7 / 11
    S&P/WTI 5-year mean     15            8       7 / 11
    S&P alone, 7-year mean  12            6       3 / 11
    oil alone, 7-year mean  22           11      11 / 11

False spells (7-year mean): 2013-01..02, 2013-08, 2022-01..2023-04,
2023-08..10. Five years does give more false signals, as Gave says.

Diagnostic, not pre-registered — which recessions: missed 1953, 1957, 1960
(administered oil price: the ratio is the S&P, which boomed) and 2020 (two
months, oil collapsed); seen every one from 1970 to 2008, WEAK during 75-100% of
their months. By period: 1999-2026 recession gap +13.5pp but INDPRO gap −0.06pp
(the 2026-12-20 1999-2026 study's nil on output); 1974-1998 +36pp and +3.0pp.

## D. Allocation, monthly averages, no cost

    1953-2026                      CAGR     max drawdown   worst 12 months   in equities
    S&P when STRONG, else bills    11.06%   −26.0%         −17.1%            64%
    S&P buy and hold               11.11%   −48.9%         −40.8%           100%
    S&P above its 10-month mean    11.99%   −18.9%         −12.8%            71%

It halves the worst blunders at no cost in return; a plain trend rule does
better on all three.
