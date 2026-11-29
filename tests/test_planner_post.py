"""Planner Post — Call 2 guardrail (docs/TASKS.md Task 4.2;
src/investment/planner/post.py). The deterministic guardrail directly (the
"hallucinations die" core); the LLM round-trip via PydanticAI TestModel."""

import dataclasses

from conftest import a_reading
from pydantic_ai.models.test import TestModel

from investment.planner.context import PlannerContext
from investment.planner.post import (
    Confrontation,
    ExtractedKnowledge,
    PlannerPost,
    PostPlannerResult,
    apply_guardrail,
    known_context,
)
from investment.worker.result import (
    EvaluationDraft,
    ImprovementProposal,
    ImprovementType,
    ScenarioAdjustment,
    WorkerResult,
)


def _context() -> PlannerContext:
    return PlannerContext(
        regime={"regime_name": "Stagflation", "regime_type_id": "stag"},
        global_liquidity={},
        ranking=[{"portfolio_id": "pf1"}],
        scenarios=[{"strategy_id": "s1", "scenario": "bull"}],
        top_invariants=[{"id": "inv-gold", "title": "gold beats in stagflation"}],
        recent_proposals=[],
        passages=[],
        notes="",
    )


def _eval(strategy_id: str, verdict: str, events: list[str]) -> EvaluationDraft:
    return EvaluationDraft(
        strategy_id=strategy_id, verdict=verdict, conviction_delta=0.0, events=events, reasoning="r"
    )


# -- known_context -----------------------------------------------------------


def test_known_context_collects_ids_and_evidence_tokens() -> None:
    kc = known_context(_context())
    assert kc.strategies == {"s1"}
    assert kc.invariants == {"inv-gold"}
    assert kc.portfolios == {"pf1"}
    # tokens include ids, invariant title words, regime + scenario names
    assert {"s1", "inv-gold", "stag", "bull", "gold"} <= kc.tokens


def test_known_context_drops_stopwords_from_title_tokens() -> None:
    """Title words are PROSE: 'in'/'the' in the bag would make any sentence
    'traceable to the context' and the downgrade rule would never fire."""
    kc = known_context(_context())
    assert "in" not in kc.tokens  # too short, and a function word
    assert not {"the", "this", "with", "from"} & kc.tokens


def test_a_verdict_evidenced_only_by_a_stopword_is_still_downgraded() -> None:
    result = PostPlannerResult(
        # 'in' is the only overlap with the invariant title — not evidence
        evaluations=[_eval("s1", "confirms", ["conditions improved in general"])]
    )
    cleaned = apply_guardrail(result, _context())
    assert cleaned.evaluations[0].verdict == "neutral"


# -- the four guardrail behaviours -------------------------------------------


def test_unevidenced_verdict_is_downgraded_to_neutral() -> None:
    result = PostPlannerResult(
        evaluations=[_eval("s1", "confirms", ["markets felt calm this week"])]
    )
    cleaned = apply_guardrail(result, _context())
    assert cleaned.evaluations[0].verdict == "neutral"
    assert "downgraded s1" in cleaned.regime_notes


def test_evidenced_verdict_survives() -> None:
    # the event mentions 'stag' (the regime) — traceable to the context
    result = PostPlannerResult(
        evaluations=[_eval("s1", "confirms", ["stag regime deepened, gold led"])]
    )
    cleaned = apply_guardrail(result, _context())
    assert cleaned.evaluations[0].verdict == "confirms"
    assert cleaned.regime_notes == ""


def test_a_strategy_shown_only_in_favors_is_known() -> None:
    """`market-signal-stack` has no scenarios, so a known set read off the
    scenario table dropped the Worker's evaluation of the one strategy that
    allocates, every week. FAVORS shows it; an evaluation of it is kept."""
    context = dataclasses.replace(
        _context(), favors=[{"strategy_id": "s1"}, {"strategy_id": "market-signal-stack"}]
    )
    kept = apply_guardrail(
        PostPlannerResult(evaluations=[_eval("market-signal-stack", "neutral", ["Stagflation"])]),
        context,
    )
    assert [ev.strategy_id for ev in kept.evaluations] == ["market-signal-stack"]
    assert "unknown strategy" not in kept.regime_notes


def test_unknown_strategy_evaluation_is_dropped() -> None:
    result = PostPlannerResult(evaluations=[_eval("ghost", "invalidates", ["stag"])])
    cleaned = apply_guardrail(result, _context())
    assert cleaned.evaluations == []
    assert "unknown strategy ghost" in cleaned.regime_notes


def test_scenario_update_without_a_trigger_is_dropped() -> None:
    result = PostPlannerResult(
        scenario_updates=[
            ScenarioAdjustment(strategy_id="s1", scenario="bull", probability=60.0, rationale=""),
            ScenarioAdjustment(
                strategy_id="s1", scenario="bear", probability=20.0, rationale="curve inverted"
            ),
        ]
    )
    cleaned = apply_guardrail(result, _context())
    assert [s.scenario for s in cleaned.scenario_updates] == ["bear"]
    assert "no trigger named" in cleaned.regime_notes


def test_confrontation_of_unknown_invariant_is_dropped() -> None:
    result = PostPlannerResult(
        confrontations=[
            Confrontation(invariant_id="inv-gold", verdict="confirmed"),
            Confrontation(invariant_id="inv-ghost", verdict="refuted"),
        ]
    )
    cleaned = apply_guardrail(result, _context())
    assert [c.invariant_id for c in cleaned.confrontations] == ["inv-gold"]
    assert "unknown invariant inv-ghost" in cleaned.regime_notes


def test_confrontation_with_an_out_of_vocabulary_verdict_is_dropped() -> None:
    """invariant_confrontations.verdict has no CHECK constraint, so the guardrail
    IS the vocabulary gate: anything else would insert a ledger row that moves
    neither counter."""
    result = PostPlannerResult(
        confrontations=[
            Confrontation(invariant_id="inv-gold", verdict="neutral"),
        ]
    )
    cleaned = apply_guardrail(result, _context())
    assert cleaned.confrontations == []
    assert "neither 'confirmed' nor 'refuted'" in cleaned.regime_notes


def test_a_repeat_confrontation_of_one_invariant_is_dropped() -> None:
    """Writeback recomputes the weight from counters read BEFORE its loop, so a
    second entry would write a weight ignoring the first — and confirmed next to
    refuted is a contradiction, not evidence."""
    result = PostPlannerResult(
        confrontations=[
            Confrontation(invariant_id="inv-gold", verdict="confirmed"),
            Confrontation(invariant_id="inv-gold", verdict="refuted"),
        ]
    )
    cleaned = apply_guardrail(result, _context())
    assert [(c.invariant_id, c.verdict) for c in cleaned.confrontations] == [
        ("inv-gold", "confirmed")
    ]
    assert "repeat confrontation" in cleaned.regime_notes


def test_a_clean_result_is_left_untouched() -> None:
    result = PostPlannerResult(regime_notes="all coherent")
    cleaned = apply_guardrail(result, _context())
    assert cleaned.regime_notes == "all coherent"  # no GUARDRAIL flags appended


# -- LLM round-trip ----------------------------------------------------------


async def test_run_extracts_then_guardrails() -> None:
    post = PlannerPost("planner/x", "sk-test", reasoning_effort="high")
    worker = WorkerResult(
        market_signal_assessment=a_reading("d"),
        reasoning="c",
        scenario_adjustments=[],
        evaluations=[],
        innovations_proposed=[],
        my_book=None,
    )
    # TestModel returns an evaluation with an unknown strategy -> guardrail drops it
    forced = TestModel(
        custom_output_args={
            "evaluations": [
                {
                    "strategy_id": "ghost",
                    "verdict": "confirms",
                    "conviction_delta": 0.0,
                    "events": ["x"],
                    "reasoning": "r",
                }
            ],
            "scenario_updates": [],
            "confrontations": [],
            "regime_notes": "",
        }
    )
    with post.agent.override(model=forced):
        result = await post.run(worker, _context())
    assert isinstance(result, PostPlannerResult)
    assert result.evaluations == []  # the guardrail dropped the unknown-strategy eval
    assert "unknown strategy ghost" in result.regime_notes


async def test_the_workers_proposals_are_committed_as_it_wrote_them() -> None:
    """2026-11-29: the Post model turned a testable `new_invariant` into a `data`
    idea without its condition, and nothing ever tested it."""
    proposal = ImprovementProposal(
        type=ImprovementType.new_invariant,
        title="Institutional volatility-hedge panic marks equity rebounds",
        rationale="r",
        spec={
            "condition": [
                {"signal": "asset_mgr_vix", "feature": "speed", "op": ">", "value": 5.0},
                {"signal": "lev_funds_vix", "feature": "speed", "op": "<", "value": -5.0},
            ],
            "effect": {"handle": "asset-class:equities"},
        },
        trace="t",
    )
    worker = WorkerResult(
        market_signal_assessment=a_reading("d"),
        reasoning="c",
        scenario_adjustments=[],
        evaluations=[],
        innovations_proposed=[proposal],
        my_book=None,
    )
    post = PlannerPost("planner/x", "sk-test", reasoning_effort="high")
    with post.agent.override(model=TestModel(custom_output_args={"regime_notes": "n"})):
        result = await post.run(worker, _context())
    assert result.innovations == [proposal]
    # The model has nowhere to write one.
    assert "innovations" not in ExtractedKnowledge.model_fields
