# Commodities or oil in the tight-flat book, and what an oil shock is followed by

Written 2026-12-26 before any figure below was computed. Owner's question: do
commodities and oil lower correlation and improve a regime, given geopolitical
shocks (Hormuz)?

## Already seen
DJP in place of the old inflation book's SPY cost 1.3pp a year (I-39); DJP 10 in
the bond book is not distinguishable (2026-10-17). Oil shocks do not foretell
falls of SPY (2026-12-19). Never measured: part of the GOLD of SPY 60 / GLD 40.

## Part 1 - the sleeve
STACK against the stack whose tight-flat book is SPY 60 / GLD 30 / X 10:
- DJP (primary), USO (crude futures fund), XLE (US energy equities);
- DJP-SHOCK: DJP 10 only on decisions when WTI spot (DCOILWTICO, as knowable) is
  up 40% or more over its last 126 prints, else GLD 40.
X is trend-checked as GLD is (previous close against its own 150/300 averages).
All other books, dates, 23 bps and NAV engine are production's. Each arm runs
from the first decision where X's averages are warm (before: equals the stack).
USO and XLE: Yahoo adjusted closes, read for this study only, never stored.

Paired moving-block bootstrap (63 days, 2,000 draws, fixed seed) on Sortino. X is
BETTER iff delta > 0 with at most 0.05/4 = 1.25% of draws at or below zero and
delta > 0 on both halves of its window; WORSE symmetrically; else NOT
DISTINGUISHABLE, and simplicity keeps two sleeves.

## Part 2 - after an oil shock (descriptive, no verdict on a rule)
Episode = first day WTI is up 40% over 126 prints, with none in the previous 252
sessions. Return of SPY, IEF, GLD, DJP, USO, XLE over the next 63 and 252
sessions, against the same asset's usual return. Episodes are few: the list is
printed whole.

## Part 3 - correlation (descriptive)
Correlation of monthly returns with SPY, for GLD, DJP, USO, XLE: whole common
window, and SPY's worst tenth of months.

## Limits
DJP before 2006 is a proxy. USO starts 2006, XLE 1998. No 1973 or 1979 shock.
No rule changes here: a book revision is the owner's signature.
- ^BCOM, DJP's proxy before 2006-06, leaves out the interest on the collateral.
  Sensitivity, outside the verdict: DJP-CARRY adds the T-bill return before then.
