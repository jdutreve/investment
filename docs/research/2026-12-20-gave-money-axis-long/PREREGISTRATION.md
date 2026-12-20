# Pre-registration — Charles Gave's money axis (gold against bonds) since 1975

Written 2026-12-20, before any figure below was computed.

Gave (video transcript pasted by the owner): gold against long government bonds,
against its 7-year moving average, tells an inflationary period ("printed
money") from a period of trust in money; 1980 to about 2020 was trust, the 1970s
and now gold. Companion of docs/research/2026-12-20-gave-growth-axis-long, same
method.

Data (current vintages, not added to the database):
- bonds: a 10-year constant-maturity Treasury total return index built from
  FRED GS10 (monthly: last month's yield as coupon, repriced at this month's
  yield with 10 years less a month to run);
- gold: GLD's monthly mean from the database (LBMA gold before the ETF, 1968 on);
- truth: CPI year-on-year (FRED CPIAUCSL); 3-month bill (TB3MS).

Signal, monthly: PRINTED iff bonds / gold is below its trailing 84-month mean
(gold has beaten bonds over 7 years); SOLID otherwise. First month 1975-01.
Halves split at 2000-01-01.

A. Coincident. CPI y/y PRINTED minus SOLID; CPI y/y change over the past 12
   months PRINTED minus SOLID; real bill rate (TB3MS minus CPI y/y) SOLID minus
   PRINTED. 90% CI by moving-block bootstrap (24-month blocks, 2,000 draws, seed
   20261220).
B. False signals. High-inflation months: CPI y/y above 4%. A PRINTED spell is
   CONFIRMED iff a high-inflation month lies within it or within 12 months on
   either side; otherwise FALSE. A high-inflation episode is SEEN iff some month
   from 12 months before its start to its end is PRINTED.
C. Control: gold alone above its 84-month mean (do bonds add anything?).

Verdict: A COINCIDENT INFLATION INDICATOR iff the CPI y/y gap is positive with
a 90% CI excluding 0 and positive on both halves. It ADDS TO GOLD iff its CPI
gap minus gold alone's has a 90% CI above 0. "ALMOST NO FALSE SIGNAL" iff at
most 1 PRINTED spell in 5 is false.

D. Allocation, reported, no verdict: Gave's dial with the assets of the
   transcript, one per quadrant, using the growth axis of the companion study
   (S&P / WTI against its 84-month mean): growth + solid -> S&P; growth +
   printed -> gold; recession + printed -> cash (3-month bills: the project is
   USD, not his Swiss franc); recession + solid -> 10-year bonds. Decided on a
   month's average, held the next month, no cost, 1975-01 to the last month.
   Against: equal weight of the four, rebalanced monthly; 60/40 S&P/bonds;
   S&P held. CAGR, max drawdown, worst 12 months.

Run once; figures to `results/`, the answer to `research_findings.FINDINGS`.
