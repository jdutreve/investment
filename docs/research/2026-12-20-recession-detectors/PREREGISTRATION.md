# Pre-registration — which market or labour reading SEES a US recession first?

Written 2026-12-20, before any figure below was computed.

The owner asked what to compare with to observe recessions, after the S&P
against its 7-year median turned out to cross late or never
(docs/research/2026-12-20-gave-growth-axis-long). Each reading below is dated
the month its value became KNOWABLE, so "lag" is what a reader would have seen.

Truth: NBER recession months (FRED USREC); a recession's START is its first
month. Window: 1960-01 to the last USREC month (1967-03 for claims).

Detectors (fetched from FRED 2026-12-20, not added to the database):
- D1 SAHM: FRED SAHMREALTIME (Sahm rule computed on the unemployment rate as
  first published) at or above 0.50. Known the month after its data month.
- D2 CLAIMS: initial jobless claims (ICSA, weekly), 4-week average 20% or more
  above its lowest 4-week average of the previous 52 weeks. Known 5 days after
  the week ends; a month is flagged if any week known in it is.
- D3 CREDIT: Moody's Baa yield minus the 10-year Treasury (BAA - GS10, monthly
  averages), 3-month average 0.50 point or more above its lowest 3-month average
  of the previous 12 months. Known the month after.
- D4 CURVE: 10-year minus 3-month bill (GS10 - TB3MS) below 0. Known the month
  after. A LEADING reading, judged on its own window (below).
- C  S&P below its 84-month median (monthly average; Shiller then SPY). Known
  the month after.
- Reference, not a detector: the NBER's announcement of each peak since it
  started announcing (1980-06, 1982-01, 1991-04, 2001-11, 2008-12, 2020-06).

Measures per coincident detector (D1, D2, D3, C):
- LAG for each recession: first month the flag is known, from 12 months before
  the start to the recession's end, minus the start month (negative = ahead);
  MISSED if none.
- FALSE SPELL: a flagged spell with no recession month within 12 months of it.
For D4: a spell of inversion is CONFIRMED iff a recession starts within 24
months after its first month; LEAD = start minus the first inverted month known.

Verdict: the best detector is the one with the lowest MEDIAN LAG among those
that miss no recession of their window and have at most 1 false spell in 5;
if none qualifies, NONE QUALIFIES and the table is the answer. D4 is reported
apart (it announces, it does not observe).

Run once; figures to `results/`, the answer to `research_findings.FINDINGS`.
