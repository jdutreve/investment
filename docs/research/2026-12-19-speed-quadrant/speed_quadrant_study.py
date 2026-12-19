"""Run once — see PREREGISTRATION.md in this folder.

uv run python docs/research/2026-12-19-speed-quadrant/speed_quadrant_study.py <db-copy>
"""

import asyncio
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from investment.db.sqlite import InvestmentDB

HERE = Path(__file__).parent
_spec = importlib.util.spec_from_file_location(
    "seasons", HERE.parent / "2026-12-19-regime-seasons" / "regime_seasons_study.py"
)
assert _spec and _spec.loader
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)

COST = 0.0023
rng = np.random.default_rng(20261219)
GAVE = {
    "overheating": {"SPY": 0.6, "GLD": 0.4},
    "prosperity": {"SPY": 0.6, "IEF": 0.4},
    "stagflation": {"GLD": 0.4, "cash": 0.6},
    "deflation": {"IEF": 1.0},
    "uncertain": {"SPY": 0.25, "IEF": 0.25, "GLD": 0.25, "cash": 0.25},
}
DETECTOR = {
    "rising-growth-rising-inflation": "overheating",
    "rising-growth-falling-inflation": "prosperity",
    "falling-growth-rising-inflation": "stagflation",
    "falling-growth-falling-inflation": "deflation",
    "uncertain": "uncertain",
}
COLS = ["SPY", "IEF", "GLD", "cash"]


def series(con: sqlite3.Connection, ticker: str) -> pd.Series:
    rows = con.execute(
        "SELECT ts, level FROM market_data WHERE ticker = ? AND level IS NOT NULL ORDER BY ts",
        (ticker,),
    ).fetchall()
    return pd.Series({pd.Timestamp(t): v for t, v in rows}, dtype=float).sort_index()


def asof(x: pd.Series, t: pd.Timestamp) -> float | str | None:
    past = x[x.index <= t]
    return None if past.empty else past.iloc[-1]


def simulate(labels: pd.Series, rets: pd.DataFrame, days: pd.DatetimeIndex) -> pd.Series:
    out = pd.Series(np.nan, index=days)
    held = None
    decisions = list(labels.index)
    for i, t in enumerate(decisions):
        start = days.get_loc(t) + 1
        end = days.get_loc(decisions[i + 1]) + 1 if i + 1 < len(decisions) else len(days)
        seg = days[start:end]
        if len(seg) == 0:
            continue
        w = pd.Series(GAVE[labels[t]]).reindex(COLS, fill_value=0.0)
        traded = 1.0 if held is None else float((w - held).abs().sum() / 2)
        r = (rets.loc[seg, COLS] * w).sum(axis=1)
        r.iloc[0] -= COST * traded
        out.loc[seg] = r
        held = w
    return out.dropna()


def sortino(r: pd.Series, rf: pd.Series) -> float:
    ex = r - rf
    return float(ex.mean() / np.sqrt((np.minimum(ex, 0) ** 2).mean()) * np.sqrt(252))


def stats(r: pd.Series, rf: pd.Series) -> dict:
    nav = (1 + r).cumprod()
    return {
        "cagr": round(float(nav.iloc[-1] ** (252 / len(r)) - 1), 4),
        "sortino": round(sortino(r, rf), 3),
        "maxdd": round(float((nav / nav.cummax() - 1).min()), 4),
    }


def compare(a: pd.Series, b: pd.Series, rf: pd.Series) -> dict:
    df = pd.DataFrame({"a": a, "b": b, "rf": rf}).dropna()
    n, block, arr = len(df), 63, df.to_numpy()
    diffs = []
    for _ in range(2000):
        starts = rng.integers(0, n - block, size=n // block + 1)
        idx = np.concatenate([np.arange(s, s + block) for s in starts])[:n]
        d = pd.DataFrame(arr[idx], columns=df.columns)
        diffs.append(sortino(d.a, d.rf) - sortino(d.b, d.rf))
    halves = {
        h: round(sortino(x.a, x.rf) - sortino(x.b, x.rf), 3)
        for h, x in (
            ("first", df[df.index < "2010-01-01"]),
            ("second", df[df.index >= "2010-01-01"]),
        )
    }
    ci = [round(float(np.percentile(diffs, q)), 3) for q in (5, 95)]
    verdict = (
        "BEATS"
        if ci[0] > 0 and all(v > 0 for v in halves.values())
        else "LOSES TO"
        if ci[1] < 0 and all(v < 0 for v in halves.values())
        else "NOT DISTINGUISHABLE"
    )
    return {
        "window": [str(df.index[0].date()), str(df.index[-1].date())],
        "a": stats(df.a, df.rf),
        "b": stats(df.b, df.rf),
        "sortino_diff": round(sortino(df.a, df.rf) - sortino(df.b, df.rf), 3),
        "ci90": ci,
        "halves": halves,
        "verdict": verdict,
    }


async def detector_prints(path: str) -> pd.Series:
    db = InvestmentDB(path)
    try:
        return await S.pit_labels(db)
    finally:
        await db.close()


def main(path: str) -> None:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    spy = series(con, "SPY")
    days = spy.index[spy.index >= "1992-01-01"]
    px = pd.DataFrame({t: series(con, t).reindex(days).ffill() for t in ("SPY", "IEF", "GLD")})
    rets = px.pct_change()
    rets["cash"] = series(con, "^IRX").reindex(days).ffill() / 100 / 252
    month_end = days[
        pd.Series(days, index=days).dt.to_period("M").duplicated(keep="last").eq(False)
    ]
    month_end = month_end[month_end <= "2026-11-30"]

    growth, cpi = series(con, "GROWTH_COMPOSITE"), series(con, "CPIAUCSL")
    prints = asyncio.run(detector_prints(path))
    speed, accel = {}, {}
    for t in month_end:
        g, c, d = asof(growth, t), asof(cpi, t), asof(prints, t)
        if g is not None and c is not None and not pd.isna(px.at[t, "IEF"]):
            fast, high = float(g) > 100, float(c) > 2.5
            speed[t] = {
                (True, True): "overheating",
                (True, False): "prosperity",
                (False, True): "stagflation",
                (False, False): "deflation",
            }[(fast, high)]
        if d is not None and not pd.isna(px.at[t, "IEF"]):
            accel[t] = DETECTOR[str(d)]
    speed_l, accel_l = pd.Series(speed), pd.Series(accel)

    # the market dial, as the cadran study reads it
    oil = series(con, "DCOILWTICO").reindex(days).ffill()
    gr, mo = px.SPY / oil, px.IEF / px.GLD
    gm, mm = gr.rolling(1764, min_periods=1764).mean(), mo.rolling(1764, min_periods=1764).mean()
    market = {}
    for t in month_end:
        if pd.isna(gm[t]) or pd.isna(mm[t]):
            continue
        strong, printed = gr[t] > gm[t], mo[t] < mm[t]
        market[t] = {
            (True, True): "overheating",
            (True, False): "prosperity",
            (False, True): "stagflation",
            (False, False): "deflation",
        }[(bool(strong), bool(printed))]
    market_l = pd.Series(market)

    def nav_of(pid: str) -> pd.Series:
        rows = con.execute(
            "SELECT ts, nav FROM portfolio_nav WHERE portfolio_id = ? ORDER BY ts", (pid,)
        ).fetchall()
        return pd.Series({pd.Timestamp(a): b for a, b in rows}).pct_change()

    stack, baseline = nav_of("ms-stack"), nav_of("ms-trend-baseline")
    rf = rets["cash"]
    dials = {"SPEED": speed_l, "ACCELERATION": accel_l, "MARKET": market_l}
    navs = {k: simulate(v, rets, days) for k, v in dials.items()}
    result: dict = {}
    for k, lab in dials.items():
        result[k] = {
            "months": len(lab),
            "label_share": {
                a: round(float(b), 3) for a, b in lab.value_counts(normalize=True).items()
            },
            "same_label_12m_later": round(float((lab == lab.shift(-12)).iloc[:-12].mean()), 3),
            "latest": f"{lab.index[-1].date()} {lab.iloc[-1]}",
            "vs_stack": compare(navs[k], stack, rf),
            "vs_trend_baseline": compare(navs[k], baseline, rf),
        }
    result["SPEED_vs_ACCELERATION"] = compare(navs["SPEED"], navs["ACCELERATION"], rf)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "speed_quadrant.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
