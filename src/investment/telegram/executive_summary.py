"""The digest in four plain lines, at the head of every front (owner,
2026-12-19: "very short, at the top of the page, like an executive summary").

Built by the code from the digest's own inputs, never by a model: each line
restates a fact printed in full further down (progressive disclosure — the
summary says what, the blocks below say how much and why). A line whose inputs
are missing is left out rather than guessed.
"""

from typing import Any

from investment.market.regime import AXIS_WORDS
from investment.mechanical.market_signal import BOOKS
from investment.mechanical.trend_breadth import MARKETS

NAMES = {**MARKETS, "cash": "cash"}


def holding(weights: dict[str, float]) -> str:
    """An allocation in words: '100% 7-10y Treasuries (IEF)'."""
    parts = [
        f"{w:g}% {NAMES.get(t, t)}{'' if t == 'cash' else f' ({t})'}"
        for t, w in sorted(weights.items(), key=lambda kv: -kv[1])
        if w
    ]
    return " + ".join(parts) or "nothing"


def _order(decision: dict[str, Any]) -> str | None:
    target = decision.get("target_allocation")
    if not target:
        return None
    held = decision.get("held_allocation")
    was = f"; last month {holding(held)}" if held and held != target else ""
    return f"Order: hold {holding(target)}{was}."


def _why(decision: dict[str, Any]) -> str | None:
    book = BOOKS.get(str(decision.get("held_book")))
    target = decision.get("target_allocation") or {}
    if not book:
        return None
    falling = [t for t in book if t != "cash" and not target.get(t)]
    if not falling:
        return None
    return (
        f"Why: book {holding(book)}; {' and '.join(falling)} under trend, "
        "its share waits in Treasuries or cash."
    )


def _next(coming: dict[str, Any], current: dict[str, Any] | None) -> str | None:
    target = coming.get("target")
    if not target:
        return None
    when = "" if coming.get("fixed") else " (provisional)"
    same = "still " if current and current.get("target_allocation") == target else ""
    line = f"Next {coming.get('decision_date')}{when}: {same}{holding(target)}"
    book = BOOKS.get(str(coming.get("book")))
    flips = coming.get("flip_points") or {}
    waiting = [
        f"{t} +{min(v) * 100:.0f}-{max(v) * 100:.0f}%"
        for t, v in flips.items()
        if book and t in book and v and min(v) > 0
    ]
    if book and waiting:
        line += f"; book {holding(book)}, bought after " + ", ".join(waiting)
    return line + "."


def _weather(regime: dict[str, Any], breadth: dict[str, Any] | None) -> str | None:
    parts = []
    growth, inflation = regime.get("latest_growth"), regime.get("latest_inflation")
    if growth and inflation:
        level = regime.get("latest_inflation_level")
        rate = f" ({level:.1f}%)" if isinstance(level, int | float) else ""
        parts.append(
            f"growth {AXIS_WORDS['growth'][growth]}, "
            f"inflation {AXIS_WORDS['inflation'][inflation]}{rate}"
        )
    if breadth:
        share = f"{breadth['share']:.0%} of markets in a downtrend"
        if breadth["on"] and breadth.get("fall_usual"):
            share += f" (10% fall risk {breadth['fall_on'] / breadth['fall_usual']:.1f}x usual)"
        parts.append(share)
    return f"Weather: {'; '.join(parts)}." if parts else None


def _is_the_decision(coming: dict[str, Any], decision: dict[str, Any] | None) -> bool:
    """The coming decision is the one just journalled: the order line says it."""
    return bool(decision) and coming.get("decision_date") == (decision or {}).get("decision_date")


def summary_lines(
    decision: dict[str, Any] | None,
    coming: dict[str, Any] | None,
    regime: dict[str, Any],
    breadth: dict[str, Any] | None,
) -> list[str]:
    lines = [
        _order(decision) if decision else None,
        _why(decision) if decision else None,
        _next(coming, decision) if coming and not _is_the_decision(coming, decision) else None,
        _weather(regime, breadth),
    ]
    return [line for line in lines if line]
