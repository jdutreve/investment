"""Measure a proposed RULE revision of the market-signal stack over 35 years.

WHY THIS EXISTS. The M8b runs produced 22 innovations across two passes, and
the great majority were `strategy_revision` proposals that change a RULE and
carry no target allocation. `writeback._commit_candidate_portfolio` needs an
allocation to build a NAV, FAVORS needs a NAV, and probation judges on FAVORS —
so a rule revision had no path to evidence at all. It was born `proposed`,
waited out its windows unmeasurable, and was closed. **The most reproducible
output of the screen was untestable by the machine that produced it.**

It did not have to be. The two revisions adopted on 2026-08-07 (IWN under the
overlay, the haven trend-checked) were measured in minutes, by running the same
`walk_decisions` twice with one constant changed. Every rule revision that only
moves a KNOWN KNOB is testable the same way; what was missing is a list of the
knobs and a function that runs the comparison.

WHAT IS NOT TESTABLE HERE, and the boundary is honest: a revision that needs new
CODE (a new signal, a different classifier shape) is outside this, and the
registry saying so is itself useful — "we cannot measure this yet" is a better
verdict than an unmeasurable strategy quietly ageing out.

THE VERDICT RULE is PARETO over the four NavMetrics indicators: adopt iff at
least one improves and none degrades. It was "Sortino not degraded AND max
drawdown improved" — the Worker's own words, and the test the 2026-08-07 pair
was adopted under — until measuring the Worker's most repeated critique showed
that test could only ever adopt OVERLAY changes, because the stack's max
drawdown is an overlay property and book selection cannot move it (see `adopt`).
Rule #1 is intact: nothing may get worse.
"""

import dataclasses
import json
import math
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from typing import Any, Literal

import numpy as np
import pandas as pd

from investment.db.sqlite import InvestmentDB
from investment.mechanical import market_signal, ratios
from investment.mechanical.book_nav import NavMetrics

# The five answers a measurement can give. A Literal rather than a bare str so
# a caller that maps over them (`writeback`, `render`, the digest alert) fails
# type-checking when a sixth arrives, instead of silently falling through the
# `else` branch the way the True/False/None mapping did.
#
# `insufficient` is the newest (ADR-006 amendment, 2026-09-16): the effect is
# there and the evidence is not. It was the fifth to arrive and the first to be
# added because a verdict was WRONG rather than merely unsaid.
Verdict = Literal["adopt", "trade-off", "reject", "insufficient", "unmeasurable"]

# The knobs a revision may move and still be measured mechanically. Name ->
# (module attribute, coercer). Anything outside this set needs code, and
# `extract_overrides` says so rather than guessing.
#
# Kept deliberately SMALL. Every entry is a constant `walk_decisions` reads, so
# overriding it exercises the real decision path rather than a parallel model —
# the same discipline `agentic_replay` follows by calling `run_decision_cycle`
# instead of reimplementing it.
TESTABLE_PARAMETERS: dict[str, str] = {
    "trend_sleeves": "TREND_SLEEVES",
    "trend_haven": "TREND_HAVEN",
    "trend_fallback_haven": "TREND_FALLBACK_HAVEN",
    "confirm_decisions": "CONFIRM_DECISIONS",
    "ma_windows": "MA_WINDOWS",
    "median_window_years": "MEDIAN_WINDOW_YEARS",
    "spread_speed_veto": "SPREAD_SPEED_VETO",
    "spread_speed_wide_trigger": "SPREAD_SPEED_WIDE_TRIGGER",
    "spread_stress_sleeve_gate": "SPREAD_STRESS_SLEEVE_GATE",
    "stress_gated_sleeves": "STRESS_GATED_SLEEVES",
    "slope_bear_veto": "SLOPE_BEAR_VETO",
    "slope_speed_veto": "SLOPE_SPEED_VETO",
}

# What each knob MEANS, in the Worker's terms — the text it reads when deciding
# whether its critique is expressible. Separate from the attribute map because
# they answer different questions, and paired with it by a test: a knob added
# without a description fails, rather than existing in the registry and being
# invisible to the only thing that can name it.
PARAMETER_DESCRIPTIONS: dict[str, str] = {
    "trend_sleeves": (
        "which sleeves the trend overlay moves line by line (the haven is not one of them: "
        "it is read on the same lines, all-or-nothing)"
    ),
    "trend_haven": "where a below-trend sleeve is redirected",
    "trend_fallback_haven": "where it goes when the haven is itself below trend",
    "confirm_decisions": "consecutive agreeing decisions before a book change",
    "ma_windows": (
        "the trend overlay's moving-average windows, a LIST — one vote each, so a sleeve "
        "below k of n lines moves k/n of its weight (e.g. [150, 300]; [300] is all-or-nothing)"
    ),
    "median_window_years": "how many YEARS the signal's trailing medians look back",
    # The lookback is INTERPOLATED, not typed: these three descriptions state the
    # units a model must write its candidate in, so a hand-typed "30 days" that
    # outlived `SPEED_LOOKBACK_DAYS` would have the Worker proposing
    # numbers on a scale the walk does not use.
    "spread_speed_veto": (
        "defer the risk-on wide-spread book while the spread is still widening faster "
        f"than this, in spread points per {market_signal.SPEED_LOOKBACK_DAYS} days "
        "(null = off)"
    ),
    "spread_speed_wide_trigger": (
        "enter the risk-on wide-spread book as soon as the spread widens faster than "
        "this, whatever the level says, same units (null = off)"
    ),
    "spread_stress_sleeve_gate": (
        "send the gated sleeves to the haven whenever the spread is wide and widening "
        "faster than this, without waiting for their own trend read, same units (null = off)"
    ),
    "stress_gated_sleeves": (
        "which sleeves that stress gate empties — equities by default, and credit "
        "sleeves are the obvious candidate to add"
    ),
    # THE SLOPE'S FIRST TESTABLE KNOB, and the reason it exists is a claim that
    # arrived three times with nowhere to go: the three knobs above all read the
    # SPREAD's trajectory, so "this steepening is bear-flavored" was
    # unmeasurable prose and twice became a `reference` invariant that nothing
    # can ever confront (mechanical/market_signal.py SLOPE_BEAR_VETO).
    # THE WORKER'S 2026-09-13 CLAIM, made nameable. It filed a `strategy_revision`
    # for it with no `parameters`, because the vocabulary had no slope-trajectory
    # knob — `slope_bear_veto` reads the LONG END's speed, not the curve's — so it
    # went to probation, where a rule revision carries no allocation and earns no
    # FAVORS: the slow path that closes unmeasured. Here it is a knob, and the
    # next sweep answers it.
    "slope_speed_veto": (
        "distrust a STEEP slope reading the curve is COLLAPSING out of — read it as flat "
        "while the slope itself falls faster than this, in slope points per "
        f"{market_signal.SPEED_LOOKBACK_DAYS} days (stated positive). Different question from "
        "slope_bear_veto, which asks whether the LONG END drives a steepening: a curve can "
        "flatten fast with the 10-year going nowhere (null = off)"
    ),
    "slope_bear_veto": (
        "distrust a STEEP slope reading when the long end is driving it — read the curve "
        "as flat while the 10-year yield (DGS10) rises faster than this, in yield points "
        f"per {market_signal.SPEED_LOOKBACK_DAYS} days, which tells a bear steepener "
        "(long end selling off) from a bull one (front end easing). Both books it "
        "redirects to carry LESS duration (null = off)"
    ),
}


def describe_testable_parameters() -> str:
    """The knob vocabulary as prompt text, GENERATED from the registry.

    The same promise `market_signal.describe_rule` makes, for the same reason
    and after the same failure. This list was hand-written in
    `skill-read-market-signal.md`, and on 2026-08-09 a knob was added
    (`spread_speed_veto`) that the list did not mention — so the Worker could not
    name the one parameter built specifically to express its most repeated
    critique, and would have gone on filing that critique as unmeasurable prose.

    THIS IS THE LOOP CLOSING, and it is why the list must not be typed by hand:
    a knob added here becomes nameable by the Worker on the very next cycle, the
    revision naming it is measured over 35 years on the spot, and ADR-006 issues
    a verdict — with no human noticing anything. A hand-written list breaks that
    chain at its first link, silently, and the break looks exactly like a Worker
    with nothing to say."""
    width = max(len(name) for name in TESTABLE_PARAMETERS)
    return "\n".join(
        f"    {name:<{width}}  {PARAMETER_DESCRIPTIONS[name]}" for name in TESTABLE_PARAMETERS
    )


# The knobs whose VALUE must name a tradable sleeve, and the ones that must be a
# positive whole number. A model writes these, and until 2026-08-09 nothing
# checked them: `measure_revision` set the module constant and the error
# surfaced as a `KeyError` deep inside a pandas price frame, twice in two days
# (`dynamic_best_of(GLD,IEF)` on 08-08, `SHY` on 08-09). Both degraded cleanly —
# the caller catches and logs "could not be measured" — but the revision then
# carries a traceback instead of a verdict, and the owner reads neither.
_TICKER_KNOBS = frozenset(
    {"trend_haven", "trend_fallback_haven", "trend_sleeves", "stress_gated_sleeves"}
)
_COUNT_KNOBS = frozenset({"confirm_decisions", "median_window_years"})
# Knobs whose value is a LIST of positive whole numbers. `ma_windows` joined on
# 2026-08-14 when the overlay became graduated: it used to be one integer, and a
# revision naming a bare int must fail loudly rather than be silently wrapped —
# "300" and "[300]" are the same rule, but "[150, 300]" is not "150".
_COUNT_LIST_KNOBS = frozenset({"ma_windows"})
# A threshold in ITS OWN SERIES' units (the spread's for the three that read
# BAA10Y, the 10-year yield's for `slope_bear_veto`), so any finite number is
# expressible — including a negative one, which for the spread knobs vetoes only
# while spreads are TIGHTENING and for `slope_bear_veto` distrusts a steep curve
# whose long end is RALLYING. Both are perfectly good things to measure and
# reject; the point of the registry is that neither has to be argued about
# first.
_FLOAT_KNOBS = frozenset(
    {
        "spread_speed_veto",
        "spread_speed_wide_trigger",
        "spread_stress_sleeve_gate",
        "slope_bear_veto",
        "slope_speed_veto",
    }
)

# WHAT COUNTS AS "UNCHANGED", and the number is MEASURED, not chosen.
#
# A Pareto verdict has to tell an indicator that MOVED from one that merely got
# there by a different path. Two things move these numbers without the strategy
# changing at all, and both are measured rather than assumed:
#
#   float noise — the velocity veto reached the SAME covid trough by a different
#   arithmetic path: -0.2061245891298571 vs -0.20612458912985732, a delta of
#   -2.2e-16. An exact comparison called that a degradation and refused the
#   revision. Left alone it refuses EVERYTHING, since any change perturbs every
#   indicator at machine epsilon.
#
#   THE GROUND ITSELF — and this is the larger term. Shifting the replay's start
#   date across 1991 changes nothing about the strategy (it is not a different
#   strategy because you began measuring it in March), and moves the indicators
#   by this much over twelve starts, 2026-08-09:
#
#       indicator        spread   stdev
#       sortino           0.71%   0.20%
#       cagr              0.54%   0.15%
#       calmar            0.54%   0.15%
#       max_drawdown      0.00%   0.00%
#
#   Independently corroborated: the 2026-08-03 re-seed moved CAGR by 0.36% with
#   418 IDENTICAL decisions (docs/IMPROVEMENTS.md I-48).
#
# 0.71% is the worst observed spread — Sortino's — so anything smaller is ground
# and not result. It is a NOISE floor, deliberately not a materiality threshold:
# a 1% band was considered and refused because it sits inside the 8-basis-point
# corridor between this floor and the smallest improvement the sweep classifies
# as real (+1.02% of Sortino at a 225-day window, then `ma_window_days`).
# Choosing a number in that
# corridor decides one specific case, which is calibrating to an outcome rather
# than measuring noise. Whether a small Sortino loss is worth a large drawdown
# gain is a TRADE-OFF and belongs to the owner, stated as such — not laundered
# through a tolerance.
#
# Verified to change no verdict on the day it shipped: it only stops the system
# ever calling a shift of the ground an improvement.
NOISE_REL_TOL = 0.0071
NOISE_ABS_TOL = 1e-12

# THE SAMPLING-UNCERTAINTY HALF OF A VERDICT (ADR-006 amendment, 2026-09-16).
#
# `NOISE_REL_TOL` above is the GROUND moving — how far an indicator shifts when
# the replay's start date does, which changes nothing about the strategy. That is
# not the sample's luck, and the two differ by an order of magnitude: measured
# 2026-09-13, the paired 90% interval of a Sortino difference is about +/-0.08
# over 33 years and +/-0.15 over a half, against a floor of 0.009. Every verdict
# this module issued was therefore decided inside the luck margin, in both
# directions — `SLOPE_BEAR_VETO` refused on -0.013, `SPREAD_SPEED_VETO` adopted
# at P = 0.11 and live since.
#
# PAIRED, which is what makes the test possible at all: the two arms hold the
# same book on 85-96% of days, so resampling them on the SAME blocks removes the
# shared variance and leaves the difference. An unpaired test on this much
# history resolves nothing.
#
# Blocks of one trading quarter keep the autocorrelation a day-by-day resample
# would destroy; the seed is fixed so a verdict is reproducible from the ledger.
EVIDENCE_BLOCK_DAYS = 63
EVIDENCE_DRAWS = 2000
EVIDENCE_CHUNK = 250
EVIDENCE_SEED = 20260916
# The same 5% ADR-006 uses for the invariant tail, and for the same question:
# would evidence this good arrive by chance?
EVIDENCE_ALPHA = 0.05


@dataclasses.dataclass(frozen=True)
class Evidence:
    """What a resample of the same history says about a Sortino difference.

    `p_improve` is the share of resamples in which the difference is NOT an
    improvement, `p_degrade` the share in which it is NOT a degradation, so the
    gate reads the same way in both directions; `ci_low`/`ci_high` are the 90%
    interval for a reader who wants the size rather than the verdict."""

    p_improve: float
    p_degrade: float
    ci_low: float
    ci_high: float


def _sortino(excess: np.ndarray) -> np.ndarray:
    """Sortino over rows of daily EXCESS returns (MAR = rf) — `ratios.rolling_sortino`'s
    pinned formula applied to a whole row instead of a rolling window."""
    downside = np.sqrt((np.minimum(excess, 0.0) ** 2).mean(axis=-1))
    # `asarray` because numpy's own operators are untyped here and mypy --strict
    # refuses the Any that comes back out of them.
    return np.asarray(excess.mean(axis=-1) / downside * math.sqrt(252))


def measure_evidence(
    baseline_nav: pd.Series, variant_nav: pd.Series, rf: pd.Series
) -> Evidence | None:
    """Resample both arms on the same moving blocks and ask how often the Sortino
    difference fails to reproduce. `None` when the window is too short to resample,
    which is read as "evidence not measured" and never as "no effect"."""
    idx = baseline_nav.dropna().index.intersection(variant_nav.dropna().index)
    if len(idx) < EVIDENCE_BLOCK_DAYS * 4:
        return None
    daily_rf = rf.reindex(idx).ffill().to_numpy()[1:]
    base = baseline_nav.loc[idx].pct_change().to_numpy()[1:] - daily_rf
    variant = variant_nav.loc[idx].pct_change().to_numpy()[1:] - daily_rf
    n = len(base)
    rng = np.random.default_rng(EVIDENCE_SEED)
    parts: list[np.ndarray] = []
    for _ in range(0, EVIDENCE_DRAWS, EVIDENCE_CHUNK):
        starts = rng.integers(
            0, n - EVIDENCE_BLOCK_DAYS, size=(EVIDENCE_CHUNK, n // EVIDENCE_BLOCK_DAYS + 1)
        )
        rows = (starts[:, :, None] + np.arange(EVIDENCE_BLOCK_DAYS)).reshape(EVIDENCE_CHUNK, -1)
        parts.append(_sortino(variant[rows[:, :n]]) - _sortino(base[rows[:, :n]]))
    deltas = np.concatenate(parts)
    return Evidence(
        p_improve=float((deltas <= 0.0).mean()),
        p_degrade=float((deltas >= 0.0).mean()),
        ci_low=float(np.quantile(deltas, EVIDENCE_ALPHA)),
        ci_high=float(np.quantile(deltas, 1.0 - EVIDENCE_ALPHA)),
    )


# The window `run_market_signal` defaults to — named there, not here. It was a
# COPY of that pair of literals, which is the drift this project keeps finding:
# two statements of one fact with nothing making them agree.
FULL_WINDOW = market_signal.PINNED_WINDOW


def untestable_values(overrides: dict[str, Any]) -> dict[str, str]:
    """`{knob: why}` for every override this registry cannot apply, empty if all
    are applicable.

    A knob NAMED correctly can still carry a value the walk cannot use, and the
    two failures are different answers: an unknown knob means "the registry does
    not reach that", an unusable value means "the proposal is not expressible".
    Both belong in the verdict; neither belongs in a traceback.

    `cash` is legal as the FALLBACK haven and nowhere else, which is one notch
    narrower than the first version of this check allowed — and the measurement
    sweep it exists to protect caught it the same hour: `trend_haven: cash`
    passed validation and then raised `KeyError: 'cash'` inside the price frame.
    The primary haven is TREND-CHECKED, so it needs a series; the fallback is
    where the overlay goes precisely because cash cannot fall."""
    bad: dict[str, str] = {}
    # What the RUN can serve, not what the books happen to hold — a haven is
    # where the overlay flees to and need not be a sleeve. The two were the same
    # set until 2026-08-11, which is why SHY (active, full 1991 history) came
    # back as "not a tradable sleeve with a price series".
    known = set(market_signal.LOADABLE_TICKERS)
    for knob, value in overrides.items():
        if knob in _TICKER_KNOBS:
            names = list(value) if isinstance(value, list | tuple) else [value]
            allowed = known | (
                {market_signal.TREND_FALLBACK_HAVEN} if knob == "trend_fallback_haven" else set()
            )
            unknown = [n for n in names if not isinstance(n, str) or n not in allowed]
            if unknown:
                bad[knob] = (
                    f"outside the instruments this run loads prices for "
                    f"({', '.join(sorted(known))}): {unknown}"
                )
        elif knob in _FLOAT_KNOBS and not (
            isinstance(value, int | float) and not isinstance(value, bool)
        ):
            bad[knob] = f"expected a number in spread units, got {value!r}"
        elif knob in _COUNT_KNOBS and not (
            isinstance(value, int) and not isinstance(value, bool) and value > 0
        ):
            bad[knob] = f"expected a positive whole number, got {value!r}"
        elif knob in _COUNT_LIST_KNOBS and not (
            isinstance(value, list | tuple)
            and value
            and all(isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in value)
        ):
            # A BARE INT MUST FAIL rather than be wrapped: the graduated overlay
            # reads this as a list of voters, so 300 and [300] are the same rule
            # but [150, 300] is not 150, and silently wrapping would let a model
            # propose a window when it meant a set of them.
            bad[knob] = f"expected a non-empty list of positive whole numbers, got {value!r}"
    return bad


def direction(baseline: float, variant: float) -> int:
    """+1 improved, -1 degraded, 0 unchanged — every indicator being
    higher-is-better (see `RevisionMeasurement.deltas`).

    `math.isclose` rather than `==`, for the reason `NOISE_REL_TOL` records: two
    runs that reach the same trough by different arithmetic differ in the last
    bit, and a verdict that cannot say "unchanged" refuses every revision ever
    proposed.

    PUBLIC because a second comparator arrived (`mechanical/attribution.py`,
    2026-08-30) and hit the SAME covid trough at the SAME machine epsilon —
    `ms-trend-baseline` reproduces the stack's max drawdown to the last bit by
    construction, so an exact `>` made float noise decide whether the control
    arm beat the stack. The measured noise floor above is the answer to both
    questions, and it must be ONE floor: two comparators with two epsilons would
    be two statements of one fact with nothing making them agree."""
    if math.isclose(baseline, variant, rel_tol=NOISE_REL_TOL, abs_tol=NOISE_ABS_TOL):
        return 0
    return 1 if variant > baseline else -1


@dataclasses.dataclass(frozen=True)
class RevisionMeasurement:
    """Baseline and variant measured in ONE process on ONE data vintage.

    Both, always. Comparing a variant against a figure pinned on another day is
    what I-48 is about: the seed's backfill start rolls, Yahoo restates adjusted
    closes, and a 0.4pp 'improvement' can be the ground moving. The baseline is
    re-measured every time so the delta is the only thing that varies."""

    overrides: dict[str, Any]
    baseline: NavMetrics
    variant: NavMetrics
    baseline_turnover: float
    variant_turnover: float
    # None when the measurement predates the bootstrap, or when the window is too
    # short to resample. Absent evidence is not evidence of absence: a
    # measurement carrying none keeps the four-answer behaviour.
    evidence: Evidence | None = None

    @property
    def sortino_delta(self) -> float | None:
        if self.baseline.sortino is None or self.variant.sortino is None:
            return None
        return self.variant.sortino - self.baseline.sortino

    @property
    def drawdown_delta(self) -> float | None:
        """POSITIVE means the drawdown got shallower — the improvement direction.
        Both are negative fractions, so the sign flip is worth stating rather
        than leaving every caller to work it out."""
        if self.baseline.max_drawdown is None or self.variant.max_drawdown is None:
            return None
        return self.variant.max_drawdown - self.baseline.max_drawdown

    @property
    def deltas(self) -> dict[str, float] | None:
        """variant - baseline, per indicator. EVERY `NavMetrics` field is
        higher-is-better, `max_drawdown` included: it is a negative fraction, so
        -0.18 beats -0.24 and the sign needs no special case.

        `None` if any indicator is missing on either arm — a partial comparison
        is not a comparison."""
        base, var = self.baseline.as_map(), self.variant.as_map()
        if any(base[k] is None or var[k] is None for k in base):
            return None
        return {k: float(var[k]) - float(base[k]) for k in base}  # type: ignore[arg-type]  # guarded

    @property
    def verdict(self) -> Verdict:
        """PARETO, with the ARBITRATION case named — four answers, not three.

        WHY THE FOURTH EXISTS (owner decision, 2026-08-13). Pareto refuses
        anything that degrades an indicator, which is right and stays right. But
        it gave `reject` to two completely different things: a revision that
        makes everything worse, and a revision that buys a large gain with a
        small loss. The owner never saw the second kind, because the word was
        the same and the strategy was closed either way.

        The case that forced it is measured and sitting in docs/V1_STRATEGY.md:
        a 125-day window (then the knob `ma_window_days`, superseded by the
        list-valued `ma_windows`) improves the max drawdown by 2.75pp — from -20.61%
        to -17.86%, the largest safety gain ever measured on this stack — and
        gives up 0.94% of Sortino. Refused, silently, by both the original
        acceptance test and by Pareto. No rule in this system could adopt it,
        and no rule could even REPORT it, so the one change that would have
        bought real safety looked exactly like a bad idea.

        So:
          adopt        at least one improves, NONE degrades — unchanged, and
                       still the only verdict that acts on its own;
          trade-off    at least one improves AND at least one degrades — the
                       machine measured it and will not decide it;
          reject       nothing improves and something degrades;
          unmeasurable an indicator is missing on either arm.

        RULE #1 IS INTACT. `trade-off` adopts nothing and changes no constant —
        it is strictly a widening of what the system can SAY. The exchange rate
        between drawdown and Sortino is not defined here and deliberately never
        will be: choosing that number after seeing the cases is calibrating to
        an outcome, which is exactly the reasoning that refused a 1% noise band
        (see NOISE_REL_TOL). An arbitration belongs to the owner, stated as one.

        THE TEST USED TO BE "Sortino not degraded AND max drawdown improved",
        which the proposing Worker wrote and which the 2026-08-07 pair was
        adopted under. Measuring the Worker's own most repeated critique
        (`SPREAD_SPEED_VETO`) is what retired it, on 2026-08-09.

        The veto improved Sortino by 0.071 and CAGR by 0.38pp and was refused,
        because the drawdown did not move — and it could not have: the stack's
        worst drawdown is 2020-03-20, the book in force through the covid crash
        was already the tight one, and the veto only defers a WIDE read. The
        -20.61% belongs to the trend overlay's latency, not to book selection.
        So "the drawdown must IMPROVE" was structurally an overlay-only filter:
        no book-selection revision could ever pass it, whatever its merit, and
        both revisions ever adopted were overlay changes.

        Pareto keeps the doctrine and drops the artefact. Nothing may get worse
        — rule #1 is intact, and a revision that buys CAGR with drawdown is
        still refused on the spot. What changes is that a revision improving
        return at UNCHANGED risk is now expressible as an adoption instead of
        being rejected without the test ever being able to say why (owner
        decision 2026-08-09).

        A FIFTH ANSWER SINCE 2026-09-16, and it is the honest one. `insufficient`
        means the effect is there and the evidence is not: `NOISE_REL_TOL` tells a
        move from the ground shifting and says nothing about whether the sample's
        own luck reproduces it, which a paired bootstrap puts at ten to twenty
        times that floor. An adoption now also needs P(delta <= 0) <= ALPHA, and a
        rejection resting on a DEGRADATION needs P(delta >= 0) <= ALPHA. A
        revision that moves nothing beyond the floor stays `reject` — a measured
        null is an answer, and only a difference too small to TRUST becomes
        `insufficient` (ADR-006 amendment)."""
        base, var = self.baseline.as_map(), self.variant.as_map()
        if any(base[k] is None or var[k] is None for k in base):
            return "unmeasurable"
        directions = [direction(float(base[k]), float(var[k])) for k in base]  # type: ignore[arg-type]  # guarded
        improved, degraded = any(d > 0 for d in directions), any(d < 0 for d in directions)
        if improved and degraded:
            return "trade-off"
        if not improved and not degraded:
            return "reject"
        if self.evidence is None:
            return "adopt" if improved else "reject"
        chance = self.evidence.p_improve if improved else self.evidence.p_degrade
        return "insufficient" if chance > EVIDENCE_ALPHA else ("adopt" if improved else "reject")

    @property
    def traded(self) -> str | None:
        """What a `trade-off` costs and buys, one indicator per clause, or None
        when the verdict is not one. The whole point of the fourth verdict is
        that the owner reads the EXCHANGE rather than the word, so the numbers
        travel with it — into the log line, the EventLog payload and the digest
        alert, none of which would otherwise carry them."""
        if self.verdict != "trade-off":
            return None
        deltas = self.deltas or {}
        # BY `direction`, not by the raw sign — the verdict's own test. A delta
        # inside the noise floor is "unchanged" to the verdict, and the raw sign
        # listed it anyway: the 2026-09-13 slope-veto sweep printed "costs
        # max_drawdown -0.000" beside a drawdown that had not moved.
        base, var = self.baseline.as_map(), self.variant.as_map()
        moved = {k: direction(float(base[k]), float(var[k])) for k in deltas}  # type: ignore[arg-type]  # a trade-off has every indicator
        gains = [f"{k} {v:+.3f}" for k, v in sorted(deltas.items()) if moved[k] > 0]
        losses = [f"{k} {v:+.3f}" for k, v in sorted(deltas.items()) if moved[k] < 0]
        return f"buys {', '.join(gains)} — costs {', '.join(losses)}"


def extract_overrides(spec: dict[str, Any]) -> dict[str, Any] | None:
    """The testable parameter changes a revision spec proposes, or None.

    Reads ONE structured field, `spec["parameters"]`, and never the prose. A
    revision's `proposed_rule` is a sentence written by a language model; parsing
    it into constants would be guessing, and guessing wrong here means measuring
    a rule nobody proposed and reporting the result as evidence.

    So the contract is on the proposer: name the knobs, in a dict, or accept that
    the claim is not mechanically testable. `worker/skills/skill-read-market-
    signal.md` tells it which knobs exist — the same pattern as the queryable
    schema and the citable-invariant list, and for the same reason: a constraint
    the model is told is a constraint it can satisfy.

    Returns None (not an empty dict) when nothing testable is named, so the
    caller can tell "proposes no parameter change" from "proposes an empty one"."""
    raw = spec.get("parameters")
    if not isinstance(raw, dict):
        return None
    overrides = {k: v for k, v in raw.items() if k in TESTABLE_PARAMETERS}
    return overrides or None


def unknown_parameters(spec: dict[str, Any]) -> list[str]:
    """Named parameters this registry cannot move — the reason a revision is
    only PARTLY testable, which the verdict must carry rather than silently
    measuring the half it understands."""
    raw = spec.get("parameters")
    if not isinstance(raw, dict):
        return []
    return sorted(k for k in raw if k not in TESTABLE_PARAMETERS)


async def measure_revision(
    db: InvestmentDB,
    overrides: dict[str, Any],
    *,
    start: date | None = None,
    end: date | None = None,
    title: str | None = None,
) -> RevisionMeasurement:
    """Run the stack twice — as it is, then with `overrides` — and return both.

    `start`/`end` BOUND THE WINDOW, and exist so out-of-sample validation is a
    capability of the measurement rather than a scratchpad hack. A knob that
    "adopts" on the whole 35-year sample and on neither half of it has been
    fitted, not found, and the only way to see that is to measure the halves
    with the same function that measured the whole. Defaults keep
    `run_market_signal`'s own window.

    The overrides are applied by SETTING THE MODULE CONSTANTS and restoring them
    in a `finally`. That is blunt, and the alternative is worse: threading six
    parameters through `run_market_signal`, `walk_decisions` and
    `apply_trend_overlay` would add a knob-passing seam to the live decision path
    for the sole benefit of an offline measurement, and the live path is the one
    thing this module must not perturb. Single-process, single-writer, no
    concurrency (ADR-004) — the restore is the whole guarantee needed."""
    unusable = untestable_values(overrides)
    if unusable:
        raise ValueError(f"revision names values the walk cannot apply: {unusable}")

    window: dict[str, date] = {}
    if start is not None:
        window["start"] = start
    if end is not None:
        window["end"] = end
    baseline_run = await market_signal.run_market_signal(db, **window)  # type: ignore[arg-type]  # date kwargs
    baseline = await market_signal.stack_metrics(db, baseline_run, until=end)

    saved = {attr: getattr(market_signal, attr) for attr in TESTABLE_PARAMETERS.values()}
    try:
        for key, value in overrides.items():
            attr = TESTABLE_PARAMETERS[key]
            current = saved[attr]
            setattr(market_signal, attr, tuple(value) if isinstance(current, tuple) else value)
        variant_run = await market_signal.run_market_signal(db, **window)  # type: ignore[arg-type]  # date kwargs
        variant = await market_signal.stack_metrics(db, variant_run, until=end)
    finally:
        for attr, value in saved.items():
            setattr(market_signal, attr, value)

    # THE SECOND QUESTION, asked on every measurement (ADR-006 amendment): both
    # NAVs are priced already, so asking it costs no extra backtest. Bounded like
    # `stack_metrics`, or the evidence would cover a window the deltas do not.
    priced_baseline, priced_variant = baseline_run.nav.dropna(), variant_run.nav.dropna()
    if end is not None:
        cut = pd.Timestamp(end)
        priced_baseline, priced_variant = priced_baseline.loc[:cut], priced_variant.loc[:cut]
    measurement = RevisionMeasurement(
        overrides=dict(overrides),
        baseline=baseline,
        variant=variant,
        baseline_turnover=baseline_run.turnover,
        variant_turnover=variant_run.turnover,
        evidence=measure_evidence(priced_baseline, priced_variant, await ratios.load_rf_daily(db)),
    )
    # RECORDED, because a measurement whose result is thrown away is measured
    # again. See `revision_measurement` in the schema: the verdict used to reach
    # a log line and an EventLog row in whatever database was open — a THROWAWAY
    # snapshot on every replayed date — so "add VCIT to the overlay" was
    # re-derived three times and the Worker kept proposing it.
    await _record_measurement(
        db,
        measurement,
        priced=baseline_run.nav.dropna().loc[: pd.Timestamp(end)] if end else baseline_run.nav,
        title=title,
    )
    return measurement


def overrides_key(overrides: Mapping[str, Any]) -> str:
    """The identity of an EXPERIMENT: the canonical JSON of its override set.

    Not the title. Five differently worded haven proposals resolving to the same
    constants are one experiment — established when the M8b sweep was
    deduplicated on the override set rather than on the wording, which turned
    nine proposals into five measurements."""
    return json.dumps({k: overrides[k] for k in sorted(overrides)}, sort_keys=True, default=str)


async def _record_measurement(
    db: InvestmentDB,
    measurement: RevisionMeasurement,
    *,
    priced: pd.Series,
    title: str | None,
) -> None:
    """UPSERT one verdict, keyed on (override set, window).

    THE WINDOW IS READ OFF THE NAV THAT WAS PRICED, never off the arguments,
    and the difference is not pedantic. `measure_revision` runs against whatever
    database it is handed, and on every replayed decision date that database is
    a SNAPSHOT bounded at t (db/as_of_snapshot.py) — so a call with no explicit
    window measures 1991..t, not 1991..2026.

    Measured 2026-08-11: the Worker proposed lowering both trajectory knobs to
    0.12 at the 2008-09-02 date and the in-cycle verdict was ADOPT, which was
    honest for the seventeen years knowable then and false for the full sample,
    where the same change rejects on all three windows. Recording it under the
    default full window would have written that falsehood into the one place
    built to stop questions being re-asked."""
    verdict = measurement.verdict
    deltas = measurement.deltas or {}
    async with db.transaction() as tx:
        await tx.command(
            "INSERT INTO revision_measurement (overrides_key, window_start, window_end, "
            "overrides, title, verdict, sortino_delta, cagr_delta, drawdown_delta, "
            "sortino_p_improve, sortino_p_degrade, measured_at) "
            "VALUES (:k, :ws, :we, :ov, :t, :v, :sd, :cd, :dd, :pi, :pd, :now) "
            "ON CONFLICT(overrides_key, window_start, window_end) DO UPDATE SET "
            "verdict=excluded.verdict, sortino_delta=excluded.sortino_delta, "
            "cagr_delta=excluded.cagr_delta, drawdown_delta=excluded.drawdown_delta, "
            "sortino_p_improve=excluded.sortino_p_improve, "
            "sortino_p_degrade=excluded.sortino_p_degrade, "
            "title=COALESCE(excluded.title, revision_measurement.title), "
            "measured_at=excluded.measured_at",
            k=overrides_key(measurement.overrides),
            ws=str(priced.index[0].date()) if len(priced) else FULL_WINDOW[0].isoformat(),
            we=str(priced.index[-1].date()) if len(priced) else FULL_WINDOW[1].isoformat(),
            ov=json.dumps(measurement.overrides, default=str),
            t=title,
            v=verdict,
            sd=deltas.get("sortino"),
            cd=deltas.get("cagr"),
            dd=deltas.get("max_drawdown"),
            pi=None if measurement.evidence is None else measurement.evidence.p_improve,
            pd=None if measurement.evidence is None else measurement.evidence.p_degrade,
            now=datetime.now(UTC).isoformat(),
        )


async def measured_verdicts(db: InvestmentDB) -> list[dict[str, Any]]:
    """One entry per experiment with EVERY window measured for it, widest first,
    so the Worker is told what each answer covers and where it held.

    NOT a filter on the full-window constants, which is what the first version
    did and why it surfaced one verdict of seven. The recorded window is read
    off the priced NAV, so it is the data's real first and last day
    (1991-10-29, not 1991-01-01), and an equality test against a constant
    matches almost nothing. Same defect as everything else this week: the
    identity written and the identity queried were not the same identity."""
    rows = await db.query(
        "SELECT overrides, title, verdict, sortino_delta, cagr_delta, drawdown_delta, "
        "       sortino_p_improve, sortino_p_degrade, window_start, window_end, "
        "       julianday(window_end) - julianday(window_start) AS span "
        "FROM revision_measurement ORDER BY span DESC, measured_at DESC"
    )
    # AGGREGATED ACROSS WINDOWS, because a full-sample verdict alone is the
    # trap this project keeps walking into: TLT-as-haven adopts over 35 years
    # and fails BOTH halves, the 175- and 225-day windows each fail the half
    # they are not fitted to. Reporting "ADOPT" for those would hand the Worker
    # three sample artefacts to propose.
    #
    # So an experiment is ADOPT only if every window measured for it adopts;
    # disagreement is reported as MIXED, which is the sample-artefact signal
    # itself. The windows TRAVEL WITH that headline (2026-09-13): "MIXED" alone
    # does not say which half failed, and it reads as "still open".
    by_experiment: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_experiment.setdefault(str(row["overrides"]), []).append(dict(row))

    # NO CAP. There was one, `[:20]`, which named the ledger's size when it held
    # fewer than twenty experiments; the four `slope_bear_veto` values measured
    # on 2026-09-13 took it past, and the cut would have fallen silently on
    # whichever experiment had the shortest window. A refusal the Worker is not
    # shown is a refusal it re-derives, and the refused settings matter as much
    # as the kept ones (owner, 2026-09-13).
    out: list[dict[str, Any]] = []
    for overrides, measured in sorted(by_experiment.items()):
        verdicts = {str(m["verdict"]) for m in measured}
        out.append(
            {
                "overrides": overrides,
                "title": next((m["title"] for m in measured if m["title"]), None),
                "verdict": verdicts.pop() if len(verdicts) == 1 else "mixed",
                "windows": measured,  # rows arrive span DESC: the widest first
            }
        )
    return out


# The headline of an experiment measured on SEVERAL windows, in words a reader
# who never saw the ledger can act on. MIXED is the loudest: it adopts on one
# window and fails another, which is a fitted result and not a finding.
_HEADLINES: dict[str, str] = {
    "adopt": "ADOPT on every window measured",
    "reject": "REJECT on every window measured",
    "trade-off": "TRADE-OFF on every window measured (one indicator better, another worse)",
    "insufficient": (
        "MEASURED AND UNDECIDABLE: the difference is inside what this history's own luck "
        "produces, so the rule was left as it is"
    ),
    "unmeasurable": "UNMEASURABLE",
    "mixed": "MIXED: the windows disagree, so the result is fitted to one of them",
}


def describe_measured(verdicts: Sequence[Mapping[str, Any]]) -> list[str]:
    """What the history already answered, as prompt lines GENERATED from the
    ledger: each knob named once with its meaning and its setting in the rule
    today, then every value measured for it, each window with its verdict and
    all three deltas.

    THE REFUSED SETTINGS ARE STATED AS FULLY AS THE KEPT RULE (owner,
    2026-09-13). They used to reach the Worker as one line of JSON each —
    `MIXED {"spread_speed_wide_trigger": 0.2} [4 windows: sortino ..., cagr ...]`
    — with no meaning, no drawdown, and a headline that reads as "still open".
    On 2026-09-13 the Worker wrote that "the trajectory veto guards only the
    WIDE side of the spread; the tight side has no symmetric guard" with that
    very line in its context: a speed rule on the tight side was built,
    measured, and refused on two windows of three. `market_signal.describe_rule`
    says what decided; this says what lost, and a rule described without its
    refusals invites the claim that it lacks what it tried."""
    if not verdicts:
        return []
    lines = [
        "WHAT THE HISTORY ALREADY ANSWERED — every setting of the rule above that was "
        "replayed over the history, the refused ones beside the kept ones. A refused "
        "setting is as much a fact about this market as the rule itself: before writing "
        "that the rule lacks a mechanism, look here, because it may exist and be switched "
        "off because it lost. Do not re-propose a measured setting; if you still disagree, "
        "say what yours changes that these did not. Each window reads: its verdict, then "
        "the Sortino / CAGR / max-drawdown deltas of the setting minus the rule (a POSITIVE "
        "drawdown delta is a SHALLOWER drawdown), and how often chance alone does it when "
        "the history was resampled.",
    ]
    by_knobs: dict[tuple[str, ...], list[tuple[dict[str, Any], Mapping[str, Any]]]] = {}
    for experiment in verdicts:
        overrides = json.loads(str(experiment["overrides"]))
        by_knobs.setdefault(tuple(sorted(overrides)), []).append((overrides, experiment))
    # A knob is described ONCE even when a pair of knobs was measured together:
    # `trend_haven` alone and `trend_haven` + `trend_fallback_haven` are two
    # groups, and its meaning is one.
    described: set[str] = set()
    for knobs, experiments in by_knobs.items():
        lines += [f"  {knob} — {_knob_standing(knob)}" for knob in knobs if knob not in described]
        described.update(knobs)
        experiments.sort(key=lambda pair: [_value_order(pair[0][knob]) for knob in knobs])
        for overrides, experiment in experiments:
            windows = _distinct_windows(experiment["windows"])
            verdict = str(experiment["verdict"])
            headline = (
                _HEADLINES[verdict]
                if len(windows) > 1
                else f"{verdict.upper()} (one window only: no out-of-sample check)"
            )
            setting = ", ".join(f"{knob} = {json.dumps(overrides[knob])}" for knob in knobs)
            # ONE LINE A VALUE (owner, 2026-11-03: trim the context): every number
            # the three window lines carried, without their repeated words.
            lines.append(
                f"    {setting}: {headline} — " + " · ".join(_window_line(w) for w in windows)
            )
    return lines


def _knob_standing(knob: str) -> str:
    """The knob's meaning and its setting in the rule TODAY, so a measured value
    reads against what decided. A knob the registry no longer has is said to be
    retired rather than dropped: `ma_window_days` became the list `ma_windows`,
    and what its single windows measured still answers "try another window"."""
    if knob not in TESTABLE_PARAMETERS:
        return "RETIRED, no longer a setting of the rule; what it measured still stands"
    value = getattr(market_signal, TESTABLE_PARAMETERS[knob])
    if isinstance(value, tuple):
        value = list(value)
    today = "off" if value is None else json.dumps(value)
    return f"{PARAMETER_DESCRIPTIONS[knob]} [rule today: {today}]"


def _value_order(value: Any) -> tuple[int, float, str]:
    """Numbers in numeric order (0.1 before 0.15, which the JSON text sorts the
    other way round), everything else after them by its text."""
    if isinstance(value, int | float) and not isinstance(value, bool):
        return (0, float(value), "")
    return (1, 0.0, json.dumps(value))


def _span(window: Mapping[str, Any]) -> str:
    return f"{str(window['window_start'])[:4]}-{str(window['window_end'])[:4]}"


def _distinct_windows(windows: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """One line per (years, verdict). Re-measuring after the data's last day
    moved records a second row whose window differs by days, which says the same
    thing twice in the Worker's units; keyed on the verdict too, so two rows of
    one span that DISAGREE both stay visible. The first kept is the widest, then
    the newest (`measured_verdicts` order)."""
    kept: dict[tuple[str, str], Mapping[str, Any]] = {}
    for window in windows:
        kept.setdefault((_span(window), str(window["verdict"])), window)
    return list(kept.values())


def _window_line(window: Mapping[str, Any]) -> str:
    sortino = window["sortino_delta"]
    return (
        f"{_span(window)} {window['verdict']} "
        f"{'n/a' if sortino is None else format(sortino, '+.3f')} / "
        f"{_pp(window['cagr_delta'])} / {_pp(window['drawdown_delta'])}{_chance(window)}"
    )


def _chance(window: Mapping[str, Any]) -> str:
    """How often the same history, resampled, fails to reproduce the Sortino move —
    the half of a verdict that says whether it is knowable at all. Rows measured
    before the bootstrap say so rather than showing a number they do not have."""
    improve, degrade = window.get("sortino_p_improve"), window.get("sortino_p_degrade")
    if improve is None or degrade is None:
        return ""
    return f", chance alone {min(float(improve), float(degrade)):.0%}"


def _pp(fraction: float | None) -> str:
    return "n/a" if fraction is None else f"{fraction * 100:+.2f}pp"


def render(measurement: RevisionMeasurement) -> str:
    """The comparison as the owner reads it, both arms and both deltas."""

    def line(label: str, m: NavMetrics, turnover: float) -> str:
        cagr = "n/a" if m.cagr is None else f"{m.cagr * 100:+.2f}%"
        sortino = "n/a" if m.sortino is None else f"{m.sortino:.2f}"
        dd = "n/a" if m.max_drawdown is None else f"{m.max_drawdown * 100:.2f}%"
        return f"  {label:<10}{cagr:>9}{sortino:>9}{dd:>10}{turnover:>10.1f}"

    verdict = measurement.verdict
    if verdict == "unmeasurable":
        tail = "  verdict: unmeasurable"
    else:
        tail = (
            f"  verdict: {'ADOPT' if verdict == 'adopt' else verdict}  "
            f"(sortino {measurement.sortino_delta:+.3f}, "
            f"drawdown {(measurement.drawdown_delta or 0.0) * 100:+.2f}pp)"
        )
        # The EXCHANGE, spelled out under the verdict. A reader who sees only
        # "trade-off" has to go back to the two rows above and subtract; the
        # whole reason this verdict exists is to put the decision in front of
        # the owner, and a decision needs its terms.
        if traded := measurement.traded:
            tail += f"\n  OWNER CALL — {traded}"
        if (evidence := measurement.evidence) is not None:
            chance = min(evidence.p_improve, evidence.p_degrade)
            tail += (
                f"\n  evidence: chance reproduces this {chance:.0%} of the time "
                f"(90% interval [{evidence.ci_low:+.3f}, {evidence.ci_high:+.3f}])"
            )
    return "\n".join(
        [
            f"revision: {measurement.overrides}",
            f"  {'':<10}{'CAGR':>9}{'Sortino':>9}{'maxDD':>10}{'turnover':>10}",
            line("baseline", measurement.baseline, measurement.baseline_turnover),
            line("variant", measurement.variant, measurement.variant_turnover),
            tail,
        ]
    )
