"""Run once — see PREREGISTRATION.md in this folder.

uv run python docs/research/2026-12-20-gave-growth-axis-long/gave_long_study.py <db-copy> <data-dir>

<data-dir> holds Shiller's monthly data as shiller.csv (Date, P, D, CPI) and
the FRED series WTISPLC, INDPRO, UNRATE, USREC, TB3MS as <id>.json
([[date, value], ...]); they are not in the repository.
"""

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
START = pd.Timestamp("1953-01-01")
SPLIT = pd.Timestamp("1990-01-01")
rng = np.random.default_rng(20261220)


def fred(data: Path, series_id: str) -> pd.Series:
    rows = json.loads((data / f"{series_id}.json").read_text())
    return pd.Series(
        {pd.Timestamp(d): float(v) for d, v in rows if v != "."}, dtype=float
    ).sort_index()


def shiller(data: Path) -> pd.DataFrame:
    s = pd.read_csv(data / "shiller.csv")
    s.index = pd.to_datetime(s.Date.map(lambda x: f"{int(x)}-{round((x - int(x)) * 100):02d}-01"))
    return s[["P", "D"]].astype(float)


def spy_monthly(db: str) -> pd.Series:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = con.execute(
        "SELECT ts, level FROM market_data WHERE ticker = 'SPY' AND level IS NOT NULL"
    ).fetchall()
    s = pd.Series({pd.Timestamp(t[:10]): v for t, v in rows}, dtype=float).sort_index()
    return s.groupby(s.index.to_period("M")).mean().to_timestamp()


def spells(weak: pd.Series) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    w = weak.astype(bool)
    run = (w != w.shift()).cumsum()
    return [(g.index[0], g.index[-1]) for _, g in w[w].groupby(run[w])]


def recessions(rec: pd.Series) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    return spells(rec.astype(bool))


def false_signals(weak: pd.Series, rec: pd.Series) -> dict:
    r = rec.astype(bool)
    near = r.rolling(25, center=True, min_periods=1).max().astype(bool)  # +-12 months
    sp = spells(weak)
    confirmed = [s for s in sp if near[s[0] : s[1]].any()]
    seen = []
    for a, b in recessions(r[r.index >= START]):
        seen.append(bool(weak[a - pd.DateOffset(months=12) : b].any()))
    return {
        "weak_share": round(float(weak.mean()), 3),
        "weak_spells": len(sp),
        "false_signals": len(sp) - len(confirmed),
        "false_spells": [f"{a:%Y-%m}..{b:%Y-%m}" for a, b in sp if (a, b) not in confirmed],
        "recessions": len(seen),
        "recessions_seen": int(sum(seen)),
    }


def gap(f: pd.Series, y: pd.Series) -> float:
    return float(y[f].mean() - y[~f].mean())


def gaps_ci(weak: pd.Series, m: pd.DataFrame, against: pd.Series | None = None) -> dict:
    """Recession rate WEAK minus STRONG, INDPRO y/y STRONG minus WEAK, UNRATE past
    12-month change WEAK minus STRONG; with a second signal, the recession gap of
    `weak` minus that of `against`."""
    d = m.assign(w=weak.astype(bool))
    if against is not None:
        d = d.assign(a=against.astype(bool))
    d = d.dropna()

    def stats(x: pd.DataFrame) -> dict:
        out = {
            "recession": gap(x.w, x.rec),
            "indpro": -gap(x.w, x.indpro),
            "unrate": gap(x.w, x.dunrate),
        }
        if against is not None:
            out["vs_control"] = out["recession"] - gap(x.a, x.rec)
        return out

    n, b = len(d), 24
    draws: dict[str, list[float]] = {k: [] for k in stats(d)}
    for _ in range(2000):
        starts = rng.integers(0, n - b, size=n // b + 1)
        idx = np.concatenate([np.arange(s, s + b) for s in starts])[:n]
        for k, v in stats(d.iloc[idx]).items():
            if not np.isnan(v):
                draws[k].append(v)
    full, h1, h2 = stats(d), stats(d[d.index < SPLIT]), stats(d[d.index >= SPLIT])
    return {
        k: {
            "gap": round(full[k], 3),
            "ci90": [round(float(np.percentile(draws[k], q)), 3) for q in (5, 95)],
            "halves": [round(h1[k], 3), round(h2[k], 3)],
        }
        for k in full
    }


def allocation(hold_equity: pd.Series, eq_ret: pd.Series, bill_ret: pd.Series) -> dict:
    held = hold_equity.astype(bool).shift(1)  # decided on month t, held in t+1
    r = pd.Series(np.where(held, eq_ret, bill_ret), index=eq_ret.index)[held.notna()].dropna()
    nav = (1 + r).cumprod()
    years = len(r) / 12
    return {
        "cagr_pct": round(100 * (nav.iloc[-1] ** (1 / years) - 1), 2),
        "max_dd_pct": round(100 * float((nav / nav.cummax() - 1).min()), 1),
        "worst_12m_pct": round(100 * float((nav / nav.shift(12) - 1).min()), 1),
        "share_in_equity": round(float(held[held.notna()].astype(float).mean()), 3),
    }


def main(db: str, data_dir: str) -> None:
    data = Path(data_dir)
    sh = shiller(data)
    spy = spy_monthly(db)
    junction = sh.index[-1]
    tail = spy[spy.index > junction] / spy[junction] * sh.P[junction]
    spx = pd.concat([sh.P, tail])
    wti = fred(data, "WTISPLC")
    rec, indpro, unrate, tb3 = (fred(data, s) for s in ("USREC", "INDPRO", "UNRATE", "TB3MS"))

    idx = wti.index[wti.index >= pd.Timestamp("1946-01-01")]
    idx = idx[idx <= min(rec.index[-1], spx.index[-1])]
    ratio = (spx / wti).reindex(idx)
    m = pd.DataFrame(
        {
            "rec": rec.reindex(idx),
            "indpro": (indpro / indpro.shift(12) - 1).reindex(idx) * 100,
            "dunrate": (unrate - unrate.shift(12)).reindex(idx),
        }
    )

    def below_mean(s: pd.Series, months: int) -> pd.Series:
        ref = s.rolling(months, min_periods=months).mean()
        return (s < ref).where(ref.notna())

    signals = {
        "gave_84m_mean": below_mean(ratio, 84),
        "84m_median": (ratio < ratio.rolling(84, min_periods=84).median()),
        "72m_mean": below_mean(ratio, 72),
        "60m_mean": below_mean(ratio, 60),
        "C1_spx_alone": below_mean(spx.reindex(idx), 84),
        "C2_oil_alone": below_mean(1 / wti.reindex(idx), 84),
    }
    window = idx[idx >= START]
    m = m.loc[window]
    out: dict = {"window": [f"{window[0]:%Y-%m}", f"{window[-1]:%Y-%m}"], "months": len(window)}
    control = signals["C1_spx_alone"].loc[window]
    for name, s in signals.items():
        weak = s.loc[window].astype(bool)
        out[name] = {
            "false_signals": false_signals(weak, rec.reindex(window)),
            "coincident": gaps_ci(
                weak,
                m,
                against=control if name == "gave_84m_mean" else None,
            ),
        }

    # D. allocation, monthly averages for every arm, no cost
    div = (sh.D / 12 / sh.P).reindex(spx.index)
    eq_ret = (spx.pct_change() + div).where(div.notna(), spy.pct_change().reindex(spx.index))
    eq_ret, bill = eq_ret.reindex(window), (tb3 / 100 / 12).reindex(window)
    spx_w = spx.reindex(window)
    out["allocation"] = {
        "gave_growth_axis": allocation(
            ~signals["gave_84m_mean"].loc[window].astype(bool), eq_ret, bill
        ),
        "buy_and_hold": allocation(pd.Series(True, index=window), eq_ret, bill),
        "spx_above_10m_mean": allocation(
            spx_w > spx.rolling(10).mean().reindex(window), eq_ret, bill
        ),
    }
    out["today"] = "WEAK" if signals["gave_84m_mean"].iloc[-1] else "STRONG"
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "gave_long.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


main(sys.argv[1], sys.argv[2])
