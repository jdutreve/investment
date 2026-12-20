"""The Worker's forecasts, scored when due (src/investment/mechanical/forecasts.py).

Pure tests for `resolve` — the outcome is read on the last print knowable on
the forecast's date, against the reference the rule itself computes — and a
real throwaway SQLite for the record → score → record-back cycle."""

from collections.abc import AsyncIterator
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

import pandas as pd
import pytest

from investment.db.sqlite import InvestmentDB
from investment.mechanical.forecasts import (
    FORECAST_SCORED_EVENT,
    Resolution,
    base_rate,
    describe_record,
    load_forecast_record,
    record_forecasts,
    record_summary,
    resolve,
    score_due_forecasts,
)
from investment.worker.result import Forecast

MADE_ON = date(2026, 10, 18)


def _daily(levels: list[float], start: date = date(2026, 1, 1)) -> pd.Series:
    return pd.Series(levels, index=pd.date_range(start, periods=len(levels), freq="D"))


# -- resolve: pure ------------------------------------------------------------


def test_a_value_forecast_reads_the_last_print_on_or_before_its_date() -> None:
    """ADR-003: what was knowable on the date, never a later print."""
    series = _daily([10.0, 11.0, 12.0, 13.0])  # 1 to 4 January
    outcome = resolve(
        series,
        resolve_on=date(2026, 1, 3),
        side="above",
        compared_with="value",
        threshold=11.5,
        window_days=None,
    )
    assert outcome == Resolution(
        came_true=True, observed=12.0, observed_on=date(2026, 1, 3), reference_value=11.5
    )


def test_a_moving_average_forecast_is_read_against_the_line_that_day() -> None:
    series = _daily([10.0, 10.0, 10.0, 7.0])
    outcome = resolve(
        series,
        resolve_on=date(2026, 1, 4),
        side="below",
        compared_with="moving_average",
        threshold=None,
        window_days=3,
    )
    assert isinstance(outcome, Resolution)
    assert outcome.reference_value == pytest.approx(9.0)  # (10 + 10 + 7) / 3
    assert outcome.came_true


def test_a_median_forecast_uses_the_rules_own_ten_year_median() -> None:
    """A median needs `MEDIAN_MIN_DAYS` prints before it says anything; before
    that, the forecast is unscorable and says why rather than reading a
    median of a handful."""
    long = _daily([1.0] * 200 + [3.0] * 200, start=date(2025, 1, 1))
    outcome = resolve(
        long,
        resolve_on=long.index[-1].date(),
        side="above",
        compared_with="ten_year_median",
        threshold=None,
        window_days=None,
    )
    assert isinstance(outcome, Resolution)
    assert outcome.reference_value == pytest.approx(2.0)  # median of 200 ones and 200 threes
    assert outcome.came_true

    short = resolve(
        _daily([1.0] * 10),
        resolve_on=date(2026, 1, 10),
        side="above",
        compared_with="ten_year_median",
        threshold=None,
        window_days=None,
    )
    assert short == "too little history for its ten year median"


def test_no_print_by_the_date_is_said_not_guessed() -> None:
    outcome = resolve(
        _daily([10.0], start=date(2026, 2, 1)),
        resolve_on=date(2026, 1, 15),
        side="above",
        compared_with="value",
        threshold=5.0,
        window_days=None,
    )
    assert outcome == "no print on or before 2026-01-15"


# -- record, score, read back: real SQLite --------------------------------------


@pytest.fixture
async def db(tmp_path: Path) -> AsyncIterator[InvestmentDB]:
    conn = InvestmentDB(tmp_path / "forecasts.db")
    yield conn
    await conn.close()


async def _prices(db: InvestmentDB, ticker: str, start: date, levels: list[float]) -> None:
    await db.append_ts_batch(
        "market_data",
        [
            {
                "ts": (start + timedelta(days=i)).isoformat(),
                "ticker": ticker,
                "asset_class": "bonds",
                "currency": "USD",
                "level": level,
            }
            for i, level in enumerate(levels)
        ],
    )


def _forecast(
    ticker: str, threshold: float, probability: float, side: Literal["above", "below"] = "above"
) -> Forecast:
    return Forecast(
        statement=f"Change: {ticker} {side} {threshold}",
        ticker=ticker,
        side=side,
        compared_with="value",
        threshold=threshold,
        horizon_weeks=2,
        probability=probability,
    )


async def _record(db: InvestmentDB, forecasts: list[Forecast]) -> None:
    async with db.transaction():
        event_id = await db.append_event(
            type="WorkerReadingEvent", source_uc="UC8", source_id=None, payload={}
        )
        await record_forecasts(db, reading_event_id=event_id, made_on=MADE_ON, forecasts=forecasts)


async def test_a_forecast_is_scored_once_when_due_and_comes_back_in_the_record(
    db: InvestmentDB,
) -> None:
    # IEF ends at 500 on the due date (two weeks after MADE_ON).
    await _prices(db, "IEF", MADE_ON - timedelta(days=5), [480.0] * 10 + [500.0] * 30)
    await _record(db, [_forecast("IEF", 490.0, 0.8), _forecast("IEF", 510.0, 0.6, "below")])

    # Not due yet: nothing is scored, both are open.
    assert await score_due_forecasts(db, MADE_ON + timedelta(days=13)) == 0
    assert (await load_forecast_record(db)).open == 2

    due = MADE_ON + timedelta(weeks=2)
    assert await score_due_forecasts(db, due) == 2
    assert await score_due_forecasts(db, due) == 0  # idempotent: scored once

    record = await load_forecast_record(db)
    assert (record.scored, record.open, record.unscorable) == (2, 0, 0)
    # 80% and 60% on two claims that held: both on the right side.
    assert record.right_side == 2
    assert record.brier == pytest.approx(((0.8 - 1) ** 2 + (0.6 - 1) ** 2) / 2)
    assert "Brier 0.10" in record_summary(record)
    assert "TRUE" in "\n".join(describe_record(record))

    events = await db.query("SELECT type FROM event_log WHERE type = :t", t=FORECAST_SCORED_EVENT)
    assert len(events) == 2  # one event per scored forecast, before its row


async def test_a_series_nobody_prices_is_closed_at_once_as_unscorable(db: InvestmentDB) -> None:
    """The Worker reads next cycle that it named a series the database does not
    hold, instead of waiting weeks to learn that a forecast never could be scored."""
    await _record(db, [_forecast("NOPE", 1.0, 0.7)])
    record = await load_forecast_record(db)
    assert (record.scored, record.open, record.unscorable) == (0, 0, 1)
    assert record.brier is None
    assert "UNSCORABLE, no series named NOPE" in "\n".join(describe_record(record))
    assert record_summary(record) == "Forecast record: none scored yet, 0 open, 1 unscorable."


# -- the base rate: history's own frequency for the claim ------------------------


def _walk(days: int, step: float = 0.01, start: date = date(2000, 1, 3)) -> pd.Series:
    """A series that alternates up and down by `step`: every past two-week move
    is small and centred on zero."""
    levels = [1.0 + (step if i % 2 else 0.0) for i in range(days)]
    return pd.Series(levels, index=pd.date_range(start, periods=days, freq="D"))


def test_a_claim_far_from_its_reference_has_the_base_rate_history_gives_it() -> None:
    """Far above a threshold the past moves cannot reach, "still above" always
    held and "below" never did; history alone settles it, whatever is said."""
    series = _walk(800)
    made_on = series.index[-1].date()
    common = {"made_on": made_on, "horizon_weeks": 2, "compared_with": "value", "window_days": None}
    assert base_rate(series, side="above", threshold=0.5, relative=False, **common) == 1.0
    assert base_rate(series, side="below", threshold=0.5, relative=True, **common) == 0.0


def test_the_base_rate_reads_only_what_was_known_on_the_day() -> None:
    """A crash after `made_on` must not move the base rate of a forecast made
    before it: the line is drawn from what was knowable then."""
    calm = _walk(800)
    crash = pd.Series(
        [0.1] * 30, index=pd.date_range(calm.index[-1] + pd.Timedelta(days=1), periods=30)
    )
    made_on = calm.index[-1].date()
    common = {
        "made_on": made_on,
        "horizon_weeks": 2,
        "side": "above",
        "compared_with": "moving_average",
        "threshold": None,
        "window_days": 20,
        "relative": True,
    }
    assert base_rate(pd.concat([calm, crash]), **common) == base_rate(calm, **common)


def test_too_little_history_gives_no_base_rate() -> None:
    series = _walk(100)
    assert (
        base_rate(
            series,
            made_on=series.index[-1].date(),
            horizon_weeks=2,
            side="above",
            compared_with="value",
            threshold=1.0,
            window_days=None,
            relative=False,
        )
        is None
    )


async def test_a_due_forecast_waits_while_its_series_has_no_print_after_its_date(
    db: InvestmentDB,
) -> None:
    """2026-12-20: a catch-up with no network left the prints of the week before,
    and the forecasts due were scored on them. A due forecast now waits until
    the series holds a print after its date, then is scored on the right one."""
    due = MADE_ON + timedelta(weeks=2)
    # Prints stop nine days before the due date: a refresh that failed.
    await _prices(db, "IEF", MADE_ON - timedelta(days=5), [480.0] * 10)
    await _record(db, [_forecast("IEF", 490.0, 0.8)])
    assert await score_due_forecasts(db, due) == 0
    assert (await load_forecast_record(db)).open == 1

    # The refresh comes back: 500 on the due date, and a print after it.
    await _prices(db, "IEF", MADE_ON + timedelta(days=5), [500.0] * 11)
    assert await score_due_forecasts(db, due + timedelta(days=1)) == 1
    (row,) = await db.query("SELECT came_true, observed_on FROM forecast")
    assert row["came_true"] == 1 and row["observed_on"] == due.isoformat()


async def test_a_forecast_carries_its_base_rate_and_is_scored_against_it(
    db: InvestmentDB,
) -> None:
    """Frozen at recording, then read back beside the probability: the record
    shows history's Brier next to the Worker's, and each line both numbers."""
    await _prices(db, "IEF", MADE_ON - timedelta(days=800), [480.0] * 795 + [500.0] * 40)
    await _record(db, [_forecast("IEF", 490.0, 0.8)])
    (row,) = await db.query("SELECT base_rate FROM forecast")
    assert row["base_rate"] == 1.0  # flat at 500 for weeks, 10 above: it always held

    assert await score_due_forecasts(db, MADE_ON + timedelta(weeks=2)) == 1
    record = await load_forecast_record(db)
    assert record.base_brier == 0.0 and record.with_base == 1
    assert "history's own frequency 0.00 on 1 of them" in record_summary(record)
    assert "said 80%, history 100%" in "\n".join(describe_record(record))
    assert record.latest_base_rates == {"Change: IEF above 490.0": 1.0}


def test_the_digest_prints_each_forecast_beside_its_base_rate() -> None:
    from investment.telegram.digest import _worker_challenge_lines

    reading = {
        "market_signal_decision_date": "2026-11-02",
        "market_signal_reading": {
            "bottom_line": "Nothing to do.",
            "sections": [
                {"heading": "Forecasts", "points": ["GLD above its line — 15%, in 8 weeks"]}
            ],
        },
    }
    record = {
        "summary": "Forecast record: none scored yet.",
        "latest_base_rates": {"GLD above its line": 0.05},
    }
    lines = _worker_challenge_lines(reading, "2026-11-02", record)
    # Journalled before the odds led the point: the base rate at the end.
    assert "        · GLD above its line — 15%, in 8 weeks (history: 5%)" in lines

    reading["market_signal_reading"]["sections"][0]["points"] = [  # type: ignore[index]
        "Unlikely (15% in 8 weeks): GLD above its line"
    ]
    lines = _worker_challenge_lines(reading, "2026-11-02", record)
    assert "        · Unlikely (15% in 8 weeks, history 5%): GLD above its line" in lines


def test_a_forecast_states_the_side_its_author_believes() -> None:
    """Owner, 2026-11-22: "Change: SPY above its 300-day line — 20%" read as what
    the Worker expected. The unlikely side is stated the other way round, and a
    toss-up is no forecast."""
    import pydantic

    def forecast(probability: float) -> Forecast:
        return Forecast(
            statement="Persistence: SPY stays below its 300-day line in 6 weeks",
            ticker="SPY",
            side="below",
            compared_with="moving_average",
            window_days=300,
            horizon_weeks=6,
            probability=probability,
        )

    assert forecast(0.8).render() == (
        "Likely (80% in 6 weeks): Persistence: SPY stays below its 300-day line in 6 weeks"
    )
    for probability in (0.2, 0.5, 0.55):
        with pytest.raises(pydantic.ValidationError, match="state the side you believe"):
            forecast(probability)


def test_a_forecast_said_within_a_period_is_refused() -> None:
    """It is scored on its date only; "within" would claim more than is scored."""
    import pydantic

    with pytest.raises(pydantic.ValidationError, match="scored ON its date"):
        Forecast(
            statement="Change: SPY will close below its 150-day line within 6 weeks",
            ticker="SPY",
            side="below",
            compared_with="moving_average",
            window_days=150,
            horizon_weeks=6,
            probability=0.7,
        )


def test_a_forecast_opens_with_its_kind_not_with_a_belief() -> None:
    """2026-11-08: "A change I expect" beside 28% reached the owner. The label
    is the kind of claim; the probability is the belief."""
    import pydantic

    with pytest.raises(pydantic.ValidationError, match="opens with its kind"):
        Forecast(
            statement="A change I expect: BAA10Y above 1.70 in 8 weeks",
            ticker="BAA10Y",
            side="above",
            compared_with="value",
            threshold=1.7,
            horizon_weeks=8,
            probability=0.72,
        )
