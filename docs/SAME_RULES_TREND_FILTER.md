# The same trend filter for every portfolio

Owner, 2026-12-13: "my intuition is to have the same rules, for a fairer
competition". Only `ms-stack` and `ms-trend-baseline` carry the trend filter
(each sleeve against its 150- and 300-day averages, one vote per line, the
weight moved to IEF, or to cash when IEF is itself below both). Every other
ranked portfolio holds its weights through every fall. The two filtered
portfolios lead the ranking, and the attribution says most of their lead is
the filter, not the credit signal (full history: +0.1 point of CAGR for the
signal over the filtered SPY 60 / GLD 40).

The question: what does the same filter do to each static portfolio?

The protocol below was written and committed BEFORE any figure was computed,
and the study runs once. Research only: the live database is read.

## Protocol (committed 2026-12-13, before the run)

**Arms.** For each static portfolio of the ranking (`spy-USD`,
`all-weather-USD`, `permanent-balanced`, `barbell-defensive`,
`4s-balanced-defender`, `momentum-macro-rotation`):

- **raw**: its fixed weights, rebalanced monthly;
- **filtered**: the same weights read through the stack's overlay applied to
  EVERY sleeve it holds except cash — each sleeve's share out is one vote per
  `MA_WINDOWS` line its previous close sits below; the weight out goes to
  IEF, or to cash when IEF is below both lines; a portfolio that holds IEF has
  that weight tested too.

Both arms through production's pieces: `replay.shadow_book_nav` (monthly
rebalance, 23 bps per order, cash at the bill rate), the monthly decision
clock (`replay.decision_dates`), the one-session fill
(`replay.executed_targets`), `trend_read` for the votes, and moving averages
built as `load_series` builds them (on each series' own index, shifted one
session). Window: from the first month every sleeve and IEF has 300 sessions
of prices, to the latest close.

**Guard.** On SPY 60 / GLD 40, the filtered arm must reproduce
`run_trend_baseline`'s NAV on the same window, or the run stops.

**Reported per portfolio and arm.** Over the whole window: CAGR, Sortino,
Calmar, maximum drawdown. Over the last 756 sessions (the ranking's window):
Sortino and Calmar. And the ranking those 756-session figures would give,
raw and filtered, beside the two stack arms.

**Reading, fixed here.** The filter **helps** a portfolio if its whole-window
Sortino rises AND its maximum drawdown is shallower; **hurts** it if both
move the other way; **mixed** otherwise.

**Consequence.** The owner decides the scope with these figures in hand: the
filter on every ranked portfolio, or on the strategy portfolios with the two
yardsticks (`spy-USD`, `all-weather-USD`) left as the cost of doing nothing.

## Known limitations

- One history, 1991-2026 at best, with one great bear market per decade; the
  filter's value is concentrated in 2000-02, 2008 and 2022.
- `momentum-macro-rotation` is ranked on its fixed weights already, not on a
  rotation, so its arms say nothing about momentum.
- A filter applied to TLT, SHY and DJP has never been measured here; the
  stack's filter was tuned on SPY, GLD, IWN, VCIT and IEF.

## Result (run once, 2026-12-13)

**One deviation.** The first run crashed in its last step, reading the two
stack arms' stored NAV from a column that does not exist (`date` for `ts`);
everything before it is deterministic and was recomputed unchanged (commit
of the fix after 709283f). The guard passed: on SPY 60 / GLD 40 the widened
overlay reproduces `run_trend_baseline` exactly (gap 0.0).

Window 1993-01 to 2026-12-11 for every portfolio (VCIT and IWN's splices set
the floor). Turnover is the filtered arm's, summed over the window.

| portfolio | arm | CAGR | Sortino | Calmar | max DD | Sortino 3y | Calmar 3y | reading |
|---|---|---|---|---|---|---|---|---|
| spy-USD | raw | 10.5% | 0.71 | 0.19 | -55.2% | 1.15 | 0.90 | |
| | filtered | 10.9% | 0.95 | 0.49 | -22.3% | 1.07 | 1.05 | helps |
| all-weather-USD | raw | 7.1% | 0.87 | 0.29 | -24.7% | 0.63 | 1.18 | |
| | filtered | 6.8% | 0.90 | 0.49 | -13.8% | 0.11 | 0.61 | helps |
| permanent-balanced | raw | 6.8% | 0.90 | 0.39 | -17.5% | 1.05 | 1.10 | |
| | filtered | 6.6% | 1.00 | 0.68 | -9.8% | 1.03 | 1.22 | helps |
| barbell-defensive | raw | 4.4% | 0.94 | 0.51 | -8.7% | 0.68 | 2.69 | |
| | filtered | 4.3% | 0.98 | 0.78 | -5.5% | 0.43 | 2.69 | helps |
| 4s-balanced-defender | raw | 7.0% | 0.89 | 0.32 | -21.7% | 0.82 | 1.35 | |
| | filtered | 6.7% | 0.94 | 0.58 | -11.7% | 0.41 | 1.10 | helps |
| momentum-macro-rotation | raw | 7.7% | 0.87 | 0.30 | -25.7% | 1.10 | 1.32 | |
| | filtered | 7.6% | 1.03 | 0.67 | -11.3% | 0.81 | 1.26 | helps |
| ms-stack (stored, from 1993-11) | | 10.3% | 1.13 | 0.68 | -15.3% | 1.63 | 1.83 | |
| ms-trend-baseline (stored, from 1993-11) | | 10.2% | 1.10 | 0.67 | -15.3% | 1.67 | 1.55 | |

**Reading, by the rule fixed in advance: the filter helps all six.** Over 33
years it raises every Sortino and roughly halves every maximum drawdown, for
0 to 0.4 point of CAGR; on SPY it adds 0.4 point and cuts the drawdown from
-55% to -22%.

- **The last three years say the opposite** for five of six: the 2025-26
  dips crossed the lines and recovered, and the filter sold low and bought
  back higher (all-weather's 3-year Sortino 0.63 → 0.11). That is the
  insurance premium the overlay's own finding describes, paid in a quiet
  stretch; it is the window the ranking reads.
- **Under the same rules the two stack arms still lead**: whole-window
  Sortino 1.13 and 1.10 against 1.03 for the best filtered static portfolio,
  and 1.63/1.67 against 1.07 on the ranking's three years. Their lead is not
  only the filter: the book matters too (SPY 60 / GLD 40 filtered beats every
  filtered static book).

**Consequence:** the owner decides the scope with these figures.

## Applied (owner, 2026-12-13 — ADR-018)

"Do it for the six, but add another SPY without filter as the market's
benchmark", then "add IUSQ.DE, as for SPY (filtered and raw)". In production
(`mechanical/trend_filter.py`, `seed_data.TREND_FILTERED_PORTFOLIOS`):

- `all-weather-USD`, `permanent-balanced`, `barbell-defensive`, `4s-balanced`
  and `momentum-macro-rotation` run the filter in place;
- SPY is ranked twice: `spy-USD` raw (the market's yardstick) and
  `spy-filtered`;
- MSCI ACWI, the index of the owner's PER fund, is ranked twice through
  IUSQ.DE valued in dollars (`ratios.load_price_usd`, DEXUSEU): `iusq-USD` raw
  and `iusq-filtered`.

The production code reproduces this study's filtered Sortino for all six to
four decimals on the live data. The ACWI pair, 2011-2026 in dollars:

| | from | CAGR | Sortino | max DD |
|---|---|---|---|---|
| iusq-USD (raw) | 2011-10 | 9.3% | 0.71 | -33.0% |
| iusq-filtered | 2012-12 | 9.7% | 0.88 | -15.7% |
