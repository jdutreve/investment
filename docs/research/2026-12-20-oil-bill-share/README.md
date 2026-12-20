# Does the US oil bill, as a share of GDP, foretell growth?

Protocol: PREREGISTRATION.md. Script: `oil_bill_study.py`, run once on
2026-12-20 (a first launch crashed on a pandas dtype before computing any
figure). Figures: `results/oil_bill.json`.

Share (WTI x 20 mb/d / nominal GDP), 1993-2026: median 2.1%, peak 7.1% in
2008-07, today 1.9%.

    flagged minus not flagged         episodes   INDPRO y/y 12m later      unemployment change 12m    verdict
                                      (halves)   gap [90% CI] halves       gap [90% CI] halves
    H1 share above 5%                 3 / 0      -9.7 [-14.3, +2.0] -10/–   +2.5 [-0.6, +3.8] +2.4/–   NOT ESTABLISHED
    H2 share up 1 pt of GDP in 12m    7 / 3      -2.5 [-6.7, +2.1] -4/+2    +0.6 [-0.7, +1.7] +1.0/-0.9 NOT AN INDICATOR
    H3 share at its 36-month high     14 / 7     -2.6 [-6.0, +0.5] -3.8/-0.1 +0.6 [-0.3, +1.5] +0.8/-0.2 NOT AN INDICATOR
    C2 WTI above its 7-year median    4 / 7      +0.3 [-1.7, +2.4]          +0.1 [-0.9, +0.9]

H1 has the expected sign and a large gap, but it is 10 months (2008, 2011-12)
and never flagged after 2013: it cannot be confirmed. H3 points the expected way
(growth composite 12 months later -7.9 [-16.4, -0.3], both halves) but misses
the pre-registered pair. Coincidentally, a high or rising bill goes with
STRONGER output now (H3 +2.4pp [+1.1, +3.8], both halves): demand lifts oil.
