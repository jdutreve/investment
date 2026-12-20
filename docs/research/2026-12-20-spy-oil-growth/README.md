# Is SPY/WTI against its 7-year median a growth indicator?

Protocol: PREREGISTRATION.md. Script: `spy_oil_growth_study.py`, run once on
2026-12-20. Figures: `results/spy_oil_growth.json`.

1998-12 to 2026-12, 337 months; STRONG (ratio above its 7-year median) 60% of
months, 16 switches. Today STRONG since 2023-11. Median and mean agree in 95%
of months.

    STRONG minus WEAK                     gap      90% CI            halves
    INDPRO y/y now (pp)                  -0.06    [-1.91, +2.09]    +0.45 / -2.05
    INDPRO y/y 12 months later (pp)      +0.00    [-2.22, +2.08]    -0.30 / +1.39
    unemployment change, next 12m (pp)   -0.37    [-1.13, +0.41]    +0.06 / -0.49
    growth composite now                 +1.05    [-3.59, +5.82]    -1.47 / +0.73
    growth composite 12 months later     -0.16    [-5.62, +5.08]    -3.80 / +1.59

Verdict: NOT A GROWTH INDICATOR — neither coincident nor leading; no CI
excludes 0 and the halves change sign.

Controls: oil alone is coincident the wrong way for the idea (cheap oil goes
with weaker output now, -2.3pp [-4.6, -0.7], both halves: oil falls in
recessions, which lifts the ratio); SPY alone above its median is coincident
with output (+4.7pp) but foretells nothing; current INDPRO foretells nothing
12 months out either.
