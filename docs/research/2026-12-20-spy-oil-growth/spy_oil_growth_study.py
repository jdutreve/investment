"""Run once — see PREREGISTRATION.md in this folder.

uv run python docs/research/2026-12-20-spy-oil-growth/spy_oil_growth_study.py <db-copy>
"""

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
WINDOW = 1764
SPLIT = pd.Timestamp("2013-01-01")
rng = np.random.default_rng(20261220)


def series(con: sqlite3.Connection, ticker: str) -> pd.Series:
    rows = con.execute(
        "SELECT ts, level FROM market_data WHERE ticker = ? AND level IS NOT NULL ORDER BY ts",
        (ticker,),
    ).fetchall()
    return pd.Series({pd.Timestamp(t[:10]): v for t, v in rows}, dtype=float).sort_index()


def known_at(s: pd.Series, t: pd.Timestamp) -> float:
    s = s[s.index <= t]
    return float(s.iloc[-1]) if len(s) else np.nan


def diff_ci(flag: pd.Series, y: pd.Series) -> dict:
    d = pd.DataFrame({"f": flag, "y": y}).dropna()
    if d.f.nunique() < 2:
        return {"n": len(d)}

    def gap(x: pd.DataFrame) -> float:
        return float(x.y[x.f].mean() - x.y[~x.f].mean())

    n, b = len(d), 12
    draws = []
    for _ in range(2000):
        starts = rng.integers(0, n - b, size=n // b + 1)
        idx = np.concatenate([np.arange(s, s + b) for s in starts])[:n]
        sample = d.iloc[idx]
        if sample.f.nunique() == 2:
            draws.append(gap(sample))
    first, second = d[d.index < SPLIT], d[d.index >= SPLIT]
    return {
        "n": n,
        "share_flag": round(float(d.f.mean()), 3),
        "gap": round(gap(d), 3),
        "ci90": [round(float(np.percentile(draws, q)), 3) for q in (5, 95)],
        "halves": [round(gap(first), 3), round(gap(second), 3)],
    }


def main(db: str) -> None:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    spy = series(con, "SPY")
    days = spy.index[spy.index >= pd.Timestamp("1991-12-29")]
    wti = series(con, "DCOILWTICO").reindex(days).ffill()
    spy = spy.reindex(days)
    ratio = spy / wti
    med = lambda s: s.rolling(WINDOW, min_periods=WINDOW).median()  # noqa: E731
    sigs = {
        "spy_wti": ratio > med(ratio),
        "spy_wti_mean": ratio > ratio.rolling(WINDOW, min_periods=WINDOW).mean(),
        "C1_spy": spy > med(spy),
        "C2_inv_wti": wti < med(wti),
    }
    valid = med(ratio).notna()
    indpro, unrate, gc = (series(con, t) for t in ("INDPRO", "UNRATE", "GROWTH_COMPOSITE"))
    last_known = max(indpro.index[-1], unrate.index[-1])
    month_end = days[~pd.Series(days, index=days).dt.to_period("M").duplicated(keep="last")]
    rows = {}
    for t in month_end:
        if not valid[t]:
            continue
        t12 = t + pd.DateOffset(months=12)
        fut = t12 <= last_known
        rows[t] = {
            **{k: bool(v[t]) for k, v in sigs.items()},
            "C3_indpro_pos": known_at(indpro, t) > 0,
            "G1_now": known_at(indpro, t),
            "G1_12m": known_at(indpro, t12) if fut else np.nan,
            "G2_dunrate_12m": (known_at(unrate, t12) - known_at(unrate, t)) if fut else np.nan,
            "G3_now": known_at(gc, t),
            "G3_12m": known_at(gc, t12) if fut else np.nan,
        }
    m = pd.DataFrame(rows).T
    outcomes = ["G1_now", "G1_12m", "G2_dunrate_12m", "G3_now", "G3_12m"]
    out: dict = {"window": [str(m.index[0].date()), str(m.index[-1].date())], "months": len(m)}
    for s in ["spy_wti", "C1_spy", "C2_inv_wti", "C3_indpro_pos"]:
        f = m[s].astype(bool)
        out[s] = {o: diff_ci(f, m[o].astype(float)) for o in outcomes}
    out["median_vs_mean_agree"] = round(float((m.spy_wti == m.spy_wti_mean).mean()), 3)
    out["switches"] = int((m.spy_wti.astype(bool).diff().fillna(False) != 0).sum())
    lab = m.spy_wti.astype(bool)
    other = lab[lab != lab.iloc[-1]]
    out["today"] = {
        "label": "STRONG" if lab.iloc[-1] else "WEAK",
        "since_after": str(other.index[-1].date()) if len(other) else None,
    }
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "spy_oil_growth.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


main(sys.argv[1])
