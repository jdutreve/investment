# Which reading SEES a US recession first?

Protocol: PREREGISTRATION.md. Script: `recession_detectors_study.py`, run once
on 2026-12-20. Figures: `results/recession_detectors.json`. 1960-2026, 9 NBER
recessions (8 for claims, from 1968). Lag = months from the recession's first
month to the first month the flag was knowable; negative = ahead.

    recession   Sahm   claims   credit   S&P < 7y median   NBER announced
    1960-05      -4      –        +3        missed            –
    1970-01      -2      0        +8        +2                –
    1973-12      +4      0        +1        +1                –
    1980-02      +3     -10        0       -11               +4
    1981-08     -12*    -12*     -12*       missed            +5
    1990-08      +4     -10       -7        missed            +8
    2001-04      +3      -5      -10        missed            +7
    2008-01      +4      +3        0       +10               +11
    2020-03    missed†   0       -12*       missed            +3
    median lag    3     -2.5       0        1.5               6
    false spells 2/14   6/16     7/22      6/12

\* still on from the 1980 recession or an earlier spell, not a warning.
† the recession lasted two months (2020-03..04); Sahm fired in 2020-05, one
month after its end, which the protocol counts as missed.

Verdict: NONE QUALIFIES (no detector both misses nothing and has at most 1
false spell in 5). Closest: Sahm, 3 months after the start, 3 months before
the NBER's median announcement, false in 1976 and 2024 only; its one miss is the
two-month 2020 recession. Claims and credit see every recession, often ahead,
but cry wolf a third of the time. The S&P against its 7-year median misses 5
of 9.

Curve (10-year minus 3-month bill below 0, leading): 7 of 9 recessions
preceded within 24 months (not 1960, nor 1990 on monthly averages), lead 1-16
months; 4 of 13 inversion spells false (1966-67, 1974 and 2020-03 inside a
recession, 2022-12..2024-12).
