"""The NAV engine every rotating portfolio is priced on (`mechanical/book_nav.py`):
the shadow book, its calendar, its costs and its clock."""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from investment.mechanical import book_nav, ratios
from investment.mechanical.book_nav import shadow_book_nav


def _prices(index: pd.DatetimeIndex, drift: float, seed: int) -> pd.Series:
    rng = np.random.default_rng(seed)
    steps = 1.0 + drift + rng.normal(0.0, 0.004, len(index))
    return pd.Series(100.0 * np.cumprod(steps), index=index)


# -- the shadow book -------------------------------------------------------


def test_shadow_book_matches_synthesize_nav() -> None:
    """THE anti-drift guarantee (see `shadow_book_nav`): with a single target
    and zero cost, the stepper must reproduce `ratios.synthesize_nav` — the
    M4-validated NAV engine, whose golden numbers were checked against
    Portfolio Visualizer — to the last decimal. If this drifts, every NAV the
    replay reports is measured on a different engine than the rest of the
    system, and the M6 verdict means nothing."""
    index = pd.bdate_range("1991-10-29", periods=900)
    prices = {"SPY": _prices(index, 0.0004, 1), "TLT": _prices(index, 0.0002, 2)}
    rf = pd.Series(0.0001, index=index)
    allocation = {"SPY": 60.0, "TLT": 30.0, "cash": 10.0}

    expected = ratios.synthesize_nav(ratios._normalize_weights(allocation), prices, rf)
    actual, turnover = shadow_book_nav(
        {index[0]: allocation}, prices, rf, cost_bps=0.0, calendar=index
    )

    assert turnover == 0.0
    pd.testing.assert_series_equal(actual, expected)


def test_a_sleeve_that_does_not_exist_yet_is_refused_not_frozen() -> None:
    """The defect measured on the live database on 2026-08-15: the stepper
    applied a return only `if pd.notna(r)`, so a sleeve whose series had not
    STARTED was carried frozen — no gain, no loss, not even rf — while counting
    in the NAV. 17 of the stack's 418 monthly decisions held
    `credit-spread-wide-yield-curve-flat` (50% IWN) before IWN had a price.

    A refusal, not a repair: there is no honest number to substitute for a
    price that does not exist, and the caller's job is to walk a calendar where
    its book can be valued (`priced_calendar`)."""
    index = pd.bdate_range("1991-10-29", periods=400)
    prices = {"SPY": _prices(index, 0.0004, 1), "IWN": _prices(index[200:], 0.0004, 2)}
    rf = pd.Series(0.0001, index=index)

    with pytest.raises(ValueError, match="IWN"):
        shadow_book_nav(
            {index[0]: {"SPY": 50.0, "IWN": 50.0}}, prices, rf, cost_bps=0.0, calendar=index
        )

    # ...and the same book IS priceable once its sleeve exists.
    nav, _ = shadow_book_nav(
        {index[200]: {"SPY": 50.0, "IWN": 50.0}}, prices, rf, cost_bps=0.0, calendar=index
    )
    assert not nav.empty


def test_a_gap_inside_a_series_still_freezes_and_does_not_raise() -> None:
    """The distinction the refusal above rests on. An instrument that did not
    trade on a day the calendar carries is legitimately a 0% day, and the NaN
    that represents it must keep freezing the sleeve. Only a series that has not
    begun is a sleeve nobody could hold."""
    index = pd.bdate_range("1991-10-29", periods=300)
    spy = _prices(index, 0.0004, 1)
    gapped = spy.drop(spy.index[150:155])  # a five-day hole, mid-series
    rf = pd.Series(0.0001, index=index)

    nav, _ = shadow_book_nav(
        {index[0]: {"SPY": 100.0}}, {"SPY": gapped}, rf, cost_bps=0.0, calendar=index
    )
    assert len(nav) == len(index)
    assert nav.notna().all()


def test_priced_calendar_is_the_dates_every_sleeve_has_a_price() -> None:
    """One rule, three callers (`market_signal.stack_calendar`,
    `compute_context`'s reference books, and `ratios.synthesize_nav` stating it
    in its own words). Cash imposes nothing; a sleeve with no series at all
    makes the basket unpriceable, which is NOT the same answer as an all-cash
    basket's and is why the caller special-cases that one."""
    index = pd.bdate_range("1991-10-29", periods=300)
    prices = {"SPY": _prices(index, 0.0004, 1), "IWN": _prices(index[100:], 0.0004, 2)}

    both = book_nav.priced_calendar(prices, ["SPY", "IWN", "cash"])
    assert both[0] == index[100]
    assert len(both) == 200

    assert list(book_nav.priced_calendar(prices, ["SPY", "cash"])) == list(index)
    assert book_nav.priced_calendar(prices, ["SPY", "GLD"]).empty  # GLD has no series
    assert book_nav.priced_calendar(prices, ["cash"]).empty  # the caller's to read


def test_shadow_book_charges_20bps_on_a_full_switch() -> None:
    """docs/TASKS.md Task 9.1 step 4: cost = `sum(|delta weight|) x cost_bps`,
    the UN-halved sum ("= 2 x turnover; do NOT also x2"). A full switch has
    sum|delta| = 2.0, so at 10 bps it costs exactly 20 bps."""
    index = pd.bdate_range("2000-01-03", periods=60)
    flat = pd.Series(100.0, index=index)
    prices = {"SPY": flat, "TLT": flat.copy()}
    rf = pd.Series(0.0, index=index)
    switch_date = index[30]

    held, _ = shadow_book_nav({index[0]: {"SPY": 100.0}}, prices, rf, 10.0, index)
    switched, turnover = shadow_book_nav(
        {index[0]: {"SPY": 100.0}, switch_date: {"TLT": 100.0}}, prices, rf, 10.0, index
    )

    # Prices are flat, so the ONLY difference between the two books is the cost.
    assert turnover == pytest.approx(1.0)  # sum|delta|/2 = 1.0 = a full rotation
    assert switched.iloc[-1] == pytest.approx(held.iloc[-1] * (1.0 - 0.0020))


def test_shadow_book_costs_are_measured_against_drifted_weights() -> None:
    """The trade the owner really places is from the book's ACTUAL weights, not
    from its last target: after SPY doubles, a 50/50 book is really 67/33, so
    re-targeting 50/50 still trades (and costs)."""
    index = pd.bdate_range("2000-01-03", periods=40)
    rising = pd.Series(np.linspace(100.0, 200.0, len(index)), index=index)
    flat = pd.Series(100.0, index=index)
    prices = {"SPY": rising, "TLT": flat}
    rf = pd.Series(0.0, index=index)

    _, turnover = shadow_book_nav(
        {index[0]: {"SPY": 50.0, "TLT": 50.0}, index[20]: {"SPY": 50.0, "TLT": 50.0}},
        prices,
        rf,
        10.0,
        index,
    )
    assert turnover > 0.0


# -- metrics ---------------------------------------------------------------


def test_cagr_is_the_pinned_annualization() -> None:
    index = pd.bdate_range("2000-01-03", periods=253)
    nav = pd.Series(np.linspace(100.0, 110.0, len(index)), index=index)
    metrics = book_nav.nav_metrics(nav, pd.Series(0.0, index=index))
    expected = (110.0 / 100.0) ** (ratios.TRADING_DAYS_PER_YEAR / len(index)) - 1.0
    assert metrics.cagr == pytest.approx(expected)


def test_nav_metrics_of_a_too_short_book_are_none() -> None:
    index = pd.bdate_range("2000-01-03", periods=1)
    metrics = book_nav.nav_metrics(pd.Series([100.0], index=index), pd.Series(0.0, index=index))
    assert metrics == book_nav.NavMetrics(None, None, None, None)


# -- the decision clock ----------------------------------------------------


def test_decision_dates_step_weekly_within_the_window() -> None:
    calendar = pd.DatetimeIndex(pd.bdate_range("2020-01-01", periods=60))
    dates = book_nav.decision_dates(calendar, date(2020, 1, 6), date(2020, 2, 7), "weekly")
    assert dates[0] >= pd.Timestamp("2020-01-06")
    assert dates[-1] <= pd.Timestamp("2020-02-07")
    # One decision per calendar week, and every one is a real trading day.
    assert len(dates) == len({(d.year, d.isocalendar().week) for d in dates})
    assert all(d in calendar for d in dates)


def test_decision_dates_episodes_spends_the_llm_budget_on_the_stress_windows() -> None:
    """M8b's cost-bounded cadence. Unlike the fixed steps, `episodes` is a
    CHOICE of dates — an agentic date costs an LLM call — so what it must
    guarantee is that every date falls inside a named window and that the total
    stays inside the milestone's ~20-run budget."""
    calendar = pd.DatetimeIndex(pd.bdate_range("2007-01-01", periods=5200))  # through 2026
    dates = book_nav.decision_dates(calendar, date(2007, 1, 1), date(2026, 8, 1), "episodes")

    assert 18 <= len(dates) <= 22  # docs/MILESTONES.md M8b: "≈20 LLM runs"
    assert dates == sorted(dates)
    windows = [(opens, closes) for _name, opens, closes in book_nav.EPISODES]
    assert all(any(o <= d.date() <= c for o, c in windows) for d in dates)
    # monthly INSIDE each window — one decision per month, no denser
    for opens, closes in windows:
        inside = [d for d in dates if opens <= d.date() <= closes]
        assert inside and len(inside) == len({(d.year, d.month) for d in inside})


def test_decision_dates_episodes_are_bounded_by_the_callers_window() -> None:
    """The caller still owns start/end: an episode outside them contributes
    nothing rather than smuggling its dates back in."""
    calendar = pd.DatetimeIndex(pd.bdate_range("2007-01-01", periods=5200))
    dates = book_nav.decision_dates(calendar, date(2020, 1, 1), date(2020, 12, 31), "episodes")
    assert dates and all(d.year == 2020 for d in dates)


def test_decision_dates_step_quarterly_and_monthly_are_coarser_than_weekly() -> None:
    """The cadences OPEN #2 compares (docs/IMPROVEMENTS.md I-40) must actually
    step at their stated frequency — a silently-wrong clock would make a
    cadence comparison meaningless rather than fail."""
    calendar = pd.DatetimeIndex(pd.bdate_range("2020-01-01", periods=520))  # ~2 years
    window = (date(2020, 1, 6), date(2021, 12, 31))
    weekly, monthly, quarterly = (
        book_nav.decision_dates(calendar, *window, cadence)
        for cadence in ("weekly", "monthly", "quarterly")
    )
    # One decision per calendar quarter / month, all real trading days in window.
    assert len(quarterly) == len({(d.year, d.quarter) for d in quarterly}) == 8
    assert len(monthly) == len({(d.year, d.month) for d in monthly}) == 24
    assert len(quarterly) < len(monthly) < len(weekly)
    assert all(d in calendar for d in quarterly)


def test_a_decided_target_is_priced_on_the_session_after_its_decision() -> None:
    """A decision dated D reads the close before D; priced on D, the book would
    trade at that very close, which no hand-placed order can (2026-11-01: 0.62 pp
    a year over 1977-2026). It is priced on the next session instead, and a
    target decided on the last priced session has not been filled yet."""
    calendar = pd.bdate_range("2026-10-26", "2026-11-06")
    decided = {
        pd.Timestamp("2026-10-26"): {"SPY": 100.0},
        pd.Timestamp("2026-10-30"): {"cash": 100.0},  # a Friday
        pd.Timestamp("2026-11-06"): {"SPY": 100.0},  # the last priced session
    }
    executed = book_nav.executed_targets(decided, calendar)
    assert list(executed) == [pd.Timestamp("2026-10-27"), pd.Timestamp("2026-11-02")]
    assert executed[pd.Timestamp("2026-11-02")] == {"cash": 100.0}
