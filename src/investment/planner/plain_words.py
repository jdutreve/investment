"""What stands out on the macro board, explained in very simple words.

WHY THIS EXISTS (owner, 2026-11-29: "the Planner must explain What stands out in
ultra simple terms"). `market.macro_board.highlights` finds the facts and words
them from templates: exact, and unreadable to a near-beginner ("Leveraged funds
in S&P 500 e-mini rising much faster than usual").

THE CODE KEEPS THE FACTS, THE PLANNER ONLY EXPLAINS THEM. Which lines stand out
is decided mechanically and never here. Each explanation is journalled with the
exact line it explains (`macro_reading.line_key`): when the facts change, the
page goes back to the mechanical sentence rather than show words about others.

NEVER FATAL. It is presentation: a failure is logged, the page keeps the
mechanical sentences and the chain goes on. It decides nothing, and no weight,
verdict or allocation reads it.
"""

import asyncio
import json
import logging
import re
from datetime import date
from typing import Any

from pydantic import BaseModel
from pydantic_ai import Agent, ModelRetry, RunContext

from investment.db.sqlite import InvestmentDB
from investment.mechanical.macro_reading import (
    EXPLAINED_EVENT,
    line_key,
    macro_reading,
    plain_explanations,
)
from investment.planner.pre import planner_chat_model, planner_settings

logger = logging.getLogger(__name__)

OUTPUT_RETRIES = 2
EXPLAIN_BUDGET_SECONDS = 240.0
# Two short sentences, each with its own limit: with one limit of 40 words for
# both, the first version explained how each figure is computed.
MAX_WHAT_WORDS = 22
MAX_MEANING_WORDS = 18

# Words a near-beginner does not know. Refused, so the model explains instead.
JARGON = re.compile(
    r"\b(yields?|spreads?|futures|leveraged|speculators?|open interest|net (?:long|short)"
    r"|long positions?|short positions?|positioning|volatility|vix|e-mini|duration|composite"
    r"|deals|contracts|hawkish|dovish|basis points?|un?favou?rable|real rates?|series)\b",
    re.IGNORECASE,
)

INSTRUCTIONS = f"""\
You explain economic facts to a saver who is almost a beginner. English is not
their first language. You receive numbered facts, already checked. For EACH one,
write as if you were talking to a friend:

- `what`: ONE short sentence, {MAX_WHAT_WORDS} words at most. What is happening.
- `meaning`: ONE short sentence, {MAX_MEANING_WORDS} words at most. Why it can
  matter in everyday life or for savings. Only what is simple and widely
  accepted, with "can" or "often". Leave it empty rather than force it.

Rules:
- Use words a 12-year-old knows, and short sentences with one idea. NEVER
  explain how a figure is computed: no share, difference, percentage or measure.
- Say it the everyday way: "The US government pays a lot to borrow for 10
  years", "US stocks", "fear in the stock market", "big investment companies",
  "funds that borrow to invest", "traders".
- These words are refused: yield, spread, futures, leveraged, speculator, net
  long, net short, positioning, volatility, VIX, duration, favourable, series,
  deals, contracts.
- Keep who, what and the direction exact. Add no fact, no figure, no forecast
  and no advice. Never say what will happen.
- `cause_explains` says what the cause is about: the LEVEL (why it is high or
  low) or the MOVE (why it changes). Never use one for the other. Put it in
  `what` or `meaning` in a few words, with "probably". No cause: mention none.
- `good_side` says which side is good FOR THE ECONOMY, never for a saver's
  return. Turn favourable and unfavourable into high and low. When HIGH is bad:
  "unfavourable" is "high", "a little less favourable than usual" is "a little
  high", "favourable" is "low". When LOW is bad, the opposite. Say "a month ago"
  and "now" for a change.
- A real rate is "the cost of borrowing for 10 years, after removing price
  rises". Never call it a return or pay.
- A fact with `net_position` is about the BETS of a group of investors, never
  about the price itself. `net_position` says which bets are bigger now:
  - bets on a RISE, and the fact says rising: they are adding to them;
  - bets on a RISE, and the fact says falling: they are cutting them;
  - bets on a FALL, and the fact says rising: they are cutting them;
  - bets on a FALL, and the fact says falling: they are adding to them.
  Two good sentences about gold: "Big investment companies have their biggest
  bets in ten years on higher gold prices, and they are still adding."
  "Traders still bet on lower gold prices, but they are cutting those bets
  fast." A bet can be a protection: never say what they think, expect or fear,
  and leave `meaning` empty for these facts.
- No ticker and no code. Return every number once."""


class PlainLine(BaseModel):
    number: int
    what: str
    meaning: str = ""

    @property
    def plain(self) -> str:
        return f"{self.what.strip()} {self.meaning.strip()}".strip()


class PlainLines(BaseModel):
    lines: list[PlainLine]


def problems_with(lines: list[PlainLine]) -> list[str]:
    """What keeps these explanations from being simple."""
    found = []
    for line in lines:
        if words := sorted({match.group(0).lower() for match in JARGON.finditer(line.plain)}):
            found.append(f"line {line.number} uses {', '.join(words)}: explain it instead")
        for field, text, limit in (
            ("what", line.what, MAX_WHAT_WORDS),
            ("meaning", line.meaning, MAX_MEANING_WORDS),
        ):
            if len(text.split()) > limit:
                found.append(f"line {line.number}: `{field}` runs past {limit} words")
    return found


def build_plain_agent(
    model_name: str,
    api_key: str,
    *,
    reasoning_effort: str,
    base_url: str = "https://openrouter.ai/api/v1",
) -> Agent[int, PlainLines]:
    """`deps` is how many facts there are to explain."""
    agent: Agent[int, PlainLines] = Agent(
        planner_chat_model(model_name, api_key, base_url),
        deps_type=int,
        output_type=PlainLines,
        instructions=INSTRUCTIONS,
        retries=OUTPUT_RETRIES,
        model_settings=planner_settings(reasoning_effort),
    )

    @agent.output_validator
    def _every_fact_once_and_simple(ctx: RunContext[int], result: PlainLines) -> PlainLines:
        if sorted(line.number for line in result.lines) != list(range(1, ctx.deps + 1)):
            raise ModelRetry(f"Return each number from 1 to {ctx.deps} exactly once.")
        problems = problems_with(result.lines)
        if problems and ctx.retry < ctx.max_retries:
            raise ModelRetry("Make it simpler: " + "; ".join(problems))
        return result

    return agent


def facts_for(
    highlights: list[dict[str, Any]], board: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Each highlight with what its words leave out: what the series measures,
    what the cause explains, and which way a group of investors stands."""
    by_ticker = {entry["ticker"]: entry for entry in board}
    facts = []
    for number, line in enumerate(highlights, 1):
        fact: dict[str, Any] = {"number": number, "kind": line["kind"], "fact": line["text"]}
        entry = by_ticker.get(line["ticker"])
        if entry is not None:
            fact["what_it_measures"] = entry["label"]
            if line["cause"].startswith("Probable cause"):
                fact["cause"] = line["cause"]
                fact["cause_explains"] = (
                    "the LEVEL" if line["kind"] == "At an extreme" else "the MOVE"
                )
            # "Unfavourable" says neither high nor low, nor for whom: a real yield
            # too high for the economy was read as a poor return for the saver.
            if entry["favourable"] is not None:
                good, bad = ("LOW", "HIGH") if entry["favourable"] == "low" else ("HIGH", "LOW")
                fact["good_side"] = f"for the economy, {good} is good and {bad} is bad"
            if entry["group"] == "Positioning":
                fact["net_position"] = (
                    "bets on a RISE are bigger"
                    if entry["level"] > 0
                    else "bets on a FALL are bigger"
                )
        elif line["cause"]:
            fact["detail"] = line["cause"]
        facts.append(fact)
    return facts


async def explain_highlights(
    db: InvestmentDB, agent: Agent[int, PlainLines], *, run_id: str | None, today: date
) -> int:
    """Explain today's highlights and journal them. Returns how many were
    explained: 0 when there is nothing new to pay for, or when it failed."""
    reading = await macro_reading(db, today)
    highlights = reading["highlights"]
    known = await plain_explanations(db)
    if all(line_key(line) in known for line in highlights):
        return 0
    facts = facts_for(highlights, reading["board"])
    try:
        async with asyncio.timeout(EXPLAIN_BUDGET_SECONDS):
            result = await agent.run(json.dumps(facts, indent=1), deps=len(facts))
    except Exception:
        # Presentation only (module docstring): the mechanical sentences stay.
        logger.exception("plain words: the highlights were not explained")
        return 0
    if problems := problems_with(result.output.lines):
        logger.warning("plain words kept after the last retry: %s", "; ".join(problems))
    plain = {line.number: line.plain for line in result.output.lines}
    async with db.transaction():
        await db.append_event(
            type=EXPLAINED_EVENT,
            source_uc="UC7",
            source_id=run_id,
            payload={"lines": {line_key(line): plain[n] for n, line in enumerate(highlights, 1)}},
            event_date=today,
        )
    return len(plain)
