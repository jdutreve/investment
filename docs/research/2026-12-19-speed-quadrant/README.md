# A quadrant read on the economy's speed, against the stack

Protocol: PREREGISTRATION.md. Script: `speed_quadrant_study.py`, run once on
2026-12-19. Figures: `results/speed_quadrant.json`. Same asset map for every
dial (Charles Gave's, fixed the same day), same fill, 23 bps.

    dial (quadrant read on)     window      CAGR    Sortino   maxDD    same label 12m on
    SPEED (growth & CPI level)  1993-2026   7.14%   0.721     -18.7%   35%
    ACCELERATION (detector)     1993-2026   6.51%   0.728     -19.5%   25% (42% uncertain)
    MARKET (newsletter dial)    1999-2026   9.31%   1.019     -22.6%   70%
    ms-stack                    1993-2026  10.32%   1.126     -15.3%
    ms-trend-baseline           1993-2026  10.19%   1.097     -15.3%

Sortino minus the stack: SPEED −0.404 [90%: −0.731, +0.008], halves −0.67 /
−0.16 — NOT DISTINGUISHABLE by the pre-registered rule, at its edge; against
ms-trend-baseline −0.376 [−0.645, −0.059], both halves negative — LOSES TO.
ACCELERATION: −0.398 [−0.758, +0.015] against the stack; loses to the baseline.
SPEED against ACCELERATION: −0.013 [−0.319, +0.335] — the same.

Reading: the speed quadrant is never uncertain and reads today what the
newsletter reads (overheating: growth composite above 100, CPI 3.7%), but
allocating on it, by speed or by acceleration, earns about 3 points a year less
than the stack for a deeper drawdown. A clearer label is not a better signal.
