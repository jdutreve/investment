# Pre-registration — Charles Gave's growth axis on 70 years: does it SEE growth?

Written 2026-12-20, before any figure below was computed.

The owner pasted Gave's own words (video transcript): "the economy is
transformed energy"; S&P 500 / WTI against its 7-year moving average says
whether we are to the right (growth) or the left (recession) of the dial; "we
predict nothing at all — it is to OBSERVE whether we are in growth or not";
5- and 6-year windows give more false signals, 7 years "almost no false signal
over the last 100 years". docs/research/2026-12-20-spy-oil-growth tested it
1999-2026 only (WTI in the database starts 1991). This tests his claim as he
states it — coincident, a 7-year MEAN, the longest history available.

Data (fetched 2026-12-20, NOT added to the database; current vintages, so
revised, not point in time — the question is what the economy WAS doing):
- S&P composite, monthly average price: Shiller (ie_data.xls) to its last
  month, then SPY's monthly mean from the database, scaled at the junction;
- WTI monthly (FRED WTISPLC, 1946-01 on). Limit: until 1973 the US oil price
  was administered (posted prices), so the ratio is then mostly the S&P alone;
- truth: NBER recession months (FRED USREC); INDPRO year-on-year (FRED, revised);
  UNRATE (FRED).

Signal, monthly: STRONG iff R = S&P / WTI is above its trailing 84-month mean
(Gave's rule); WEAK otherwise. First month 1953-01. Variant reported: 84-month
median, and 60- and 72-month means (his "more false signals").

A. Coincident. P(recession | WEAK) minus P(recession | STRONG); INDPRO y/y mean
   when STRONG minus when WEAK; UNRATE 12-month change (past 12 months) WEAK
   minus STRONG. 90% CI by moving-block bootstrap (24-month blocks, 2,000
   draws, seed 20261220); halves split at 1990-01-01.
B. False signals. A WEAK spell is CONFIRMED iff an NBER recession month lies
   within it or within 12 months on either side; otherwise it is a FALSE
   SIGNAL. A recession is SEEN iff some month from 12 months before its start
   to its end is WEAK. Counts reported, with the share of all months WEAK.
C. Controls, same measures: C1 S&P alone above its 84-month mean (does oil
   add anything?); C2 WTI below its 84-month mean (oil alone).

Verdict: A COINCIDENT GROWTH INDICATOR iff on A the recession gap is positive
and the INDPRO gap positive, both 90% CIs excluding 0, same signs on both
halves. It ADDS TO THE S&P iff, in addition, its recession gap minus C1's has a
90% CI above 0. "ALMOST NO FALSE SIGNAL" holds iff at most 1 WEAK spell in 5 is
a false signal. Otherwise each part is reported as failed.

D. Allocation ("avoid the immense blunders"), reported, no verdict beyond the
   numbers: S&P total return (price + dividend/12; after Shiller's dividends end,
   SPY's monthly change) when STRONG, 3-month T-bill (TB3MS) when WEAK, decided
   on a month's average, held the next month; against buy-and-hold and against
   S&P above its 10-month mean (a plain trend rule). CAGR, max drawdown, worst
   12 months. Same monthly averages for every arm; no cost charged.

Run once; figures to `results/`, the answer to `research_findings.FINDINGS`.
