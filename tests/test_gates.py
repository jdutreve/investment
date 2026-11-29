"""M6 unit tests for the deterministic proposal gates (docs/USE_CASES.md UC8-A
switch / UC8-B reallocation) — pure functions in `mechanical/gates.py`, no DB.
"""

import math
from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from investment.mechanical import market_signal
from investment.mechanical.gates import (
    ALLOCATION_SUM_TOLERANCE,
    Caps,
    ProposalThresholds,
    allocation_well_formed,
    blend_allocation,
    concentration_ok,
    drawdown_ok,
    max_allocation_change_pts,
    reallocation_gates,
    switch_gates,
    turnover_pct,
    weights_well_formed,
)
from investment.mechanical.market_signal import HAVEN_EXEMPT
from investment.mechanical.snapshots import RankedRow, ValuationRow

CAPS = Caps(max_single_asset_pct=40.0, max_drawdown_pct=-15.0)
THRESHOLDS = ProposalThresholds(
    sortino_gap_min=0.02,
    calmar_min=1.5,
    min_allocation_change_pts=5.0,
    max_turnover_pct=30.0,
    blend_scenario_weight=0.4,
    blend_favors_weight=0.6,
)


def _ranked(
    portfolio_id: str,
    *,
    rank: int,
    defender: bool = False,
    sortino: float | None = 1.0,
    calmar: float | None = 2.0,
    max_drawdown: float | None = -0.10,
    allocation: dict[str, float] | None = None,
    gap: float | None = None,
) -> RankedRow:
    row = ValuationRow(
        portfolio_id=portfolio_id,
        defender=defender,
        framework_id="4seasons",
        designed_regime_type_id=None,
        primary_strategy_id="four-seasons-rp",
        allocation=allocation or {"SPY": 30.0, "TLT": 30.0, "IEF": 20.0, "GLD": 20.0},
        max_drawdown_rule=None,
        max_single_asset_pct=None,
        sharpe_rolling=sortino,
        sortino_rolling=sortino,
        calmar_rolling=calmar,
        max_drawdown=max_drawdown,
        volatility=None,
        cagr=None,
        return_3m=None,
        return_6m=None,
        return_1y=None,
        return_3y=None,
        return_5y=None,
        observations=756,
    )
    return RankedRow(
        row=row,
        rank=rank,
        gap_to_defender=None if defender else {"sortino_rolling": gap},
    )


# -- binding caps (CLAUDE.md "Binding caps") -------------------------------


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


# -- UC8-A switch gates ----------------------------------------------------


def test_switch_gates_pass_on_a_clean_challenger() -> None:
    challenger = _ranked(
        "barbell",
        rank=1,
        gap=0.30,
        allocation={"SHY": 35.0, "cash": 30.0, "IEF": 20.0, "SPY": 15.0},
    )
    defender = _ranked("4s", rank=2, defender=True)
    assert switch_gates(challenger, defender, CAPS, THRESHOLDS).passed


def test_gate_1_refuses_a_challenger_ranked_below_the_defender() -> None:
    challenger = _ranked("barbell", rank=3, gap=0.30)
    defender = _ranked("4s", rank=1, defender=True)
    outcome = switch_gates(challenger, defender, CAPS, THRESHOLDS)
    assert not outcome.passed
    assert outcome.failed_gate == "outranks_defender"


def test_gate_2_refuses_a_sortino_gap_below_the_floor() -> None:
    challenger = _ranked("barbell", rank=1, gap=0.01)
    defender = _ranked("4s", rank=2, defender=True)
    assert switch_gates(challenger, defender, CAPS, THRESHOLDS).failed_gate == "sortino_gap_min"


def test_gate_3_calmar_is_absolute_not_relative_to_the_defender() -> None:
    """UC8-A: "compared to the threshold, not to the defender's Calmar" — a
    challenger may pass with a WORSE Calmar than the defender."""
    barbell = {"SHY": 35.0, "cash": 30.0, "IEF": 20.0, "SPY": 15.0}
    challenger = _ranked("barbell", rank=1, gap=0.30, calmar=1.6, allocation=barbell)
    defender = _ranked("4s", rank=2, defender=True, calmar=9.0)
    assert switch_gates(challenger, defender, CAPS, THRESHOLDS).passed

    weak = _ranked("barbell", rank=1, gap=0.30, calmar=1.4, allocation=barbell)
    assert switch_gates(weak, defender, CAPS, THRESHOLDS).failed_gate == "calmar_min"


def test_gate_4_refuses_a_drawdown_rule_breach() -> None:
    """CLAUDE.md: breaching the user drawdown rule "keeps the row ranked but
    excludes it from defender role and proposal candidacy"."""
    challenger = _ranked("barbell", rank=1, gap=0.30, max_drawdown=-0.22)
    defender = _ranked("4s", rank=2, defender=True)
    assert switch_gates(challenger, defender, CAPS, THRESHOLDS).failed_gate == "max_drawdown_pct"


def test_gate_4_refuses_a_concentration_breach() -> None:
    challenger = _ranked("concentrated", rank=1, gap=0.30, allocation={"SPY": 70.0, "cash": 30.0})
    defender = _ranked("4s", rank=2, defender=True)
    assert (
        switch_gates(challenger, defender, CAPS, THRESHOLDS).failed_gate == "max_single_asset_pct"
    )


def test_gate_5_refuses_a_cosmetic_allocation_difference() -> None:
    defender_allocation = {"SPY": 30.0, "TLT": 30.0, "IEF": 20.0, "GLD": 20.0}
    challenger = _ranked(
        "near-clone",
        rank=1,
        gap=0.30,
        allocation={"SPY": 32.0, "TLT": 28.0, "IEF": 20.0, "GLD": 20.0},
    )
    defender = _ranked("4s", rank=2, defender=True, allocation=defender_allocation)
    assert (
        switch_gates(challenger, defender, CAPS, THRESHOLDS).failed_gate
        == "min_allocation_change_pts"
    )


def test_max_allocation_change_counts_a_dropped_ticker_in_full() -> None:
    assert max_allocation_change_pts({"SPY": 30.0, "GLD": 20.0}, {"SPY": 30.0}) == 20.0


# -- UC8-B reallocation: the blend ------------------------------------------


def test_blend_is_04_scenario_plus_06_favors_rounded_to_25() -> None:
    """docs/ARCHITECTURE.md: `delta = 0.4 x scenario_delta + 0.6 x favors_delta`,
    rounded to 2.5-point increments, then re-normalized to sum 100."""
    current = {"SPY": 50.0, "TLT": 50.0}
    scenario = {"SPY": 100.0, "TLT": 0.0}  # scenario_delta: SPY +50, TLT -50
    favors = {"SPY": 0.0, "TLT": 100.0}  # favors_delta:   SPY -50, TLT +50
    # blended delta: SPY 0.4*50 + 0.6*(-50) = -10 -> 40; TLT +10 -> 60.
    assert blend_allocation(current, scenario, favors, THRESHOLDS) == pytest.approx(
        {"SPY": 40.0, "TLT": 60.0}
    )


def test_blend_sums_to_100_after_rounding() -> None:
    current = {"SPY": 33.0, "TLT": 33.0, "GLD": 34.0}
    scenario = {"SPY": 44.0, "TLT": 28.0, "GLD": 28.0}
    blended = blend_allocation(current, scenario, None, THRESHOLDS)
    assert sum(blended.values()) == pytest.approx(100.0)


def test_blend_with_a_none_leg_uses_a_zero_delta_not_a_void() -> None:
    """docs/EXAMPLE.md Step 8: when the top-FAVORS strategy for the regime is
    already the defender's own, the blend is `0.4 x scenario_delta + 0.6 x 0`."""
    current = {"SPY": 50.0, "TLT": 50.0}
    scenario = {"SPY": 100.0, "TLT": 0.0}
    # 0.4 * +50 = +20 -> SPY 70, TLT 30.
    assert blend_allocation(current, scenario, None, THRESHOLDS) == pytest.approx(
        {"SPY": 70.0, "TLT": 30.0}
    )


def test_blend_never_returns_a_negative_sleeve() -> None:
    current = {"SPY": 5.0, "TLT": 95.0}
    scenario = {"SPY": 0.0, "TLT": 100.0}
    favors = {"SPY": 0.0, "TLT": 100.0}
    blended = blend_allocation(current, scenario, favors, THRESHOLDS)
    assert all(w >= 0.0 for w in blended.values())


# -- UC8-B reallocation: the gates ------------------------------------------

ALLOWED = frozenset({"SPY", "TLT", "IEF", "GLD", "DJP", "SHY", "cash"})


def test_reallocation_gates_pass_on_a_clean_proposal() -> None:
    current = {"SPY": 30.0, "TLT": 30.0, "IEF": 20.0, "GLD": 20.0}
    proposed = {"SPY": 22.5, "TLT": 30.0, "IEF": 20.0, "GLD": 27.5}
    assert reallocation_gates(current, proposed, CAPS, THRESHOLDS, ALLOWED).passed


def test_gate_1_refuses_an_allocation_that_does_not_sum_to_100() -> None:
    current = {"SPY": 50.0, "TLT": 50.0}
    proposed = {"SPY": 40.0, "TLT": 45.0}
    outcome = reallocation_gates(current, proposed, CAPS, THRESHOLDS, ALLOWED)
    assert outcome.failed_gate == "allocation_sums_to_100"


def test_turnover_is_the_halved_absolute_delta_sum() -> None:
    """Turnover is `sum(|delta|)/2` — a full rotation is 100%, not 200%."""
    assert turnover_pct({"SPY": 100.0}, {"TLT": 100.0}) == pytest.approx(100.0)


def test_gate_4_refuses_turnover_above_the_ceiling() -> None:
    current = {"SPY": 30.0, "TLT": 30.0, "IEF": 20.0, "GLD": 20.0}
    # Deltas -20/-20/+20/+20 -> sum|delta| 80 -> turnover 40% > the 30% ceiling,
    # while every sleeve stays inside the 40% concentration cap.
    proposed = {"SPY": 10.0, "TLT": 10.0, "IEF": 40.0, "GLD": 40.0}
    assert turnover_pct(current, proposed) == pytest.approx(40.0)
    outcome = reallocation_gates(current, proposed, CAPS, THRESHOLDS, ALLOWED)
    assert outcome.failed_gate == "max_turnover_pct"


def test_gate_5_refuses_a_ticker_outside_allowed_tickers() -> None:
    current = {"SPY": 50.0, "TLT": 50.0}
    proposed = {"SPY": 40.0, "TLT": 30.0, "DOGE": 30.0}
    outcome = reallocation_gates(current, proposed, CAPS, THRESHOLDS, ALLOWED)
    assert outcome.failed_gate == "allowed_tickers"


def test_admissibility_is_decided_without_caps_or_thresholds() -> None:
    """The rule that KEEPS the order right, rather than a note asking for it.

    A check belongs in `_inadmissible` exactly when it can be answered without
    the user's caps or thresholds — which is why `allowed_tickers` sits there
    and `max_turnover_pct` cannot. Passing junk for both proves the split is
    real: if a merit gate ever drifts into that function, this raises or
    returns the wrong name, instead of the mistake surfacing six months later
    as a slightly misleading line in a weekly run digest."""
    junk_caps = Caps(max_single_asset_pct=float("nan"), max_drawdown_pct=float("nan"))
    junk_thresholds = replace(
        THRESHOLDS,
        min_allocation_change_pts=float("nan"),
        max_turnover_pct=float("nan"),
    )
    proposed = {"SPY": 40.0, "TLT": 30.0, "DOGE": 30.0}

    outcome = reallocation_gates({"SPY": 100.0}, proposed, junk_caps, junk_thresholds, ALLOWED)

    assert outcome.failed_gate == "allowed_tickers"


def test_an_unknown_ticker_is_reported_over_any_merit_gate_it_also_trips() -> None:
    """Only the FIRST refusal is reported, so evaluation order decides what the
    owner reads on Monday. This book trips the turnover ceiling too — and used
    to be refused as `max_turnover_pct`, sending the owner to look for a book
    that moved too much rather than one built on an instrument that does not
    exist (owner decision 2026-08-06: relevant reporting is the point)."""
    current = {"SPY": 30.0, "TLT": 30.0, "IEF": 20.0, "GLD": 20.0}
    proposed = {"SPY": 10.0, "TLT": 10.0, "IEF": 40.0, "DOGE": 40.0}
    assert turnover_pct(current, proposed) > THRESHOLDS.max_turnover_pct
    outcome = reallocation_gates(current, proposed, CAPS, THRESHOLDS, ALLOWED)
    assert outcome.failed_gate == "allowed_tickers"


def test_gate_3_refuses_a_reallocation_too_small_to_matter() -> None:
    """The gate IS the replay's "should I propose?" trigger — a sub-5pt tweak
    is noise that only pays costs (see `replay._reallocation_target`)."""
    current = {"SPY": 30.0, "TLT": 30.0, "IEF": 20.0, "GLD": 20.0}
    proposed = {"SPY": 32.0, "TLT": 28.0, "IEF": 20.0, "GLD": 20.0}
    outcome = reallocation_gates(current, proposed, CAPS, THRESHOLDS, ALLOWED)
    assert outcome.failed_gate == "min_allocation_change_pts"


# -- gate 0: well-formedness (the precondition gates 1-5 assume) --------------

NAN, INF = float("nan"), float("inf")


def test_allocation_well_formed_rejects_non_finite_and_negative() -> None:
    assert allocation_well_formed({"SPY": 60.0, "TLT": 40.0})
    assert allocation_well_formed({"SPY": 100.0, "cash": 0.0})  # a zero sleeve is legal
    assert not allocation_well_formed({})
    assert not allocation_well_formed({"SPY": 100.0, "TLT": NAN})
    assert not allocation_well_formed({"SPY": 100.0, "TLT": INF})
    assert not allocation_well_formed({"SPY": 100.0, "TLT": -INF})
    assert not allocation_well_formed({"SPY": 130.0, "TLT": -30.0})


def test_a_short_leg_is_refused_though_every_other_gate_passes() -> None:
    """V1 is long-only. This book sums to 100 and no sleeve exceeds the cap, so
    gates 1-5 see nothing wrong with it — the short leg is arithmetically
    invisible to all of them, which is why gate 0 exists."""
    current = {"SPY": 50.0, "TLT": 50.0}
    proposed = {"SPY": 40.0, "TLT": 40.0, "IEF": 30.0, "GLD": -10.0}
    assert abs(sum(proposed.values()) - 100.0) < 0.1  # gate 1 would pass
    assert concentration_ok(proposed, CAPS)  # gate 2 would pass
    assert max_allocation_change_pts(current, proposed) >= THRESHOLDS.min_allocation_change_pts
    assert turnover_pct(current, proposed) <= THRESHOLDS.max_turnover_pct  # gate 4 too
    outcome = reallocation_gates(current, proposed, CAPS, THRESHOLDS, ALLOWED)
    assert outcome.failed_gate == "allocation_well_formed"


def test_a_nan_weight_is_refused_rather_than_slipping_through_every_comparison() -> None:
    """Every numeric gate is a comparison and every comparison against NaN is
    False, so a NaN sleeve passed the sum, concentration, min-change and
    turnover gates and reached the writeback. It is also order-dependent —
    `max()` keeps or discards NaN depending on the key's position — so the same
    book could be refused by different gates, or by none."""
    current = {"SPY": 30.0, "TLT": 70.0}
    proposed = {"SPY": 50.0, "TLT": 50.0, "GLD": NAN}
    assert not (abs(sum(proposed.values()) - 100.0) > 0.1)  # gate 1 was blind
    assert not (turnover_pct(current, proposed) > THRESHOLDS.max_turnover_pct)  # gate 4 too
    outcome = reallocation_gates(current, proposed, CAPS, THRESHOLDS, ALLOWED)
    assert outcome.failed_gate == "allocation_well_formed"

    # ... and the NaN-first ordering, which used to fail on a different gate
    reordered = {"GLD": NAN, "SPY": 50.0, "TLT": 50.0}
    assert (
        reallocation_gates(current, reordered, CAPS, THRESHOLDS, ALLOWED).failed_gate
        == "allocation_well_formed"
    )


def test_a_nan_in_the_INCUMBENT_blinds_the_two_comparison_gates() -> None:
    """Found by the property test below, not by review — and it is the same
    defect one argument over. Gates 3 and 4 measure the target AGAINST the
    incumbent, so a NaN in `current` makes `max_allocation_change_pts` and
    `turnover_pct` return NaN, and both gates are `<` / `>` comparisons that
    NaN answers False. A perfectly legal proposal was accepted after being
    measured against a book that is not a book."""
    current = {"DJP": NAN, "GLD": 50.0}
    proposed = {"DJP": 33.34, "GLD": 33.33, "IEF": 33.33}
    assert allocation_well_formed(proposed)  # the target is beyond reproach
    assert math.isnan(turnover_pct(current, proposed))  # the measurement is not
    outcome = reallocation_gates(current, proposed, CAPS, THRESHOLDS, ALLOWED)
    assert outcome.failed_gate == "current_allocation_well_formed"


def test_an_empty_incumbent_is_well_formed_not_malformed() -> None:
    """Holding nothing is the market-signal stack's opening state
    (`market_signal_cycle.held_allocation`), so the incumbent predicate must
    accept `{}` where the TARGET predicate rejects it."""
    assert weights_well_formed({})
    assert not allocation_well_formed({})


# -- property tests: the gate chain as a LAW, not as six examples ------------
#
# CLAUDE.md "Tests": "hypothesis for numeric invariants that must hold at the
# edges". The edges are exactly where the example tests above came from — and
# they came from a REVIEW, not from the suite, because a NaN slipping through
# four comparisons is an interaction nobody writes down as an example. A
# generator that is allowed to produce nan/inf/negative weights finds it.

_TRADABLE = sorted(ALLOWED)
_POISON = [NAN, INF, -INF, -0.0001, -50.0]


@st.composite
def _allocations(draw: st.DrawFn) -> dict[str, float]:
    """Mostly-legal books with a pathological sleeve injected part of the time.

    Deliberately NOT `st.dictionaries(..., st.floats())`: unconstrained floats
    essentially never sum to 100, so every example would be refused on gate 1
    and the law below would hold vacuously. Normalising first puts the generator
    in the region where the gates actually have to decide something, and the
    poison step is what walks it back off the edge."""
    tickers = draw(st.lists(st.sampled_from(_TRADABLE), min_size=2, max_size=5, unique=True))
    raw = draw(
        st.lists(
            st.floats(min_value=0.1, max_value=100.0),
            min_size=len(tickers),
            max_size=len(tickers),
        )
    )
    total = sum(raw)
    allocation = {t: w / total * 100.0 for t, w in zip(tickers, raw, strict=True)}
    poison = draw(st.one_of(st.none(), st.sampled_from(_POISON)))
    if poison is not None:
        allocation[draw(st.sampled_from(tickers))] = poison
    return allocation


@settings(max_examples=400)
@given(current=_allocations(), proposed=_allocations())
def test_reallocation_gates_pass_exactly_when_every_postcondition_holds(
    current: dict[str, float], proposed: dict[str, float]
) -> None:
    """`passed` is the conjunction of the six postconditions — asserted as an
    IFF, and both directions earn their keep.

    (->) SOUNDNESS: nothing malformed is ever accepted. This is the direction
    the short-leg and NaN defects broke.
    (<-) COMPLETENESS: every book satisfying all six IS accepted, which is what
    stops this property from being vacuously true — a generator that only ever
    produced refusals would still pass a one-directional test."""
    expected = (
        allocation_well_formed(proposed)
        and weights_well_formed(current)
        and abs(sum(proposed.values()) - 100.0) <= ALLOCATION_SUM_TOLERANCE
        and concentration_ok(proposed, CAPS)
        and max_allocation_change_pts(current, proposed) >= THRESHOLDS.min_allocation_change_pts
        and turnover_pct(current, proposed) <= THRESHOLDS.max_turnover_pct
        and not (set(proposed) - ALLOWED)
    )
    assert reallocation_gates(current, proposed, CAPS, THRESHOLDS, ALLOWED).passed is expected


@settings(max_examples=400)
@given(proposed=_allocations())
def test_no_accepted_allocation_is_ever_unholdable(proposed: dict[str, float]) -> None:
    """The single guarantee the owner cares about, stated without reference to
    any gate: a book that reaches the writeback can be BOUGHT — every weight a
    finite, non-negative number. V1 is long-only and nothing downstream re-checks
    it."""
    if reallocation_gates({"SPY": 100.0}, proposed, CAPS, THRESHOLDS, ALLOWED).passed:
        assert proposed
        for weight in proposed.values():
            assert math.isfinite(weight) and weight >= 0.0


def test_the_haven_chain_is_exempt_on_the_cognitive_path_too() -> None:
    """Owner decision 2026-08-09, from 2008-10-01 of the on-stack M8b run.

    The incumbent was the stack's own IEF 100 — legal, the market-signal path
    has exempted the haven since ADR-007's second addendum — and the Worker
    proposed IEF 72.5 / TLT 12.5 / GLD 10 / cash 5. A DE-concentration, refused
    by `max_single_asset_pct`, which left the 100% standing: the gate could only
    freeze the breach it would not let the Worker reduce.

    The exemption is about the SLEEVE, not the path. Pinned with the real
    numbers, against the behaviour that shipped, and with the conviction bet
    that must still be refused."""
    caps = Caps(max_single_asset_pct=50.0, max_drawdown_pct=-25.0)
    allowed = frozenset({"IEF", "TLT", "GLD", "SPY", "cash"})
    incumbent = {"IEF": 100.0}
    de_concentrated = {"IEF": 72.5, "TLT": 12.5, "GLD": 10.0, "cash": 5.0}

    # What shipped, and what it cost: the move toward compliance, refused.
    assert (
        reallocation_gates(incumbent, de_concentrated, caps, THRESHOLDS, allowed).failed_gate
        == "max_single_asset_pct"
    )
    assert reallocation_gates(
        incumbent, de_concentrated, caps, THRESHOLDS, allowed, exempt=HAVEN_EXEMPT
    ).passed

    # A conviction bet on a NON-haven sleeve is still bound, exemption or not.
    concentrated_equity = {"SPY": 70.0, "IEF": 30.0}
    assert (
        reallocation_gates(
            incumbent, concentrated_equity, caps, THRESHOLDS, allowed, exempt=HAVEN_EXEMPT
        ).failed_gate
        == "max_single_asset_pct"
    )


# -- the cap binds an asset class, not a ticker (2026-08-14) ----------------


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
