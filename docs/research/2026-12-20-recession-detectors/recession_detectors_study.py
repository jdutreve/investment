"""Run once — see PREREGISTRATION.md in this folder.

uv run python docs/research/2026-12-20-recession-detectors/recession_detectors_study.py \
    <db-copy> <data-dir>

<data-dir> holds FRED USREC, SAHMREALTIME, ICSA, BAA, GS10, TB3MS as <id>.json
([[date, value], ...]) and Shiller's shiller.csv; not in the repository.
"""

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
START = pd.Timestamp("1960-01-01")
NBER_ANNOUNCED = ["1980-06", "1982-01", "1991-04", "2001-11", "2008-12", "2020-06"]


def fred(data: Path, series_id: str) -> pd.Series:
    rows = json.loads((data / f"{series_id}.json").read_text())
    return pd.Series(
        {pd.Timestamp(d): float(v) for d, v in rows if v != "."}, dtype=float
    ).sort_index()


def known_next_month(flag: pd.Series) -> pd.Series:
    """A monthly reading of month m is knowable in month m + 1."""
    out = flag.copy()
    out.index = out.index + pd.DateOffset(months=1)
    return out


def spells(flag: pd.Series) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    f = flag.astype(bool)
    run = (f != f.shift()).cumsum()
    return [(g.index[0], g.index[-1]) for _, g in f[f].groupby(run[f])]


def months_between(a: pd.Timestamp, b: pd.Timestamp) -> int:
    return (b.year - a.year) * 12 + b.month - a.month


def coincident(flag: pd.Series, rec: pd.Series) -> dict:
    flag = flag.dropna().astype(bool)
    r = rec.reindex(flag.index).dropna().astype(bool)
    flag = flag.reindex(r.index)
    lags: dict[str, int | None] = {}
    for a, b in spells(r):
        w = flag[a - pd.DateOffset(months=12) : b]
        lags[f"{a:%Y-%m}"] = months_between(a, w[w].index[0]) if w.any() else None
    near = r.astype(float).rolling(25, center=True, min_periods=1).max().astype(bool)
    sp = spells(flag)
    false = [f"{a:%Y-%m}..{b:%Y-%m}" for a, b in sp if not near[a:b].any()]
    seen = [v for v in lags.values() if v is not None]
    return {
        "window": [f"{flag.index[0]:%Y-%m}", f"{flag.index[-1]:%Y-%m}"],
        "lags": lags,
        "missed": sum(v is None for v in lags.values()),
        "median_lag": float(np.median(seen)) if seen else None,
        "spells": len(sp),
        "false_spells": false,
    }


def curve(inverted: pd.Series, rec: pd.Series) -> dict:
    inverted = inverted.dropna().astype(bool)
    r = rec.reindex(inverted.index).dropna().astype(bool)
    starts = [a for a, _ in spells(r)]
    out = []
    for a, b in spells(inverted.reindex(r.index)):
        hit = [s for s in starts if a < s <= a + pd.DateOffset(months=24)]
        out.append(
            {
                "spell": f"{a:%Y-%m}..{b:%Y-%m}",
                "lead_months": months_between(a, hit[0]) if hit else None,
            }
        )
    preceded = {
        f"{s:%Y-%m}": any(
            a < s <= a + pd.DateOffset(months=24) for a, _ in spells(inverted.reindex(r.index))
        )
        for s in starts
    }
    return {
        "spells": out,
        "false": sum(o["lead_months"] is None for o in out),
        "recessions_preceded": preceded,
    }


def main(db: str, data_dir: str) -> None:
    data = Path(data_dir)
    rec = fred(data, "USREC")
    rec = rec[rec.index >= START]

    sahm = known_next_month(fred(data, "SAHMREALTIME") >= 0.5)

    icsa = fred(data, "ICSA")
    avg4 = icsa.rolling(4).mean()
    low = avg4.shift(1).rolling(52, min_periods=52).min()
    weekly = (avg4 >= 1.2 * low).where(low.notna())
    known = weekly.copy()
    known.index = known.index + pd.Timedelta(days=5)
    claims = known.dropna().astype(float).groupby(known.dropna().index.to_period("M")).max()
    claims.index = claims.index.to_timestamp()

    spread = (fred(data, "BAA") - fred(data, "GS10")).dropna()
    avg3 = spread.rolling(3).mean()
    low3 = avg3.shift(1).rolling(12, min_periods=12).min()
    credit = known_next_month((avg3 >= low3 + 0.5).where(low3.notna()))

    inverted = known_next_month(
        ((fred(data, "GS10") - fred(data, "TB3MS")).dropna() < 0).astype(float)
    )

    sh = pd.read_csv(data / "shiller.csv")
    sh.index = pd.to_datetime(sh.Date.map(lambda x: f"{int(x)}-{round((x - int(x)) * 100):02d}-01"))
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = con.execute("SELECT ts, level FROM market_data WHERE ticker = 'SPY'").fetchall()
    spy_d = pd.Series({pd.Timestamp(t[:10]): v for t, v in rows}, dtype=float).sort_index()
    spy = spy_d.groupby(spy_d.index.to_period("M")).mean().to_timestamp()
    j = sh.index[-1]
    spx = pd.concat([sh.P.astype(float), spy[spy.index > j] / spy[j] * float(sh.P[j])])
    med = spx.rolling(84, min_periods=84).median()
    sp_flag = known_next_month((spx < med).where(med.notna()))

    out: dict = {
        "D1_sahm": coincident(sahm, rec),
        "D2_claims": coincident(claims, rec),
        "D3_credit": coincident(credit, rec),
        "C_spx_below_7y_median": coincident(sp_flag, rec),
        "D4_curve": curve(inverted, rec),
    }
    starts = [a for a, _ in spells(rec.astype(bool))]
    out["nber_announcement_lags"] = {
        f"{s:%Y-%m}": months_between(s, pd.Timestamp(f"{ann}-01"))
        for s, ann in zip(starts[-6:], NBER_ANNOUNCED, strict=True)
    }
    qualified = {
        k: v["median_lag"]
        for k, v in out.items()
        if k.startswith("D")
        and k != "D4_curve"
        and v["missed"] == 0
        and len(v["false_spells"]) * 5 <= v["spells"]
    }
    out["verdict"] = min(qualified, key=qualified.get) if qualified else "NONE QUALIFIES"
    out["qualified_median_lags"] = qualified
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "recession_detectors.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


main(sys.argv[1], sys.argv[2])
