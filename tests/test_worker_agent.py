"""Worker agent + result contract (docs/TASKS.md Phase 5 "Worker agent";
docs/ARCHITECTURE.md "WORKER"). The deterministic core is tested here; the LLM
round-trip uses PydanticAI's TestModel — its own transport double, not a mock
of our code (CLAUDE.md forbids mocking OUR components, e.g. the DB, which stays
a real throwaway SQLite below)."""

import json
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import a_reading
from pydantic import ValidationError
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart, UserPromptPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.test import TestModel

import investment.worker.agent as agent_module
from investment.db.sqlite import InvestmentDB
from investment.mechanical.market_signal import MA_WINDOWS
from investment.worker.agent import (
    CLOSING_REQUEST,
    OUTPUT_RETRIES,
    SKILL_ORDER,
    SKILLS_DIR,
    WORKER_REQUEST_LIMIT,
    WORKER_SYSTEM_PROMPT,
    WORKER_TOOL_CALLS_LIMIT,
    WorkerCallExhausted,
    build_system_prompt,
    build_worker_agent,
    load_skills,
    run_worker,
)
from investment.worker.result import (
    Forecast,
    ImprovementProposal,
    ImprovementType,
    MarketSignalReading,
    ScenarioAdjustment,
    WorkerResult,
    journalled_sections,
)

# -- the result contract: the empty state is EXPLICIT, not forgotten ---------


def test_worker_result_empty_state_is_a_value_not_an_omission() -> None:
    """ "Nothing to propose" is None / [] SAID EXPLICITLY (docs/ARCHITECTURE.md:
    "always complete, fields possibly empty"). The empty state stays
    constructible; what is no longer allowed is reaching it by leaving the key
    out, which made "nothing to propose" and "forgot the field"
    indistinguishable."""
    r = WorkerResult(
        market_signal_assessment=a_reading("the book fits the spread"),
        reasoning="—",
        scenario_adjustments=[],
        evaluations=[],
        innovations_proposed=[],
        my_book=None,
    )
    assert r.innovations_proposed == []
    assert r.scenario_adjustments == []
    assert r.evaluations == []


def test_an_omitted_field_fails_validation_rather_than_defaulting() -> None:
    """The Phase-1bis policy the docstring claims: a partial answer FAILS
    validation instead of passing silently. PydanticAI feeds the error back as a
    retry, so the Worker is told what is missing."""
    with pytest.raises(ValidationError):
        WorkerResult(
            market_signal_assessment=a_reading("the book fits the spread"),
            reasoning="—",
        )


def test_an_unknown_field_is_refused_not_dropped() -> None:
    """pydantic's default is to DISCARD unknown keys: a plausible-looking
    misspelling validated clean and the Worker's real answer vanished."""
    with pytest.raises(ValidationError):
        ScenarioAdjustment(
            strategy_id="s",
            scenario="bull",
            probability=40.0,
            rationale="x",
            confidence_pct=90.0,  # type: ignore[call-arg]
        )


def test_scenario_probability_is_bounded() -> None:
    """A scenario probability outside 0-100 cannot even be constructed — the
    3-must-sum-to-100 rule lives in Writeback, but a 140 is a schema error."""
    with pytest.raises(ValidationError):
        ScenarioAdjustment(strategy_id="s", scenario="bull", probability=140.0, rationale="x")


def test_innovation_round_trip() -> None:
    r = WorkerResult(
        market_signal_assessment=a_reading(
            "the steep-curve book is defensible; watch the haven crowding"
        ),
        innovations_proposed=[
            ImprovementProposal(
                type=ImprovementType.new_invariant,
                title="t",
                rationale="r",
                spec={"condition": []},
                weight_initial=0.5,
                floor_weight=0.2,
                trace="tr",
            )
        ],
        my_book=None,
        reasoning="—",
        scenario_adjustments=[],
        evaluations=[],
    )
    assert r.innovations_proposed[0].type is ImprovementType.new_invariant
    # author/status default to the floor-tier + proposed convention
    assert r.innovations_proposed[0].author == "system"
    assert r.innovations_proposed[0].status == "proposed"


# -- the agent: it builds, and it round-trips to a valid WorkerResult --------


_OUTPUT = object()


@pytest.fixture
async def db(tmp_path: Path) -> AsyncIterator[InvestmentDB]:
    conn = InvestmentDB(tmp_path / "worker.db")
    yield conn
    await conn.close()


def test_build_worker_agent_registers_exactly_the_three_tools(db: InvestmentDB) -> None:
    """Least privilege: the Worker gets db_query / market_fetch /
    portfolio_check and nothing else (docs/ARCHITECTURE.md WORKER)."""
    agent = build_worker_agent(db, "test/worker", "sk-test", reasoning_effort="high")
    tool_names = set(agent._function_toolset.tools)
    assert tool_names == {"db_query", "market_fetch", "portfolio_check"}


def test_persona_states_the_unawareness_the_tools_enforce() -> None:
    """The prompt asserts what the tool boundary makes true — the Worker is
    unaware of the Planner/Writeback/storage (docs/ARCHITECTURE.md)."""
    assert "unaware of the Planner, Writeback, and internal storage" in WORKER_SYSTEM_PROMPT
    assert "do not recalculate" in WORKER_SYSTEM_PROMPT


def test_the_persona_names_the_field_its_contribution_must_land_in() -> None:
    """The prompt names the Worker's contribution — since 2026-11-22 the critique
    of the whole system, no longer a commentary on the rule. It must also say
    WHERE it goes, or the model puts it in `reasoning` and the journal and
    digest never find it — which is exactly how the promise went unkept before
    `market_signal_assessment` existed."""
    assert "YOUR CONTRIBUTION IS NOT TO COMMENT" in WORKER_SYSTEM_PROMPT
    assert "gadfly of the WHOLE system" in WORKER_SYSTEM_PROMPT
    assert "market_signal_assessment" in WORKER_SYSTEM_PROMPT
    assert "market_signal_assessment" in WorkerResult.model_fields


# The Worker's answer as TEXT: it runs on prompted output (worker/agent.py,
# requirement 1), so TestModel must be handed the JSON a real model writes —
# left to itself it answers "success (no tool calls)", which is not a result.
_VALID_OUTPUT = WorkerResult(
    market_signal_assessment=a_reading("the book fits the spread"),
    reasoning="—",
    scenario_adjustments=[],
    evaluations=[],
    innovations_proposed=[],
    my_book=None,
).model_dump_json()


async def test_round_trip_returns_a_valid_worker_result(db: InvestmentDB) -> None:
    """The Phase-5 Definition of Done: a Worker round-trip returns a valid
    WorkerResult. TestModel drives the agent's output path (call_tools=[] keeps
    it to the structured output — the tools themselves are covered in
    test_worker_tools.py)."""
    agent = build_worker_agent(db, "test/worker", "sk-test", reasoning_effort="high")
    with agent.override(model=TestModel(call_tools=[], custom_output_text=_VALID_OUTPUT)):
        result = await run_worker(agent, "the prepared context")
    # A schema-valid WorkerResult came back through the real output path. The
    # empty state is no longer asserted here: with the fields required, TestModel
    # POPULATES them with samples rather than defaulting them, so this test can
    # only speak to validity — the empty state is covered directly above.
    assert isinstance(result, WorkerResult)


# -- the agentic-loop budget -------------------------------------------------


def _worker_model(*, closes: bool) -> FunctionModel:
    """A Worker that asks for a tool call on every turn. When `closes`, it
    answers as soon as it is told its budget is spent; otherwise it keeps
    asking — the runaway loop the cap exists for."""

    def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        told = any(
            isinstance(p, UserPromptPart) and p.content == CLOSING_REQUEST
            for p in messages[-1].parts
        )
        if told and closes:
            return ModelResponse(parts=[TextPart(_VALID_OUTPUT)])
        return ModelResponse(parts=[ToolCallPart("portfolio_check", {"portfolio_id": "spy-usd"})])

    return FunctionModel(reply)


async def test_a_spent_budget_closes_the_research_instead_of_losing_the_cycle(
    db: InvestmentDB, monkeypatch: pytest.MonkeyPatch
) -> None:
    """2026-12-13: the Worker asked for its 51st call, the step failed and the
    paid run was thrown away. A careful Worker whose budget runs out answers
    from what it gathered, in one turn without tools."""
    monkeypatch.setattr(agent_module, "WORKER_TOOL_CALLS_LIMIT", 3)
    agent = build_worker_agent(db, "test/worker", "sk-test", reasoning_effort="high")
    with agent.override(model=_worker_model(closes=True)):
        result = await run_worker(agent, "ctx")
    assert isinstance(result, WorkerResult)


async def test_a_runaway_tool_loop_is_still_stopped_by_the_budget(
    db: InvestmentDB, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The one unbounded cost in the system: the tools are ROW-capped but were
    not CALL-capped, so a Worker that kept calling `db_query` ran until the
    timeout, billing every turn. The closing turn has no tools: a Worker that
    still calls one there fails, it does not get a second budget."""
    monkeypatch.setattr(agent_module, "WORKER_TOOL_CALLS_LIMIT", 3)
    agent = build_worker_agent(db, "test/worker", "sk-test", reasoning_effort="high")
    with (
        agent.override(model=_worker_model(closes=False)),
        pytest.raises(UsageLimitExceeded),
    ):
        await run_worker(agent, "ctx")


async def test_the_shipped_budget_does_not_bite_a_normal_cycle(db: InvestmentDB) -> None:
    """The guard is a RUNAWAY bound, not a frugality knob. `call_tools=[]` keeps
    this to the structured-output path — TestModel's synthetic tool ARGS are
    rejected by the real tool validators long before any budget, so a
    tools-and-all happy path cannot be simulated here; the runaway case above is
    what the budget exists for, and this pins that it stays out of the way."""
    agent = build_worker_agent(db, "test/worker", "sk-test", reasoning_effort="high")
    with agent.override(model=TestModel(call_tools=[], custom_output_text=_VALID_OUTPUT)):
        result = await run_worker(agent, "ctx")
    assert isinstance(result, WorkerResult)


def test_the_shipped_budget_leaves_room_for_the_answer_and_its_retries() -> None:
    """`request_limit` must sit ABOVE `tool_calls_limit`: each tool call costs a
    request and the final structured answer costs one more, plus the schema
    retries. Equal limits would fail the cycle on its last, correct turn."""
    assert WORKER_REQUEST_LIMIT > WORKER_TOOL_CALLS_LIMIT + OUTPUT_RETRIES


# -- the skill files (docs/TASKS.md Phase 5) ---------------------------------


def test_every_skill_file_is_ordered_explicitly() -> None:
    """`SKILL_ORDER` is the contract; a file on disk but missing from it would
    still load (appended last) but in the wrong place, which is invisible."""
    assert {p.name for p in SKILLS_DIR.glob("*.md")} == set(SKILL_ORDER)


def test_the_live_path_leads_the_prompt() -> None:
    """The Worker's ONLY contribution to the adopted allocation is its reading of
    the mechanical decision. Alphabetically that skill was third; TASKS' pre-pivot
    list did not have it at all."""
    assert SKILL_ORDER[0] == "skill-read-market-signal.md"
    skills = load_skills()
    assert skills.index("read the market-signal decision") < skills.index("retained bridge")


def test_an_unlisted_skill_is_appended_not_dropped(tmp_path: Path) -> None:
    """Silently never reaching the prompt is the hardest kind of bug to see:
    everything runs, the guidance is simply absent."""
    (tmp_path / "skill-brand-new.md").write_text("BRAND NEW GUIDANCE")
    (tmp_path / "skill-read-market-signal.md").write_text("LIVE PATH")
    loaded = load_skills(tmp_path)
    assert loaded.index("LIVE PATH") < loaded.index("BRAND NEW GUIDANCE")


def test_the_skills_carry_the_contracts_the_gates_enforce() -> None:
    """A skill that taught something the gates refuse would spend cycles on
    retries. These three are each ALSO enforced mechanically, so the prompt and
    the gate must agree."""
    skills = load_skills()
    assert "[-10, +10]" in skills  # EvaluationDraft's Field bounds
    assert "neutral" in skills  # the fourth Literal verdict
    assert "0.4 x scenario + 0.6 x structural" in skills  # the blend, now mechanical


def test_the_persona_says_what_a_dormant_invariant_is() -> None:
    """The one instruction that outlived `skill-interpret-invariants.md`. The
    context renders `dormant` beside an invariant whose condition does not hold
    today (`decision_cycle.render_context`), and a label nobody explained is a
    label a model is free to ignore."""
    assert "`dormant`" in WORKER_SYSTEM_PROMPT


def test_the_bridge_skill_says_it_is_the_bridge() -> None:
    """The docs cleanup's point, applied where a model actually reads it: the
    superseded path must not read as live instruction."""
    text = (SKILLS_DIR / "skill-the-retained-bridge.md").read_text()
    assert "NONE OF THIS IS THE LIVE ALLOCATION" in text
    assert "ADR-012" in text  # stated where the bridge says it does not allocate


def test_the_live_skill_separates_an_assessment_from_a_rule_challenge() -> None:
    """The distinction the whole ADR-011 channel rests on: a reading goes in
    `market_signal_assessment`, a disagreement with the RULE goes in
    `innovations_proposed` as a strategy_revision. Collapsing the two either
    loses the objection or wastes a probation slot."""
    text = (SKILLS_DIR / "skill-read-market-signal.md").read_text()
    assert "market_signal_assessment" in text
    assert "strategy_revision" in text
    assert "Do not re-pick the book" in text


def test_the_prompt_carries_the_skills() -> None:
    prompt = build_system_prompt()
    assert prompt.startswith(WORKER_SYSTEM_PROMPT)
    assert "# SKILLS" in prompt
    assert "Do not re-pick the book" in prompt


def test_a_missing_skills_directory_degrades_rather_than_breaks(tmp_path: Path) -> None:
    """The prompt teaches; the GATES decide. Every contract the skills describe
    is enforced mechanically too, so a missing file must not make the cycle
    unsafe — or unrunnable."""
    assert load_skills(tmp_path / "nope") == ""
    assert build_system_prompt(skills="") == WORKER_SYSTEM_PROMPT


async def test_a_cut_call_is_re_asked_immediately_not_left_to_the_date(
    db: InvestmentDB, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Diagnosed 2026-08-08: `JSONDecodeError: Expecting value: line 3709
    column 1`, raised 12m57s after the previous successful call — a body VALID
    for 3708 lines and then cut. A truncated stream, not a model writing bad
    JSON.

    Nothing caught it early because nothing watched the TOTAL: httpx's read
    timeout re-arms on every chunk, PydanticAI's retries apply only after a
    successful parse, and the OpenAI SDK does not retry a 200 with an incomplete
    body. So a call dribbled for thirteen minutes and took the date with it.

    Re-asked HERE, not at the date level, because
    `agentic_replay._cycle_with_retry` never retries a TimeoutError — right for
    "the date's budget ran out", wrong for "one call was cut with twenty minutes
    left"."""
    calls = {"n": 0}
    agent = build_worker_agent(db, "test/worker", "sk-test", reasoning_effort="high")

    async def _truncated_then_fine(*args: object, **kwargs: object) -> object:
        calls["n"] += 1
        if calls["n"] == 1:
            raise json.JSONDecodeError("Expecting value", "{", 3709)
        return SimpleNamespace(output=_OUTPUT)

    monkeypatch.setattr(agent, "run", _truncated_then_fine)
    out = await run_worker(agent, "context")

    assert calls["n"] == 2  # cut once, re-asked once, answered
    assert out is _OUTPUT


async def test_exhausted_calls_do_not_masquerade_as_the_date_budget(
    db: InvestmentDB, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Measured 2026-08-08 at 2009-01-02, the run after the call budget shipped.

    Both calls were cut at 300s, `run_worker` re-raised the last `TimeoutError`
    as-is, and `agentic_replay._cycle_with_retry` — whose `except TimeoutError`
    can only have meant its OWN deadline — abandoned the date at 874s of 1800
    with 15 minutes unspent, logging a bound that had not been reached.

    The type is what tells the two bounds apart, so the type is what this test
    pins: never `TimeoutError` out of here, whatever cut the calls, and the last
    cause still attached for the log line that reports it."""
    agent = build_worker_agent(db, "test/worker", "sk-test", reasoning_effort="high")

    async def _always_cut(*args: object, **kwargs: object) -> object:
        raise TimeoutError

    monkeypatch.setattr(agent, "run", _always_cut)

    with pytest.raises(WorkerCallExhausted) as caught:
        await run_worker(agent, "context")

    # A date-level handler keying on TimeoutError must NOT catch this one.
    assert not isinstance(caught.value, TimeoutError)
    assert isinstance(caught.value.__cause__, TimeoutError)
    assert "TimeoutError" in str(caught.value)


# -- the reading of the market-signal decision, in parts ----------------------


def _reading(**overrides: object) -> dict[str, object]:
    return {**a_reading("Nothing is asked of you: the stack holds its book."), **overrides}


def test_the_prompt_names_every_part_the_schema_requires() -> None:
    """The prompt tells the Worker what goes where and the schema refuses what
    does not fit; a part one of them has and the other lacks is a part filled
    by guesswork, or never."""
    for part in MarketSignalReading.model_fields:
        assert part in WORKER_SYSTEM_PROMPT, part


def test_the_bottom_line_is_required_and_comes_first() -> None:
    reading = MarketSignalReading.model_validate(
        _reading(what_the_system_misses=["The spread cannot see positioning."])
    )
    assert reading.render().splitlines()[0] == "Nothing is asked of you: the stack holds its book."
    with pytest.raises(ValidationError):
        MarketSignalReading.model_validate(_reading(bottom_line=""))


def test_a_point_that_runs_on_is_refused() -> None:
    """The 2026-10-11 reading was six hundred words in one paragraph. A point
    is one idea: what does not fit in one is two points, and the schema says
    so to the model, which gets to answer again."""
    with pytest.raises(ValidationError):
        MarketSignalReading.model_validate(_reading(what_the_system_misses=["x" * 401]))
    with pytest.raises(ValidationError):
        MarketSignalReading.model_validate(_reading(what_the_system_misses=["one"] * 4))
    with pytest.raises(ValidationError):
        MarketSignalReading.model_validate(_reading(what_would_prove_it_wrong=["one"] * 2))


def _forecast(**overrides: object) -> dict[str, object]:
    return {
        "statement": "Change: IEF closes above its 150-day line",
        "ticker": "IEF",
        "side": "above",
        "compared_with": "moving_average",
        "window_days": MA_WINDOWS[0],
        "horizon_weeks": 4,
        "probability": 0.65,
        **overrides,
    }


def test_a_forecast_carries_exactly_what_scoring_it_needs() -> None:
    """A forecast is scored by a machine (`mechanical/forecasts.py`), so one
    that names no reference, or a reference with the wrong field, is refused at
    the boundary — the model answers again rather than leaving a claim nothing
    can settle."""
    assert Forecast.model_validate(_forecast()).window_days == MA_WINDOWS[0]
    Forecast.model_validate(_forecast(compared_with="value", window_days=None, threshold=490.0))
    Forecast.model_validate(_forecast(compared_with="ten_year_median", window_days=None))
    refused = [
        _forecast(window_days=7),  # not one of the overlay's lines
        _forecast(compared_with="value", window_days=None),  # a value with no threshold
        _forecast(threshold=490.0),  # a threshold on a moving average
        _forecast(compared_with="ten_year_median"),  # a window on a median
        _forecast(horizon_weeks=14),  # past one quarter
        _forecast(probability=1.2),
    ]
    for bad in refused:
        with pytest.raises(ValidationError):
            Forecast.model_validate(bad)
    with pytest.raises(ValidationError):
        MarketSignalReading.model_validate(_reading(forecasts=[_forecast()] * 4))


def test_the_reading_carries_no_restated_facts_and_keeps_its_headings() -> None:
    """Owner, 2026-10-18: three parts of five restated the context. The facts
    are printed by the machine now, so the reading has no part for them; the
    headings it has are journalled WITH it, and the digest, the mail and the
    dashboard read them from there and hold no copy."""
    assert set(MarketSignalReading.model_fields) == {
        "bottom_line",
        "what_the_system_misses",
        "what_would_prove_it_wrong",
        "forecasts",
    }
    reading = MarketSignalReading.model_validate(
        _reading(
            what_would_prove_it_wrong=["A soft CPI print rallies bonds while the book is cash."],
            forecasts=[_forecast()],
        )
    )
    journalled = reading.journal()
    assert journalled["bottom_line"].startswith("Nothing is asked")
    assert journalled["forecasts"][0]["ticker"] == "IEF"
    assert journalled_sections(journalled) == [
        (
            "What would prove the position wrong",
            ["A soft CPI print rallies bonds while the book is cash."],
        ),
        (
            "Forecasts (scored when due)",
            ["Likely (65% in 4 weeks): Change: IEF closes above its 150-day line"],
        ),
    ]
    assert "My reading" not in reading.render()  # an empty part prints no heading


def _result(*ideas: ImprovementProposal) -> WorkerResult:
    return WorkerResult(
        market_signal_assessment=a_reading("the book fits the spread"),
        reasoning="—",
        scenario_adjustments=[],
        evaluations=[],
        innovations_proposed=list(ideas),
        my_book=None,
    )


def test_the_worker_files_as_many_ideas_as_it_has() -> None:
    """Owner, 2026-11-18: no limit on the number of ideas (it was one per scope
    since 2026-11-08, one in all since 2026-10-18); each is measured anyway."""
    revision = ImprovementProposal(
        type=ImprovementType.strategy_revision, title="t", rationale="r", spec={}, trace="tr"
    )
    series = ImprovementProposal(
        type=ImprovementType.data,
        title="Fetch the yen-dollar rate",
        rationale="the carry-trade invariant needs it",
        spec={},
        trace="tr",
        measure="whether the invariant that needs it becomes measurable",
    )
    assert len(_result(revision, revision, series, series).innovations_proposed) == 4


def test_a_system_idea_says_how_it_will_be_measured() -> None:
    """Owner, 2026-11-08: "measure it when it is possible"."""
    with pytest.raises(ValidationError, match="states `measure`"):
        ImprovementProposal(
            type=ImprovementType.process, title="t", rationale="r", spec={}, trace="tr"
        )


async def test_every_worker_request_asks_for_prompt_caching(tmp_path: Path) -> None:
    """Without it, some providers bill the whole conversation again at each tool
    turn: 2.26 $ a cycle instead of 0.83 $ (2026-11-29)."""
    db = InvestmentDB(tmp_path / "cache.db")
    try:
        agent = build_worker_agent(db, "x/y", "sk-test", reasoning_effort="high")
        settings = agent.model_settings
        assert isinstance(settings, dict)
        assert settings["extra_body"] == {"cache_control": {"type": "ephemeral"}}
    finally:
        await db.close()
