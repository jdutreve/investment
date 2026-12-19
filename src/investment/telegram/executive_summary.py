"""The digest in four plain lines, at the head of every front (owner,
2026-12-19: "very short, at the top of the page, like an executive summary").

Built by the code from the digest's own inputs, never by a model: each line
restates a fact printed in full further down (progressive disclosure — the
summary says what, the blocks below say how much and why). A line whose inputs
are missing is left out rather than guessed.
"""

from typing import Any

from investment.mechanical.market_signal import BOOKS
from investment.mechanical.trend_breadth import MARKETS

NAMES = {**MARKETS, "SPY": "US stocks", "IWN": "US small-value stocks", "cash": "cash"}
GROWTH_WORDS = {"rising": "speeding up", "falling": "slowing", "flat": "steady"}
INFLATION_WORDS = {"rising": "rising", "falling": "easing", "flat": "steady"}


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
    line = f"Your order this month: hold {holding(target)}"
    held = decision.get("held_allocation")
    if held and held != target:
        line += f"; last month {holding(held)}"
    return f"{line} (decided {decision.get('decision_date')})."


def _why(decision: dict[str, Any]) -> str | None:
    book = BOOKS.get(str(decision.get("held_book")))
    target = decision.get("target_allocation") or {}
    if not book:
        return None
    falling = [t for t in book if t != "cash" and not target.get(t)]
    if not falling:
        return f"Why: the strategy's book is {holding(book)}, and all of it is in trend."
    names = " and ".join(f"{NAMES.get(t, t)} ({t})" for t in falling)
    return (
        f"Why: the strategy's book is {holding(book)}; the falling part, {names}, "
        "under its trend lines, waits in safe Treasuries or cash instead."
    )


def _next(coming: dict[str, Any], current: dict[str, Any] | None) -> str | None:
    target = coming.get("target")
    if not target:
        return None
    when = "" if coming.get("fixed") else " (provisional)"
    same = "still " if current and current.get("target_allocation") == target else ""
    line = f"Next decision {coming.get('decision_date')}{when}: {same}{holding(target)}"
    book = BOOKS.get(str(coming.get("book")))
    flips = coming.get("flip_points") or {}
    waiting = [
        f"{NAMES.get(t, t)} {min(v) * 100:.0f}-{max(v) * 100:.0f}%"
        for t, v in flips.items()
        if book and t in book and v and min(v) > 0
    ]
    if book and waiting:
        line += f". The book becomes {holding(book)}, bought only after a rise of " + (
            " and ".join(waiting)
        )
    return line + "."


def _weather(regime: dict[str, Any], breadth: dict[str, Any] | None) -> str | None:
    parts = []
    growth, inflation = regime.get("latest_growth"), regime.get("latest_inflation")
    if growth and inflation:
        level = regime.get("latest_inflation_level")
        rate = f" ({level:.1f}% a year)" if isinstance(level, int | float) else ""
        parts.append(
            f"economy {GROWTH_WORDS[growth]}, inflation {INFLATION_WORDS[inflation]}{rate}"
        )
    if breadth:
        share = f"{breadth['share']:.0%} of markets in a downtrend"
        if breadth["on"] and breadth.get("fall_usual"):
            times = breadth["fall_on"] / breadth["fall_usual"]
            share += f", a rough quarter about {times:.1f}x as likely as usual"
        parts.append(share)
    return f"The weather: {'; '.join(parts)}." if parts else None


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
