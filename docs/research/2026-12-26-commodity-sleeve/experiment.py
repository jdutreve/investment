"""Commodities or oil in the tight-flat book. Protocol: PREREGISTRATION.md.

Usage: experiment.py DB_COPY. No global, rule or live row is touched.
"""

import asyncio
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yfinance as yf

from investment.db.sqlite import InvestmentDB
from investment.mechanical import book_nav, ratios
from investment.mechanical import market_signal as ms

FLAT = "credit-spread-tight-yield-curve-flat"
START = date(1993, 11, 1)
SLOT = "IWN"  # absent from the tight-flat book: X rides production's overlay under its name
BAR = 0.05 / 4
SEED, DRAWS, CHUNK, BLOCK = 20261226, 2000, 250, 63


def sortino(excess: np.ndarray) -> Any:
    return excess.mean(-1) / np.sqrt((np.minimum(excess, 0) ** 2).mean(-1)) * np.sqrt(252)


def paired_bootstrap(a: pd.Series, b: pd.Series, rf: pd.Series) -> dict[str, Any]:
    """`a` minus `b`, both arms resampled on the same moving blocks."""
    generator = np.random.default_rng(SEED)
    index = a.index.intersection(b.index)
    free = rf.reindex(index).ffill().to_numpy()[1:]
    ra, rb = a.loc[index].pct_change().to_numpy()[1:], b.loc[index].pct_change().to_numpy()[1:]
    ea, eb, la, lb = ra - free, rb - free, np.log1p(ra), np.log1p(rb)
    days = len(ea)
    s_parts, r_parts = [], []
    for _ in range(0, DRAWS, CHUNK):
        starts = generator.integers(0, days - BLOCK, size=(CHUNK, days // BLOCK + 1))
        drawn = (starts[:, :, None] + np.arange(BLOCK)).reshape(CHUNK, -1)[:, :days]
        s_parts.append(sortino(ea[drawn]) - sortino(eb[drawn]))
        r_parts.append((la[drawn].mean(-1) - lb[drawn].mean(-1)) * 252)
    out = {}
    for name, point, parts in (
        ("sortino", float(sortino(ea) - sortino(eb)), s_parts),
        ("log_return_per_year", float((la.mean() - lb.mean()) * 252), r_parts),
    ):
        deltas = np.concatenate(parts)
        out[name] = {
            "delta": point,
            "p05": float(np.quantile(deltas, 0.05)),
            "p95": float(np.quantile(deltas, 0.95)),
            "share_at_or_below_zero": float((deltas <= 0).mean()),
        }
    return out


def yahoo(ticker: str) -> pd.Series:
    p = yf.Ticker(ticker).history(period="max", auto_adjust=True)["Close"].dropna()
    p.index = pd.DatetimeIndex(p.index.tz_localize(None).normalize())
    return p


async def main() -> None:
    db = InvestmentDB(sys.argv[1])
    try:
        rf = await ratios.load_rf_daily(db)
        s = await ms.load_series(db)
        djp = await ratios.load_price(db, "DJP")
        wti = (await ratios.load_price(db, "DCOILWTICO")).dropna()
        run = await ms.run_market_signal(db, start=START, end=s.calendar[-1].date(), series=s)
    finally:
        await db.close()

    free = rf.reindex(djp.index).ffill().fillna(0.0)
    carried = djp.pct_change().fillna(0.0) + free.where(djp.index < pd.Timestamp("2006-06-06"), 0.0)
    prices = dict(s.prices) | {
        "DJP": djp,
        "DJP-CARRY": (1 + carried).cumprod(),
        "USO": yahoo("USO"),
        "XLE": yahoo("XLE"),
    }
    shock = wti / wti.shift(126) - 1 >= 0.40

    def shares_of(x: str) -> tuple[dict[pd.Timestamp, float], pd.Timestamp]:
        p = prices[x].dropna()
        lines = [p.rolling(w, min_periods=w).mean().shift(1) for w in ms.MA_WINDOWS]
        prev, warm = p.shift(1), lines[-1].dropna().index[0]
        out: dict[pd.Timestamp, float] = {}
        for d in run.decisions:
            i = p.index.searchsorted(d.date)
            if d.date >= warm and i < len(p):
                day = p.index[i]
                out[d.date] = ms.trend_read(
                    float(prev.loc[day]), [float(line.loc[day]) for line in lines]
                ).share
        return out, min(out)

    def nav_with(x: str | None, only_in_shock: bool = False) -> tuple[pd.Series, pd.Timestamp, int]:
        reads, first = shares_of(x) if x else ({}, pd.Timestamp(START))
        cps: dict[pd.Timestamp, dict[str, float]] = {}
        previous, seated = None, 0
        for d in run.decisions:
            shares = {t: r.share for t, r in d.trend.items()}
            book = ms.BOOKS[d.held]
            known = shock.loc[: d.date - pd.Timedelta(days=1)]
            active = not only_in_shock or (len(known) > 0 and bool(known.iloc[-1]))
            if x and d.held == FLAT and d.date in reads and active:
                seated += 1
                target = ms.apply_trend_overlay(
                    {"SPY": 60.0, "GLD": 30.0, SLOT: 10.0}, shares | {SLOT: reads[d.date]}
                )
                target = {(x if k == SLOT else k): v for k, v in target.items()}
            else:
                target = ms.apply_trend_overlay(book, shares)
            if target != previous:
                cps[d.date] = target
            previous = target
        executed = book_nav.executed_targets(cps, s.calendar)
        nav, _ = book_nav.shadow_book_nav(executed, prices, s.rf, ms.COST_BPS, s.calendar)
        return nav.dropna(), first, seated

    stack = run.nav.dropna()
    check, _, _ = nav_with(None)
    assert np.allclose(check.loc[stack.index].to_numpy(), stack.to_numpy(), atol=1e-9)

    out: dict[str, Any] = {"end": str(stack.index[-1].date()), "arms": {}}
    for name, x, only in (
        ("DJP", "DJP", False),
        ("USO", "USO", False),
        ("XLE", "XLE", False),
        ("DJP-SHOCK", "DJP", True),
        ("DJP-CARRY", "DJP-CARRY", False),
    ):
        nav, first, n = nav_with(x, only)
        a, b = nav.loc[first:], stack.loc[first:]
        mid = a.index[len(a) // 2]
        boot = paired_bootstrap(a, b, rf)
        halves = [
            paired_bootstrap(a.loc[w], b.loc[w], rf)["sortino"]["delta"]
            for w in (slice(None, mid), slice(mid, None))
        ]
        d, p = boot["sortino"]["delta"], boot["sortino"]["share_at_or_below_zero"]
        reading = (
            "BETTER"
            if d > 0 and p <= BAR and min(halves) > 0
            else "WORSE"
            if d < 0 and 1 - p <= BAR and max(halves) < 0
            else "NOT DISTINGUISHABLE"
        )
        mv, mb = book_nav.nav_metrics(a, rf), book_nav.nav_metrics(b, rf)
        out["arms"][name] = {
            "from": str(first.date()),
            "decisions": n,
            "boot": boot,
            "halves": halves,
            "reading": reading,
            "cagr": [mv.cagr, mb.cagr],
            "sortino": [mv.sortino, mb.sortino],
            "maxdd": [mv.max_drawdown, mb.max_drawdown],
        }
        q = boot["sortino"]
        print(
            f"{name:10s} {first.date()} n={n:3d} dSortino {d:+.3f} "
            f"[{q['p05']:+.3f},{q['p95']:+.3f}] P<=0 {p:.3f} "
            f"halves {halves[0]:+.3f}/{halves[1]:+.3f} "
            f"cagr {100 * mv.cagr:.2f}/{100 * mb.cagr:.2f} "
            f"sortino {mv.sortino:.3f}/{mb.sortino:.3f} "
            f"dd {100 * mv.max_drawdown:.1f}/{100 * mb.max_drawdown:.1f} {reading}"
        )

    print("\nPART 2: % return after the shock, 63 | 252 sessions")
    assets = ["SPY", "IEF", "GLD", "DJP", "USO", "XLE"]
    fwd = {
        (t, h): prices[t].dropna().shift(-h) / prices[t].dropna() - 1
        for t in assets
        for h in (63, 252)
    }
    on = shock[shock].index
    episodes = [t for t in on if not shock.loc[:t].iloc[-253:-1].any()]
    rows = []
    for t in episodes:
        row: dict[str, Any] = {"date": str(t.date()), "wti": round(float(wti.loc[t]), 1)}
        for (a, h), f in fwd.items():
            i = f.index.searchsorted(t)
            row[f"{a}{h}"] = (
                round(100 * float(f.iloc[i]), 1) if f.index[0] <= t and i < len(f) else None
            )
        rows.append(row)
    table = pd.DataFrame(rows)
    print(table.to_string())
    usual = {f"{a}{h}": round(100 * float(f.loc["1992":].mean()), 1) for (a, h), f in fwd.items()}
    print("mean ", table.drop(columns=["date", "wti"]).astype(float).mean().round(1).to_dict())
    print("usual", usual)

    print("\nPART 3: monthly correlation with SPY")
    m = pd.DataFrame(
        {t: prices[t].dropna().resample("ME").last().pct_change() for t in assets}
    ).dropna()
    worst = m[m["SPY"].le(m["SPY"].quantile(0.10))]
    print(str(m.index[0].date()), len(m), "months; all:", m.corr().SPY.round(2).to_dict())
    print("with GLD:", m.corr().GLD.round(2).to_dict())
    print("mean % in SPY's worst tenth:", (100 * worst.mean()).round(1).to_dict())
    print(
        "yearly return %, volatility %:",
        {
            t: (
                round(100 * ((1 + m[t]).prod() ** (12 / len(m)) - 1), 1),
                round(100 * m[t].std() * 12**0.5, 1),
            )
            for t in assets
        },
    )
    out |= {"episodes": rows, "usual": usual}
    Path(__file__).with_name("summary.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    asyncio.run(main())
