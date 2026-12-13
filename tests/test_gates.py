"""The binding caps on an allocation — pure functions in `mechanical/gates.py`,
no DB."""

from investment.mechanical import market_signal
from investment.mechanical.gates import (
    Caps,
    allocation_well_formed,
    concentration_ok,
    drawdown_ok,
    max_allocation_change_pts,
    weights_well_formed,
)

CAPS = Caps(max_single_asset_pct=40.0, max_drawdown_pct=-15.0)
NAN, INF = float("nan"), float("inf")


def test_concentration_cap_is_inclusive_at_the_limit() -> None:
    # 4s-rising-growth-equities really is seeded at SPY 40 against a 40 cap —
    # an exclusive test would silently make a seeded portfolio ineligible.
    assert concentration_ok({"SPY": 40.0, "TLT": 35.0, "IEF": 25.0}, CAPS)
    assert not concentration_ok({"SPY": 40.01, "TLT": 34.99, "IEF": 25.0}, CAPS)


def test_drawdown_rule_compares_fraction_against_percent_points() -> None:
    """docs/DATA_MODELS.md "Units convention": `max_drawdown` is a decimal
    fraction, `max_drawdown_pct` is percent points. Reading -0.20 against
    -15.0 without converting would pass every drawdown ever recorded."""
    assert drawdown_ok(-0.14, CAPS)
    assert drawdown_ok(-0.15, CAPS)  # exactly at the rule
    assert not drawdown_ok(-0.16, CAPS)
    assert not drawdown_ok(-0.20, CAPS)


def test_missing_drawdown_does_not_breach() -> None:
    assert drawdown_ok(None, CAPS)


def test_max_allocation_change_counts_a_dropped_ticker_in_full() -> None:
    assert max_allocation_change_pts({"SPY": 30.0, "GLD": 20.0}, {"SPY": 30.0}) == 20.0


def test_allocation_well_formed_rejects_non_finite_and_negative() -> None:
    assert allocation_well_formed({"SPY": 60.0, "TLT": 40.0})
    assert allocation_well_formed({"SPY": 100.0, "cash": 0.0})  # a zero sleeve is legal
    assert not allocation_well_formed({})
    assert not allocation_well_formed({"SPY": 100.0, "TLT": NAN})
    assert not allocation_well_formed({"SPY": 100.0, "TLT": INF})
    assert not allocation_well_formed({"SPY": 100.0, "TLT": -INF})
    assert not allocation_well_formed({"SPY": 130.0, "TLT": -30.0})


def test_an_empty_incumbent_is_well_formed_not_malformed() -> None:
    """Holding nothing is the market-signal stack's opening state
    (`market_signal_cycle.held_allocation`), so the incumbent predicate must
    accept `{}` where the TARGET predicate rejects it."""
    assert weights_well_formed({})
    assert not allocation_well_formed({})


def test_the_cap_sums_tickers_of_the_same_asset_class() -> None:
    """THE ARBITRAGE THIS CLOSES. `SPY 50 / VTI 20` is two compliant sleeves
    under a 60% cap read per-ticker, and 70% of ONE thing — both are US_EQUITY.
    A candidate measured better that way during the 2026-08-14 search and was
    better only because the cap could be satisfied by splitting a position
    across two wrappers of the same asset. A cap that counts line items limits
    paperwork, not risk."""
    caps = Caps(max_single_asset_pct=60.0, max_drawdown_pct=-25.0)
    assert not concentration_ok({"SPY": 50.0, "VTI": 20.0, "GLD": 30.0}, caps)
    assert concentration_ok({"SPY": 60.0, "GLD": 40.0}, caps)  # the same 60, honestly


def test_distinct_asset_classes_are_not_summed_however_correlated() -> None:
    """The validated books stay legal, and they must: `IWN 50 / SPY 50` is 100%
    equity, but US_SMALL_VALUE and US_EQUITY are different exposures deliberately
    held together — that concentration IS the countercyclical bet ADR-007 signed.
    What the sum refuses is one exposure wearing two names, not two exposures."""
    caps = Caps(max_single_asset_pct=60.0, max_drawdown_pct=-25.0)
    for book in market_signal.BOOKS.values():
        assert concentration_ok(book, caps), book


def test_a_shared_risk_FACTOR_across_classes_is_NOT_caught() -> None:
    """Pinned as a KNOWN LIMIT rather than left to be discovered as a surprise.
    `TLT 50 / IEF 40` is 90% duration and passes, because US_LONG_TREASURY and
    US_TREASURY_7_10 are two classes. A factor taxonomy would catch it — and
    would also refuse the 90-100% equity books ADR-007 validated on purpose, so
    it is a strictly larger decision than this gate makes."""
    caps = Caps(max_single_asset_pct=60.0, max_drawdown_pct=-25.0)
    assert concentration_ok({"TLT": 50.0, "IEF": 40.0, "IWN": 10.0}, caps)


def test_an_unknown_ticker_is_still_capped_on_its_own() -> None:
    """The synthetic `cash` sleeve and any test fixture map to themselves, so
    nothing escapes the gate by being absent from the catalog."""
    caps = Caps(max_single_asset_pct=60.0, max_drawdown_pct=-25.0)
    assert not concentration_ok({"cash": 70.0, "SPY": 30.0}, caps)
    assert concentration_ok({"cash": 70.0, "SPY": 30.0}, caps, exempt=frozenset({"cash"}))
