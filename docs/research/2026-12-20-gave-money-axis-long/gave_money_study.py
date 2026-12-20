"""Run once — see PREREGISTRATION.md in this folder.

uv run python docs/research/2026-12-20-gave-money-axis-long/gave_money_study.py <db-copy> <data-dir>

<data-dir> as for docs/research/2026-12-20-gave-growth-axis-long, plus GS10.json
and CPIAUCSL.json from FRED.
"""

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
START = pd.Timestamp("1975-01-01")
SPLIT = pd.Timestamp("2000-01-01")
rng = np.random.default_rng(20261220)


def fred(data: Path, series_id: str) -> pd.Series:
    rows = json.loads((data / f"{series_id}.json").read_text())
    return pd.Series(
        {pd.Timestamp(d): float(v) for d, v in rows if v != "."}, dtype=float
    ).sort_index()


def db_monthly(db: str, ticker: str) -> pd.Series:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = con.execute(
        "SELECT ts, level FROM market_data WHERE ticker = ? AND level IS NOT NULL", (ticker,)
    ).fetchall()
    s = pd.Series({pd.Timestamp(t[:10]): v for t, v in rows}, dtype=float).sort_index()
    return s.groupby(s.index.to_period("M")).mean().to_timestamp()


def bond_returns(gs10: pd.Series) -> pd.Series:
    """10-year constant-maturity total return: last month's par bond (semi-annual
    coupon = last month's yield) repriced at this month's yield, a month older."""
    c, y = gs10.shift(1) / 100, gs10 / 100
    n = 2 * (10 - 1 / 12)
    price = c / y * (1 - (1 + y / 2) ** -n) + (1 + y / 2) ** -n
    return (price - 1 + c / 12).dropna()


def spells(flag: pd.Series) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    f = flag.astype(bool)
    run = (f != f.shift()).cumsum()
    return [(g.index[0], g.index[-1]) for _, g in f[f].groupby(run[f])]


def false_signals(printed: pd.Series, high: pd.Series) -> dict:
    near = high.astype(float).rolling(25, center=True, min_periods=1).max().astype(bool)
    sp = spells(printed)
    false = [s for s in sp if not near[s[0] : s[1]].any()]
    episodes = spells(high[high.index >= START])
    seen = [bool(printed[a - pd.DateOffset(months=12) : b].any()) for a, b in episodes]
    return {
        "printed_share": round(float(printed.mean()), 3),
        "printed_spells": [f"{a:%Y-%m}..{b:%Y-%m}" for a, b in sp],
        "false_signals": len(false),
        "false_spells": [f"{a:%Y-%m}..{b:%Y-%m}" for a, b in false],
        "high_inflation_episodes": [f"{a:%Y-%m}..{b:%Y-%m}" for a, b in episodes],
        "episodes_seen": int(sum(seen)),
    }


def gap(f: pd.Series, y: pd.Series) -> float:
    return float(y[f].mean() - y[~f].mean())


def gaps_ci(printed: pd.Series, m: pd.DataFrame, control: pd.Series | None) -> dict:
    d = m.assign(p=printed.astype(bool))
    if control is not None:
        d = d.assign(c=control.astype(bool))
    d = d.dropna()

    def stats(x: pd.DataFrame) -> dict:
        out = {
            "cpi_yoy": gap(x.p, x.cpi),
            "cpi_accel_12m": gap(x.p, x.accel),
            "real_bill_rate": -gap(x.p, x.real),
        }
        if control is not None:
            out["vs_gold_alone"] = out["cpi_yoy"] - gap(x.c, x.cpi)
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


def perf(r: pd.Series) -> dict:
    r = r.dropna()
    nav = (1 + r).cumprod()
    return {
        "cagr_pct": round(100 * (nav.iloc[-1] ** (12 / len(r)) - 1), 2),
        "max_dd_pct": round(100 * float((nav / nav.cummax() - 1).min()), 1),
        "worst_12m_pct": round(100 * float((nav / nav.shift(12) - 1).min()), 1),
    }


def main(db: str, data_dir: str) -> None:
    data = Path(data_dir)
    gold = db_monthly(db, "GLD")
    bond_r = bond_returns(fred(data, "GS10"))
    bonds = (1 + bond_r).cumprod()
    cpi, tb3, wti = (fred(data, s) for s in ("CPIAUCSL", "TB3MS", "WTISPLC"))
    idx = gold.index.intersection(bonds.index).intersection(cpi.index)
    ratio = (bonds / gold).reindex(idx)
    ref = ratio.rolling(84, min_periods=84).mean()
    printed = (ratio < ref).where(ref.notna())
    gold_ref = gold.reindex(idx).rolling(84, min_periods=84).mean()
    gold_alone = (gold.reindex(idx) > gold_ref).where(gold_ref.notna())
    cpi_yoy = (cpi / cpi.shift(12) - 1) * 100
    m = pd.DataFrame(
        {
            "cpi": cpi_yoy.reindex(idx),
            "accel": (cpi_yoy - cpi_yoy.shift(12)).reindex(idx),
            "real": (tb3 - cpi_yoy).reindex(idx),
        }
    )
    window = idx[idx >= START]
    p, g, m = printed.loc[window].astype(bool), gold_alone.loc[window].astype(bool), m.loc[window]
    high = m.cpi > 4
    out: dict = {"window": [f"{window[0]:%Y-%m}", f"{window[-1]:%Y-%m}"], "months": len(window)}
    out["gave_money_axis"] = {
        "false_signals": false_signals(p, high),
        "coincident": gaps_ci(p, m, g),
    }
    out["C_gold_alone"] = {
        "false_signals": false_signals(g, high),
        "coincident": gaps_ci(g, m, None),
    }

    # D. the dial, with the companion study's growth axis
    sh = pd.read_csv(data / "shiller.csv")
    sh.index = pd.to_datetime(sh.Date.map(lambda x: f"{int(x)}-{round((x - int(x)) * 100):02d}-01"))
    sh = sh[["P", "D"]].astype(float)
    spy = db_monthly(db, "SPY")
    j = sh.index[-1]
    spx = pd.concat([sh.P, spy[spy.index > j] / spy[j] * sh.P[j]])
    div = (sh.D / 12 / sh.P).reindex(spx.index)
    eq_r = (spx.pct_change() + div).where(div.notna(), spy.pct_change().reindex(spx.index))
    g_ratio = (spx / wti).dropna()
    g_ref = g_ratio.rolling(84, min_periods=84).mean()
    growth = (g_ratio > g_ref).where(g_ref.notna())
    rets = pd.DataFrame(
        {
            "spx": eq_r,
            "gold": gold.pct_change(),
            "cash": tb3 / 100 / 12,
            "bonds": bond_r,
        }
    ).reindex(window)
    quadrant = pd.DataFrame({"g": growth.reindex(window), "p": printed.reindex(window)})
    asset = np.select(
        [
            (quadrant.g == 1) & (quadrant.p == 0),
            (quadrant.g == 1) & (quadrant.p == 1),
            (quadrant.g == 0) & (quadrant.p == 1),
        ],
        ["spx", "gold", "cash"],
        "bonds",
    )
    held = pd.Series(asset, index=window).shift(1)
    dial = pd.Series(
        [rets.at[t, a] if isinstance(a, str) else np.nan for t, a in held.items()], index=window
    )
    out["allocation"] = {
        "gave_dial": perf(dial),
        "equal_weight_4": perf(rets.mean(axis=1)[held.notna()]),
        "spx_60_bonds_40": perf((0.6 * rets.spx + 0.4 * rets.bonds)[held.notna()]),
        "spx_held": perf(rets.spx[held.notna()]),
        "months_per_asset": pd.Series(asset).value_counts().to_dict(),
    }
    out["today"] = {"money": "PRINTED" if p.iloc[-1] else "SOLID"}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "gave_money.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


main(sys.argv[1], sys.argv[2])
