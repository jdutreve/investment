"""Run once — see PREREGISTRATION.md in this folder.

uv run python docs/research/2026-12-22-lender-dominoes/lender_dominoes_study.py \
    <db> <data-dir>

<data-dir> holds Yahoo closes (split-adjusted, without dividends) of ARCC, MAIN,
BX, KKR, APO, ARES, OWL, KBE, XLF, HYG and FRED SAHMREALTIME as <id>.json
([[date, value], ...]); not in the repository. <db> is opened read-only.
"""

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binom

HERE = Path(__file__).parent
LENDERS = ["ARCC", "MAIN", "BX", "KKR", "APO", "ARES", "OWL"]
RESET_DAYS = 182  # a new fall needs this long without being fallen
HORIZON_DAYS = 365
HISTORY_DAYS = 300  # trading days before a price rule can be computed


def load(data: Path, name: str) -> pd.Series:
    rows = json.loads((data / f"{name}.json").read_text())
    return pd.Series(
        {pd.Timestamp(d): float(v) for d, v in rows if v not in (".", "")}, dtype=float
    ).sort_index()


def lender_basket(data: Path) -> pd.Series:
    """Equal-weight daily-rebalanced index; each name joins on its first return."""
    rets = pd.concat({t: load(data, t).pct_change() for t in LENDERS}, axis=1)
    return (1 + rets.mean(axis=1, skipna=True).dropna()).cumprod()


def price_fallen(px: pd.Series) -> pd.Series:
    """20% below the 252-day high AND below the 150- and 300-day averages."""
    high = px.rolling(252, min_periods=252).max()
    fallen = (px <= 0.8 * high) & (px < px.rolling(150).mean()) & (px < px.rolling(300).mean())
    return fallen[px.index[HISTORY_DAYS - 1] :]


def credit_fallen(baa10y: pd.Series) -> pd.Series:
    avg = baa10y.rolling(63, min_periods=63).mean()
    floor = avg.shift(1).rolling(252, min_periods=252).min()
    return (avg - floor >= 0.5)[floor.first_valid_index() :]


def sahm_fallen(data: Path) -> pd.Series:
    s = load(data, "SAHMREALTIME")
    s.index = s.index + pd.DateOffset(months=1)  # known the month after
    daily = (s >= 0.5).reindex(pd.date_range(s.index[0], pd.Timestamp("2026-12-22")))
    return daily.ffill().astype(bool)


def falls(fallen: pd.Series) -> list[pd.Timestamp]:
    on = fallen[fallen].index
    out: list[pd.Timestamp] = []
    last = None
    for d in on:
        if last is None or (d - last).days > RESET_DAYS:
            out.append(d)
        last = d
    return out


def fallen_between(fallen: pd.Series, a: pd.Timestamp, b: pd.Timestamp) -> pd.Series:
    w = fallen[a:b]
    return w[w]


def worst_ahead(px: pd.Series | None, d: pd.Timestamp) -> float | None:
    if px is None or d < px.index[0] or d + pd.Timedelta(days=HORIZON_DAYS) > px.index[-1]:
        return None
    w = px[d : d + pd.Timedelta(days=HORIZON_DAYS)]
    return round(float(w.min() / w.iloc[0] - 1), 4)


def link(up: pd.Series, down: pd.Series, payoff: pd.Series | None) -> dict:
    start = max(up.index[0], down.index[0])
    end = min(up.index[-1], down.index[-1])
    decided_end = end - pd.Timedelta(days=HORIZON_DAYS)
    events = []
    for d in falls(up[start:end]):
        before = fallen_between(down, d - pd.Timedelta(days=RESET_DAYS), d - pd.Timedelta(days=1))
        after = fallen_between(down, d, d + pd.Timedelta(days=HORIZON_DAYS))
        if len(before):
            fate, lag = "already", None
        elif len(after):
            fate, lag = "followed", (after.index[0] - d).days
        elif d > decided_end:
            fate, lag = "open", None
        else:
            fate, lag = "not followed", None
        events.append(
            {
                "fall": f"{d:%Y-%m-%d}",
                "fate": fate,
                "lag_days": lag,
                "worst_ahead": worst_ahead(payoff, d),
            }
        )
    # base rate over every eligible day
    days = up[start:decided_end].index
    eligible = hit = 0
    worst_all = []
    for d in days:
        if len(fallen_between(down, d - pd.Timedelta(days=RESET_DAYS), d - pd.Timedelta(days=1))):
            continue
        eligible += 1
        hit += bool(len(fallen_between(down, d, d + pd.Timedelta(days=HORIZON_DAYS))))
        w = worst_ahead(payoff, d)
        if w is not None:
            worst_all.append(w)
    base = hit / eligible if eligible else float("nan")
    decided = [e for e in events if e["fate"] in ("followed", "not followed")]
    k = sum(e["fate"] == "followed" for e in decided)
    n = len(decided)
    rate = k / n if n else float("nan")
    p = float(binom.sf(k - 1, n, base)) if n else float("nan")
    usable = n >= 3 and rate >= 0.5 and rate >= 2 * base and p <= 0.05
    worst_ev = [e["worst_ahead"] for e in events if e["worst_ahead"] is not None]
    return {
        "window": [f"{start:%Y-%m-%d}", f"{end:%Y-%m-%d}"],
        "events": events,
        "decided": n,
        "followed": k,
        "hit_rate": round(rate, 3) if n else None,
        "base_rate": round(base, 3),
        "p": round(p, 4) if n else None,
        "median_lag_days": float(np.median([e["lag_days"] for e in decided if e["lag_days"]]))
        if k
        else None,
        "median_worst_ahead_after_fall": round(float(np.median(worst_ev)), 4) if worst_ev else None,
        "median_worst_ahead_any_day": round(float(np.median(worst_all)), 4) if worst_all else None,
        "verdict": "USABLE" if usable else "NOT ESTABLISHED",
    }


def main(db: str, data_dir: str) -> None:
    data = Path(data_dir)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    baa = pd.read_sql(
        "select ts, level from market_data where ticker='BAA10Y' order by ts",
        con,
        index_col="ts",
        parse_dates=["ts"],
    )["level"].dropna()
    con.close()

    kbe, xlf, hyg = load(data, "KBE"), load(data, "XLF"), load(data, "HYG")
    dom = {
        "L": price_fallen(lender_basket(data)),
        "B": price_fallen(kbe),
        "XLF": price_fallen(xlf),
        "C": credit_fallen(baa),
        "E": sahm_fallen(data),
    }
    payoff = {"B": kbe, "C": hyg, "E": None}
    links = {
        "primary": {
            "L->B": link(dom["L"], dom["B"], payoff["B"]),
            "B->C": link(dom["B"], dom["C"], payoff["C"]),
            "C->E": link(dom["C"], dom["E"], payoff["E"]),
        },
        "secondary": {
            "L->C": link(dom["L"], dom["C"], payoff["C"]),
            "L->E": link(dom["L"], dom["E"], None),
            "B->E": link(dom["B"], dom["E"], None),
            "XLF->C": link(dom["XLF"], dom["C"], payoff["C"]),
            "XLF->E": link(dom["XLF"], dom["E"], None),
        },
    }
    now = {
        k: {
            "last_day": f"{v.index[-1]:%Y-%m-%d}",
            "fallen": bool(v.iloc[-1]),
            "falls": [f"{d:%Y-%m-%d}" for d in falls(v)],
        }
        for k, v in dom.items()
    }
    lb = lender_basket(data)
    now["L"]["below_252d_high"] = round(float(lb.iloc[-1] / lb.iloc[-252:].max() - 1), 4)
    now["B"]["below_252d_high"] = round(float(kbe.iloc[-1] / kbe.iloc[-252:].max() - 1), 4)
    out = {"links": links, "state": now}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "lender_dominoes.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
