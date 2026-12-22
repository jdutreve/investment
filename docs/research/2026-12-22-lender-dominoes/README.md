# Does a fall of the lenders announce the next domino?

Protocol: PREREGISTRATION.md. Script: `lender_dominoes_study.py`, run once on
2026-12-22. Figures: `results/lender_dominoes.json`. Dominoes: L = non-bank
lenders (equal-weight ARCC, MAIN, BX, KKR, APO, ARES, OWL), B = banks (KBE),
C = credit (BAA10Y 63-day average 0.50 point above its 12-month low),
E = economy (Sahm ≥ 0.50). A domino FALLS when its price is 20% below its
252-day high and below its 150- and 300-day averages (C, E: their own rule),
after 182 days without. Hit = the next domino falls within 365 days.

    link          window       decided  followed  hit    base   p       median lag  verdict
    L -> B        2007-2026    6        5         0.83   0.61   0.25    50 d        not established
    B -> C        2007-2026    7        5         0.71   0.38   0.074   66 d        not established
    C -> E        1993-2026    7        2         0.29   0.16   0.30    89 d        not established
    secondary, reported only:
    L -> C        2006-2026    8        6         0.75   0.35   0.026   97 d        usable*
    L -> E        2006-2026    7        2         0.29   0.20   0.42    182 d       not established
    B -> E        2007-2026    6        2         0.33   0.22   0.38    119 d       not established
    XLF -> C      2000-2026    8        7         0.88   0.32   0.0019  64 d        usable*
    XLF -> E      2000-2026    8        3         0.38   0.21   0.23    101 d       not established

\* secondary links, eight links examined in all; XLF -> C alone survives a
Bonferroni bar (0.05 / 8). The falls are not independent of each other: one
risk-off episode moves bank prices and the Baa spread within weeks.

Put payoff, median lowest close of the 365 days after the upstream fall,
against any day: KBE after L falls -16.6% (any day -13.3%); HYG after B falls
-7.6% (any day -5.4%), after L falls -8.7%. HYG fell more than 20% after a fall
only in 2007-08 (-35%) and 2020 (-20%).

Verdict: no link of the chain qualifies. Lenders, banks and credit fall
together, usually within two to three months of each other, and the credit
spread follows a bank fall far more often than chance (5 of 7; XLF 7 of 8) — but
the cascade stopped before the economy in most episodes (credit -> Sahm 2 of 7:
2008, 2020), and the credit market's further fall was small except in those
two. A domino is a description of a risk-off, not a forecast of a 2008.

State on 2026-12-22: L fallen (since 2025-03, 24% below its 252-day high),
B fallen since 2026-12-14 (KBE 21% below), XLF, C and E not fallen.
