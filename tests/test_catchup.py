"""The Monday 08:00 catch-up (`mechanical/catchup.py`, docs/USE_CASES.md UC1).

Real throwaway SQLite, a synthetic fetcher, no network (CLAUDE.md "Tests"). What
these pin is the property the whole job exists for: the tail comes from the
network, the HISTORY comes from the database, and the numbers that result are
the ones a full re-seed would have produced for the same day. Everything else
here is about the failure modes — a dead endpoint, a ticker with no history, a
restated close.
"""

import contextlib
from collections.abc import AsyncIterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from investment.config import Settings
from investment.db.seed_data import ALLOWED_TICKERS
from investment.db.sqlite import InvestmentDB
from investment.market import derivatives, fetcher
from investment.mechanical import catchup, ratios

TODAY = date(2026, 8, 10)
LOOKBACK = 30

# One daily series, two years of it, so the stored history is long enough for
# the derivative lookback to have something to read.
_DAYS = 730
_START = TODAY - timedelta(days=_DAYS)


def _settings(tmp_path: Path) -> Settings:
    return Settings(  # type: ignore[call-arg]
        openrouter_api_key="x",
        fred_api_key="x",
        planner_model="p",
        worker_model="w",
        planner_reasoning_effort="high",
        worker_reasoning_effort="high",
        curator_model="test/curator",
        curator_reasoning_effort="high",
        telegram_bot_token="t",
        telegram_chat_id="c",
        gmail_address="test",
        gmail_app_password="test",
        db_path=tmp_path / "catchup.db",
        inbox_path=tmp_path / "inbox",
        sources_path=tmp_path / "sources",
    )


def _rising(days: int, start: date, base: float = 100.0, step: float = 0.1) -> pd.Series:
    index = pd.to_datetime([start + timedelta(days=n) for n in range(days)])
    return pd.Series([base + n * step for n in range(days)], index=index)


@pytest.fixture
async def db(tmp_path: Path) -> AsyncIterator[InvestmentDB]:
    conn = InvestmentDB(tmp_path / "catchup.db")
    yield conn
    await conn.close()


async def _store(db: InvestmentDB, ticker: str, series: pd.Series) -> None:
    """Persist a series the way step 9 does — through the same row builder, so
    the fixture cannot disagree with production about the row shape."""
    deriv = derivatives.compute_derivatives(series, ticker, LOOKBACK)
    await db.append_ts_batch(
        "market_data", derivatives.market_data_rows(ticker, "equities", "USD", deriv, None)
    )


# SPY is SPLICED (`HISTORY_PROXIES`), so its stored level is a ratio-chained
# index and not its price — the case that has to be chained.
_SPY = {
    "ticker": "SPY",
    "source": "yahoo",
    "asset_class": "equities",
    "currency": "USD",
    "transform": "none",
}
# QQQ is not spliced: stored level IS the adjusted close, so a fetch is directly
# comparable and replaces it.
_QQQ = {**_SPY, "ticker": "QQQ"}


def _tail_overlapping(stored: pd.Series, days: int = 5, drift: float = 0.1) -> pd.Series:
    """A fetch window as the real one arrives: OVERLAPPING the stored tail and
    extending past it. On the raw quote's own scale (~1/20th of a spliced index
    level here), which is the whole point of the chained path."""
    anchor = stored.index.max()
    overlap = stored.loc[stored.index >= anchor - pd.Timedelta(days=30)] / 20.0
    extra = pd.Series(
        [float(overlap.iloc[-1]) + drift * (n + 1) for n in range(days)],
        index=pd.to_datetime([anchor.date() + timedelta(days=n + 1) for n in range(days)]),
    )
    return pd.concat([overlap, extra])


async def test_the_tail_is_fetched_and_the_history_is_not(db: InvestmentDB) -> None:
    """The point of the job. The fetcher is asked for a BOUNDED window — it
    records what it was asked for — while the stored history stays untouched and
    still feeds the derivatives."""
    stored = _rising(_DAYS, _START)
    await _store(db, "SPY", stored)
    asked: list[date | None] = []

    async def fetch(row: Any, key: str, start: date | None, *, attempts: int) -> pd.Series:
        asked.append(start)
        return _tail_overlapping(stored)

    written = await catchup.refresh_series(db, _SPY, "k", fetch_raw=fetch, lookback=LOOKBACK)

    assert asked == [stored.index.max().date() - timedelta(days=catchup.FETCH_MARGIN_DAYS)]
    assert written == 5  # only the five days past the anchor, not the whole window
    level = await catchup.stored_level(db, "SPY")
    assert level.index.max() == stored.index.max() + pd.Timedelta(days=5)
    assert level.index.min().date() == _START  # nothing older was dropped


async def test_the_derivatives_match_what_a_full_rebuild_would_produce(db: InvestmentDB) -> None:
    """THE INVARIANT THAT MATTERS (CLAUDE.md: "two implementations must produce
    the same numbers"). The catch-up computes speed/acceleration over the MERGED
    series, so its newest rows must equal what a whole-history pass would have
    written for the same day — a windowed recompute would read a truncated level
    and get both wrong."""
    stored = _rising(_DAYS, _START)
    tail = _rising(5, TODAY + timedelta(days=1), base=100.0 + _DAYS * 0.1)
    await _store(db, "QQQ", stored)

    async def fetch(row: Any, key: str, start: date | None, *, attempts: int) -> pd.Series:
        return pd.concat([stored.iloc[-30:], tail])

    await catchup.refresh_series(db, _QQQ, "k", fetch_raw=fetch, lookback=LOOKBACK)

    whole = derivatives.compute_derivatives(pd.concat([stored, tail]), "QQQ", LOOKBACK)
    rows = await db.query(
        "SELECT ts, level, speed, acceleration FROM market_data "
        "WHERE ticker = 'QQQ' ORDER BY ts DESC LIMIT 3"
    )
    for row in rows:
        expected = whole.loc[pd.Timestamp(str(row["ts"]))]
        assert row["level"] == pytest.approx(float(expected["level"]))
        assert row["speed"] == pytest.approx(float(expected["speed"]))
        assert row["acceleration"] == pytest.approx(float(expected["acceleration"]))


async def test_a_restated_close_wins_over_the_stored_one(db: InvestmentDB) -> None:
    """Why the window OVERLAPS at all, on the UNSPLICED path where stored and
    fetched are the same quantity. Yahoo revises adjusted closes after a
    dividend, and only the re-read window gets the correction — `combine_first`
    is ordered so the fetched value wins."""
    await _store(db, "QQQ", _rising(_DAYS, _START))
    restated_day = TODAY - timedelta(days=3)

    async def fetch(row: Any, key: str, start: date | None, *, attempts: int) -> pd.Series:
        return pd.Series([999.0], index=pd.to_datetime([restated_day]))

    await catchup.refresh_series(db, _QQQ, "k", fetch_raw=fetch, lookback=LOOKBACK)

    level = await catchup.stored_level(db, "QQQ")
    assert level.loc[pd.Timestamp(restated_day)] == 999.0


async def test_a_ticker_with_no_history_is_refused_rather_than_half_filled(
    db: InvestmentDB,
) -> None:
    """A bounded window would give a newly added ticker a truncated history that
    LOOKS complete, and every rolling window computed on it afterwards would be
    quietly wrong. Backfilling is the seed's job."""

    async def fetch(row: Any, key: str, start: date | None, *, attempts: int) -> pd.Series:
        return _rising(10, TODAY)

    with pytest.raises(LookupError, match="run the seed"):
        await catchup.refresh_series(db, _SPY, "k", fetch_raw=fetch, lookback=LOOKBACK)


async def test_an_empty_fetch_writes_nothing_and_is_not_an_error(db: InvestmentDB) -> None:
    """A market holiday, or a series that simply has not printed. Distinct from
    a FAILURE, which the caller records by name."""
    await _store(db, "QQQ", _rising(_DAYS, _START))

    async def fetch(row: Any, key: str, start: date | None, *, attempts: int) -> pd.Series:
        return pd.Series(dtype=float)

    assert await catchup.refresh_series(db, _QQQ, "k", fetch_raw=fetch, lookback=LOOKBACK) == 0


async def test_one_dead_endpoint_does_not_cost_the_others(db: InvestmentDB, tmp_path: Path) -> None:
    """A single dead FRED endpoint must not cost the week's ranking. It is
    RECORDED by name — "3 skipped" would not tell the owner which feed died, and
    the freshness alert is what turns a persistent skip into something read on
    Monday."""
    for ticker in ("SPY", "IEF"):
        await _store(db, ticker, _rising(_DAYS, _START))

    async def fetch(row: Any, key: str, start: date | None, *, attempts: int) -> pd.Series:
        if str(row["ticker"]) == "SPY":
            raise RuntimeError("yahoo said no")
        return pd.Series(dtype=float)

    refreshed, _rows, skipped = await catchup.refresh_market_data(
        db,
        _settings(tmp_path),
        fetch_raw=fetch,
        yahoo_rate_limit_seconds=0.0,
        lookback=LOOKBACK,
    )
    assert "SPY" in skipped and "yahoo said no" in skipped["SPY"]
    assert "IEF" not in skipped  # it had no data to add, which is not a failure
    assert refreshed >= 1


async def test_a_second_run_changes_nothing(db: InvestmentDB) -> None:
    """Idempotent, which is what lets the cron and the heartbeat both reach it:
    every write is an UPSERT keyed on (ticker, ts)."""
    stored = _rising(_DAYS, _START)
    await _store(db, "SPY", stored)
    tail = _tail_overlapping(stored)

    async def fetch(row: Any, key: str, start: date | None, *, attempts: int) -> pd.Series:
        return tail

    await catchup.refresh_series(db, _SPY, "k", fetch_raw=fetch, lookback=LOOKBACK)
    first = await db.query("SELECT count(*) AS n FROM market_data WHERE ticker = 'SPY'")
    await catchup.refresh_series(db, _SPY, "k", fetch_raw=fetch, lookback=LOOKBACK)
    second = await db.query("SELECT count(*) AS n FROM market_data WHERE ticker = 'SPY'")
    assert first[0]["n"] == second[0]["n"]


async def test_the_composites_are_recomputed_over_the_whole_history(db: InvestmentDB) -> None:
    """Both composites are z-scores against a TRAILING window — 10 years for
    growth, 5 for liquidity. Computed over a short window they would be scored
    against a different distribution than the seed used and would drift from it
    on the same date, so the inputs are read back from the database rather than
    from whatever the fetch returned."""
    months = pd.to_datetime([date(2016, 1, 1) + timedelta(days=30 * n) for n in range(130)])
    await db.append_ts_batch(
        "market_data",
        [
            {
                "ticker": ticker,
                "asset_class": "MACRO",
                "currency": "USD",
                "ts": ts.date().isoformat(),
                "level": value,
            }
            for ticker, base in (("INDPRO", 2.0), ("UNRATE", 5.0))
            for ts, value in zip(months, [base + 0.01 * n for n in range(len(months))], strict=True)
        ],
    )

    written, rows = await catchup.refresh_composites(db, LOOKBACK)

    assert "GROWTH_COMPOSITE" in written and rows > 0
    composite = await catchup.stored_level(db, "GROWTH_COMPOSITE")
    assert not composite.empty
    # GLOBAL_LIQUIDITY has no components here: skipped, never invented.
    assert "GLOBAL_LIQUIDITY" not in written


async def test_a_spliced_tickers_tail_is_chained_and_never_pasted(db: InvestmentDB) -> None:
    """THE REGRESSION. A spliced ticker's stored level is a ratio-chained INDEX,
    not its price: measured live on 2026-08-12, SPY read 16223 in `market_data`
    while Yahoo quoted 773 — a factor of 21. Pasting the quote in writes a -95%
    single-day return into the series, and this project has already paid for
    that once (`splice._construct_spliced_level`: a raw ETF price left in a
    spliced series produced "a ~-91% return followed by a ~+1000% one, straight
    into every NAV built on them", found at M4 by the All Weather check).

    The unit tests passed through it: a synthetic fixture has no splice, so
    stored and fetched shared a scale and the defect was invisible. It took a
    real ticker against a copy of the live database to see it."""
    stored = _rising(_DAYS, _START, base=16000.0, step=1.0)  # an index, not a price
    await _store(db, "SPY", stored)
    quote = stored / 21.0  # the same shape on the quote's own scale

    async def fetch(row: Any, key: str, start: date | None, *, attempts: int) -> pd.Series:
        anchor = stored.index.max()
        extra = pd.Series(
            [float(quote.iloc[-1]) * 1.01, float(quote.iloc[-1]) * 1.02],
            index=pd.to_datetime([anchor + pd.Timedelta(days=1), anchor + pd.Timedelta(days=2)]),
        )
        return pd.concat([quote.iloc[-40:], extra])

    await catchup.refresh_series(db, _SPY, "k", fetch_raw=fetch, lookback=LOOKBACK)

    level = await catchup.stored_level(db, "SPY")
    # The join carries a REAL return, not a change of scale.
    returns = level.pct_change().dropna()
    assert returns.abs().max() < 0.05, "a scale break would show as a ~-95% day"
    # ...and the new points sit on the STORED scale, carrying the quote's moves.
    assert float(level.iloc[-2]) == pytest.approx(float(stored.iloc[-1]) * 1.01, rel=1e-9)
    assert float(level.iloc[-1]) == pytest.approx(float(stored.iloc[-1]) * 1.02, rel=1e-9)


async def test_a_gap_too_wide_to_chain_is_refused_rather_than_guessed(db: InvestmentDB) -> None:
    """No overlap means no anchor, and the return spanning the gap is unknown.
    Inventing it would put a fabricated move into a 35-year series; refusing
    leaves the stored history intact and lets the freshness alert say so."""
    stored = _rising(_DAYS, _START, base=16000.0, step=1.0)
    await _store(db, "SPY", stored)

    async def fetch(row: Any, key: str, start: date | None, *, attempts: int) -> pd.Series:
        far = stored.index.max() + pd.Timedelta(days=90)
        return pd.Series([800.0, 801.0], index=pd.to_datetime([far, far + pd.Timedelta(days=1)]))

    with pytest.raises(LookupError, match="too wide to chain"):
        await catchup.refresh_series(db, _SPY, "k", fetch_raw=fetch, lookback=LOOKBACK)


async def test_a_macro_series_is_never_chained(db: InvestmentDB) -> None:
    """Chaining assumes a strictly positive price index. `T10Y2Y` goes NEGATIVE
    at every curve inversion, and a percentage change across zero is
    meaningless — so a macro fetch is taken as it came."""
    slope = pd.Series(
        [0.5, 0.2, -0.1, -0.3, 0.1],
        index=pd.to_datetime([TODAY - timedelta(days=n) for n in range(5, 0, -1)]),
    )
    await _store(db, "T10Y2Y", slope)
    fetched = pd.Series([-0.2, 0.4], index=pd.to_datetime([TODAY - timedelta(days=1), TODAY]))

    rebased = catchup.rebase_onto(fetched, slope, chain=False)
    assert list(rebased) == [-0.2, 0.4]  # as fetched, sign intact


async def test_a_rebuilt_nav_that_starts_later_prunes_the_head_it_no_longer_covers(
    db: InvestmentDB,
) -> None:
    """`persist_nav` writes with INSERT OR REPLACE, so a series that starts
    LATER than a previous run's would leave the older rows behind — and they are
    not stale, they are a DIFFERENT series: every NAV is indexed to 100 at its
    own first date, so the join shows a fabricated jump back to 100.

    Real on 2026-08-15: the market-signal stack's calendar moved from 1991-10-29
    to 1993-11-01 and left ~500 rows of a walk that priced a frozen sleeve.

    The TAIL is deliberately left alone — a run that ends early is a data outage,
    and deleting on that signal would let one bad fetch erase good history."""
    index = pd.bdate_range("1991-10-29", periods=400)
    await _store(db, "^IRX", pd.Series(2.0, index=index))

    long_nav = pd.Series(100.0 + pd.Series(range(len(index)), index=index) * 0.1, index=index)
    await ratios.persist_nav(db, "ms-stack", long_nav, window=60)
    rows = await db.query(
        "SELECT ts FROM portfolio_nav WHERE portfolio_id = 'ms-stack' ORDER BY ts"
    )
    assert len(rows) == len(index)

    # The same book, rebuilt on a clock that opens 200 days later.
    short = index[200:]
    short_nav = pd.Series(100.0 + pd.Series(range(len(short)), index=short) * 0.1, index=short)
    await ratios.persist_nav(db, "ms-stack", short_nav, window=60)

    rows = await db.query(
        "SELECT ts FROM portfolio_nav WHERE portfolio_id = 'ms-stack' ORDER BY ts"
    )
    assert len(rows) == len(short)
    assert rows[0]["ts"] == short[0].date().isoformat()


async def test_a_record_under_a_quarter_carries_no_annualized_ratio(db: InvestmentDB) -> None:
    """Owner 2026-12-06: two weeks of the Worker's book read Sortino -5.15. The
    first `MIN_ANNUALIZED_OBS` sessions store Sharpe, Sortino and Calmar NULL;
    the drawdown, which is not annualized, is kept from the first day."""
    index = pd.bdate_range("2026-01-01", periods=ratios.MIN_ANNUALIZED_OBS + 5)
    await _store(db, "^IRX", pd.Series(2.0, index=index))
    nav = pd.Series(
        [100.0 * (1.001 if i % 2 else 0.9995) ** i for i in range(len(index))], index=index
    )
    await ratios.persist_nav(db, "worker-portfolio", nav, window=756)
    rows = await db.query(
        "SELECT sharpe_rolling, sortino_rolling, calmar_rolling, drawdown FROM portfolio_nav "
        "WHERE portfolio_id = 'worker-portfolio' ORDER BY ts"
    )
    young, grown = rows[ratios.MIN_ANNUALIZED_OBS - 1], rows[ratios.MIN_ANNUALIZED_OBS]
    assert (young["sharpe_rolling"], young["sortino_rolling"], young["calmar_rolling"]) == (
        None,
        None,
        None,
    )
    assert young["drawdown"] is not None
    assert grown["sortino_rolling"] is not None and grown["calmar_rolling"] is not None


async def test_a_provider_that_is_down_stops_costing_retries(
    db: InvestmentDB, tmp_path: Path
) -> None:
    """2026-11-01: FRED answered 500 all morning and four series in a row were
    each lost after their full 3 attempts, 3 minutes apiece. The breaker is
    shared by the whole pass: after two FRED series lost in a row, the next
    FRED series gets one attempt, and Yahoo, a different provider, keeps its
    full retries."""
    fred = [str(r["ticker"]) for r in ALLOWED_TICKERS if r["source"] == "fred"][:3]
    for ticker in [*fred, "SPY"]:
        await _store(db, ticker, _rising(_DAYS, _START))
    asked: dict[str, int] = {}

    async def fetch(row: Any, key: str, start: date | None, *, attempts: int) -> pd.Series:
        asked[str(row["ticker"])] = attempts
        if row["source"] == "fred":
            raise RuntimeError("500 Internal Server Error")
        return pd.Series(dtype=float)

    _refreshed, _rows, skipped = await catchup.refresh_market_data(
        db,
        _settings(tmp_path),
        fetch_raw=fetch,
        yahoo_rate_limit_seconds=0.0,
        lookback=LOOKBACK,
    )
    assert [asked[t] for t in fred] == [3, 3, 1]
    assert set(fred) <= set(skipped)  # a series tried once is still reported
    assert asked["SPY"] == 3


async def test_one_answer_closes_the_breaker() -> None:
    """One attempt, not zero, so a provider that comes back still delivers, and
    the first series it answers restores full retries for the next one."""
    breaker = fetcher.ProviderBreaker()
    answers = iter([False, False, True, True])
    asked: list[int] = []

    async def fetch(row: Any, key: str, start: date | None, *, attempts: int) -> pd.Series:
        asked.append(attempts)
        if not next(answers):
            raise RuntimeError("500")
        return pd.Series(dtype=float)

    for n in range(4):
        row = {"ticker": f"S{n}", "source": "fred"}
        with contextlib.suppress(RuntimeError):
            await breaker.fetch(fetch, row, "k", None)
    assert asked == [3, 3, 1, 3]
    assert not breaker.is_open("fred")
