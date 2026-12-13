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

## Result

(Run once, below this line.)
