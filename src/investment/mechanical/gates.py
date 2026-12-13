"""The binding caps on an allocation (CLAUDE.md "Binding caps"): the allocation
is well formed, its largest asset class stays under `max_single_asset_pct`, and
a measured drawdown stays above `max_drawdown_pct`. Writeback runs them on the
market-signal proposal, the ranking stamps the drawdown flag with them.

PURE module: no I/O, no DB, deterministic; every threshold arrives as an
argument. The switch and reallocation gates of the Dalio bridge lived here too,
shared by its M6 replay and Writeback, and left with the bridge on 2026-12-13.

ONE STATIC IMPORT: `seed_data.ALLOWED_TICKERS`, for the ticker -> asset-class
map `concentration_ok` needs. It is a frozen catalog, not a threshold and not
I/O, and it is imported rather than passed because an optional map defaulted
to None would silently restore the per-ticker blindness for any caller that
forgot it. The rule belongs to the gate, not to the discipline of its callers.
"""

import dataclasses
import math
from collections.abc import Mapping
from typing import Any

from investment.db.seed_data import ALLOWED_TICKERS

# An allocation sums to 100 (+-0.1).
ALLOCATION_SUM_TOLERANCE = 0.1


@dataclasses.dataclass(frozen=True)
class Caps:
    """The BINDING user_profile caps (CLAUDE.md "Binding caps"); per-portfolio
    rules may only be STRICTER. Units are the schema's, unconverted (docs/DATA_MODELS.md "Units
    convention"): `_pct` fields are percent points on 0-100, while a
    portfolio's own `max_drawdown` indicator is a decimal fraction — the
    conversion is `drawdown_ok`'s job, and doing it there rather than at the
    call sites is why the two can never drift apart by a factor of 100."""

    max_single_asset_pct: float
    max_drawdown_pct: float


@dataclasses.dataclass(frozen=True)
class GateOutcome:
    """`failed_gate` names the FIRST refusing gate: the journal has to say WHY,
    not just "no"."""

    passed: bool
    failed_gate: str | None = None

    @classmethod
    def refused(cls, gate: str) -> "GateOutcome":
        return cls(passed=False, failed_gate=gate)


PASSED = GateOutcome(passed=True)


# -- the cap checks (CLAUDE.md "Binding caps") ------------------------------


def weights_well_formed(allocation: Mapping[str, float]) -> bool:
    """Every weight is a FINITE, NON-NEGATIVE number. An EMPTY map is
    well-formed — it means nothing is held, which is the opening state of the
    market-signal stack, not a malformed book.

    Split out of `allocation_well_formed` for the INCUMBENT side of the
    two-argument gates. Found by the property test, not by review: guarding only
    the target left `max_allocation_change_pts` and `turnover_pct` reading a NaN
    out of `current`, and both are comparisons, so both went blind exactly as
    they did for the target. A malformed incumbent is a different defect from a
    malformed target — DB or held state rather than a bad LLM answer — so the
    two get their own gate names."""
    return all(math.isfinite(w) and w >= 0.0 for w in allocation.values())


def allocation_well_formed(allocation: Mapping[str, float]) -> bool:
    """A TARGET book: well-formed weights AND at least one sleeve.

    A PRECONDITION, not a merit gate, and it has to run before all of them
    because of how the others are written: every numeric gate in this module is
    a comparison, and every comparison against NaN is False. So a NaN weight
    walks straight through `abs(sum - 100) > tolerance`, through `max(...) >
    cap`, through `change < min` and through `turnover > max` — measured, not
    reasoned: a `{SPY: 50, TLT: 50, GLD: nan}` reallocation passed all five
    gates and would have been persisted. `max()` makes it worse than uniform:
    it discards NaN or returns it depending on where the key sits in the dict,
    so the SAME allocation could be refused by different gates, or by none.

    NON-NEGATIVE is a separate rule with a separate reason: V1 is long-only
    (docs/DATA_MODELS.md allocation: percent weights summing to 100). A short
    leg is arithmetically invisible to the other gates — `{SPY: 50, TLT: 50,
    GLD: 30, IEF: -30}` sums to 100 and no sleeve exceeds the cap — so nothing
    downstream would have caught a book the owner cannot hold.

    `+inf` alone WAS caught (by the sum gate), but only incidentally, and an
    accidental refusal is not a control: it reports the wrong gate name and
    stops working the moment the arithmetic changes."""
    return bool(allocation) and weights_well_formed(allocation)


# ticker -> asset class, read from the SEED CATALOG rather than restated. An
# unknown ticker (the synthetic `cash` sleeve, a test fixture) maps to itself, so
# it is still capped individually and nothing silently escapes the gate.
_ASSET_CLASS: dict[str, str] = {str(t["ticker"]): str(t["asset_class"]) for t in ALLOWED_TICKERS}


def concentration_ok(
    allocation: Mapping[str, float], caps: Caps, exempt: frozenset[str] = frozenset()
) -> bool:
    """No single sleeve above `max_single_asset_pct`.

    Judgment call (spec silent): the cap is applied to EVERY key including the
    synthetic 'cash' sleeve, uniformly — the literal reading of "single asset",
    and the strict direction, which is the safe one for a BINDING cap. No
    seeded portfolio or scenario target is affected (the largest cash sleeve
    is barbell-defensive's 30, under the cap — 50 since the ADR-007 addendum,
    40 when this was written).

    `exempt` names sleeves the cap does NOT bind — the ADR-007 addendum's
    trend-haven exception (docs/V1_STRATEGY.md, docs/DECISIONS.md). The market-signal
    overlay redirects the SPY/GLD sleeves into IEF below trend, which can
    concentrate the HAVEN to ~90% during risk-off; that is the deliberate flight
    to safety (the drawdown control), not a conviction bet, so the market-signal
    path passes `exempt=HAVEN_EXEMPT` — the whole haven CHAIN, IEF and the cash
    fallback it goes to when IEF is itself below trend (owner, 2026-08-08; it
    named IEF alone until the cap froze the stack in its stale book on four 2022
    dates). Empty by default, so the seeded-portfolio callers
    (switch/reallocation gates) are unchanged and still bind every sleeve.

    THE CAP BINDS AN ASSET CLASS, NOT A TICKER (2026-08-14), and the difference
    is the whole point of the fix. Reading it per-ticker, `SPY 50 / VTI 20` is
    two compliant sleeves under a 60% cap — and it is 70% of ONE thing, since
    both are `US_EQUITY`. A candidate measured better that way during the
    2026-08-14 search, and it was better only because the cap could be satisfied
    by splitting a position across two wrappers of the same asset. A cap that
    counts line items limits paperwork, not risk.

    Summing by `allowed_tickers.asset_class` keeps every validated book legal,
    because the concentration those books carry is REAL and across distinct
    sleeves: `IWN 50 / SPY 50` is 100% equity but US_SMALL_VALUE and US_EQUITY
    are different exposures deliberately held together, and the countercyclical
    bet IS that concentration. What the sum refuses is the same exposure wearing
    two names.

    WHAT THIS DOES NOT FIX, stated so it is not mistaken for solved: a shared
    RISK FACTOR across different classes. `TLT 50 / IEF 40` is 90% duration and
    still passes, because US_LONG_TREASURY and US_TREASURY_7_10 are two classes.
    A factor taxonomy would catch it — and would also refuse the 90-100% equity
    books ADR-007 validated on purpose, so it is a strictly larger decision than
    this one and belongs to the owner, not to a quiet generalisation here."""
    considered: dict[str, float] = {}
    for ticker, weight in allocation.items():
        if ticker in exempt:
            continue
        considered[_ASSET_CLASS.get(ticker, ticker)] = considered.get(
            _ASSET_CLASS.get(ticker, ticker), 0.0
        ) + float(weight)
    return not considered or max(considered.values()) <= caps.max_single_asset_pct


def effective_caps(user_profile: Mapping[str, Any], portfolio: Mapping[str, Any] | None) -> Caps:
    """The BINDING caps for one portfolio: the STRICTER of the user_profile and
    the portfolio's own rule (CLAUDE.md "Binding caps": per-portfolio rules may
    only be stricter). Both drawdown limits are negative, so stricter is the
    LARGER (less-negative) — `max`; for the single-asset cap stricter is the
    SMALLER — `min`. A portfolio without its own rule inherits the user cap
    unchanged.

    Lives HERE, beside `Caps` and the two predicates that consume it, rather
    than in `writeback` where it was written: it is a pure function over two
    mappings and this module's contract is exactly that ("PURE module: no I/O,
    no DB"). Three callers now need it — the reallocation disposition, the
    market-signal disposition, and `snapshots.build_snapshot`'s exclusion flag —
    and the cap algebra has to be one implementation for the same reason the
    percent/fraction conversion lives in `drawdown_ok`."""
    single = float(user_profile["max_single_asset_pct"])
    drawdown = float(user_profile["max_drawdown_pct"])
    if portfolio is not None:
        p_single = portfolio.get("max_single_asset_pct")
        p_drawdown = portfolio.get("max_drawdown_rule")
        if p_single is not None:
            single = min(single, float(p_single))
        if p_drawdown is not None:
            drawdown = max(drawdown, float(p_drawdown))
    return Caps(max_single_asset_pct=single, max_drawdown_pct=drawdown)


def drawdown_ok(max_drawdown: float | None, caps: Caps) -> bool:
    """The user drawdown rule. A ranked portfolio that breaches it stays ranked
    and is flagged (CLAUDE.md "Ranking rule").

    Unit conversion lives here (see `Caps`): `max_drawdown` is a decimal
    fraction (-0.062 = -6.2%), `max_drawdown_pct` is percent points
    (-15.0 = -15%). Both are negative, so the test is `>=`: a drawdown of
    -0.20 is WORSE than the -0.15 rule.

    A missing indicator does not breach: it is unmeasured, not bad. It cannot
    smuggle a breach through either — an unranked portfolio loses on the
    ranking key long before it reaches this gate (`snapshots._indicator`)."""
    if max_drawdown is None:
        return True
    return max_drawdown >= caps.max_drawdown_pct / 100.0


def max_allocation_change_pts(current: Mapping[str, float], proposed: Mapping[str, float]) -> float:
    """The largest per-asset move, in allocation percent points, over the UNION
    of both sleeves — a ticker dropped to zero (absent from one map) is a full
    change of its own weight, not a missing key."""
    tickers = set(current) | set(proposed)
    if not tickers:
        return 0.0
    return max(abs(proposed.get(t, 0.0) - current.get(t, 0.0)) for t in tickers)
