import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { get, type RankingPayload, type Row } from "../api";
import { ErrorState } from "../components/States";
import { allocation, num, pct, signClass } from "../format";

/*
 * THE STORED ORDER IS THE ORDER OF RECORD. The ranking job wrote `rank`
 * (`mechanical/snapshots.py`) under a rule that is not a plain sort — Sortino
 * ties are GROUPED, not compared pairwise, because a pairwise "within 0.02" test
 * is not transitive and admits no consistent order. Re-deriving that here would
 * be a second implementation of a subtle rule; sorting by a column is offered as
 * a VIEW, and the rank column always shows what the agent decided.
 *
 * THE PORTFOLIO COLUMN SAYS WHAT EACH ROW HOLDS (owner, 2026-11-29): the
 * allocation stored with the snapshot, so a past date shows what was held then.
 * A trend-filtered row shows its BASE book and what the filter held (owner,
 * 2026-12-13: "show the base and the filter for each portfolio"; ADR-018).
 * A record under 36 months is ranked after the others
 * (`snapshots.COMPARABLE_OBS`), which the note under the table says. The one
 * badge is `breach`: the row breaches the user drawdown rule and keeps its rank.
 *
 * THE PERIOD-MATCHED RETURN IS 3y, NOT 1y — owner correction, 2026-08-15: "the return's
 * horizon must match the risk's". Sortino/Sharpe/Calmar/Max DD
 * are computed on the pinned 756-TRADING-DAY rolling window (CLAUDE.md
 * "Mechanical calculations"), which is exactly 3 calendar years (756 / 252).
 * Putting `return_1y` in the same row made `ms-stack` read as the worst
 * performer on the table — a single noisy year beside three-year risk figures
 * — when its 3y figure and its Sortino agree with each other. `return_1y`,
 * `return_6m` and `return_3m` (the last two: owner, 2026-11-29) stay muted, as
 * the recency signals they actually are rather than period-matched ranking
 * dimensions — but sortable like every other column
 * (owner, 2026-08-18), because "muted" is a READING hint, not a permission.
 *
 * ONE ARRAY DRIVES BOTH THE HEADER ROW AND THE BODY ROW, deliberately, after
 * this table's header/body markup drifted out of sync three times in one
 * afternoon (CAGR passing Recommendation, Volatility passing NAV, 1y return
 * passing everything) — CLAUDE.md "WHEN A SECOND ONE ARRIVES, FIND WHAT NAMED
 * THE FIRST" applies to a column list, not just a constant. `#` (rank) stays
 * OUTSIDE this array: its click resets to the STORED order rather than
 * sorting client-side, a different action from every other header here.
 */

type SortKey =
  | "rank"
  | "portfolio_id"
  | "return_3y"
  | "return_1y"
  | "return_6m"
  | "return_3m"
  | "cagr"
  | "sortino_rolling"
  | "sharpe_rolling"
  | "calmar_rolling"
  | "max_drawdown"
  | "volatility";

interface Column {
  key: SortKey;
  label: string;
  title?: string;
  numeric?: boolean; // default true — right-aligned; Portfolio is the one exception
  muted?: boolean; // dims the header + cell — recency/secondary reading, not a permission
  signed?: boolean; // color the cell by sign (return/drawdown columns)
  render: (row: Row) => ReactNode;
}

const COLUMNS: Column[] = [
  {
    key: "portfolio_id",
    label: "Portfolio",
    numeric: false,
    render: (row) => (
      <>
        <Link to={`/portfolio/${String(row.portfolio_id)}`}>{String(row.portfolio_id)}</Link>
        {row.breaches_drawdown_rule ? (
          <span className="badge excluded" title="breaches the user drawdown rule">
            breach
          </span>
        ) : null}
        {row.base_allocation ? (
          <>
            <span className="cell-sub">base {allocation(row.base_allocation)}</span>
            {allocation(row.allocation) === allocation(row.base_allocation) ? (
              <span className="cell-sub">filter: nothing moved, holds its base</span>
            ) : (
              <span className="cell-sub filter-active">
                filter active → holds {allocation(row.allocation)}
              </span>
            )}
          </>
        ) : (
          <span className="cell-sub">{allocation(row.allocation)}</span>
        )}
      </>
    ),
  },
  {
    key: "return_3y",
    label: "3y return",
    signed: true,
    render: (row) => pct(row.return_3y),
  },
  {
    key: "return_1y",
    label: "1y return",
    muted: true,
    title: "Recency only — a single noisy year, not the same period as the 3y/756-day columns",
    render: (row) => pct(row.return_1y),
  },
  {
    key: "return_6m",
    label: "6m return",
    muted: true,
    title: "Recency only — cumulative over 6 months, not annualized",
    render: (row) => pct(row.return_6m),
  },
  {
    key: "return_3m",
    label: "3m return",
    muted: true,
    title: "Recency only — cumulative over 3 months, not annualized",
    render: (row) => pct(row.return_3m),
  },
  {
    key: "cagr",
    label: "CAGR",
    signed: true,
    title: "Since-inception (NAV_end/NAV_start)^(252/n) - 1, not the 756-day window",
    render: (row) => pct(row.cagr),
  },
  {
    key: "sortino_rolling",
    label: "Sortino",
    render: (row) => num(row.sortino_rolling),
  },
  {
    key: "sharpe_rolling",
    label: "Sharpe",
    render: (row) => num(row.sharpe_rolling),
  },
  {
    key: "calmar_rolling",
    label: "Calmar",
    render: (row) => num(row.calmar_rolling),
  },
  {
    key: "max_drawdown",
    label: "Max DD",
    signed: true,
    render: (row) => pct(row.max_drawdown),
  },
  {
    key: "volatility",
    label: "Volatility",
    title: "std(daily return) x sqrt(252) over the pinned 756-day window",
    render: (row) => pct(row.volatility, false),
  },
];

export function Ranking() {
  const [snapshotDate, setSnapshotDate] = useState<string | null>(null);
  const [sort, setSort] = useState<SortKey>("rank");
  const { data, error, isPending, isFetching } = useQuery({
    queryKey: ["ranking", snapshotDate],
    queryFn: () =>
      get<RankingPayload>(`/api/ranking${snapshotDate ? `?date=${snapshotDate}` : ""}`),
  });

  if (error) return <ErrorState error={error} />;
  if (isPending) return <div className="empty">Loading…</div>;

  const rows = [...data.rows];
  if (sort !== "rank") {
    if (sort === "portfolio_id") {
      rows.sort((a, b) => String(a.portfolio_id).localeCompare(String(b.portfolio_id)));
    } else {
      // A missing indicator sorts LAST in either direction rather than as a zero:
      // an unmeasured Sortino is not the worst one.
      rows.sort((a, b) => {
        const av = a[sort];
        const bv = b[sort];
        if (typeof av !== "number") return 1;
        if (typeof bv !== "number") return -1;
        return bv - av;
      });
    }
  }

  return (
    <div className={isFetching ? "stale" : undefined}>
      <div className="page-head">
        <div>
          <h1>Ranking</h1>
          <p>
            All enabled portfolios ranked together.
            Under each name, what it held on this date, in percent; for a portfolio under the
            trend filter, its base book and what the filter made of it.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          {sort !== "rank" ? (
            <button className="button" onClick={() => setSort("rank")}>
              Reset to agent order
            </button>
          ) : null}
          <select
            className="select"
            value={snapshotDate ?? data.date ?? ""}
            onChange={(e) => setSnapshotDate(e.target.value)}
          >
            {data.available_dates.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </div>
      </div>

      {rows.length === 0 ? (
        <div className="card">
          <div className="empty">No ranking snapshot yet — the weekly chain has not run.</div>
        </div>
      ) : (
        <div className="card">
          <div className="table-wrap">
            <div className="table-scroll sticky-head">
            <table className="data-table ranking-table">
              <thead>
                <tr>
                  <th
                    className="sortable num"
                    onClick={() => setSort("rank")}
                    title="the order the ranking job wrote"
                    style={sort === "rank" ? { color: "var(--ink)" } : undefined}
                  >
                    #
                  </th>
                  {COLUMNS.map((c) => (
                    <th
                      key={c.key}
                      className={["sortable", c.numeric === false ? "" : "num", c.muted ? "muted" : ""]
                        .filter(Boolean)
                        .join(" ")}
                      onClick={() => setSort(c.key)}
                      title={c.title}
                      style={sort === c.key ? { color: "var(--ink)" } : undefined}
                    >
                      {c.label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr
                    key={String(row.portfolio_id)}
                    // The stack is what is held: its row is set apart, lightly.
                    className={
                      row.portfolio_id === data.stack_portfolio_id ? "held-row" : undefined
                    }
                  >
                    <td className="num muted">{String(row.rank)}</td>
                    {COLUMNS.map((c) => (
                      <td
                        key={c.key}
                        className={[
                          c.numeric === false ? "portfolio-cell" : "num",
                          c.muted ? "muted" : "",
                          c.signed ? signClass(row[c.key]) : "",
                        ]
                          .filter(Boolean)
                          .join(" ")}
                      >
                        {c.render(row)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            </div>
          </div>
          <div className="paper-note">
            A portfolio with less than 36 months of record is ranked after the others: its
            figures cover a shorter period, so they are not comparable yet.{" "}
            Volatility is annualized std(daily return) over the same pinned 756-day
            window as Sortino/Sharpe/Calmar; CAGR is SINCE INCEPTION, a different (and
            usually longer) window — the two are not measuring the same period, so
            reading them as a pair understates or overstates volatility-adjusted return
            depending on the row. Both are — unlike a raw NAV level — directly
            comparable across rows regardless of each portfolio&apos;s own inception
            date. All figures paper, all USD, all charged 23 bps per order.
          </div>
        </div>
      )}
    </div>
  );
}
