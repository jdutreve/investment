import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { get, type PortfolioPayload, type Row } from "../api";
import { Tile } from "../components/Bits";
import { NavChart } from "../components/NavChart";
import { ErrorState } from "../components/States";
import { nav, num, pct, pctPoints, weight } from "../format";

/*
 * ALLOCATION GROUPED BY ASSET CLASS, not by ticker, because that is what the
 * concentration cap actually binds: `SPY 50 / VTI 20` is 70% of one exposure,
 * and a page listing tickers would show two compliant lines where the rule sees
 * one breach (CLAUDE.md "Binding caps"; `gates.concentration_ok` has counted
 * classes rather than line items since 2026-08-14).
 */

const ASSET_CLASS: Record<string, string> = {
  SPY: "US equity",
  VTI: "US equity",
  QQQ: "US equity",
  EFA: "Intl equity",
  VEA: "Intl equity",
  EEM: "EM equity",
  IEF: "Treasuries",
  TLT: "Treasuries",
  SHY: "Treasuries",
  BIL: "Cash",
  TIP: "TIPS",
  VTIP: "TIPS",
  LQD: "Credit",
  VCIT: "Credit",
  HYG: "Credit",
  GLD: "Gold",
  IAU: "Gold",
  DBC: "Commodities",
  GSG: "Commodities",
  VNQ: "Real estate",
};

function classOf(ticker: string): string {
  return ASSET_CLASS[ticker] ?? "Other";
}

function AllocationTable({ allocation }: { allocation: Record<string, number> }) {
  const byClass = new Map<string, Array<[string, number]>>();
  for (const [ticker, w] of Object.entries(allocation)) {
    const cls = classOf(ticker);
    byClass.set(cls, [...(byClass.get(cls) ?? []), [ticker, w]]);
  }
  const classes = [...byClass.entries()]
    .map(([cls, items]) => ({
      cls,
      items,
      total: items.reduce((sum, [, w]) => sum + w, 0),
    }))
    .sort((a, b) => b.total - a.total);
  const largest = classes[0];

  return (
    <>
      <div className="table-wrap">
        <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th>Asset class</th>
              <th>Tickers</th>
              <th className="num">Weight</th>
            </tr>
          </thead>
          <tbody>
            {classes.map(({ cls, items, total }) => (
              <tr key={cls}>
                <td>{cls}</td>
                <td className="mono muted">
                  {items.map(([t, w]) => `${t} ${weight(w)}`).join(" · ")}
                </td>
                <td className="num">{weight(total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      </div>
      {largest ? (
        <div className="paper-note">
          Largest asset class: {largest.cls} at {weight(largest.total)}% — this is the
          number the concentration cap binds, not the largest ticker.
        </div>
      ) : null}
    </>
  );
}

export function PortfolioDetail() {
  const { portfolioId = "" } = useParams();
  const { data, error, isPending } = useQuery({
    queryKey: ["portfolio", portfolioId],
    queryFn: () => get<PortfolioPayload>(`/api/portfolio/${encodeURIComponent(portfolioId)}`),
  });

  if (error) return <ErrorState error={error} />;
  if (isPending) return <div className="empty">Loading…</div>;

  const p: Row = data.portfolio;
  const snap = data.latest_snapshot;
  // ADR-018: a filtered portfolio stores its base book; the snapshot holds
  // what the filter made of it, beside that base.
  const base = (snap?.base_allocation ?? null) as Record<string, number> | null;
  const allocation = (base ? snap?.allocation : p.allocation ?? {}) as Record<string, number>;
  const simulated = data.held_unchanged?.returns ?? null;
  // A record under 3 years has none of the ranking's indicators; the Worker's
  // book shows its allocation's simulated ones instead, labelled as such.
  const sim = data.held_unchanged?.indicators ?? {};
  const SIM = "simulated: allocation held 3y";
  const navs = data.nav.map((point) => point.nav).filter((v): v is number => v != null);
  const [first, last] = [navs[0], navs[navs.length - 1]];
  const sinceInception = navs.length > 1 && first && last ? last / first - 1 : null;
  const indicator = (real: unknown, key: string) =>
    real == null && sim[key] != null
      ? { value: num(sim[key]), sub: SIM }
      : { value: num(real), sub: undefined };
  const inception = data.nav[0]?.ts?.slice(0, 10);

  return (
    <div>
      <div className="page-head">
        <div>
          <Link className="freshness" to="/ranking">
            <ArrowLeft size={12} style={{ verticalAlign: "-1px" }} /> Ranking
          </Link>
          <h1 style={{ marginTop: 4 }}>{String(p.name ?? portfolioId)}</h1>
          <p>
            <span className="mono">{portfolioId}</span> · framework{" "}
            {String(p.framework_id ?? "—")} · own drawdown rule{" "}
            {pctPoints(p.max_drawdown_rule)} · own cap {pctPoints(p.max_single_asset_pct, 0)}
          </p>
        </div>
      </div>

      <div className="grid cols-4" style={{ marginBottom: 14 }}>
        {/* 3y, not 1y — matched to the 756-trading-day (3y) rolling window
            Sortino/Sharpe/Calmar/Max DD share (CLAUDE.md; owner, 2026-08-15).
            1y rides along as recency context, not as a competing headline. */}
        {(snap?.return_3y ?? p.return_3y) == null && simulated?.["3y"] != null ? (
          <Tile
            label="3y return"
            value={pct(simulated["3y"])}
            sub={`${SIM} · its record ${pct(sinceInception)} since ${inception ?? "—"}`}
          />
        ) : (
          <Tile
            label="3y return"
            value={pct(snap?.return_3y ?? p.return_3y)}
            sub={`1y ${pct(snap?.return_1y ?? p.return_1y)}`}
          />
        )}
        <Tile label="Sortino" {...indicator(snap?.sortino_rolling ?? p.sortino_rolling, "sortino")} />
        <Tile label="Sharpe" {...indicator(snap?.sharpe_rolling ?? p.sharpe_rolling, "sharpe")} />
        <Tile label="Calmar" {...indicator(snap?.calmar_rolling ?? p.calmar_rolling, "calmar")} />
        <Tile label="Max drawdown" value={pct(snap?.max_drawdown ?? p.max_drawdown)} />
        <Tile label="Volatility" value={pct(snap?.volatility ?? p.volatility, false)} />
        <Tile label="NAV" value={nav(snap?.nav)} sub={inception ? `since ${inception}` : undefined} />
      </div>

      <div className="grid cols-2">
        <div className="card">
          <h2>Paper NAV</h2>
          <NavChart points={data.nav} />
          {/* Series with different inceptions are not comparable levels, and the
              page says so where the level is shown. */}
          <div className="paper-note">
            Base 100 at this portfolio&apos;s own inception
            {inception ? ` (${inception})` : ""} — not comparable with another
            portfolio&apos;s level.
          </div>
        </div>
        <div className="card">
          <h2>{base ? `Held under the trend filter (${String(snap?.date)})` : "Allocation"}</h2>
          {Object.keys(allocation).length ? (
            <AllocationTable allocation={allocation} />
          ) : (
            <div className="empty">No allocation recorded.</div>
          )}
          {base ? (
            <>
              <h2 style={{ marginTop: 14 }}>Base book</h2>
              <AllocationTable allocation={base} />
            </>
          ) : null}
          {simulated && Object.keys(simulated).length ? (
            <>
              <h2 style={{ marginTop: 14 }}>This allocation held unchanged</h2>
              <div className="grid cols-4">
                {Object.entries(simulated).map(([window, value]) => (
                  <Tile key={window} label={window} value={pct(value)} />
                ))}
              </div>
              <div className="paper-note">
                A simulation of the allocation in force, kept at constant weights over each
                window, 23 bps per order — not the record of the Worker&apos;s past choices.
              </div>
            </>
          ) : null}
        </div>
      </div>

      {data.recent_snapshots.length ? (
        <div className="card" style={{ marginTop: 14 }}>
          <h2>Recent weeks</h2>
          <div className="table-wrap">
            <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th className="num">Rank</th>
                  <th className="num">Sortino</th>
                  <th className="num">Calmar</th>
                  <th className="num">3y</th>
                  <th className="num muted">1y</th>
                </tr>
              </thead>
              <tbody>
                {data.recent_snapshots.map((row) => (
                  <tr key={String(row.date)}>
                    <td className="mono">{String(row.date)}</td>
                    <td className="num">{String(row.rank)}</td>
                    <td className="num">{num(row.sortino_rolling)}</td>
                    <td className="num">{num(row.calmar_rolling)}</td>
                    <td className="num">{pct(row.return_3y)}</td>
                    <td className="num muted">{pct(row.return_1y)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
