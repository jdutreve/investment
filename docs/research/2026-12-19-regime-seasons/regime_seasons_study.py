"""Run once — see PREREGISTRATION.md in this folder.

    uv run python docs/research/2026-12-19-regime-seasons/regime_seasons_study.py <db-copy>

Reads a COPY of the agent's database (the agent is the sole writer, ADR-004).
"""

import asyncio
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from investment.db.sqlite import InvestmentDB
from investment.market import regime as R

OUT = Path(__file__).parent / "results"
LABELS = [
    "rising-growth-rising-inflation",
    "rising-growth-falling-inflation",
    "falling-growth-rising-inflation",
    "falling-growth-falling-inflation",
    "uncertain",
]
ASSETS = ["SPY", "IEF", "GLD", "cash"]
COST = 0.0023
SPLIT = pd.Timestamp("2009-01-01")
rng = np.random.default_rng(20261219)


async def pit_labels(db: InvestmentDB) -> pd.Series:
    """The committed regime after each print, dated at that print."""
    thresholds = await R._load_thresholds(db)
    g = await R._history(db, R.GROWTH_TICKER)
    i = await R._history(db, R.INFLATION_TICKER)
    liq = await R._history(db, R.LIQUIDITY_TICKER)
    vix = await R._history(db, R.VIX_TICKER)
    state, current, out = R.EMPTY_STATE, None, {}
    for ts in sorted(set(g.ts) | set(i.ts)):
        res = R.step(
            state=state,
            current=current,
            print_ts=date.fromisoformat(ts),
            growth=g.asof_smoothed(ts, thresholds.smoothing_months),
            inflation=i.asof_smoothed(ts, thresholds.smoothing_months),
            liquidity=liq.asof(ts),
            vix_level=vix.asof(ts).level,
            thresholds=thresholds,
        )
        state = res.state
        if res.commit is not None:
            current = R.CurrentRegime("x", res.commit.regime_type_id, 0.0, ())
        if current is not None:
            out[pd.Timestamp(ts)] = current.regime_type_id
    return pd.Series(out).sort_index()


def monthly_labels(prints: pd.Series) -> pd.Series:
    months = pd.date_range(prints.index[0] + pd.offsets.MonthBegin(1), "2026-11-01", freq="MS")
    # in force at the month's first day: the last print STRICTLY before it
    return pd.Series([prints[prints.index < m].iloc[-1] for m in months], index=months)


def log_loss(train: pd.DataFrame, test: pd.DataFrame, conditional: bool) -> float:
    losses = []
    for _, row in test.iterrows():
        pool = train[train.now == row.now] if conditional else train
        counts = pool.later.value_counts().reindex(LABELS, fill_value=0) + 1
        losses.append(-np.log(counts[row.later] / counts.sum()))
    return float(np.mean(losses))


def study_a(labels: pd.Series) -> dict:
    result = {}
    for h in (3, 6, 12):
        pairs = pd.DataFrame({"now": labels, "later": labels.shift(-h)}).dropna()
        first, second = pairs[pairs.index < SPLIT], pairs[pairs.index >= SPLIT]
        scores = {
            "fit_1991_2008_score_2009_2026": {
                "conditional": log_loss(first, second, True),
                "unconditional": log_loss(first, second, False),
            },
            "fit_2009_2026_score_1991_2008": {
                "conditional": log_loss(second, first, True),
                "unconditional": log_loss(second, first, False),
            },
        }
        informative = all(s["conditional"] < s["unconditional"] for s in scores.values())
        persistence = {
            lab: round(float((pairs[pairs.now == lab].later == lab).mean()), 3) for lab in LABELS
        }
        result[f"{h}m"] = {
            "scores": scores,
            "verdict": "INFORMATIVE" if informative else "NOT INFORMATIVE",
            "persistence": persistence,
            "n_pairs": len(pairs),
        }
    return result


async def monthly_returns(db: InvestmentDB) -> pd.DataFrame:
    cols = {}
    for t in ("SPY", "IEF", "GLD"):
        rows = await db.query("SELECT ts, level FROM market_data WHERE ticker = :t", t=t)
        s = pd.Series({pd.Timestamp(r["ts"]): r["level"] for r in rows}).sort_index()
        cols[t] = s.resample("MS").first()
    rows = await db.query("SELECT ts, level FROM market_data WHERE ticker = '^IRX'")
    irx = pd.Series({pd.Timestamp(r["ts"]): r["level"] for r in rows}).sort_index()
    px = pd.DataFrame(cols)
    rets = px.shift(-1) / px - 1  # return over the month starting at the index
    rets["cash"] = irx.resample("MS").first() / 100 / 12
    return rets.dropna()


def run_books(labels: pd.Series, rets: pd.DataFrame) -> pd.DataFrame:
    rows, prev = [], {"FOLLOW": None, "CONTRARIAN": None, "EQUAL": None}
    equal = dict.fromkeys(ASSETS, 0.25)
    for t in rets.index[rets.index >= "2001-01-01"]:
        lab = labels.get(t)
        past = rets[(rets.index < t)].join(labels.rename("lab"), how="inner")
        same = past[past.lab == lab][ASSETS]
        if lab is None or len(same) < 12:
            books = {"FOLLOW": equal, "CONTRARIAN": equal, "EQUAL": equal}
        else:
            means = same.mean()
            books = {
                "FOLLOW": {a: float(a == means.idxmax()) for a in ASSETS},
                "CONTRARIAN": {a: float(a == means.idxmin()) for a in ASSETS},
                "EQUAL": equal,
            }
        row = {"t": t}
        for name, w in books.items():
            gross = sum(w[a] * rets.at[t, a] for a in ASSETS)
            traded = (
                1.0 if prev[name] is None else sum(abs(w[a] - prev[name][a]) for a in ASSETS) / 2
            )
            row[name] = gross - COST * traded
            prev[name] = w
        row["cash"] = rets.at[t, "cash"]
        rows.append(row)
    return pd.DataFrame(rows).set_index("t")


def sortino(r: pd.Series, rf: pd.Series) -> float:
    ex = r - rf
    down = np.sqrt((np.minimum(ex, 0) ** 2).mean())
    return float(ex.mean() / down * np.sqrt(12)) if down > 0 else float("nan")


def ann(r: pd.Series) -> float:
    return float((1 + r).prod() ** (12 / len(r)) - 1)


def maxdd(r: pd.Series) -> float:
    nav = (1 + r).cumprod()
    return float((nav / nav.cummax() - 1).min())


def block_bootstrap(df: pd.DataFrame, a: str, b: str, draws: int = 5000) -> dict:
    n, p = len(df), 1 / 12
    sdiff, rdiff = [], []
    for _ in range(draws):
        idx, i = [], int(rng.integers(n))
        while len(idx) < n:
            idx.append(i)
            i = int(rng.integers(n)) if rng.random() < p else (i + 1) % n
        s = df.iloc[idx]
        sdiff.append(sortino(s[a], s.cash) - sortino(s[b], s.cash))
        rdiff.append(ann(s[a]) - ann(s[b]))
    point = sortino(df[a], df.cash) - sortino(df[b], df.cash)
    return {
        "sortino_diff": round(point, 3),
        "sortino_ci90": [round(float(np.percentile(sdiff, q)), 3) for q in (5, 95)],
        "return_diff": round(ann(df[a]) - ann(df[b]), 4),
        "return_ci90": [round(float(np.percentile(rdiff, q)), 4) for q in (5, 95)],
    }


def study_b(labels: pd.Series, rets: pd.DataFrame) -> dict:
    books = run_books(labels, rets)
    windows = {
        "2001-2026": books,
        "2001-2013": books[books.index < "2014-01-01"],
        "2014-2026": books[books.index >= "2014-01-01"],
    }
    stats = {
        w: {
            k: {
                "return": round(ann(d[k]), 4),
                "sortino": round(sortino(d[k], d.cash), 3),
                "maxdd": round(maxdd(d[k]), 4),
            }
            for k in ("FOLLOW", "CONTRARIAN", "EQUAL")
        }
        for w, d in windows.items()
    }
    pairs = [("CONTRARIAN", "EQUAL"), ("CONTRARIAN", "FOLLOW"), ("FOLLOW", "EQUAL")]
    boot = {f"{a}-{b}": block_bootstrap(books, a, b) for a, b in pairs}
    sub = {
        f"{a}-{b}": {
            w: round(sortino(d[a], d.cash) - sortino(d[b], d.cash), 3)
            for w, d in windows.items()
            if w != "2001-2026"
        }
        for a, b in pairs
    }

    def wins(a: str, b: str) -> bool:
        return boot[f"{a}-{b}"]["sortino_ci90"][0] > 0 and all(
            v > 0 for v in sub[f"{a}-{b}"].values()
        )

    if wins("CONTRARIAN", "EQUAL") and wins("CONTRARIAN", "FOLLOW"):
        verdict = "EXPLOITABLE INVERSION"
    elif wins("FOLLOW", "EQUAL") and boot["CONTRARIAN-FOLLOW"]["sortino_ci90"][1] < 0:
        verdict = "PERSISTENT RANKING"
    else:
        verdict = "NEITHER"

    joined = rets.join(labels.rename("lab"), how="inner")
    halves = {}
    for lab in LABELS:
        a = joined[(joined.lab == lab) & (joined.index < SPLIT)][ASSETS].mean()
        b = joined[(joined.lab == lab) & (joined.index >= SPLIT)][ASSETS].mean()
        halves[lab] = {
            "spearman": round(float(a.rank().corr(b.rank())), 2),
            "first_half_order": list(a.sort_values(ascending=False).index),
            "second_half_order": list(b.sort_values(ascending=False).index),
        }
    held = run_books(labels, rets)  # same books; months the label had history
    return {
        "stats": stats,
        "bootstrap_whole": boot,
        "sortino_diff_subperiods": sub,
        "verdict": verdict,
        "halves": halves,
        "months": len(held),
    }


async def main(path: str) -> None:
    db = InvestmentDB(path)
    try:
        prints = await pit_labels(db)
        labels = monthly_labels(prints)
        rets = await monthly_returns(db)
    finally:
        await db.close()
    result = {
        "label_window": [str(labels.index[0].date()), str(labels.index[-1].date())],
        "label_share": labels.value_counts(normalize=True).round(3).to_dict(),
        "study_a": study_a(labels),
        "study_b": study_b(labels, rets),
    }
    OUT.mkdir(exist_ok=True)
    (OUT / "regime_seasons.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
