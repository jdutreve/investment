# The Fed's policy rate: the median of the effective rate, or the target itself

Owner, 2026-12-13, on the Worker's process proposal of the same day. On
2026-12-09 the FOMC raised its target range by 0.25 point. On 2026-12-13 the
effective rate DFF read 4.14% and `fed_funds_policy` still read 3.88% with a
speed of zero. `fed_funds_policy` is the median of the last 20 DFF prints
(`backtests.fed_funds_policy`, docs/FED_CUTS_AND_EQUITIES.md). A median of 20
moves only once more than half its window sits on the new level, so a decision
reaches it about ten prints late, on top of DFF's own dating lag.

FRED publishes the target itself: `DFEDTAR` (a single rate, 1982-09-27 to
2008-12-15) and the range's bounds `DFEDTARL`/`DFEDTARU` (from 2008-12-16).
Measured on 2026-12-13 against first-release vintages, 377 observations of the
past year: the upper bound is published at a lag of min -1, median 0, p95 0,
max 2 days. It has no spikes: it moves only when the FOMC decides.

The candidate: **the target series**, `DFEDTAR` until 2008-12-15, the midpoint
of the range after, each observation dated two days after its reference date
(the p95 plus two days, the rule `DCOILWTICO`'s lag follows).

The protocol below was written and committed BEFORE any figure was computed,
and the study runs once. Research only: the live database is read; the
candidate is written into a COPY of it.

## Protocol (committed 2026-12-13, before the run)

**M1, timing.** For every change of the target from 1991 to 2026, the number
of days from the date the change is knowable (the target's dating) to the first
date the stored `fed_funds_policy` level has covered at least half of the
change. Reported: count, median, p90, max.

**M2, records.** On the copy, `fed_funds_policy` is replaced by the target
series, through production's own derivative code
(`derivatives.compute_derivatives`, `derivative_lookback_short`). On the
current database and on the copy, the October bench (tested equal to
production) measures:

- every corpus invariant whose condition reads `fed_funds` (one at the time of
  writing: `01M9Q480W5XM4C70NAW9TYJY44`, "policy rate pushed higher → bonds
  fall");
- the four hypotheses of docs/FED_CUTS_AND_EQUITIES.md (H0 the guard, H1 the
  Fed cut within the month with growth rising, H2 the bill market falling with
  growth rising and no cut, H3 the Fed cut within the month).

Reported for each: decided moments, confirmations, rate, null, status.

**Guard.** On the current database the bench must reproduce each invariant's
stored record and H0's 46/69, or the run stops.

**Reading, fixed here.**

- The target is **faster** if M1's median falls by at least 5 days.
- It **changes a record** if any status in M2 changes.

**Consequence, fixed here.** If the target is faster, it replaces the median
in production whatever M2 says: `fed_funds_policy` is what the Worker reads
as the policy rate today, and a decision shown ten days late is a wrong
present. The production re-measure then rewrites the records M2 previewed.
If it is not faster and changes no record, the proposal is refused with these
figures.

## Known limitations

- Before February 1994 the FOMC did not announce its target; the market
  inferred each change from the Desk's operations, usually within a day or
  two. `DFEDTAR` before 1994 is the Fed's later record of those targets, so
  1991-1993 dates a change a day or so earlier than anyone could be sure of it.
- Cutting and hiking cycles are few; M2 reads the same handful of episodes
  with a different clock, and a status change on a record of about twenty
  moments can be one moment moving across a bar.

## Result

(Run once, below this line.)
