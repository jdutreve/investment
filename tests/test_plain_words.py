"""What stands out, in plain words (`planner/plain_words.py`): the code keeps
the facts, the Planner explains them, and a failure costs nothing."""

from collections.abc import AsyncIterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from investment.db.sqlite import InvestmentDB
from investment.mechanical import macro_reading as MR
from investment.planner import plain_words as P

TODAY = date(2026, 11, 29)
SHORTS = {
    "kind": "Moving",
    "tone": "neutral",
    "text": "Leveraged funds in S&P 500 e-mini (COT_ES_LF) rising much faster than usual.",
    "cause": "No cause visible on this board.",
    "ticker": "COT_ES_LF",
}
TOTAL = {
    "kind": "Direction of travel",
    "tone": "poor",
    "text": "7 series worsening, 6 improving, 21 steady.",
    "cause": "Mostly rates: 3 of the 7 worsening.",
    "ticker": "",
}


@pytest.fixture
async def db(tmp_path: Path) -> AsyncIterator[InvestmentDB]:
    conn = InvestmentDB(tmp_path / "plain.db")
    yield conn
    await conn.close()


def _entry(ticker: str, **over: Any) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "label": f"what {ticker} measures",
        "group": "Rates",
        "favourable": "low",
        "level": 1.0,
    } | over


def test_jargon_and_length_are_refused() -> None:
    lines = [
        P.PlainLine(number=1, what="The yield rose.", meaning=""),
        P.PlainLine(number=2, what="word " * (P.MAX_WHAT_WORDS + 1), meaning=""),
        P.PlainLine(number=3, what="US stocks fell.", meaning="This can worry savers."),
    ]
    problems = P.problems_with(lines)
    assert len(problems) == 2
    assert "line 1 uses yield" in problems[0]
    assert "line 2: `what` runs past" in problems[1]


def test_the_facts_say_what_the_words_leave_out() -> None:
    """The three misreadings of 2026-11-29: a position read as a price, a cause
    of the level used for the move, a rate too high for the economy called a
    poor return."""
    extreme = {
        "kind": "At an extreme",
        "tone": "bad",
        "text": "10-year yield (DGS10) near its ten-year high but now falling.",
        "cause": "Probable cause: inflation (CPIAUCSL) rising.",
        "ticker": "DGS10",
    }
    board = [
        _entry("DGS10"),
        _entry("COT_ES_LF", group="Positioning", favourable=None, level=-11.2),
    ]
    level, shorts, total = P.facts_for([extreme, SHORTS, TOTAL], board)
    assert level["cause_explains"] == "the LEVEL"
    assert level["good_side"] == "for the economy, LOW is good and HIGH is bad"
    assert shorts["net_position"] == "bets on a FALL are bigger"
    assert "cause" not in shorts and "good_side" not in shorts
    assert total["detail"] == TOTAL["cause"]


def _board_with(monkeypatch: pytest.MonkeyPatch, *lines: dict[str, str]) -> None:
    async def reading(db: InvestmentDB, today: date | None = None) -> dict[str, Any]:
        return {
            "highlights": list(lines),
            "board": [_entry("COT_ES_LF", group="Positioning", favourable=None)],
        }

    monkeypatch.setattr(P, "macro_reading", reading)


def _answers(*answers: list[dict[str, Any]]) -> tuple[FunctionModel, list[int]]:
    """A model giving these answers in turn, and the calls it received."""
    calls: list[int] = []

    def reply(_: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        answer = answers[min(len(calls), len(answers) - 1)]
        calls.append(1)
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, {"lines": answer})])

    return FunctionModel(reply), calls


async def test_each_line_is_explained_once_and_only_beside_its_own_fact(
    db: InvestmentDB, monkeypatch: pytest.MonkeyPatch
) -> None:
    _board_with(monkeypatch, SHORTS, TOTAL)
    agent = P.build_plain_agent("x/y", "sk-test", reasoning_effort="high")
    model, calls = _answers(
        [{"number": 1, "what": "The yield rose."}],  # a fact missing
        [{"number": 1, "what": "Leveraged funds."}, {"number": 2, "what": "Two."}],  # jargon
        [{"number": 1, "what": "Simple.", "meaning": "Why."}, {"number": 2, "what": "Two."}],
    )
    with agent.override(model=model):
        assert await P.explain_highlights(db, agent, run_id="run-1", today=TODAY) == 2
        assert len(calls) == 3
        # The same facts are never paid for twice.
        assert await P.explain_highlights(db, agent, run_id="run-2", today=TODAY) == 0
        assert len(calls) == 3

    plain = await MR.plain_explanations(db)
    assert plain[MR.line_key(SHORTS)] == "Simple. Why."
    # The facts moved: these words explain another line and are not shown.
    changed = SHORTS | {"text": SHORTS["text"].replace("rising", "falling")}
    assert MR.line_key(changed) not in plain


async def test_a_failed_explanation_never_stops_the_chain(
    db: InvestmentDB, monkeypatch: pytest.MonkeyPatch
) -> None:
    _board_with(monkeypatch, SHORTS)
    agent = P.build_plain_agent("x/y", "sk-test", reasoning_effort="high")

    def down(*_: object) -> ModelResponse:
        raise RuntimeError("provider down")

    with agent.override(model=FunctionModel(down)):
        assert await P.explain_highlights(db, agent, run_id="run-1", today=TODAY) == 0
    assert await MR.plain_explanations(db) == {}
