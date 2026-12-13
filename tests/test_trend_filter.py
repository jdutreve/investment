"""The stack's trend filter on a static portfolio (`mechanical/trend_filter.py`)
and the dollar valuation of a sleeve quoted in euros (`ratios.load_price_usd`)."""

from collections.abc import AsyncIterator
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from investment.db.sqlite import InvestmentDB
from investment.mechanical import ratios, snapshots, trend_filter
from investment.mechanical.market_signal import MA_WINDOWS

DAY = pd.Timestamp("2026-06-01")


def _flat(level: float) -> pd.Series:
    return pd.Series([level], index=[DAY])


def _targets(prices: dict[str, float], averages: dict[str, float], book: dict[str, float]):
    return trend_filter.filtered_targets(
        book,
        [DAY],
        {k: _flat(v) for k, v in prices.items()},
        {w: {k: _flat(v) for k, v in averages.items()} for w in MA_WINDOWS},
    )[DAY]


def test_a_sleeve_below_both_lines_moves_whole_to_the_haven() -> None:
    target = _targets(
        {"TLT": 90.0, "GLD": 110.0, "IEF": 100.0},
        {"TLT": 100.0, "GLD": 100.0, "IEF": 99.0},
        {"TLT": 40.0, "GLD": 40.0, "cash": 20.0},
    )
    assert target == {"IEF": 40.0, "GLD": 40.0, "cash": 20.0}


def test_when_the_haven_is_below_both_lines_the_sleeve_goes_to_cash() -> None:
    target = _targets(
        {"SPY": 90.0, "IEF": 90.0},
        {"SPY": 100.0, "IEF": 100.0},
        {"SPY": 100.0},
    )
    assert target == {"cash": 100.0}


def test_one_line_breached_moves_half() -> None:
    """Each average is one vote: above the 150-day line and below the 300-day,
    half the sleeve moves."""
    target = trend_filter.filtered_targets(
        {"SPY": 100.0},
        [DAY],
        {"SPY": _flat(100.0), "IEF": _flat(110.0)},
        {
            150: {"SPY": _flat(95.0), "IEF": _flat(100.0)},
            300: {"SPY": _flat(105.0), "IEF": _flat(100.0)},
        },
    )[DAY]
    assert target == {"SPY": 50.0, "IEF": 50.0}


def test_a_rising_market_is_held_whole_and_pays_only_its_entry() -> None:
    index = pd.bdate_range("2020-01-01", periods=max(MA_WINDOWS) + 300)
    rising = pd.Series(100.0 * np.cumprod(np.full(len(index), 1.0004)), index=index)
    nav = trend_filter.filtered_nav(
        {"SPY": 100.0}, {"SPY": rising, "IEF": rising}, pd.Series(0.0, index=index), 23.0
    )
    assert not nav.empty
    assert nav.index[0] >= index[max(MA_WINDOWS)]  # starts once the longest average is warm
    growth = rising[nav.index[-1]] / rising[nav.index[0]]
    assert nav.iloc[-1] / nav.iloc[0] == pytest.approx(growth, rel=5e-3)


@pytest.fixture
async def db(tmp_path: Path) -> AsyncIterator[InvestmentDB]:
    conn = InvestmentDB(tmp_path / "t.db")
    yield conn
    await conn.close()


async def test_a_euro_quote_is_valued_in_dollars_at_the_last_known_rate(
    db: InvestmentDB,
) -> None:
    for ticker, cls, currency in (("IUSQ.DE", "OWNER_FUND", "EUR"), ("DEXUSEU", "FX", "USD")):
        await db.command(
            "INSERT INTO allowed_tickers (ticker, asset_class, currency, source, transform, "
            "active) VALUES (:t, :c, :cur, 'yahoo', 'none', 1)",
            t=ticker,
            c=cls,
            cur=currency,
        )
    rows = [
        ("DEXUSEU", "2026-01-02", 1.10),
        ("IUSQ.DE", "2026-01-01", 50.0),  # before any rate: dropped, not guessed
        ("IUSQ.DE", "2026-01-05", 100.0),
        ("DEXUSEU", "2026-01-06", 1.20),
        ("IUSQ.DE", "2026-01-06", 100.0),
    ]
    await db.append_ts_batch(
        "market_data",
        [
            {"ticker": t, "asset_class": "x", "currency": "USD", "ts": ts, "level": v}
            for t, ts, v in rows
        ],
    )
    usd = await ratios.load_price_usd(db, "IUSQ.DE")
    assert list(usd.index.strftime("%Y-%m-%d")) == ["2026-01-05", "2026-01-06"]
    assert list(usd) == pytest.approx([110.0, 120.0])


async def _store(db: InvestmentDB, series: dict[str, pd.Series]) -> None:
    for ticker in series:
        await db.command(
            "INSERT INTO allowed_tickers (ticker, asset_class, currency, source, transform, "
            "active) VALUES (:t, 'EQUITY', 'USD', 'yahoo', 'none', 1)",
            t=ticker,
        )
    await db.append_ts_batch(
        "market_data",
        [
            {
                "ticker": t,
                "asset_class": "x",
                "currency": "USD",
                "ts": ts.date().isoformat(),
                "level": float(v),
            }
            for t, s in series.items()
            for ts, v in s.items()
        ],
    )


async def test_the_ranking_shows_what_the_filter_holds_beside_the_base_book(
    db: InvestmentDB,
) -> None:
    """Owner, 2026-12-13: "show the base and the filter for each portfolio". SPY
    rose, then fell below both its lines months ago: the filtered portfolio
    holds IEF, its base book is still SPY 100, and a portfolio under no filter
    holds its book with no base beside it."""
    index = pd.bdate_range("2020-01-01", periods=max(MA_WINDOWS) + 400)
    up = np.cumprod(np.full(len(index) - 120, 1.0004))
    spy = np.concatenate([up, up[-1] * np.cumprod(np.full(120, 0.995))])
    ief = 100.0 * np.cumprod(np.full(len(index), 1.0002))
    await _store(
        db, {"SPY": pd.Series(100.0 * spy, index=index), "IEF": pd.Series(ief, index=index)}
    )

    assert await trend_filter.held_allocation(db, {"SPY": 100.0}) == {"IEF": 100.0}

    def row(pid: str) -> snapshots.ValuationRow:
        return snapshots.ValuationRow(
            pid,
            "f",
            None,
            None,
            {"SPY": 100.0},
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            0,
        )

    filtered, raw = await snapshots._with_base_books(db, [row("spy-filtered"), row("spy-USD")])
    assert (filtered.allocation, filtered.base_allocation) == ({"IEF": 100.0}, {"SPY": 100.0})
    assert (raw.allocation, raw.base_allocation) == ({"SPY": 100.0}, None)
