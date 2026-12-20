"""Run once — see PREREGISTRATION.md in this folder.

uv run python docs/research/2026-12-20-oil-bill-share/oil_bill_study.py <db-copy>
"""

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
SPLIT = pd.Timestamp("2013-01-01")
BARRELS_A_YEAR = 20e6 * 365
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


def episodes(f: pd.Series) -> int:
    f = f.astype(bool)
    return int((f & ~f.shift(1, fill_value=False)).sum())


def diff_ci(flag: pd.Series, y: pd.Series) -> dict:
    d = pd.DataFrame({"f": flag.astype(bool), "y": y}).dropna()

    def gap(x: pd.DataFrame) -> float:
        if x.f.nunique() < 2:
            return float("nan")
        return float(x.y[x.f].mean() - x.y[~x.f].mean())

    n, b = len(d), 12
    draws = []
    for _ in range(2000):
        starts = rng.integers(0, n - b, size=n // b + 1)
        idx = np.concatenate([np.arange(s, s + b) for s in starts])[:n]
        g = gap(d.iloc[idx])
        if not np.isnan(g):
            draws.append(g)
    first, second = d[d.index < SPLIT], d[d.index >= SPLIT]
    return {
        "n": n,
        "flagged": int(d.f.sum()),
        "gap": round(gap(d), 3),
        "ci90": [round(float(np.percentile(draws, q)), 3) for q in (5, 95)] if draws else None,
        "halves": [round(gap(first), 3), round(gap(second), 3)],
    }


def main(db: str) -> None:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    wti = series(con, "DCOILWTICO")
    gdp, indpro, unrate, gc = (
        series(con, t) for t in ("GDP", "INDPRO", "UNRATE", "GROWTH_COMPOSITE")
    )
    days = wti.index
    month_end = days[~pd.Series(days, index=days).dt.to_period("M").duplicated(keep="last")]
    monthly_wti = wti.groupby(wti.index.to_period("M")).mean()
    wti_med = wti.rolling(1764, min_periods=1764).median()
    last_known = max(indpro.index[-1], unrate.index[-1])
    rows = {}
    for t in month_end:
        if t < pd.Timestamp("1993-01-01"):
            continue
        t12 = t + pd.DateOffset(months=12)
        fut = t12 <= last_known
        rows[t] = {
            "share": monthly_wti[t.to_period("M")] * BARRELS_A_YEAR / (known_at(gdp, t) * 1e9),
            "C2_wti_above_7y_median": bool(wti[t] > wti_med[t]) if wti_med.notna()[t] else np.nan,
            "G1_now": known_at(indpro, t),
            "G1_12m": known_at(indpro, t12) if fut else np.nan,
            "G2_dunrate_12m": (known_at(unrate, t12) - known_at(unrate, t)) if fut else np.nan,
            "G3_now": known_at(gc, t),
            "G3_12m": known_at(gc, t12) if fut else np.nan,
        }
    m = pd.DataFrame(rows).T.astype(float)
    m["H1_above_5pct"] = m.share > 0.05
    rise = m.share.diff(12)
    peak = m.share.rolling(36, min_periods=36).max()
    m["H2_up_1pt_12m"] = (rise > 0.01).astype(float).where(rise.notna())
    m["H3_36m_high"] = (m.share >= peak).astype(float).where(peak.notna())
    outcomes = ["G1_now", "G1_12m", "G2_dunrate_12m", "G3_now", "G3_12m"]
    out: dict = {
        "window": [str(m.index[0].date()), str(m.index[-1].date())],
        "share_pct": {
            "min": round(100 * m.share.min(), 2),
            "median": round(100 * m.share.median(), 2),
            "max": round(100 * m.share.max(), 2),
            "max_month": str(m.share.idxmax().date()),
            "today": round(100 * m.share.iloc[-1], 2),
        },
    }
    for flag in ["H1_above_5pct", "H2_up_1pt_12m", "H3_36m_high", "C2_wti_above_7y_median"]:
        f = m[flag].dropna()
        out[flag] = {
            "episodes_halves": [episodes(f[f.index < SPLIT]), episodes(f[f.index >= SPLIT])],
            "flag_months": [str(t.date())[:7] for t in f[f.astype(bool)].index],
            **{o: diff_ci(f, m[o].reindex(f.index)) for o in outcomes},
        }
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "oil_bill.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["share_pct"]))


main(sys.argv[1])
