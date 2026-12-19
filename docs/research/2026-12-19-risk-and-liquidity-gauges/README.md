# Risk gauges and liquidity gauges, against what follows

Protocol: PREREGISTRATION.md. Script: `gauges_study.py`, run once on
2026-12-19 on a copy of the database. Figures: `results/gauges.json`. Weekly
samples, point in time; CRASH = SPY 10% below the week's close within 63
sessions, BEAR = 20% within 252, RISK-ON = SPY minus IEF over 60 sessions.

## Risk gauges (primary: CRASH; usual rate about 14%)

    gauge                     ON      usual  x usual  ON-OFF 90% CI      halves        verdict
    A trend breadth >= 0.5    27.4%   14.5%  1.9x     [+0.027, +0.278]   +0.22 +0.15   HOLDS (not at 99%)
    B oil shock (Gave rules)  17.5%   13.6%  1.3x     [-0.031, +0.139]   +0.05 +0.05   does not hold
    C contagion >= 4 of 5     23.2%   16.3%  1.4x     [-0.038, +0.226]   +0.10 +0.06   does not hold

Trend breadth says the next quarter is rougher (1.9x the usual chance of a 10%
fall) but NOT that a bear market follows: BEAR 13.8% ON against 15.1% usual.
It reads the turbulence already under way; it does not foretell a bear.
Contagion at 3 of 5 (the newsletter's "élevé"): 23.2% against 16.3%,
descriptive.

## Liquidity gauges (primary: RISK-ON, SPY minus IEF over 60 sessions)

    gauge                          ON - OFF   90% CI              halves           coincident
    L1 global liquidity rising     -1.22pp    [-3.28, +0.41]      -3.74  -0.17     -1.63pp
    L2 net liquidity rising        -0.97pp    [-3.68, +0.85]      -3.42  +0.29     +0.04pp
    L3 Fed balance sheet rising    -2.01pp    [-4.81, -0.02]      -3.81  -0.91     -0.14pp
    L4 M2 growth rising            +0.46pp    [-1.28, +2.41]      +1.15  -0.20     +1.37pp
    L5 credit growth rising        +0.29pp    [-1.41, +1.95]      +1.15  -0.85     -0.48pp
    L6 dollar below 200 sessions   +1.54pp    [-0.09, +3.37]      +1.34  +2.16     +0.95pp
    L7 real yield falling          -0.64pp    [-2.12, +0.74]      -0.67  -0.46     -4.22pp

None holds. The Fed's balance sheet rising goes with WORSE equities against
bonds (the Fed buys in a crisis: it answers falls, it does not cause rises). A
falling real yield goes with a HIGHER crash rate (CRASH 16.8% vs 13.4%): real
yields fall when money flees to bonds. The closest is a weak dollar (+1.5pp per
quarter for equities over bonds, positive on both halves, CI just touching 0).
The coincident column answers "drives": over the same 13 weeks, a rising
liquidity gauge does not even go with equities beating bonds.

Reading on 2026-12-11: trend breadth ON (0.88 of the sleeves redirected), oil
shock ON, contagion 3 of 5.
