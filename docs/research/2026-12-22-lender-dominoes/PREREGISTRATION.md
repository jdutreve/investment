# Pre-registration — does a fall of the lenders announce the next domino?

Written 2026-12-22, before any figure below was computed. Only the first trading
day of each price series was looked at (to fix the window).

The owner fears a cascade from the AI borrowers to their lenders, then to the
banks, the credit market and the economy (as in 2007-2009), and asked how to buy
protection (puts) on the next domino while it is still calm. The question: when
one domino falls, how often, and how fast, does the next one fall — more often
than on any day picked at random?

## The dominoes, upstream to downstream

- **L — non-bank lenders**: an equal-weight basket, rebalanced daily, of ARCC,
  MAIN, BX, KKR, APO, ARES and OWL, each joining on its second trading day.
  Price = split-adjusted close WITHOUT dividends (what a put is written on).
  Yahoo, fetched 2026-12-22.
- **B — banks**: KBE, same price convention.
- **C — credit market**: BAA10Y from the agent's database (`ts` = the day it was
  knowable). Fallen when its 63-day average is 0.50 point or more above the
  lowest 63-day average of the previous 252 days (the daily form of the credit
  rule measured in docs/research/2026-12-20-recession-detectors).
- **E — economy**: FRED SAHMREALTIME at or above 0.50, knowable on the first day
  of the month after its data month.

## When a price domino (L, B) is fallen

Its close is 20% or more below its highest close of the previous 252 trading
days AND below both its 150- and 300-day simple moving averages (the stack's
trend lines).

A FALL is the first day a domino is fallen after at least 182 calendar days
without being fallen (one fall per episode, not one per wobble).

## Measures, for each upstream fall

- FOLLOWED: the downstream domino falls (first fallen day) within 365 calendar
  days after; LAG = days to that day.
- ALREADY: the downstream domino was fallen on some day of the 182 days before
  (it fell first). Counted apart, excluded from the hit rate.
- NOT FOLLOWED otherwise. A fall less than 365 days before the data end is OPEN.
- BASE RATE (the null): over every day of the window with 365 days observable
  after it and the downstream domino not fallen in the 182 days before, the
  share followed by a downstream fallen day within 365 days.
- p: exact binomial tail of the hits given the base rate (treats falls as
  independent; with few falls, a rough guide).
- PUT PAYOFF: for B (KBE) and HYG (credit, from 2007-04), the lowest close of
  the 365 days after the upstream fall, relative to that day's close; median
  over falls, against the same statistic over all days of the window.

## Links and verdict

Primary (the chain): L→B, B→C, C→E. Secondary, reported only: L→C, L→E, B→E,
and, on a longer window from 2000 with XLF as the bank domino, XLF→C, XLF→E.

A link is USABLE as a trigger iff it has at least 3 decided upstream falls, a
hit rate of 50% or more and at least twice its base rate, and p ≤ 0.05.
Otherwise NOT ESTABLISHED. Three primary links are tested: a single p near 0.05
on one of them is weak evidence.

The current state (which domino is fallen on the last day of data) is reported.

Window: from the first day a domino's rule can be computed (300 trading days of
history) to 2026-12-22.

Run once; figures to `results/`, the answer to `research_findings.FINDINGS`.
