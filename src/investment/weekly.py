"""The weekly chain — what runs, in what order, and when it is DUE
(docs/TASKS.md Phase 7; CLAUDE.md "Scheduling").

Split from `main.py` when the command layer became the chain's second caller:
the owner can ask for a chain from Telegram, the CLI or the dashboard
(docs/TASKS.md Task 6ter.1 lists `chain` among the four commands), and
`ops/commands.py` cannot import the process that imports it. The process owns
TIME — the cron, the heartbeat, the signals; this module owns the WORK.

DUE-ON-START lives here too, because "is the chain due" is a property of the
chain and its marker rather than of whichever trigger asked. Both triggers go
through `chain_if_due`, and the redundancy is safe because the marker
(`detector_state.last_chain_success`) and the run-lock each independently stop a
second run (main.py explains why there are two triggers at all).
"""

import asyncio
import dataclasses
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from ulid import ULID

from investment.chain import (
    CHAIN_START_HOUR,
    ERROR_EVENT,
    STEP_COMPLETED_EVENT,
    ChainResult,
    ChainStep,
    chain_period,
    is_chain_due,
    run_chain,
)
from investment.config import Settings
from investment.corpus.curation_sweep import sweep_corpus
from investment.db.backup import backup_database
from investment.db.sqlite import InvestmentDB
from investment.decision_cycle import CYCLE_COMPLETED_EVENT, run_decision_cycle
from investment.delivery import deliver, outbox_path
from investment.gmail.draft import create_draft as create_gmail_draft
from investment.gmail.render import render_digest_html
from investment.market_signal_cycle import run_market_signal_cycle
from investment.mechanical.as_of_cycle import reweigh_invariants_asof
from investment.mechanical.attribution import run_signal_attribution
from investment.mechanical.backtests import (
    materialize_benchmark_valuation,
    run_backtests_and_favors,
)
from investment.mechanical.catchup import run_catchup
from investment.mechanical.forecasts import score_due_forecasts
from investment.mechanical.invariants import confront_completed_moments
from investment.mechanical.momentum_minvar import run_aaaf_r_cycle
from investment.mechanical.outcomes import evaluate_proposals, strategy_probation_check
from investment.mechanical.ratios import TRADING_DAYS_PER_WEEK, value_portfolios
from investment.mechanical.scenarios import warm_start_scenario_probabilities
from investment.mechanical.snapshots import build_snapshot
from investment.mechanical.worker_book import refresh_book_nav
from investment.ops.run_lock import AlreadyRunning
from investment.planner.plain_words import build_plain_agent, explain_highlights
from investment.runtime import AgentRuntime
from investment.telegram.digest import collect_digest_inputs, render_digest
from investment.watch.event_watch import run_event_watch
from investment.watch.world_events import run_world_events

logger = logging.getLogger(__name__)

# The chain's own name in the run-lock. The other holders are the command
# layer's ({catchup, uc8} — ops/commands.py).
CHAIN_LOCK = "weekly-chain"

# What UC8's journalled reading is stamped with when the CHAIN is what asked for
# it (`decision_cycle.journal_worker_reading` payload `trigger`), as against
# `commands.CYCLE_TRIGGER` for an ad-hoc UC9 re-run. It reads the same as
# `CHAIN_LOCK` and is a different thing — a lock name identifies who holds an
# operation, a trigger identifies who asked for a cycle — so they are two
# constants rather than one shared by coincidence.
CHAIN_TRIGGER = "weekly-chain"

# Opens a chain run from the top. A same-day retry keeps its `run_id`, so what
# the run has already done is found under one id (`chain_run_today`).
CHAIN_STARTED_EVENT = "ChainStartedEvent"

# The steps that call a model, and how often one may fail in a run. The heartbeat
# asks every 5 minutes, so unbounded it buys a failing call all day. The free
# steps keep retrying: a laptop that wakes without a network must catch up when
# the network returns. The next day is a new run.
PAID_STEPS = frozenset({"event-watch", "world-events", "curation", "uc8"})
MAX_PAID_STEP_FAILURES = 3


def agent_now(settings: Settings) -> datetime:
    """The wall clock the agent's calendar runs on — `settings.tz`, never the
    machine's.

    THE CONFIGURED ZONE WAS NOT AUTHORITATIVE, which is invisible for as long as
    the two agree. `datetime.now().astimezone()` reads the SYSTEM zone, so a Mac
    set to New York would ask "is it past Sunday 08:00" in New York while
    `TZ=Europe/Zurich` sat in `.env` saying otherwise, and the digest carrying
    the month's order would land six hours late. Europe/Zurich is the
    presentation edge (CLAUDE.md), and this is that edge."""
    return datetime.now(ZoneInfo(settings.tz))


async def last_chain_success(db: InvestmentDB) -> datetime | None:
    """When the weekly chain last completed, or None if it never has.

    `detector_state.last_chain_success` (docs/DATA_MODELS.md: "ISO-8601, drives
    DUE-ON-START, a timestamp, NOT a FLOAT config threshold, so it lives here
    and not in system_thresholds"). A marker rather than a scan of the EventLog:
    the chain appends an ErrorEvent when it FAILS and nothing at all when it
    succeeds, so "the last success" is not derivable from the log."""
    rows = await db.query("SELECT last_chain_success FROM detector_state WHERE id = 'singleton'")
    if not rows or not rows[0]["last_chain_success"]:
        return None
    return datetime.fromisoformat(str(rows[0]["last_chain_success"]))


async def weekly_cycle_already_ran(db: InvestmentDB, period: str) -> bool:
    """Whether the chain's UC8 cycle has already run in the week `period` opens.

    THE ONE STEP A RETRY MUST NOT REPEAT once it has completed. A retry on a
    later day starts again from the top, and that is right for every step but
    this one. The mechanical steps are UPSERTs
    and check-before-append, so re-running them on a Tuesday recomputes on
    Tuesday's prices; the market-signal decision is idempotent on its journalled
    decision date, the curation sweep on its checkpoints, the event watch on its
    triage journal. UC8 is the only step that both spends money on an LLM and
    appends a fresh set of rows — a WorkerReadingEvent, invariant
    confrontations, innovations and their recurrence entries — every single time
    it is called. A chain that broke at 09:30 on the digest therefore bought a
    second Worker deliberation to re-send one message.

    ASKED OF THE JOURNAL, not of a state table: `run_decision_cycle` already
    appends one event per COMPLETED cycle carrying its `trigger` and stamped
    with the cycle's date, so the answer is already stored and a second record
    of it would be the one that drifts. This is the same shape
    `commands.adhoc_cycles_today` uses for UC9's one-a-day rule and
    `market_signal_cycle.last_decision_date` for the monthly cadence — three
    questions of the same form, asked of the same log.

    THE TERMINAL EVENT, NOT THE READING. This asked for `WorkerReadingEvent`
    first, and that event is journalled BEFORE Planner Post and the knowledge
    commit — so a cycle that got an answer out of the Worker and then failed to
    commit it left a marker saying "done" over work that was not. The retry
    skipped UC8 and the week kept nothing. `CYCLE_COMPLETED_EVENT` is appended
    after `commit_knowledge` returns and means only that. The general form: a
    guard must read a record written by the LAST step it is guarding, never by
    the first.

    SCOPED TO THE WEEK, not to the day: a chain that starts Sunday and is
    retried on Tuesday is the SAME week's work, and `event_date = today` would
    read Tuesday as a fresh cycle. Ad-hoc UC9 cycles are excluded by the trigger
    — they are the owner asking for an extra reading, not the week's."""
    rows = await db.query(
        "SELECT COUNT(*) AS n FROM event_log WHERE type = :t AND event_date >= :period "
        "AND json_extract(payload, '$.trigger') = :trigger",
        t=CYCLE_COMPLETED_EVENT,
        period=period,
        trigger=CHAIN_TRIGGER,
    )
    return bool(rows and int(rows[0]["n"]))


@dataclasses.dataclass(frozen=True)
class ChainRun:
    """Today's chain run, as the journal tells it."""

    run_id: str
    completed: frozenset[str]
    failures: dict[str, int]  # step -> times it failed

    @property
    def worker_gave_up(self) -> bool:
        """UC8 has used its attempts: the digest goes out without it."""
        return self.exhausted_step == "uc8"

    @property
    def exhausted_step(self) -> str | None:
        """The paid step that has used its attempts without succeeding."""
        for step in sorted(PAID_STEPS - self.completed):
            if self.failures.get(step, 0) >= MAX_PAID_STEP_FAILURES:
                return step
        return None


async def chain_run_today(db: InvestmentDB, today: date) -> ChainRun | None:
    """The latest run if it started today, else None: start a new one.

    A FAILURE RESTARTS THE STEP THAT FAILED, NOT THE CHAIN (owner, 2026-11-29).
    Every step commits its own results. Starting from the top took 10 to 30
    minutes and paid the literature pass and the Planner again, three times that
    morning, to reach the step that had failed.

    TODAY ONLY. A chain retried on Tuesday must recompute on Tuesday's prices
    rather than speak on Sunday's.

    THE LATEST RUN, never an earlier one: the owner's own `/chain` opens a new
    run, and if it breaks half way its results are what the retry continues."""
    started = await db.query(
        "SELECT source_id, event_date FROM event_log WHERE type = :t ORDER BY id DESC LIMIT 1",
        t=CHAIN_STARTED_EVENT,
    )
    if not started or started[0]["event_date"] != today.isoformat():
        return None
    run_id = str(started[0]["source_id"])
    rows = await db.query(
        "SELECT type, json_extract(payload, '$.step') AS step, COUNT(*) AS n FROM event_log "
        "WHERE source_id = :run AND source_uc = 'chain' AND type IN (:done, :error) "
        "GROUP BY type, step",
        run=run_id,
        done=STEP_COMPLETED_EVENT,
        error=ERROR_EVENT,
    )
    return ChainRun(
        run_id,
        frozenset(str(r["step"]) for r in rows if r["type"] == STEP_COMPLETED_EVENT),
        {str(r["step"]): int(r["n"]) for r in rows if r["type"] == ERROR_EVENT},
    )


def remaining_steps(steps: list[ChainStep], completed: frozenset[str]) -> list[ChainStep]:
    """From the first step not completed ONWARD, never a hole in the middle: each
    step reads what the ones before it wrote."""
    for position, (name, _) in enumerate(steps):
        if name not in completed:
            return steps[position:]
    return []


async def record_chain_success(db: InvestmentDB, when: datetime) -> None:
    """Stamp the marker `is_chain_due` reads.

    The UPSERT touches `last_chain_success` AND NOTHING ELSE, exactly as
    `regime._persist_state` touches the detector's columns and not this one.
    The two writers share one row and must not clobber each other: a chain that
    reset the hysteresis streak would silently re-arm a regime change, and a
    detector step that cleared this marker would re-run the whole chain on the
    next heartbeat."""
    async with db.transaction():
        await db.command(
            "INSERT INTO detector_state (id, consecutive_prints, last_chain_success, updated_at) "
            "VALUES ('singleton', 0, :when, :now) "
            "ON CONFLICT(id) DO UPDATE SET "
            " last_chain_success = excluded.last_chain_success, "
            " updated_at = excluded.updated_at",
            when=when.isoformat(),
            now=datetime.now(UTC).isoformat(),
        )


def weekly_steps(
    runtime: AgentRuntime,
    *,
    thresholds: dict[str, float],
    user_profile: dict[str, Any],
    run_id: str,
    today: date,
    send: Callable[[str], Awaitable[bool]],
) -> list[ChainStep]:
    """The weekly chain, in the timeline CLAUDE.md pins (08:30 → 09:30).

    THE SAME FUNCTIONS `as_of_cycle.run_as_of_cycle` CALLS, in the same order,
    and that is not a coincidence to preserve by hand: the agentic replay
    hydrates its snapshots by running the live jobs, precisely so replay logic
    cannot drift from live logic (Task 9.4). If a step is added here it belongs
    there too, and the reverse.

    Each step is a THUNK so `run_chain` can sequence jobs with different
    signatures without knowing any of them (chain.py). The digest is the last
    step rather than a separate concern: a chain that aborts sends the owner an
    ErrorEvent alert instead, which is the correct substitution — a digest
    rendered on half-computed state would be worse than none."""
    db, settings = runtime.db, runtime.settings
    window = int(thresholds["rolling_window_days"])

    async def event_watch() -> None:
        """08:05. Asks the owner nothing: the triage reads each item's official
        page and decides (owner, 2026-10-18)."""
        await run_event_watch(db, runtime.ingester, runtime.triage_agent)

    async def world_events() -> None:
        """Right after the central banks: the days of the window not read yet,
        one triage per day (owner, 2026-11-08: the midterms and the Iran war
        were missing from the Worker's context)."""
        await run_world_events(db, runtime.ingester, runtime.world_triage_agent, today)

    async def outcomes() -> None:
        """The 08:52 slot is THREE jobs: CLAUDE.md's "verdicts +12w, calibration,
        probation", and since 2026-10-18 the Worker's forecasts that have come
        due (`mechanical/forecasts.py`) — before `uc8`, so the Worker reads a
        record that includes them. Scenario calibration is not among them:
        ADR-007 superseded it and `score_scenarios` was removed."""
        await evaluate_proposals(db, today)
        await strategy_probation_check(db, today)
        await score_due_forecasts(db, today)

    async def cognitive_cycle() -> None:
        """09:00. Skipped when this week's chain already ran one — the only
        step a retry must not repeat (`weekly_cycle_already_ran`)."""
        period = chain_period(today)
        if await weekly_cycle_already_ran(db, period):
            logger.info("uc8 already ran for the week of %s, skipped", period)
            return
        await run_decision_cycle(
            db,
            runtime.planner_pre,
            runtime.worker_agent,
            runtime.planner_post,
            trigger=CHAIN_TRIGGER,
            thresholds=thresholds,
            today=today,
            run_id=run_id,
            resume=True,  # continue what this run already did, if anything
        )

    async def plain_words() -> None:
        """Before UC8, so a failing Worker does not cost it. Never raises over
        its model call (`planner/plain_words.py`)."""
        agent = build_plain_agent(
            settings.planner_model,
            settings.openrouter_api_key,
            reasoning_effort=settings.planner_reasoning_effort,
        )
        await explain_highlights(db, agent, run_id=run_id, today=today)

    async def digest() -> None:
        """Render and SEND — to THREE channels now (owner, 2026-08-17): the
        Telegram/local-file pair `send` already tries in order, plus a Gmail
        draft alongside it. The Gmail step is ADDITIONAL, not a replacement in
        the fallback chain — `create_gmail_draft` never raises
        (`gmail/draft.py`'s own contract, mirroring `delivery.deliver`'s), so a
        bad app password or a network hiccup there costs a log line, never the
        rest of the chain.

        ONE ASSEMBLY, not two: `inputs` is the same `DigestInputs` the
        dashboard's `/api/overview` reads (ADR-005), so the phone, the browser
        and the mail can disagree on layout but never on a number."""
        inputs = await collect_digest_inputs(db, today)
        text = render_digest(**inputs)
        await send(text)
        # `imaplib` is BLOCKING network I/O (CLAUDE.md "Asyncio single-writer:
        # never block the loop") — off the loop via `to_thread`, exactly as
        # every other synchronous network call in this codebase must be.
        await asyncio.to_thread(
            create_gmail_draft,
            address=settings.gmail_address,
            app_password=settings.gmail_app_password,
            subject=f"Investment digest — {today.isoformat()}",
            text=text,
            html=render_digest_html(inputs, inputs["live_values"], today),
        )

    return [
        # FIRST, and everything after it reads what it leaves: a chain that
        # ranked before refreshing would rank last week's world (UC1).
        ("catch-up", lambda: run_catchup(db, settings)),
        # THE REST OF THE REFRESH BLOCK. `run_catchup` rebuilds the NAV of the
        # STATIC portfolios only — it skips `seed_data.TIME_VARYING_PORTFOLIOS`,
        # whose weights move over time, so `backfill_nav`'s constant weights
        # would price a portfolio nobody holds. Those three series have their own
        # producers, and these are they: `market-signal` writes `ms-stack` and
        # `ms-trend-baseline`, `aaaf-r` writes `aaaf-r-USD`. They belong HERE,
        # beside catch-up, and not at their old slot after `ranking`.
        #
        # They sat there until 2026-08-30 and it made the sentence above false
        # for exactly the portfolios the sentence matters most for. Measured on
        # the live DB: the 2026-08-30 ranking scored `ms-stack` on Sortino 1.703,
        # the value of its NAV row of 2026-08-21, while every static portfolio
        # was scored on 2026-08-28 — one ranking, two as-of dates. It was not
        # cosmetic: on the fresh numbers `permanent-balanced` (1.611) passes
        # `aaaf-r-USD` (1.598), so ranks 3 and 4 swapped, and the 0.02 Sortino
        # GROUPING recomposed around a different leader. `backtests` reads the
        # same series (`ratios.load_nav`), so FAVORS — the peer-set measurement
        # ADR-014 keeps the bridge alive for — was aggregated on the stale NAV
        # too, which is why the block goes before `backtests` and not merely
        # before `valuations`.
        #
        # Nothing is lost by moving them: both read `market_data` alone (prices
        # + rf, via `ratios.load_price` / `load_rf_daily`) plus their own
        # journal, so catch-up is their only upstream. The one ordering they DO
        # owe is downstream and still holds — the decision is journalled before
        # the Worker speaks (`uc8`), which is what ADR-011 requires.
        #
        # ONE THING DOES CHANGE, and it is a choice rather than an oversight.
        # `chain.run_chain` aborts on the first failure, so a market-signal
        # raise now costs the week its `event-watch` and `curation` too, where
        # before it only cost `uc8` and the digest. Accepted, for two reasons:
        # `load_series` raises only when a STACK SLEEVE has no price series at
        # all, and in that state every later step WOULD be running on the stale
        # NAV the chain contract exists to prevent ("no later step runs on
        # stale/half-computed state"); and the two steps lost are idempotent,
        # checkpointed knowledge work that next week's run picks up, whereas the
        # digest of a week with no priceable stack carries no order anyway.
        # `aaaf-r` cannot cause this — it warns and skips on a missing series by
        # design, and that contract is why it can sit here safely.
        ("market-signal", lambda: run_market_signal_cycle(db, user_profile, today=today)),
        # AAAF-R (mechanical/momentum_minvar.py) — a benchmark, not a decision:
        # no gate, no proposal, just a weekly NAV refresh, same category as the
        # market-signal step above and placed right beside it for that reason.
        ("aaaf-r", lambda: run_aaaf_r_cycle(db, today=today)),
        # THE WORKER'S OWN BOOK (ADR-016): its NAV rebuilt from its journal,
        # beside the other time-varying producers and for the same reason — the
        # ranking and every reader of `portfolio_nav` follow it.
        ("worker-portfolio", lambda: refresh_book_nav(db)),
        # LAST OF THE REFRESH BLOCK: the series every invariant is measured on
        # — the benchmark valuations an effect is read against, and the derived
        # signals (real rates, broad money, equity trend, gold deviation) a
        # condition reads. After the three NAV producers because the strategy
        # benchmarks are built from `portfolio_nav`.
        #
        # ONLY THE SEED WROTE THEM until 2026-10-04, so both stood still between
        # two seeds: no outcome window ever completed, which is why an
        # invariant's mechanical record stopped the day it was born, and
        # "is this condition active today?" was answered on the derived signals
        # of the last seed. Same call as the seed's step 10b, on the same
        # window — the confrontation horizon, not the ranking window.
        (
            "benchmark-valuations",
            lambda: materialize_benchmark_valuation(
                db,
                int(thresholds["proposal_outcome_weeks"] * TRADING_DAYS_PER_WEEK),
                int(thresholds["derivative_lookback_short"]),
            ),
        ),
        ("event-watch", event_watch),
        ("world-events", world_events),
        # 08:10. Free on a stable corpus — the checkpoint answers "already
        # curated" without an LLM call — and the retry path for an ingestion
        # whose curation failed during the week.
        ("curation", lambda: sweep_corpus(db, settings, embedder=runtime.embedder)),
        ("backtests", lambda: run_backtests_and_favors(db, window, today=today)),
        ("scenarios", lambda: warm_start_scenario_probabilities(db, today=today)),
        # Before `invariant-weights`, which restates every invariant on whatever
        # rows it finds. NOT in `as_of_cycle`, and that is the one exception to
        # "a step added here belongs there too": an as-of snapshot keeps the
        # confrontations whose outcome was knowable at t, and the birth sweep
        # already holds every such moment — there is nothing forward of it.
        ("invariant-forward", lambda: confront_completed_moments(db, today)),
        ("invariant-weights", lambda: reweigh_invariants_asof(db, today, thresholds)),
        ("valuations", lambda: value_portfolios(db, window)),
        ("ranking", lambda: build_snapshot(db, thresholds["ranking_tiebreak_window"], today)),
        ("outcomes", outcomes),
        # AFTER `ranking`, and the dependency is real rather than stylistic: it
        # reads `portfolio_weekly_snapshot` for the stack's rank history, so it
        # must follow the step that writes this week's row, and it reads the NAV
        # the refresh block leaves. Beside `outcomes` because it is the same
        # arm of the improvement cycle — the difference is only WHICH object is
        # measured: `outcomes` judges Proposals and innovation-born strategies,
        # this judges the one strategy `strategy_probation_check` cannot reach
        # (`source='corpus'`), which happens to be the one that allocates.
        ("attribution", lambda: run_signal_attribution(db, today=today)),
        ("plain-words", plain_words),
        ("uc8", cognitive_cycle),
        ("digest", digest),
    ]


def _what_happens_next(run: ChainRun | None) -> str:
    """The alert's last sentence."""
    if run is not None and run.exhausted_step is not None:
        digest = "The digest goes out without the Worker's cycle. " if run.worker_gave_up else ""
        return digest + (
            f"'{run.exhausted_step}' calls a paid model and has failed "
            f"{run.failures[run.exhausted_step]} times in this run: no more automatic retry "
            "today. A new chain runs from the top tomorrow on fresh data, or when you run the "
            "chain command."
        )
    return (
        "Today, the next heartbeat resumes at the step that failed, on these results. From "
        "tomorrow, the chain starts again from the top on fresh data."
    )


async def run_weekly_chain(
    runtime: AgentRuntime, *, today: date | None = None, resume: ChainRun | None = None
) -> ChainResult | None:
    """One weekly chain, under the run-lock. `None` when the lock refused.

    `resume` continues that run, under its id, at its first uncompleted step.
    Only `chain_if_due` passes it, and this function itself for the case below:
    a chain the owner asks for always runs whole.

    A WORKER THAT KEEPS FAILING DOES NOT COST THE OWNER THE DIGEST (owner,
    2026-11-29): the decision in it is mechanical. When UC8 has used its
    attempts, the digest step alone runs and says the analysis is missing
    (`digest.WORKER_ANALYSIS_MISSING`). Not before: a retry that succeeds the
    same day would send a second one. The chain is NOT marked successful, so the
    next day's run tries for a whole digest.

    On SUCCESS: stamp `last_chain_success`, then back up. On FAILURE: alert the
    owner with the step that broke — `run_chain` already appended the ErrorEvent
    and never re-raises, so this function's job is to say it out loud.

    THE SUCCESS MARKER IS STAMPED ONLY ON A COMPLETE CHAIN. A partial run leaves
    the chain DUE, and the next heartbeat continues it the same day
    (`chain_run_today`). On a later day it runs FROM THE TOP, on that day's
    prices, which the steps allow because they are idempotent (UPSERTs and
    check-before-append, CLAUDE.md). A UC8 cycle that completed is never
    repeated in its week (`weekly_cycle_already_ran`)."""
    db, settings = runtime.db, runtime.settings
    today = today or agent_now(settings).date()
    run_id = resume.run_id if resume else str(ULID())
    token, chat = settings.telegram_bot_token, settings.telegram_chat_id

    async def send(text: str) -> bool:
        """Deliver to the owner, Telegram first and a local file if that fails
        (`delivery.py`). Returns whether it went out over Telegram — the chain
        does not act on it either way, because a message written to the outbox
        has still been delivered."""
        channel = await deliver(
            text, token=token, chat_id=chat, outbox=outbox_path(settings.db_path)
        )
        return channel == "telegram"

    try:
        async with runtime.lock.hold(CHAIN_LOCK):
            thresholds = {
                str(r["key"]): float(r["value"])
                for r in await db.query("SELECT key, value FROM system_thresholds")
            }
            profile_rows = await db.query("SELECT * FROM user_profile LIMIT 1")
            if not profile_rows:
                raise RuntimeError("no user_profile row — run the seed first")

            steps = weekly_steps(
                runtime,
                thresholds=thresholds,
                user_profile=dict(profile_rows[0]),
                run_id=run_id,
                today=today,
                send=send,
            )
            if resume:
                steps = remaining_steps(steps, resume.completed)
                if resume.worker_gave_up:
                    steps = [step for step in steps if step[0] == "digest"]
            else:
                async with db.transaction():
                    await db.append_event(
                        type=CHAIN_STARTED_EVENT,
                        source_uc="chain",
                        source_id=run_id,
                        payload={"run_id": run_id},
                        event_date=today,
                    )
            result = await run_chain(db, steps, run_id)
    except AlreadyRunning as exc:
        logger.info("weekly chain skipped: %s", exc)
        return None

    if result.ok and resume is not None and resume.worker_gave_up:
        logger.info("weekly chain %s: digest sent without the Worker's cycle", run_id)
    elif result.ok:
        await record_chain_success(db, datetime.now(UTC))
        # AFTER the marker, so a backup that fails cannot make the chain look
        # unfinished and re-run the whole week on the next heartbeat.
        await asyncio.to_thread(
            backup_database, settings.db_path, settings.db_path.parent / "backups", today=today
        )
        logger.info("weekly chain %s complete: %s", run_id, result.completed)
    else:
        run = await chain_run_today(db, today)
        resumed = "Resumed today's run. " if resume else ""
        await send(
            f"🚨 weekly chain ABORTED at step '{result.failed_step}': {result.error}\n\n"
            f"{resumed}Completed before it: {', '.join(result.completed) or 'nothing'}.\n"
            "The results of the steps that ran are kept. " + _what_happens_next(run)
        )
        if result.failed_step == "uc8" and run is not None and run.worker_gave_up:
            await run_weekly_chain(runtime, today=today, resume=run)
    return result


async def chain_if_due(runtime: AgentRuntime, *, now: datetime | None = None) -> ChainResult | None:
    """DUE-ON-START: run the chain iff its last success predates the most recent
    anchor, Sunday 08:00 (chain.py `is_chain_due`). `None` when it is not due.

    The naive-vs-aware comparison is settled HERE: the marker is written in UTC
    and `is_chain_due` compares against a local Sunday 08:00, so `now` must be
    local wall-clock and the marker is converted to it. Europe/Zurich lives at
    the presentation edge (CLAUDE.md), and "the most recent Sunday 08:00" is a
    statement about the owner's calendar, not about UTC — `settings.tz`'s
    calendar specifically, see `agent_now`."""
    now = now or agent_now(runtime.settings)
    last = await last_chain_success(runtime.db)
    if not is_chain_due(last.astimezone(now.tzinfo) if last else None, now, hour=CHAIN_START_HOUR):
        return None
    today = now.date()
    run = await chain_run_today(runtime.db, today)
    if run is None:
        logger.info("weekly chain is DUE (last success: %s)", last)
    elif run.worker_gave_up and "digest" not in run.completed:
        logger.info("weekly chain is DUE: sending the digest without the Worker's cycle")
    elif run.exhausted_step is not None:
        logger.info(
            "weekly chain is DUE, not retried today: %s has used its attempts", run.exhausted_step
        )
        return None
    else:
        logger.info(
            "weekly chain is DUE, resuming run %s after %d steps", run.run_id, len(run.completed)
        )
    return await run_weekly_chain(runtime, today=today, resume=run)
