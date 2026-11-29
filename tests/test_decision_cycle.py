"""The cognitive decision cycle end to end (docs/USE_CASES.md UC8;
src/investment/decision_cycle.py).

The full cognitive chain — PlannerPre -> Worker -> PlannerPost -> Writeback —
driven by PydanticAI TestModel on a real throwaway SQLite. Covers M8's Definition
of Verified item: a reallocation the Worker proposes passes the gates and is
persisted; and the knowledge-only path where nothing is proposed."""

import dataclasses
import json
from collections.abc import AsyncIterator
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from conftest import a_reading
from pydantic_ai.models.test import TestModel

from investment import decision_cycle as DC
from investment.db.sqlite import InvestmentDB
from investment.decision_cycle import (
    PLANNER_CONTEXT_EVENT,
    journal_planner_context,
    render_context_for_worker,
    run_decision_cycle,
)
from investment.mechanical.gates import Caps
from investment.planner.context import PlannerContext
from investment.planner.post import PlannerPost, PostPlannerResult
from investment.planner.pre import PlannerPre
from investment.planner.worker_history import WORKER_READING_EVENT
from investment.worker.agent import build_worker_agent
from investment.worker.result import WorkerResult
from investment.writeback import writeback as W

USER = {"max_single_asset_pct": 50.0, "max_drawdown_pct": -25.0}
THRESHOLDS = {
    "proposal_sortino_gap_min": 0.02,
    "proposal_calmar_min": 1.5,
    "proposal_min_allocation_change_pts": 5.0,
    "proposal_max_turnover_pct": 30.0,
    "blend_scenario_weight": 0.4,
    "blend_favors_weight": 0.6,
    "proposal_invariant_weight_min": 0.1,
    "proposal_cooldown_weeks": 4.0,
}

_REALLOC = {
    "proposed_allocation": {"SPY": 40.0, "GLD": 35.0, "IEF": 25.0},
    "scenario_delta": {},
    "favors_delta": {},
    "blend_note": "0.4 tactical + 0.6 structural",
    "supporting_invariants": ["inv-gold"],
    "reasoning": "gold above its 7y trend and rising; tilt in",
}


def _worker_output() -> dict:
    return {
        "market_signal_assessment": a_reading(
            "the wide-spread book reads the stress correctly, "
            "but the signal cannot see the fiscal impulse building"
        ),
        "scenario_adjustments": [],
        "evaluations": [],
        "innovations_proposed": [],
        "my_book": None,
        "reasoning": "tilt to gold as the storm builds",
    }


class _StubEmbedder:
    def encode(self, texts: list[str]) -> np.ndarray:
        return np.zeros((len(texts), 4), dtype=np.float32)


async def _seed(db: InvestmentDB) -> None:
    async def cmd(stmt: str, **p: object) -> None:
        await db.command(stmt, **p)

    await cmd(
        "INSERT INTO framework (id, name, enabled, trace, created_at) "
        "VALUES ('4s', 'F', 1, 't', '2026-01-01')"
    )
    await cmd(
        "INSERT INTO regime_type (id, name, aliases, framework_id, description, created_at) "
        "VALUES ('stag', 'Stagflation', '[]', '4s', 'd', '2026-01-01')"
    )
    await cmd(
        "INSERT INTO regime (id, regime_type_id, tags, start_date, is_current, events, trace, "
        "created_at, updated_at) VALUES ('r1', 'stag', '[]', '2026-06-01', 1, '[]', 't', "
        "'2026-06-01', '2026-06-01')"
    )
    await cmd(
        "INSERT INTO portfolio_weekly_snapshot (date, portfolio_id, defender, framework_id, "
        "allocation, rank, sortino_rolling, calmar_rolling, market_context, recommendation, "
        "trace) VALUES ('2026-07-01', 'def-pf', 1, '4s', "
        "'{\"SPY\": 50, \"GLD\": 25, \"IEF\": 25}', 1, 1.2, 1.6, '{}', 'maintain', 't')"
    )
    for tk, cls in (("SPY", "equities"), ("GLD", "gold-commodities"), ("IEF", "bonds")):
        await cmd(
            "INSERT INTO allowed_tickers (ticker, asset_class, currency, source, transform, "
            "active) VALUES (:t, :c, 'USD', 'yahoo', 'none', 1)",
            t=tk,
            c=cls,
        )
    await db.command(
        "INSERT INTO portfolio (id, name, framework_id, defender, enabled, currency, benchmark, "
        "allocation, max_drawdown_rule, max_single_asset_pct, phase, trace, updated_at) VALUES "
        "('def-pf', 'D', '4s', 1, 1, 'CHF', 'b', "
        "'{\"SPY\": 50, \"GLD\": 25, \"IEF\": 25}', -25.0, 50.0, 'accumulation', 'tr', "
        "'2026-01-01')"
    )
    # The COGNITIVE BOOK the Worker reallocates (decision_cycle.WORKER_BOOK_ID).
    # Seeded at the defender's allocation, as db/seed_data.py does: before the
    # first accepted reallocation the two are identical by construction.
    await cmd(
        "INSERT INTO portfolio (id, name, framework_id, defender, enabled, currency, benchmark, "
        "allocation, max_drawdown_rule, max_single_asset_pct, phase, trace, updated_at) VALUES "
        "('worker-book', 'Cognitive Book', '4s', 0, 1, 'CHF', 'b', "
        "'{\"SPY\": 50, \"GLD\": 25, \"IEF\": 25}', -25.0, 50.0, 'accumulation', 'tr', "
        "'2026-01-01')"
    )
    # an integrated, always-active, well-confirmed invariant the Worker can cite
    await cmd(
        "INSERT INTO invariant (id, title, description, source, status, condition, "
        "weight_initial, floor_weight, weight_effective, confirmation_count, infirmation_count, "
        "market_score, trace, created_at, updated_at) VALUES ('inv-gold', 'gold above trend', "
        "'d', 's', 'integrated', '[]', 0.5, 0.2, 0.7, 5, 1, 0.83, 'tr', '2026-01-01', '2026-01-01')"
    )


_Rig = tuple[InvestmentDB, PlannerPre, object, PlannerPost]


@pytest.fixture
async def rig(tmp_path: Path) -> AsyncIterator[_Rig]:
    db = InvestmentDB(tmp_path / "decision_cycle.db")
    await _seed(db)
    pre = PlannerPre(db, _StubEmbedder(), "planner/x", "sk-test", reasoning_effort="high")
    worker = build_worker_agent(db, "anthropic/x", "sk-test", reasoning_effort="high")
    post = PlannerPost("planner/x", "sk-test", reasoning_effort="high")
    yield db, pre, worker, post
    await db.close()


def _overrides(pre: PlannerPre, worker: object, post: PlannerPost, worker_out: dict):  # type: ignore[no-untyped-def]
    query = TestModel(custom_output_args={"corpus_queries": [], "zooms": []})
    # select the integrated invariant surfaced by the baseline's global bucket
    select = TestModel(
        custom_output_args={"invariant_ids": ["inv-gold"], "passage_ids": [], "notes": "storm"}
    )
    wk = TestModel(call_tools=[], custom_output_text=json.dumps(worker_out))
    pp = TestModel(
        custom_output_args={
            "evaluations": [],
            "scenario_updates": [],
            "confrontations": [],
            "regime_notes": "coherent",
        }
    )
    return (
        pre.query_agent.override(model=query),
        pre.context_agent.override(model=select),
        worker.override(model=wk),  # type: ignore[attr-defined]
        post.agent.override(model=pp),
    )


async def test_every_cycle_is_knowledge_only(rig) -> None:  # type: ignore[no-untyped-def]
    """ADR-012: the Worker does not allocate, so EVERY cycle is knowledge-only.
    This used to be the "no reallocation" branch of two; it is now the whole
    behaviour, and what it must still prove is that a cycle proposing nothing
    is not traceless."""
    db, pre, worker, post = rig
    q, s, w, p = _overrides(pre, worker, post, _worker_output())
    with q, s, w, p:
        result = await run_decision_cycle(
            db, pre, worker, post, trigger="weekly", thresholds=THRESHOLDS
        )
    assert result.post_result.regime_notes == "coherent"
    assert await db.query("SELECT id FROM proposal") == []  # nothing disposed

    # ...but the cycle is NOT traceless (ADR-011). Before this event, a week that
    # proposed and confronted nothing left no row anywhere, so it could not be
    # told apart from a week the chain never ran — and the Worker's prose, the
    # thing the system prompt calls "your contribution", was discarded whole.
    ev = await db.query(
        "SELECT source_uc, payload FROM event_log WHERE type = :t", t=WORKER_READING_EVENT
    )
    assert len(ev) == 1
    assert ev[0]["source_uc"] == "UC8"
    payload = json.loads(str(ev[0]["payload"]))
    assert payload["market_signal_assessment"].startswith("the wide-spread book")
    # ...and in its parts, which is what the digest, the mail and the dashboard
    # lay out — the bottom line apart from whatever sections were filled.
    assert payload["market_signal_reading"]["bottom_line"].startswith("the wide-spread book")
    assert payload["market_signal_reading"]["sections"] == []
    assert payload["trigger"] == "weekly"

    # ...and neither is the Worker's INPUT. Asked on 2026-10-04 which invariants
    # that morning's cycle had been given, the system could not say: the reading
    # was journalled, what it was a reading OF was not. The context is appended
    # first, so a Worker that fails still leaves what it was handed.
    events = await db.query(
        "SELECT type, payload FROM event_log WHERE type IN (:c, :r) ORDER BY id",
        c=PLANNER_CONTEXT_EVENT,
        r=WORKER_READING_EVENT,
    )
    assert [e["type"] for e in events] == [PLANNER_CONTEXT_EVENT, WORKER_READING_EVENT]
    journalled = json.loads(str(events[0]["payload"]))
    assert journalled["worker_context"] == render_context_for_worker(result.context)
    assert journalled["corpus_queries"] == result.context.corpus_queries
    # Call 1b: the selection, beside everything it was chosen from.
    selected = [inv["id"] for inv in journalled["selected_invariants"]]
    assert selected == [inv["id"] for inv in result.context.top_invariants]
    assert set(selected) <= set(journalled["candidate_invariant_ids"])
    assert journalled["notes"] == result.context.notes


async def test_an_infinite_calmar_survives_the_journal(rig) -> None:  # type: ignore[no-untyped-def]
    """Found on the live data, 2026-11-29: strict JSON made it null, and the
    Worker's text read "?" where the first attempt had read "n/a"."""
    db, *_ = rig
    context = PlannerContext(
        regime={},
        global_liquidity={},
        ranking=[],
        scenarios=[],
        top_invariants=[],
        recent_proposals=[],
        passages=[],
        notes="",
        favors=[{"strategy_id": "s", "calmar_rolling": float("inf")}],
        stack_caps=Caps(max_single_asset_pct=60.0, max_drawdown_pct=-25.0),
    )
    await journal_planner_context(db, context, "text", trigger="weekly", run_id="run-1")
    assert (await DC.load_saved_cycle(db, "run-1")).context == context
    assert (await DC.load_saved_cycle(db, "run-2")) == DC.SavedCycle()
    stored = await db.query("SELECT json_valid(payload) AS ok FROM event_log")
    assert stored[-1]["ok"] == 1


_CRASH_POINTS = [
    "journal_planner_context",
    "journal_worker_reading",
    "record_book",
    "commit_knowledge",
    "_commit_confrontations",
    "_commit_evaluations",
    "_commit_scenario_updates",
    "commit_innovations",
]


@pytest.mark.parametrize("after", [False, True], ids=["before", "after"])
@pytest.mark.parametrize("point", _CRASH_POINTS)
async def test_a_resumed_cycle_pays_and_writes_everything_once(  # type: ignore[no-untyped-def]
    rig, monkeypatch: pytest.MonkeyPatch, point: str, after: bool
) -> None:
    """THE OWNER'S RULE (2026-11-29): restart where it crashed, never redo, repay
    or write twice. The cycle is broken once just before, then just after, each
    thing it writes, and resumed."""
    db, pre, worker, post = rig
    await db.command(
        "INSERT INTO portfolio (id, name, framework_id, defender, enabled, currency, benchmark, "
        "allocation, max_drawdown_rule, max_single_asset_pct, phase, trace, updated_at) VALUES "
        "('worker-portfolio', 'W', '4s', 0, 1, 'USD', 'b', '{\"cash\": 100}', -25.0, 60.0, "
        "'accumulation', 'tr', '2026-01-01')"
    )
    strategy = "s-test"
    await db.command(
        "INSERT INTO strategy (id, title, description, framework_id, conviction, enabled, "
        "conditions, source, status, date_opened, trace, created_at, updated_at) VALUES "
        "(:id, 'S', 'd', '4s', 50, 1, '', 'corpus', 'active', '2026-01-01', 't', "
        "'2026-01-01', '2026-01-01')",
        id=strategy,
    )
    out = _worker_output()
    out["market_signal_assessment"]["forecasts"] = [
        {
            "statement": "Change: GLD ends below 3000",
            "ticker": "GLD",
            "side": "below",
            "compared_with": "value",
            "threshold": 3000.0,
            "horizon_weeks": 6,
            "probability": 0.6,
        }
    ]
    out["my_book"] = {"allocation": {"SPY": 60, "IEF": 40}, "rationale": "r"}
    answer = WorkerResult.model_validate(out)
    extracted = PostPlannerResult.model_validate(
        {
            "evaluations": [
                {
                    "strategy_id": strategy,
                    "verdict": "neutral",
                    "conviction_delta": 0.0,
                    "events": ["e"],
                    "reasoning": "r",
                }
            ],
            "confrontations": [{"invariant_id": "inv-gold", "verdict": "confirmed"}],
            "innovations": [
                {
                    "type": kind,
                    "title": f"idea {kind}",
                    "rationale": "r",
                    "spec": {},
                    "trace": "t",
                    "measure": "m",
                }
                for kind in ("process", "data")
            ],
        }
    )
    paid: list[str] = []

    async def worker_call(*_: Any, on_answer: Any, **__: Any) -> WorkerResult:
        paid.append("worker")
        await on_answer(answer)
        return answer

    async def post_call(*_: Any) -> PostPlannerResult:
        paid.append("post")
        return extracted

    real_plan = pre.run

    async def planner_call(trigger: str) -> PlannerContext:
        paid.append("planner")
        return await real_plan(trigger)

    monkeypatch.setattr(DC, "run_worker", worker_call)
    monkeypatch.setattr(post, "run", post_call)
    monkeypatch.setattr(pre, "run", planner_call)

    owner = DC if hasattr(DC, point) else W
    real = getattr(owner, point)
    crashes = [1]

    async def crash_once(*args: Any, **kwargs: Any) -> Any:
        if not crashes:
            return await real(*args, **kwargs)
        crashes.pop()
        if after:
            await real(*args, **kwargs)
        raise RuntimeError("crash")

    monkeypatch.setattr(owner, point, crash_once)

    async def cycle() -> None:
        q, s, _, _ = _overrides(pre, worker, post, out)
        with q, s:
            await run_decision_cycle(
                db,
                pre,
                worker,
                post,
                trigger="weekly",
                thresholds=THRESHOLDS,
                today=date(2026, 11, 29),
                run_id="run-1",
                resume=True,
            )

    with pytest.raises(RuntimeError, match="crash"):
        await cycle()
    await cycle()

    # A context lost BEFORE it was journalled is the one answer bought again.
    lost_context = point == "journal_planner_context" and not after
    assert paid == ["planner"] * (2 if lost_context else 1) + ["worker", "post"]
    counts = {
        row["type"]: row["n"]
        for row in await db.query("SELECT type, COUNT(*) AS n FROM event_log GROUP BY type")
    }
    for event in (
        PLANNER_CONTEXT_EVENT,
        WORKER_READING_EVENT,
        DC.PLANNER_POST_EVENT,
        DC.CYCLE_COMPLETED_EVENT,
        "WorkerBookEvent",
        "ConfrontationEvent",
        "EvaluationEvent",
    ):
        assert counts[event] == 1, event
    assert counts[W.INNOVATION_EVENT] == 2
    for table in ("forecast", "evaluation", "invariant_confrontations"):
        rows = await db.query(f"SELECT COUNT(*) AS n FROM {table}")
        assert rows[0]["n"] == 1, table
    assert (await db.query("SELECT COUNT(*) AS n FROM innovation"))[0]["n"] == 2


async def test_an_answer_saved_before_its_review_is_used_as_it_is(  # type: ignore[no-untyped-def]
    rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The process dies during the review turn: the answer was already paid for."""
    db, pre, worker, post = rig
    answer = WorkerResult.model_validate(_worker_output())
    calls = 0

    async def dies_in_review(*_: Any, on_answer: Any, **__: Any) -> WorkerResult:
        nonlocal calls
        calls += 1
        await on_answer(answer)
        raise RuntimeError("killed in review")

    monkeypatch.setattr(DC, "run_worker", dies_in_review)

    async def cycle() -> Any:
        q, s, _, p = _overrides(pre, worker, post, _worker_output())
        with q, s, p:
            return await run_decision_cycle(
                db,
                pre,
                worker,
                post,
                trigger="weekly",
                thresholds=THRESHOLDS,
                run_id="run-1",
                resume=True,
            )

    with pytest.raises(RuntimeError, match="killed in review"):
        await cycle()
    assert (await cycle()).worker_result == answer
    assert calls == 1


async def test_the_readings_forecasts_are_recorded_with_it(rig) -> None:  # type: ignore[no-untyped-def]
    """A forecast is only worth making if it is scored, and it can only be
    scored if it is recorded: the reading's forecasts become rows tied to the
    event that journalled them, due `horizon_weeks` after the cycle."""
    db, pre, worker, post = rig
    out = _worker_output()
    out["market_signal_assessment"]["forecasts"] = [
        {
            "statement": "Change: GLD ends below 3000",
            "ticker": "GLD",
            "side": "below",
            "compared_with": "value",
            "threshold": 3000.0,
            "horizon_weeks": 6,
            "probability": 0.6,
        }
    ]
    q, s, w, p = _overrides(pre, worker, post, out)
    with q, s, w, p:
        await run_decision_cycle(
            db,
            pre,
            worker,
            post,
            trigger="weekly",
            thresholds=THRESHOLDS,
            today=date(2026, 10, 18),
        )
    event = await db.query("SELECT id FROM event_log WHERE type = :t", t=WORKER_READING_EVENT)
    rows = await db.query("SELECT * FROM forecast")
    assert len(rows) == 1
    assert rows[0]["reading_event_id"] == event[0]["id"]
    assert rows[0]["made_on"] == "2026-10-18"
    assert rows[0]["resolve_on"] == "2026-11-29"
    assert rows[0]["probability"] == pytest.approx(0.6)


def test_render_context_marks_the_defender_and_active_lighthouses() -> None:
    from investment.planner.context import PlannerContext

    ctx = PlannerContext(
        regime={"regime_name": "Stag", "regime_type_id": "stag", "confidence": 0.7},
        global_liquidity={"level": 95.0},
        ranking=[{"rank": 1, "portfolio_id": "def-pf", "defender": 1, "allocation": {"SPY": 100}}],
        scenarios=[{"strategy_id": "s1", "scenario": "bull", "probability": 60.0, "shift": 5.0}],
        top_invariants=[
            {
                "id": "inv-gold",
                "title": "gold",
                "weight_effective": 0.7,
                "active": True,
                "status": "integrated",
            },
            # dormant: right status, wrong moment
            {
                "id": "inv-dormant",
                "title": "dormant",
                "weight_effective": 0.7,
                "active": False,
                "status": "integrated",
            },
            # light, and still shown: weight is a fact the reader weighs, not a
            # threshold to pass, now that nothing is being qualified for a gate
            {
                "id": "inv-light",
                "title": "light",
                "weight_effective": 0.05,
                "active": True,
                "status": "integrated",
            },
            {
                "id": "inv-unproven",
                "title": "unproven",
                "weight_effective": 0.9,
                "active": True,
                "status": "proposed",
            },
        ],
        recent_proposals=[],
        passages=[],
        notes="framed",
    )
    text = render_context_for_worker(ctx)
    assert "def-pf *" in text  # defender starred
    # EVERY lighthouse is rendered, and none of them is qualified for anything.
    # Until ADR-012 each line carried [CITABLE] / [not citable: <reason>] and the
    # block closed on "a reallocation MUST cite at least one of them" — teaching
    # gate 6 to a Worker that can no longer allocate, cite, or be refused.
    for inv_id in ("inv-gold", "inv-dormant", "inv-light", "inv-unproven"):
        assert f"  {inv_id} — " in text
    assert "citable" not in text.lower()
    # DORMANT SURVIVES the removal, because it is a fact about the market and
    # not about a gate: a lighthouse whose condition does not hold today
    # describes a world that is not present.
    assert "(established; weight 0.7, DORMANT)" in text
    assert "(established; weight 0.7, ACTIVE)" in text  # inv-gold, condition holding
    assert "COACH NOTES: framed" in text


# -- the two clocks ---------------------------------------------------------


def _two_clock_context(macro: list[dict[str, object]]) -> PlannerContext:
    return PlannerContext(
        regime={"regime_name": "Stag", "regime_type_id": "stag", "confidence": 0.7},
        global_liquidity={"level": 95.0},
        ranking=[],
        scenarios=[],
        top_invariants=[],
        recent_proposals=[],
        passages=[],
        notes="",
        macro=macro,
        market_signal={
            "decision_date": "2026-08-03",
            "held_book": "credit-spread-tight-yield-curve-steep",
            "signal_state": "credit-spread-tight-yield-curve-steep",
            "held_allocation": {"VCIT": 50.0},
            "target_allocation": {"VCIT": 50.0},
            "signals": {
                "T10Y2Y": {
                    "value": 0.45,
                    "trailing_median": 0.41,
                    "knowable_at": "2026-08-01",
                }
            },
            "trend_overlay": {"windows_days": [150, 300], "below_trend": []},
        },
        stack_caps=Caps(max_single_asset_pct=60.0, max_drawdown_pct=-25.0),
    )


def test_the_rule_text_states_the_caps_that_bind_and_refuses_to_guess() -> None:
    """The Worker read "no sleeve above 50%" from 2026-08-14 to 2026-10-04 while
    `user_profile` said 60 and its own prompt listed a book at SPY 60: the rule
    text had a default cap and its only caller passed nothing. The figure now
    comes from the context, and a decision with no caps read is an error rather
    than a sentence built on a constant."""
    ctx = _two_clock_context([])
    assert "no sleeve above 60%" in render_context_for_worker(ctx)

    with pytest.raises(ValueError, match="no binding caps"):
        render_context_for_worker(dataclasses.replace(ctx, stack_caps=None))


def test_a_signal_is_shown_on_both_clocks_with_the_drift_named() -> None:
    """Measured 2026-08-23. The Worker wrote "0.45 vs a 0.41 median is 4bp of
    headroom, and T10Y2Y's own speed (+0.14) is the only thing keeping this book
    from flipping flat" — level off the DECISION (2026-08-01), speed off the
    LIVE tape (2026-08-22). Both numbers were correct, both were dated, and they
    were in two separate blocks; the pair never coexisted. Live it was 0.50/+0.14
    — roughly double the headroom, and steepening rather than drifting flat.
    Pairing the two clocks on adjacent lines is what makes that impossible to
    write."""
    ctx = _two_clock_context(
        [
            {
                "ticker": "T10Y2Y",
                "ts": "2026-08-22",
                "level": 0.5,
                "speed": 0.14,
                "acceleration": 0.05,
            }
        ]
    )
    text = render_context_for_worker(ctx)
    assert "T10Y2Y: DECIDED ON 0.45 vs its 10y trailing median 0.41 (knowable 2026-08-01)" in text
    assert "now 0.5 (speed 0.14, accel 0.05) as of 2026-08-22, 0.09 above that median" in text
    # The framing has to travel with the numbers, or two dated blocks is all it is.
    assert "TWO CLOCKS BELOW" in text
    assert "proxy for what the NEXT monthly decision will see" in text
    # And the pairing rule, which `baseline._macro` enforces on the prompt path
    # and cannot enforce on the tool path — `db_query` takes arbitrary SQL, so
    # the Worker is the only place that rule can be applied there.
    assert "BOTH SIGNALS ARE READ ON ONE DATE" in text
    assert "describes a state that existed on no day" in text
    # ...and it must not promise what it cannot keep: the monthly decision reads
    # its inputs at ITS OWN date, not at today's paired date, and the dashboard
    # anchors on the last day the sleeves are priced. The sentence tells the
    # Worker what to DO with a one-sided print, it does not predict the anchor.
    assert "what the next monthly decision will read" not in text


def test_a_signal_absent_from_the_tape_still_renders_its_decision_line() -> None:
    """A macro feed can die (`alerts.macro_freshness_alert`). The decision line
    is what explains the book, so it must survive the tape it is paired with."""
    ctx = _two_clock_context([])
    text = render_context_for_worker(ctx)
    assert "T10Y2Y: DECIDED ON 0.45" in text
    assert "  now " not in text


def test_float_noise_is_not_sent_to_the_model() -> None:
    """Binary subtraction leaves the tape full of `0.039999999999999813` where
    FRED published 0.04 — tokens that carry no information and invite a
    precision the series does not have."""
    ctx = _two_clock_context(
        [
            {
                "ticker": "T10Y2Y",
                "ts": "2026-08-22",
                "level": 0.5,
                "speed": 0.039999999999999813,
                "acceleration": -0.050000000000000266,
            }
        ]
    )
    text = render_context_for_worker(ctx)
    assert "0.039999999999999813" not in text
    assert "speed 0.04, accel -0.05" in text


def test_the_refused_settings_are_rendered_right_after_the_rule() -> None:
    """What lost is read beside what decided (owner, 2026-09-13) — not as a
    trailing list of JSON the Worker can pass over on its way to the ranking."""
    ctx = dataclasses.replace(
        _two_clock_context([]),
        measured_revisions=[
            {
                "overrides": '{"spread_speed_wide_trigger": 0.2}',
                "title": None,
                "verdict": "reject",
                "windows": [
                    {
                        "window_start": "1991-10-29",
                        "window_end": "2026-07-01",
                        "verdict": "reject",
                        "sortino_delta": -0.075,
                        "cagr_delta": -0.005,
                        "drawdown_delta": 0.0,
                    }
                ],
            }
        ],
    )
    text = render_context_for_worker(ctx)
    rule = text.index("THE MECHANICAL RULE THAT DECIDED THIS MONTH")
    refused = text.index("WHAT THE HISTORY ALREADY ANSWERED")
    assert rule < refused < text.index("RANKED PORTFOLIOS")
    assert "spread_speed_wide_trigger = 0.2: REJECT" in text


def test_the_central_bank_events_are_in_the_workers_context_with_their_date() -> None:
    """Read whatever the corpus search found (owner, 2026-10-18), and dated by
    publication when known — else by the day they were read, said as such, so a
    September decision read in October cannot pass for an October one."""
    ctx = dataclasses.replace(
        _two_clock_context([]),
        recent_events=[
            {
                "source": "Federal Reserve",
                "read_on": "2026-10-18",
                "published": "Wed, 16 Sep 2026 18:00:00 GMT",
                "title": "Federal Reserve issues FOMC statement",
                "summary": "The FOMC raised the range by 25bp to 3.75-4.00%.",
            },
            {
                "source": "European Central Bank",
                "read_on": "2026-10-18",
                "published": "",
                "title": "Meeting of 9-10 September 2026",
                "summary": "",
            },
        ],
    )
    text = render_context_for_worker(ctx)
    assert "CENTRAL-BANK EVENTS" in text
    assert (
        "  [Wed, 16 Sep 2026 18:00:00 GMT] Federal Reserve: Federal Reserve issues FOMC "
        "statement — The FOMC raised the range by 25bp to 3.75-4.00%." in text
    )
    assert "  [read 2026-10-18] European Central Bank: Meeting of 9-10 September 2026 — " in text
    assert "CENTRAL-BANK EVENTS" not in render_context_for_worker(_two_clock_context([]))
