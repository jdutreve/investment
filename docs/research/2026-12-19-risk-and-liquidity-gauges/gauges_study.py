"""Run once — see PREREGISTRATION.md in this folder.

uv run python docs/research/2026-12-19-risk-and-liquidity-gauges/gauges_study.py <db-copy>
"""

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "results"
SPLIT = pd.Timestamp("2010-01-01")
rng = np.random.default_rng(20261219)


def series(con: sqlite3.Connection, ticker: str) -> pd.Series:
    rows = con.execute(
        "SELECT ts, level FROM market_data WHERE ticker = ? AND level IS NOT NULL ORDER BY ts",
        (ticker,),
    ).fetchall()
    return pd.Series({pd.Timestamp(t): v for t, v in rows}, dtype=float).sort_index()


def main(path: str) -> None:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    s = {
        t: series(con, t)
        for t in [
            "SPY",
            "IWN",
            "EFA",
            "VCIT",
            "GLD",
            "DJP",
            "TLT",
            "IEF",
            "IYR",
            "^IRX",
            "DCOILWTICO",
            "GLOBAL_LIQUIDITY",
            "net_liquidity",
            "WALCL",
            "m2_yoy",
            "CREDIT_GROWTH",
            "DX-Y.NYB",
            "real_yield_10y",
        ]
    }
    days = s["SPY"].index
    px = pd.DataFrame({t: s[t].reindex(days).ffill() for t in s})
    fridays = days[pd.Series(days, index=days).dt.to_period("W").duplicated(keep="last") == False]  # noqa: E712

    # outcomes, on sessions
    spy = px["SPY"]
    fwd_min63 = spy[::-1].rolling(63, min_periods=63).min()[::-1].shift(-1)
    fwd_min252 = spy[::-1].rolling(252, min_periods=252).min()[::-1].shift(-1)
    crash = (fwd_min63 / spy - 1 <= -0.10).where(fwd_min63.notna())
    bear = (fwd_min252 / spy - 1 <= -0.20).where(fwd_min252.notna())
    riskon = (spy.shift(-60) / spy) - (px["IEF"].shift(-60) / px["IEF"])

    # A. trend breadth
    sleeves = ["SPY", "IWN", "EFA", "VCIT", "GLD", "DJP", "TLT", "IEF"]
    moved = []
    for t in sleeves:
        p = s[t].reindex(days).ffill()
        m150, m300 = p.rolling(150).mean(), p.rolling(300).mean()
        moved.append(((p < m150).astype(float) + (p < m300).astype(float)).where(m300.notna()) / 2)
    breadth = pd.concat(moved, axis=1).mean(axis=1, skipna=False)
    gauges: dict[str, tuple[pd.Series, str, str]] = {
        "A_trend_breadth": ((breadth >= 0.5).where(breadth.notna()), "risk", "crash"),
    }
    # B. oil shock
    oil, gld = px["DCOILWTICO"], px["GLD"]
    oil_up = oil / oil.shift(126) - 1 >= 0.40
    gold_oil = gld / oil
    go_down = gold_oil / gold_oil.shift(252) - 1 <= -0.25
    b = (oil_up | go_down).where(gold_oil.shift(252).notna())
    gauges["B_oil_shock"] = (b, "risk", "crash")
    # C. contagion
    cash63 = (1 + px["^IRX"] / 100 / 252).rolling(63).apply(np.prod, raw=True) - 1
    counts = sum(
        ((px[t] / px[t].shift(63) - 1) < cash63).astype(float).where(s[t].reindex(days).notna())
        for t in ("SPY", "GLD", "IEF", "DJP", "IYR")
    )
    counts = counts.where(px["IYR"].shift(63).notna())
    gauges["C_contagion"] = ((counts >= 4).where(counts.notna()), "risk", "crash")
    contagion3 = (counts >= 3).where(counts.notna())
    # liquidity: weekly-ish series, knowable dates -> forward-filled on sessions
    lag = 65  # ~13 weeks of sessions
    for name, t, up in (
        ("L1_global_liquidity_rising", "GLOBAL_LIQUIDITY", True),
        ("L2_net_liquidity_rising", "net_liquidity", True),
        ("L3_fed_balance_sheet_rising", "WALCL", True),
        ("L4_m2_yoy_rising", "m2_yoy", True),
        ("L5_credit_growth_rising", "CREDIT_GROWTH", True),
        ("L7_real_yield_falling", "real_yield_10y", False),
    ):
        x = s[t].reindex(days.union(s[t].index)).ffill().reindex(days)
        d = x - x.shift(lag)
        gauges[name] = (((d > 0) if up else (d < 0)).where(d.notna()), "liquidity", "riskon")
    dx = px["DX-Y.NYB"]
    gauges["L6_dollar_below_200d"] = (
        (dx < dx.rolling(200).mean()).where(dx.rolling(200).mean().notna()),
        "liquidity",
        "riskon",
    )

    outcomes = {"crash": crash, "bear": bear, "riskon": riskon}
    weeks = pd.DatetimeIndex(fridays)

    def boot_diff(on: pd.Series, y: pd.Series) -> list[float]:
        n, block = len(y), 52
        vals = []
        arr_on, arr_y = on.to_numpy(), y.to_numpy(dtype=float)
        for _ in range(5000):
            starts = rng.integers(0, n - block, size=n // block + 1)
            idx = np.concatenate([np.arange(st, st + block) for st in starts])[:n]
            o, yy = arr_on[idx], arr_y[idx]
            if o.sum() == 0 or (~o).sum() == 0:
                continue
            vals.append(yy[o].mean() - yy[~o].mean())
        return vals

    result: dict[str, dict] = {}
    for name, (g, kind, primary) in gauges.items():
        row: dict = {"kind": kind, "primary": primary}
        for oname, y in outcomes.items():
            df = pd.DataFrame({"on": g, "y": y}).reindex(weeks).dropna()
            if df.empty:
                continue
            on = df.on.astype(bool)
            y_ = df.y.astype(float)
            diff = y_[on].mean() - y_[~on].mean()
            vals = boot_diff(on, y_)
            halves = {
                h: float(d.y[d.on.astype(bool)].mean() - d.y[~d.on.astype(bool)].mean())
                for h, d in (("first", df[df.index < SPLIT]), ("second", df[df.index >= SPLIT]))
            }
            entry = {
                "window": [str(df.index[0].date()), str(df.index[-1].date())],
                "weeks": len(df),
                "weeks_on": int(on.sum()),
                "episodes_on": int((on & ~on.shift(1, fill_value=False)).sum()),
                "on": round(float(y_[on].mean()), 4),
                "off": round(float(y_[~on].mean()), 4),
                "base": round(float(y_.mean()), 4),
                "diff": round(float(diff), 4),
                "ci90": [round(float(np.percentile(vals, q)), 4) for q in (5, 95)],
                "ci99": [round(float(np.percentile(vals, q)), 4) for q in (0.5, 99.5)],
                "halves": {k: round(v, 4) for k, v in halves.items()},
            }
            if oname != "riskon" and entry["base"] > 0:
                entry["times_usual"] = round(entry["on"] / entry["base"], 2)
            row[oname] = entry
        # stated direction on every primary outcome: ON raises it (diff > 0)
        p = row[primary]
        holds = p["ci90"][0] > 0 and all(v > 0 for v in p["halves"].values())
        established = holds and (p["ci99"][0] > 0)
        row["verdict"] = "ESTABLISHED" if established else "HOLDS" if holds else "DOES NOT HOLD"
        if kind == "liquidity":
            x_name = name
            gx = gauges[x_name][0]
            # coincident: the gauge's 13-week change sign against SPY-IEF over the SAME 13 weeks
            past = (spy / spy.shift(lag)) - (px["IEF"] / px["IEF"].shift(lag))
            cdf = pd.DataFrame({"on": gx, "y": past}).reindex(weeks).dropna()
            row["coincident_on_minus_off"] = round(
                float(cdf.y[cdf.on.astype(bool)].mean() - cdf.y[~cdf.on.astype(bool)].mean()), 4
            )
        result[name] = row

    c3 = pd.DataFrame({"on": contagion3, "y": crash}).reindex(weeks).dropna()
    result["C_contagion_secondary_3_of_5"] = {
        "crash_on": round(float(c3.y[c3.on.astype(bool)].mean()), 4),
        "crash_base": round(float(c3.y.mean()), 4),
    }
    latest = {
        name: (None if pd.isna(g.iloc[-1]) else bool(g.iloc[-1]))
        for name, (g, _, _) in gauges.items()
    }
    result["latest_reading"] = {"date": str(days[-1].date()), **latest}
    OUT.mkdir(exist_ok=True)
    (OUT / "gauges.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
