"""Run once — see PREREGISTRATION.md in this folder.

uv run python docs/research/2026-12-19-cadran-and-meta-regimes/cadran_meta_study.py <db-copy>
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
BOOKS = {
    ("strong", "printed"): {"SPY": 0.6, "GLD": 0.4},
    ("strong", "solid"): {"SPY": 0.6, "IEF": 0.4},
    ("weak", "printed"): {"GLD": 0.4, "cash": 0.6},
    ("weak", "solid"): {"IEF": 1.0},
}


def series(con: sqlite3.Connection, ticker: str) -> pd.Series:
    rows = con.execute(
        "SELECT ts, level FROM market_data WHERE ticker = ? AND level IS NOT NULL ORDER BY ts",
        (ticker,),
    ).fetchall()
    return pd.Series({pd.Timestamp(t): v for t, v in rows}, dtype=float).sort_index()


def sortino_d(r: pd.Series, rf: pd.Series) -> float:
    ex = r - rf
    down = np.sqrt((np.minimum(ex, 0) ** 2).mean())
    return float(ex.mean() / down * np.sqrt(252))


def study_1(con: sqlite3.Connection) -> dict:
    spy = series(con, "SPY")
    days = spy.index
    px = pd.DataFrame(
        {t: series(con, t).reindex(days).ffill() for t in ("SPY", "IEF", "GLD", "DCOILWTICO")}
    )
    irx = series(con, "^IRX").reindex(days).ffill()
    growth = px.SPY / px.DCOILWTICO
    money = px.IEF / px.GLD
    g_ok = growth.rolling(1764, min_periods=1764).mean()
    m_ok = money.rolling(1764, min_periods=1764).mean()
    month_end = days[pd.Series(days, index=days).dt.to_period("M").duplicated(keep="last") == False]  # noqa: E712
    labels = {}
    for t in month_end:
        if pd.isna(g_ok[t]) or pd.isna(m_ok[t]) or t > pd.Timestamp("2026-11-30"):
            continue
        labels[t] = (
            "strong" if growth[t] > g_ok[t] else "weak",
            "printed" if money[t] < m_ok[t] else "solid",
        )
    lab = pd.Series(labels)
    # daily book: decided on month-end close, held from the next session
    rets = px[["SPY", "IEF", "GLD"]].pct_change()
    rets["cash"] = irx / 100 / 252
    cash_ret = rets["cash"]
    weights = pd.DataFrame(0.0, index=days, columns=["SPY", "IEF", "GLD", "cash"])
    held = None
    nav_ret = pd.Series(np.nan, index=days)
    decisions = list(lab.index)
    for i, t in enumerate(decisions):
        start = days.get_loc(t) + 1
        end = days.get_loc(decisions[i + 1]) + 1 if i + 1 < len(decisions) else len(days)
        book = BOOKS[lab[t]]
        w = pd.Series(book).reindex(weights.columns, fill_value=0.0)
        traded = 1.0 if held is None else float((w - held).abs().sum() / 2)
        seg = days[start:end]
        if len(seg) == 0:
            continue
        r = (rets.loc[seg, weights.columns] * w).sum(axis=1)
        r.iloc[0] -= COST * traded
        nav_ret.loc[seg] = r
        held = w
    nav_ret = nav_ret.dropna()
    nav_ret = nav_ret[nav_ret.index <= "2026-12-01"]

    def nav_of(pid: str) -> pd.Series:
        rows = con.execute(
            "SELECT ts, nav FROM portfolio_nav WHERE portfolio_id = ? ORDER BY ts", (pid,)
        ).fetchall()
        return pd.Series({pd.Timestamp(a): b for a, b in rows}).pct_change()

    others = {"ms-stack": nav_of("ms-stack"), "ms-trend-baseline": nav_of("ms-trend-baseline")}
    others["SPY"] = rets.SPY
    out: dict = {
        "window": [str(nav_ret.index[0].date()), str(nav_ret.index[-1].date())],
        "label_share": {
            "-".join(k): round(float(v), 3) for k, v in lab.value_counts(normalize=True).items()
        },
        "same_label_12m_later": round(float((lab == lab.shift(-12)).iloc[:-12].mean()), 3),
        "latest_label": "-".join(lab.iloc[-1]),
        "latest_label_since": None,
    }
    run = lab[::-1]
    since = run.index[0]
    for t, v in run.items():
        if v != lab.iloc[-1]:
            break
        since = t
    out["latest_label_since"] = str(since.date())

    def stats(r: pd.Series, rf: pd.Series) -> dict:
        nav = (1 + r).cumprod()
        years = len(r) / 252
        return {
            "cagr": round(float(nav.iloc[-1] ** (1 / years) - 1), 4),
            "sortino": round(sortino_d(r, rf), 3),
            "maxdd": round(float((nav / nav.cummax() - 1).min()), 4),
        }

    for name, other in others.items():
        df = pd.DataFrame({"dial": nav_ret, "other": other, "rf": cash_ret}).dropna()
        n, block = len(df), 63
        diffs = []
        a = df.to_numpy()
        for _ in range(2000):
            starts = rng.integers(0, n - block, size=n // block + 1)
            idx = np.concatenate([np.arange(s, s + block) for s in starts])[:n]
            d = pd.DataFrame(a[idx], columns=df.columns)
            diffs.append(sortino_d(d.dial, d.rf) - sortino_d(d.other, d.rf))
        halves = {
            h: round(sortino_d(x.dial, x.rf) - sortino_d(x.other, x.rf), 3)
            for h, x in (
                ("first", df[df.index < "2013-01-01"]),
                ("second", df[df.index >= "2013-01-01"]),
            )
        }
        diff = sortino_d(df.dial, df.rf) - sortino_d(df.other, df.rf)
        ci = [round(float(np.percentile(diffs, q)), 3) for q in (5, 95)]
        verdict = (
            "BEATS"
            if ci[0] > 0 and all(v > 0 for v in halves.values())
            else "LOSES TO"
            if ci[1] < 0 and all(v < 0 for v in halves.values())
            else "NOT DISTINGUISHABLE"
        )
        out[f"vs_{name}"] = {
            "common_window": [str(df.index[0].date()), str(df.index[-1].date())],
            "dial": stats(df.dial, df.rf),
            name: stats(df.other, df.rf),
            "sortino_diff": round(diff, 3),
            "ci90": ci,
            "halves": halves,
            "verdict": verdict,
        }
    return out


async def study_2(path: str, con: sqlite3.Connection) -> dict:
    db = InvestmentDB(path)
    try:
        labels = S.monthly_labels(await S.pit_labels(db))
        rets = await S.monthly_returns(db)
    finally:
        await db.close()
    spy, ief = series(con, "SPY"), series(con, "IEF")
    days = spy.index
    d = pd.DataFrame({"s": spy, "i": ief.reindex(days).ffill()}).pct_change()
    corr = d.s.rolling(756, min_periods=756).corr(d.i)
    ff = (
        series(con, "fed_funds_policy")
        .reindex(days.union(series(con, "fed_funds_policy").index))
        .ffill()
    )
    metas = {
        "M1_stock_bond_correlation_positive": corr,
        "M2_policy_rate_below_1pct": ff,
    }
    out = {}
    for name, x in metas.items():
        state = {}
        for m in rets.index:
            past = x[x.index < m].dropna()
            if past.empty:
                continue
            v = past.iloc[-1]
            state[m] = bool(v > 0) if name.startswith("M1") else bool(v < 1.0)
        meta = pd.Series(state)
        res = {}
        for variant in ("FOLLOW-META", "FOLLOW-META-ONLY"):
            rows, prev = [], {"book": None, "EQUAL": None}
            equal = dict.fromkeys(S.ASSETS, 0.25)
            for t in rets.index[rets.index >= "2001-01-01"]:
                lab, ms = labels.get(t), meta.get(t)
                hist = rets[rets.index < t].join(labels.rename("lab")).join(meta.rename("meta"))
                pool = hist[hist.meta == ms]
                if variant == "FOLLOW-META":
                    pool = pool[pool.lab == lab]
                if lab is None or ms is None or len(pool) < 12:
                    book = equal
                else:
                    best = pool[S.ASSETS].mean().idxmax()
                    book = {a: float(a == best) for a in S.ASSETS}
                row = {"t": t, "cash": rets.at[t, "cash"]}
                for k, w in (("book", book), ("EQUAL", equal)):
                    traded = (
                        1.0
                        if prev[k] is None
                        else sum(abs(w[a] - prev[k][a]) for a in S.ASSETS) / 2
                    )
                    row[k] = sum(w[a] * rets.at[t, a] for a in S.ASSETS) - COST * traded
                    prev[k] = w
                rows.append(row)
            books = pd.DataFrame(rows).set_index("t")
            boot = S.block_bootstrap(books, "book", "EQUAL")
            sub = {
                w: round(S.sortino(x.book, x.cash) - S.sortino(x.EQUAL, x.cash), 3)
                for w, x in (
                    ("2001-2013", books[books.index < "2014-01-01"]),
                    ("2014-2026", books[books.index >= "2014-01-01"]),
                )
            }
            res[variant] = {
                "book": {
                    "return": round(S.ann(books.book), 4),
                    "sortino": round(S.sortino(books.book, books.cash), 3),
                    "maxdd": round(S.maxdd(books.book), 4),
                },
                "equal": {
                    "return": round(S.ann(books.EQUAL), 4),
                    "sortino": round(S.sortino(books.EQUAL, books.cash), 3),
                },
                "vs_equal": boot,
                "subperiods": sub,
                "usable": boot["sortino_ci90"][0] > 0 and all(v > 0 for v in sub.values()),
            }
        res["share_on"] = round(float(meta[meta.index >= "2001-01-01"].mean()), 3)
        res["verdict"] = (
            "USABLE"
            if any(res[v]["usable"] for v in ("FOLLOW-META", "FOLLOW-META-ONLY"))
            else "NOT USABLE"
        )
        out[name] = res
    return out


def main(path: str) -> None:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    result = {"study_1_cadran": study_1(con), "study_2_meta": asyncio.run(study_2(path, con))}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "cadran_meta.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
