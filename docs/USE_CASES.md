# USE_CASES.md — Investment Agent MVP

See REVISION_NOTES.md for V1 scope and core concepts.

> **ADR-017 (2026-12-13): the defender role and the Dalio bridge are retired.**
> Where this file speaks of a defender, a challenger, switch or reallocation
> proposals, their gates, the 0.4/0.6 blend, `replay.py` or `replay_report`, it
> describes what existed before that date. The ranking has no defender; a
> snapshot flags `breaches_drawdown_rule`; a proposal names its `book_id`; the
> engine every rotating book is priced on is `mechanical/book_nav.py`. The
> schema (`db/schema.py`) is the authority.


> **ADR-007 (accepted 2026-07-20) — see `docs/V1_STRATEGY.md`.** For the adopted
> market-signal monthly stack, UC7 (portfolio ranking) becomes a MONITORING view, not
> the decision, and UC8's switch-gates + `0.4·scenario + 0.6·favors`
> reallocation blend are superseded by `regime → book + trend overlay`,
> run MONTHLY through the SAME binding-cap gates. The UC7/UC8 descriptions below
> remain accurate for the RETAINED BRIDGE (kept as fallback + benchmark until
> forward paper-mode earns the switch); the binding caps and Writeback
> gate-enforcement they describe are unchanged and still bind the new path.

The agent is a black box. These are the observable processes. The agent runs
autonomously. User receives notifications and can amend via UC9.

See IMPROVEMENTS.md for deferred UCs (UC10 monthly scorecard).

---

## Flow Overview

```
One-time (manual)
  UC0  Seed                 → SeedEvent
  —    Shadow replay        → ReplayEvent + replay_report (Phase 9 —
                              meta-backtest of the mechanical pipeline;
                              gates go-live, re-runnable after threshold
                              changes)

Event-driven — no nightly cron (the Mac sleeps at night)
  inbox watcher: deposit + 5-min quiet → ingestion batch → curation
  curator (LLM, only on new Documents) → Telegram candidates;
  backup after every weekly chain and every ingestion batch

Weekly (SUNDAY 08:00 when running — Monday until 2026-08-12, + DUE-ON-START at launch/wake — one
sequential chain: each step starts only after the previous one succeeds;
on failure the chain aborts, emits an ErrorEvent and sends a Telegram
alert. A retry the same day resumes at the step that failed, under the same
run id, and inside UC8 at the first answer not yet journalled. A step that
calls a model stops after 3 failures in a run. When that step is UC8, the
digest still goes out, with "Worker analysis missing" in place of the
reading, and the chain stays due. A retry on a later day, or
a chain the owner asks for, is a new run from the top. Times in ../CLAUDE.md are indicative.)
  UC1  Market Feed (CATCH-UP) → MarketData TS for all days since last
                              run + regime detector step (new prints) + NAV
                              catch-up + expiry sweep (also runs on-demand
                              as the prelude to an ad-hoc UC9 UC8 re-run)
  —    MARKET-SIGNAL DECISION → MarketSignalDecisionEvent, and a
                              Proposal(proposal_type='market-signal') on the
                              ~3 months a year the book moves (08:02,
                              market_signal_cycle.py). ADR-007's LIVE
                              allocation path. Runs every week and refreshes
                              the stack NAV each time, but the DECISION is
                              MONTHLY — a no-op unless the month's anchor date
                              is new. Journalled whether or not money moves.
                              PART OF THE REFRESH BLOCK, beside UC1 and not
                              after UC7 (moved 2026-08-30): it and the AAAF-R
                              refresh below are the PRODUCERS of the three
                              `TIME_VARYING_PORTFOLIOS` NAV series that UC1
                              skips, and running them after UC6/UC7 had those
                              three ranked on a NAV up to nine days older than
                              every static portfolio's.
  —    AAAF-R NAV refresh   → aaaf-r-USD's weekly walk (08:03,
                              mechanical/momentum_minvar.py). A benchmark, no
                              decision and no gate; same category and same
                              reason for its position as the step above.
  —    Benchmark valuations → benchmark_valuation + the derived signals
                              (08:04, backtests.materialize_benchmark_valuation
                              — the seed's step 10b, run weekly since
                              2026-10-04). Closes the refresh block: the series
                              an invariant's effect and condition are read on.
  UC2  (absorbed — see tombstone below)
  UC3  Event Watch          → Document(kind=event) deposits (pinned
                              official sources, LLM triage + enrichment)
  —    World events         → Document(kind=event) deposits from Wikipedia's
                              Current events portal, one triage per day
                              (08:06, watch/world_events.py, 2026-11-08)
  UC4  Knowledge Curation   → KnowledgeEvent
  UC5  Knowledge Storage    → DB updated (transverse mechanism, see below)
  UC6  Portfolio Valuation  → ValuationEvent
  UC7  Portfolio Ranking    → RankingEvent + portfolio_weekly_snapshot
  —    Outcome evaluation   → OutcomeEvent (kind: proposal | calibration |
                              probation — mechanical/outcomes.py; see
                              ARCHITECTURE "Unified improvement cycle")
  —    Signal attribution   → SignalAttributionEvent (08:54,
                              mechanical/attribution.py). What the signal layer
                              earned against its control arm, and where the
                              stack stands on the whole enabled board. The
                              ADOPTED strategy is `source='corpus'`, which
                              `strategy_probation_check` never judges, so this
                              is its only measurement. Reports; decides nothing.
  UC8  Cognitive cycle      → WorkerReadingEvent + knowledge commit.
                              NO Proposal vertex and no gate since ADR-012:
                              the Worker READS the 08:02 decision and nuances
                              it in `market_signal_assessment`, and emits no
                              allocation of any kind. It may not re-pick the
                              book, and that now holds by construction rather
                              than through ADR-011's gate 0.
  —    Weekly digest        → Telegram, local outbox, AND a Gmail draft
                              (09:30 — renders the market-signal decision from
                              its journal, plus UC7/UC8 output; always sent on
                              all three, the Gmail one additional and
                              best-effort — ADR-015)

On demand
  UC9  Chatbot              → UserDecisionEvent → may re-trigger UC8
                              (max 1 ad-hoc re-run per day)
```

---

## EventLog (append-only audit vertex — see DATA_MODELS.md)

Every UC that commits a vertex or edge appends to `EventLog` FIRST.
**Every EventLog append must precede the corresponding vertex/edge commit.**
Exemption: pure TS writes (UC1 market feed, weekly NAV catch-up and
scenario-probability appends) —
they create no vertex/edge, so no ordering constraint applies.
The catch-up regime detector emits `RegimeEvent` (only when the regime or
its tags change) and the inbox watcher's ingestion emits `IngestionEvent`
(one per processed batch).
UC8 reads EventLog weekly to assemble its inputs.

---

## UC0 — Seed
**Trigger:** one-shot CLI `uv run python -m investment.seed`.
**LLM:** none.
**Idempotent:** UPSERT on every vertex; safe to re-run.

**What it does:**

```
1.  Reference-table bootstrap (see DATA_MODELS.md):
    - user_profile (currency, BINDING drawdown rule, BINDING concentration cap)
    - allowed_tickers (ETFs + FRED macro series + composites, with
      source and transform columns — TIP, TLT, GLD, DJP, SPY, IEF,
      CHFUSD=X, ^IRX, ^VIX, CPIAUCSL, T10Y2Y, UNRATE, INDPRO,
      GROWTH_COMPOSITE, GLOBAL_LIQUIDITY, ...)
    - system_thresholds (regime thresholds, calmar window 756d,
      vector similarity 0.35, proposal gates for
      switch AND reallocation, proposal_expiry_days, ...)
    - invariant_author_config (dalio/marks/corpus-other/system
      floors and initial weight bands — keyed by `author` field on Invariant)

2.  Framework vertices:
    - '4seasons' enabled=true (the only active framework in V1)
    - 'permanent' + 'liquidity-cycle' enabled=false (metadata-only, seeded
      so I-1 can flip them on later — TASKS.md seed)

3.  RegimeType vertices (5), seeded once and never mutated:
    - rising-growth-falling-inflation
    - rising-growth-rising-inflation
    - falling-growth-rising-inflation  (aliases: ['stagflation'])
    - falling-growth-falling-inflation
    - uncertain
    Concrete Regime instances are created dynamically by `detect_regime()`
    (id convention `<regimeType.alias>-<start_date>`, e.g.
    `stagflation-2026-05-01`).
    Tags reserved on instances: 'deflation', 'market-stress', and exactly one
                   of the four liquidity states — 'liquidity-supportive',
                   'liquidity-fading', 'liquidity-repairing',
                   'liquidity-restrictive' (DATA_MODELS 'The four states')

4.  Invariant vertices (status='proposed' at creation, seed minimum,
    hand-written — guaranteed baseline even when step 6b is skipped;
    created BEFORE the corpus steps so SUPPORTS/BACKED_BY targets exist).
    They are matured over 35y at step 11b and become 'integrated' ONLY if
    time-validated (N_min/θ, not refuted) — belief does not grant
    integration, history does (ADR-006):
    - inflation-persistence-tips     (dalio, weight 0.85, floor 0.05)
    - falling-growth-duration         (dalio, weight 0.80, floor 0.05)
    - rising-growth-equities          (dalio, weight 0.80, floor 0.05)
    - liquidity-tightening-risk       (marks, weight 0.75, floor 0.05)
    - liquidity-easing-risk           (marks, weight 0.75, floor 0.05)
    - diversification-drawdown        (dalio, weight 0.70, floor 0.05)

5.  Strategy vertices (4), enabled=true:
    - four-seasons-rp, permanent-browne, barbell-taleb, momentum-macro
    - Conditions include ≥1 dimension orthogonal to regime thresholds,
      and every referenced indicator is computable from MarketData/Regime
    - BACKED_BY edges to relevant invariants

6.  Corpus seed (optional, if PDFs are in ~/data/investment/sources/corpus):
    - Calls the SAME `CorpusIngester` used by the inbox watcher
      (single pipeline: parse + chunk + embed → Document + Passage vertices)
    - SUPPORTS edges built from passage-invariant matches above similarity
      floor (invariants exist — step 4 — so the matrix is non-empty)

6b. Initial curation pass (DEFAULT when a corpus is present; skip with
    `--no-curate` — the ONLY LLM step in UC0):
    - Runs the SAME curator as weekly UC4 (Task 5.3) over the whole
      corpus ingested in step 6, in batches of passages
    - Extracted invariant candidates are proposed with
      **author = Document.author tier** ('dalio' → starting band 0.80-0.90,
      'marks' → 0.35, other → null/0.20) — NOT 'system'; 'system' is
      reserved for market-pattern discoveries (backtests, rankings)
    - Each candidate → BACKED_BY/SUPPORTS edges → mature_invariant() over
      35y → status='integrated' if time-validated (N_min/θ, not refuted),
      else stays 'proposed' (candidate). 100 % mechanical — no user gate
      (ADR-006).
    - This is how a deposited book yields matured invariants at install time
      instead of waiting for weekly UC4 cycles

7.  Scenario vertices (3 per Strategy = 12 total), bull/base/bear with
    initial probabilities summing to 100
    + HAS_SCENARIO edges

8.  Portfolio vertices (6-10), exactly one defender=true:
    - 4s-balanced-defender              (defender=true)
    - 4s-stagflation-defensive
    - 4s-rising-growth-equities
    - 4s-falling-growth-defensive
    - permanent-balanced
    - barbell-defensive
    - momentum-macro-rotation
    All seed allocations comply with the BINDING user caps
    (max_single_asset_pct 40, max_drawdown_pct -15); per-portfolio rules
    may only be stricter.
    + HOLDS edges (primary=true to main strategy)
    + DESIGNED_FOR edges to RegimeType (nullable for framework-neutral portfolios)

9.  MarketData TS backfill:
    - 35y history for macro/FRED series (→1991); ETFs from inception, spliced
      with HISTORY_PROXIES back to ~1991 for the tradable/benchmark layer
      (proxies span to 1968-86 → margin; commodity TR source the verify-gate)
      (SPY 1993, GLD/TLT/TIP 2002-04, DJP 2006, EEM 2003, ...)
    - As-known-at-ts (ADR-003): first-release ALFRED vintages for revised
      series, every macro observation indexed at its publication date
    - Computed columns: level, speed (1st derivative), acceleration (2nd),
      per-series transforms per DATA_MODELS.md "MarketData semantics"
    - GROWTH_COMPOSITE and GLOBAL_LIQUIDITY composites computed and stored

10. Historical Regime materialization (NEW — prerequisite for backtests):
    - Run the regime detector over the FULL macro backfill (35y → 1991,
      captures the 1994 bond crash + 2000 dot-com; liquidity only from ~2002)
    - Create one Regime vertex per detected historical episode
      (is_current=false, end_date set)
    - Set is_current=true on the final (ongoing) instance

10b. Benchmark valuation materialization (prerequisite for invariant
    maturation — "define and value the benchmarks before valuing invariants"):
    - asset_class rows: group the reference universe into the 5 coarse classes
      via the pinned BENCHMARK_CLASSES mapping (TASKS seed) over
      allowed_tickers.asset_class (equities / bonds / inflation-protected /
      gold-commodities / cash); per (class, period) compute return +
      sortino_rolling + max_drawdown + volatility from constituent prices,
      SPLICED with HISTORY_PROXIES before ETF inception → tradable history to
      ~1991 (equity/bond/gold/cash proxies to 1968-86, margin; commodity TR
      source is the verify-gate — TIPS floor 2000, not in the AW benchmark)
    - strategy rows: per Strategy's prescribed allocation (synthetic NAV),
      same metrics per period, same proxy splice
    - Write benchmark_valuation rows — this IS what effect.method reads
      (cross_class → asset_class rows, cross_strategy → strategy rows)
    - Also materialize DERIVED signals used by conditions (real_rate =
      irx − inflation, composites) into the MarketData TS

11. Initial Backtests:
    - For each (Strategy, RegimeType) cell where historical coverage ≥
      min_backtest_periods regime instances
    - Backtest vertex with USD sharpe_rolling, sortino_rolling, calmar_rolling
    - TESTED_IN + IN_REGIME (→ historical Regime instance) edges
    - FAVORS edges from RegimeType to Strategy with strategy-level rolling
      indicators (synthetic backtest of prescribed allocation, aggregated
      across all historical instances — n_periods now meaningful thanks to
      the 35y backfill)
11b. Invariant birth maturation:
    - Call mature_invariant() (ARCHITECTURE "Birth maturation") on EVERY
      seed invariant — the SAME factored, source-blind mechanism later
      applied to every post-launch birth. Seed invariants are just the
      first batch; there is no special seed maturation path.
    - Confronts over the FULL available history (from ~1991 where the signals
      exist; per-signal floors liquidity 2002 / TIPS 2000) — so the system
      GOES LIVE with all seed+corpus knowledge already matured over 1991-present,
      not cold. All CONDITION-moments where i.condition held (regime is
      one signal among many; frequency emergent), evaluating i.effect by its
      METHOD, reading benchmark_valuation from step 10b (cross_class → asset-
      class rows, cross_strategy → strategy rows). The invariant-specific
      comparison is recomputed on the fly — nothing per-moment stored; only
      invariant_confrontations + weights persist. Seeds confirmation_count /
      infirmation_count → market_score from day zero; verdict per N_min (3) /
      θ (0.60).
    - Prerequisite: the signals i.condition references + the benchmarks
      i.effect.method reads must be persisted — steps 10 (regime instances),
      10b (benchmark valuations) + the market TS — before this runs.

11c. Scenario probability warm-start (35y calibration — the un-matured piece
    the invariants already have; ARCHITECTURE "Unified improvement cycle"):
    - For each Scenario (bull/base/bear × strategy), run the SAME calibration
      scoring used weekly (dominant-scenario vs realized) over the FULL 35y
      history → the historical BASE-RATE frequency of each scenario's realized
      outcome, regime-conditioned where applicable.
    - Set the seed ScenarioProbability from these base rates (not hand-set) —
      so the reallocation blend's `0.4 × active-scenario` leg is HISTORICALLY
      GROUNDED at go-live, matched to the 35y-matured FAVORS/invariants, not
      cold. The weekly job then adjusts forward from these priors.
    - Same PIT/floor rules as maturation (from ~1991 where signals exist).

12. PortfolioNAV TS synthetic backfill:
    - NAV per DATA_MODELS.md calculation conventions (constant weights,
      monthly rebalancing, cash accruing at ^IRX), from the date all
      constituents exist
    - daily_return, sharpe_rolling, sortino_rolling, calmar_rolling,
      drawdown, vs_benchmark

13. First portfolio_weekly_snapshot:
    - Rank all enabled Portfolios including the defender
    - market_context filled from current regime + global liquidity state
    - gap_to_defender computed for each non-defender entry
    - recommendation = 'maintain' on day zero

14. SeedEvent → EventLog with full inventory (EXPLICIT EXEMPTION from the
    append-before-commit rule: UC0 is the bootstrap — the SeedEvent is a
    CLOSING summary, appended after the commits it inventories):
    payload = {
      frameworks, regimes (incl. historical count), invariants, strategies,
      scenarios, portfolios, market_data_rows, backtests, snapshot_date,
      schema_version
    }
```

**Done when:** Worker can run its first weekly cycle (catch-up→UC8) without missing
data, and the digest renders a non-empty defender row.

**User action:** None after running the command.

---

## UC1 — Market Feed
**Trigger:** Sunday chain 08:00 (catch-up of all days since last run) —
also invoked on-demand as the prelude to an ad-hoc UC9 UC8 re-run.
**What it does:** Fetches prices from Yahoo Finance and macro series from FRED.
Applies per-series transforms (DATA_MODELS.md "MarketData semantics") and
computes `level`, `speed`, `acceleration` for each series. Appends to
MarketData TS. Includes ^IRX (3M T-Bill risk-free rate), the
`GROWTH_COMPOSITE` and the `GLOBAL_LIQUIDITY` composites.
**Output:** → MarketData TS — the durable `market_data` table in SQLite
(35y history; what the regime detector, NAV, Planner baseline, Worker
`market_fetch` and the Phase 9 replay all read). No EventLog row: EventLog
is the audit journal for entity/relation commits, not the storage — the TS
row itself is the durable record, so auditing it would duplicate the table.
**User action:** None.

---

## UC2 — Market Valuation (ABSORBED — no separate step, no MarketEvent)

Everything UC2 once snapshotted is computed and audited elsewhere:
- **current regime** → catch-up detector (Regime `is_current` + RegimeEvent);
- **portfolio valuations** → NAV catch-up + UC6 (ValuationEvent) + UC7;
- **macro indicators** (level/speed/acceleration) → catch-up fetch →
  MarketData TS, read directly by the Planner baseline;
- **weekly audit copy of the market context** →
  `portfolio_weekly_snapshot.market_context` (written by UC7).
A separate MarketEvent was a duplicate that nothing consumed.

---

## UC3 — Event Watch (qualitative Tier-1 events, trusted sources only)

**Trigger:** Weekly chain (Sunday, after the catch-up, before UC4).
**What it does:** NOT a feed vacuum — a narrow watch over a few PINNED
official sources (static `EVENT_SOURCES` constant in code: Fed press
releases / FOMC statements, ECB press, BoJ press — the SNB until
2026-11-08; changing sources = edit
the constant — complexify to runtime config only if a real need appears):

1. Fetch new items since last run (dedupe by URL against existing Document source_paths) — mechanical.
2. **Bounded fetch** of each new item's official page, restricted to the
   EVENT_SOURCES domains (`watch/article_text.py`: HTML main region, or the
   PDF the page links on the same domain) — the feeds carry little more than
   a headline. A page that cannot be fetched leaves the item un-judged and
   retried the next week.
3. **LLM triage** on that text (curator, `skill-triage-events`): MAJOR event
   (nomination, doctrine shift, emergency action) vs routine — routine is
   discarded, its reasoning journalled. Major events → **Document(kind=event)**:
   summary, entities, and **enrichment** (e.g. Fed chair replaced → profile
   and likely intent of the successor) written only from the page's text and
   what the model actually knows. Nothing is asked of the owner (owner,
   2026-10-18 — the `needs-user-input` flag it replaces reached no one and
   kept 11 of the first 23 major items, the September Fed and ECB hikes
   among them, out of the corpus).
4. Ingested SYNCHRONOUSLY via the same `CorpusIngester` (no watcher
   round-trip — UC4's sweep, minutes later, must see the events) →
   Passages + embeddings → Worker context and citable in
   `Evaluation.events`.

**World events (2026-11-08, `watch/world_events.py`), the step right after.**
The central banks were the only events the Worker read, so a change of US
Congress and the Iran war reached it only as an ECB "energy shock". Each day
of the same window not read yet is fetched from Wikipedia's "Current events"
portal (MediaWiki API, one page per day, a contact User-Agent per Wikimedia's
robot policy), parsed into items, and triaged in ONE call per day
(`skill-triage-world-events`): the few items that move rates, inflation,
growth, credit, energy or the dollar become Document(kind=event) in the same
format, listed to the Worker as WORLD EVENTS beside the central banks'. A day
is journalled once read (`WorldEventsDayEvent`); a day whose page failed, or
parsed into no item, is read again next run; a rate limit ends the run.

The user note channel (one-line Telegram messages → `kind=note`) remains
as a complement. Quantitative shocks stay mechanical (VIX/liquidity tags).
General auto-watch (broad RSS, YouTube/X) stays deferred — I-9/I-26.
**Output:** inbox deposits → Document(kind=event) (audited by
IngestionEvent).
**User action:** None.

---

## UC4 — Knowledge Curation
**Triggers (same curator, three callers):**
1. **Event-driven:** ~5 minutes after a deposit (watcher quiet period),
   whenever the ingestion batch created ≥1 new Document, the curation
   curator processes it immediately — a deposited book yields its invariant
   candidates within minutes, not the next Sunday. Knowledge extraction
   only — never decisions.
2. **Weekly cron (Sunday, after UC3):** sweep over anything not yet curated
   + re-curation opportunities on existing invariants.
3. **UC0 seed batch** (step 6b, default): initial pass over the whole corpus.

**What it does:** Processes Documents/Passages ingested since the last run.
Raw inbox parsing (parse + chunk + embed → Document/Passage vertices +
similarity-based SUPPORTS edges) is done by the watcher batch with no LLM;
the
curator is the LLM step that turns new passages into invariant
updates and candidates (CurationResult — see TASKS.md Task 5.3).

**Curation (autonomous):** updating confirmation counts, enriching
description/example, adding SUPPORTS edges, recalculating `weight_effective`
on existing integrated Invariants.

**Innovation (also autonomous — no user gate, ADR-006; after the mechanical
dedup gate — see TASKS.md Phase 6):** creating a new Invariant, a new or
revised Strategy (`type=new_strategy` / `strategy_revision`,
`enabled=false` — auto-enabled after mechanical probation; lifecycle in
ARCHITECTURE.md "System Evolution"), or proposing a new metric (schema
self-extension is V2 — IMPROVEMENTS I-27). A new Invariant is born
`status=proposed`, matured over 35y, and reaches `status=integrated`
mechanically iff time-validated (N_min/θ, not refuted) — the digest reports
it, never asks. New invariants extracted from corpus documents carry
`author = Document.author` tier (dalio → starting band 0.80-0.90, etc.;
the floor is 0.05 for every tier since 2026-09-21 — notoriety sets where a
claim starts, not where it stops);
`author='system'` is reserved for market-pattern discoveries. `source` is
always the real free-text provenance (document+page, backtest run).

**Output:** KnowledgeEvent → EventLog.
**User action:** none — the invariant/strategy lifecycle is fully mechanical.

---

## UC5 — Knowledge Storage
**Not a use case in the weekly sequence** — a transverse mechanism invoked by
any UC that has data to persist. Planner Post decides what to persist;
Writeback executes.
**Order:** EventLog append → graph vertex → edges → FTS → vector → documents.
**Output:** DB updated.
**User action:** None.

---

## UC6 — Portfolio Valuation
**Trigger:** Weekly cron (Sunday, before Worker).
**What it does:** Calculates USD `sharpe_rolling`, `sortino_rolling`,
`calmar_rolling`, `max_drawdown`, `volatility`, plus cumulative
`return_3m / 6m / 1y / 3y / 5y` for all enabled portfolios, including the
defender. Risk-free rate = 3M T-Bill. Rolling indicator window = 36M.
Updates each `Portfolio` vertex. (PortfolioNAV TS is written by the weekly
08:00 catch-up job only — UC6 reads it, it does not append.)
**Output:** ValuationEvent → EventLog.

```json
{
  "portfolios": [
    {
      "id": "4s-stagflation-defensive",
      "defender": false,
      "allocation": {"TIP": 30, "GLD": 25, "DJP": 15, "SPY": 10, "TLT": 10, "cash": 10},
      "sharpe_rolling": 0.71, "sortino_rolling": 1.18, "calmar_rolling": 1.9,
      "max_drawdown": -0.062, "volatility": 0.084,
      "return_3m": 0.038, "return_6m": 0.072, "return_1y": 0.143,
      "return_3y": 0.321, "return_5y": 0.486
    }
  ]
}
```

It is the **portfolio** that is valued, not the strategy. Strategies are
contextualized via FAVORS edges (updated weekly), not directly valued.

---

## UC7 — Portfolio Ranking

> **RETAINED BRIDGE (ADR-007) — this is a MONITORING view, not the decision.**
> The ranking no longer selects what is held; the market-signal monthly decision
> does (08:02, `market_signal_cycle.py`). UC7 still runs weekly, still ranks
> every enabled portfolio including the stack, and is what the benchmark and the
> digest read. The ranking RULE and the binding caps below are unchanged and
> still bind.

**Trigger:** Weekly cron (Sunday, after UC6).
**What it does:** Ranks all `Portfolio(enabled=true)`, including the live
defender. The current regime does not filter the ranking universe — it is
context. Every ranked portfolio includes its concrete allocation.
**Output:** RankingEvent → EventLog + one row per portfolio in
`portfolio_weekly_snapshot`.

```json
{
  "market_context": {
    "framework": "4seasons",
    "regime": "falling-growth-rising-inflation",
    "aliases": ["stagflation"],
    "confidence": 72,
    "global_liquidity": "tightening",
    "derivatives": {"inflation_speed": "+", "growth_acceleration": "-"}
  },
  "ranking": [
    {
      "rank": 1,
      "portfolio_id": "4s-stagflation-defensive",
      "defender": false,
      "allocation": {"TIP": 30, "GLD": 25, "DJP": 15, "SPY": 10, "TLT": 10, "cash": 10},
      "sharpe_rolling": 0.71, "sortino_rolling": 1.18,
      "calmar_rolling": 1.90, "max_drawdown": -0.062
    }
  ]
}
```

---

## UC8 — Proposal Detection

> **HISTORY BELOW THIS LINE (ADR-007, then ADR-012).** Neither (A) nor (B)
> runs any more. ADR-007 retired the ranked defender/challenger duel, so no
> cycle emits a SWITCH; ADR-012 then deleted the cognitive REALLOCATION whole —
> `WorkerResult.reallocation_proposed`, `ReallocationProposal`,
> `dispose_reallocation` with its gate 0, gates 1-6 and the cooldown pre-gate,
> and (2026-08-14) gate 6's cited-invariant eligibility with the citation
> apparatus in the Worker's context. ADR-011's gate 0 needed no repeal: with no
> cognitive allocation expressible, the property it enforced holds by
> construction.
>
> **What UC8 IS today:** Planner Pre → Worker → Planner Post → knowledge commit.
> The Worker's contribution is a READING (`market_signal_assessment`, journalled
> and rendered in the digest), evaluations, scenario adjustments, and a rule
> challenge routed through `innovations_proposed` where ADR-006 measures it.
>
> **What survives of the mechanics below, and where:** the 0.4/0.6 blend and the
> merit gates live on in `gates.blend_allocation` / `gates.reallocation_gates` /
> `gates.switch_gates`, called by the retained bridge's REPLAY only
> (`replay.py`) — mechanically, with no LLM inside either policy. So the rules
> below still describe running code; they no longer describe anything the Worker
> does. Read them as the bridge's specification, not as UC8's behaviour.

**Trigger:** Weekly Worker cycle (Sunday 09:00).
**Principle: the Worker proposes, Writeback disposes.** All gates are
deterministic and run mechanically in Writeback; the Worker contributes
judgment (reasoning, qualitative trigger interpretation, Evaluations,
innovations) and, until ADR-012, reallocation proposals. V1 never auto-applies.

**A — Switch proposal (mechanical gates, Writeback):**
1. challenger outranks the defender in `portfolio_weekly_snapshot`;
2. `sortino_rolling` gap ≥ `proposal_sortino_gap_min` (system_thresholds, 0.02);
3. challenger `calmar_rolling` ≥ 1.5 (absolute Calmar threshold — compared to
   the threshold, not to the defender's Calmar);
4. binding concentration constraints pass (user caps; per-portfolio caps if
   stricter);
5. meaningful allocation change vs the defender: at least one asset differs
   by ≥ `proposal_min_allocation_change_pts` (5.0 percent points).
Pre-gate (anti-repetition): a challenger rejected by the user within the
last `proposal_cooldown_weeks` (4) is skipped, unless the regime type has
changed since the rejection.
**ADR-006 amendment (M8):** user rejections no longer exist, so this trigger
can never fire as written. The pre-gate is re-keyed onto a recently COMMITTED
proposal and moved to the path that exists (UC8-B, `writeback.cooldown_pre_gate`,
`failed_gate='cooldown_repeat_proposal'`): a reallocation is refused when a
proposal for the same defender inside the window proposed a NEAR-IDENTICAL
allocation — no asset differing by `proposal_min_allocation_change_pts`, the same
test gate 3 applies to the current book, so no new knob. The escape clause is
kept verbatim: a changed regime type lifts the cooldown. Rationale: the harm is
one bet entering the outcome ledger many times (UC9 may re-run UC8 once a day),
and a blunter "any proposal within 4 weeks" would block the first genuinely new
tilt after new information.
A challenger may pass with a worse Calmar or drawdown than the defender as
long as it stays above the absolute Calmar threshold — the digest must then
flag the weaker downside profile (see EXAMPLE.md Step 8B).
The Worker annotates the mechanical outcome with `reasoning` (invariants,
regime context, liquidity state) — it does not decide the gate.

**B — Reallocation proposal (Worker-proposed, Writeback-validated):**
The Worker may propose adjusting the DEFENDER's own allocation via
`WorkerResult.reallocation_proposed` (see DATA_MODELS.md), built from the
delta blend `0.4 × scenario_delta + 0.6 × favors_delta` (tactical scenario
target vs structural FAVORS anchor), citing supporting invariants.
Writeback validates mechanically:
0. **(ADR-011) the target is not a mechanically-allocated portfolio.** Refused
   as `mechanical_allocation` when the defender is in
   `TIME_VARYING_PORTFOLIOS` — the market-signal stack's allocation is produced
   by `market_signal_cycle.py` and is SOVEREIGN; the Worker reads it and may
   not re-pick its book or move its weights. Runs FIRST, before every gate
   below, because it is about jurisdiction rather than merit: such a proposal
   must be refused for that reason, not for whichever cap it also breached.
   Disagreement with the RULE (not with the month) goes through
   `innovations_proposed` / `strategy_revision`, where ADR-006's maturation
   measures it. The retained bridge's defender stays cognitive by design.

   Then a **well-formedness PRECONDITION** (`gates.allocation_well_formed` on
   the target, `gates.weights_well_formed` on the incumbent) — unnumbered on
   purpose: "gate 0" is ADR-011's above, and this is not a merit test but an
   assertion that both arguments are books at all. Every weight must be FINITE
   and ≥ 0, and the target non-empty (an empty INCUMBENT is legal — it is the
   market-signal stack's opening entry). It exists because gates 1-5 are all
   comparisons and every comparison against NaN is False, so a NaN weight
   passed all five and a short leg was arithmetically invisible to them
   (`{SPY:40, TLT:40, IEF:30, GLD:-10}` sums to 100 and breaches no cap, yet
   V1 is long-only). Guarding only the target was not enough: gates 3 and 4
   measure the target AGAINST the incumbent, so a NaN in the held book blinded
   them identically — found by the `hypothesis` property test, not by review.
   Separate names (`allocation_well_formed` / `current_allocation_well_formed`)
   because they are separate defects: a bad LLM answer vs bad held state. The
   same precondition guards the market-signal disposition, where a malformed
   held book would otherwise make a real rotation emit no proposal at all.
   `worker/result.py` re-checks it as a pydantic validator so the Worker is
   RETRIED with the reason rather than losing the cycle to a silent refusal.
1. `proposed_allocation` sums to 100 (±0.1);
2. binding concentration caps pass on the proposed allocation;
3. max per-asset change ≥ `proposal_min_allocation_change_pts` (5.0);
4. turnover `Σ|delta|/2` ≤ `proposal_max_turnover_pct` (30.0);
5. every proposed ticker is in `allowed_tickers` (active, non-macro)
   — **EVALUATED before gates 1-4** (owner decision 2026-08-06). Only the
   first refusal is reported, so evaluation order decides which reason the
   digest shows, and a book naming an instrument that does not exist was being
   refused as `max_turnover_pct`, sending the owner after the wrong problem.
   The numbering above is the SPEC's; the evaluation order is `gates.py`'s
   `_inadmissible` (is this a proposal at all?) then `_without_merit` (is it
   any good?), and a check belongs to the first exactly when it is answerable
   WITHOUT the user's caps or thresholds — which is why gate 5 sits there and
   why the split cannot quietly rot. Gate name and numbering unchanged, and no
   proposal changes verdict: only which of several true reasons is named. Same
   principle as ADR-011's gate 0, jurisdiction before merit;
6. every cited invariant (`supporting_invariants`) is `status='integrated'`
   with `weight_effective` ≥ `proposal_invariant_weight_min` (0.10), AND is
   not measurably refuted: if it has ≥ `invariant_refuted_min_confrontations`
   (4) confrontations and `market_score` < `invariant_refuted_score` (0.35),
   it is ineligible REGARDLESS of its authority floor — the floor protects
   authority against forgetting, never against measured refutation. AND its
   `condition` is ACTIVE now (or 'always') — a veridical-but-dormant invariant
   does not justify acting on TODAY's market (the active/veridical split:
   integration = veridical, this clause = active).
On pass: Proposal vertex (`proposal_type='reallocation'`,
`recommendation='paper-test'`), rendered in the digest with old vs new
allocation and the Worker's argued reasoning.

Inputs:
```
MarketData TS + Regime → current regime & liquidity (direct reads)
KnowledgeEvent    → invariant changes
ValuationEvent    → portfolio metrics
RankingEvent      → defender rank and challenger gap
UserDecisionEvent → user amendments
```

If a Proposal is warranted (either kind):
- EventLog append (ProposalEvent) → `Proposal` vertex
  (`recommendation` = 'paper-test' or 'monitor') → snapshot
  `recommendation` upgraded → Telegram digest payload.
- No automatic allocation change in V1.

If not warranted:
- Snapshot recommendation stays 'maintain'; no Proposal vertex created.

**C — Outcome measurement (mechanical — closes the loop):**
Every Proposal is measured at `proposal_outcome_weeks` (12) by
`evaluate_proposals()` (weekly 08:52): synthetic NAV of the proposed
allocation vs the incumbent defender allocation since `Proposal.date`, net
of costs → `outcome.verdict` 'won'/'lost' (it confronts no invariant since
2026-10-04 — ARCHITECTURE "FROM PROPOSALS"). Accepted paper-tests are tracked weekly from
`paper_started`. The digest scoreboard renders cumulative hit-rate —
the live continuation of the Phase 9 replay metric. Full spec in
ARCHITECTURE "Unified improvement cycle".

**Output:** ProposalEvent → EventLog + Proposal vertex, or nothing.

---

## UC9 — User interfaces (Telegram bot + `invest` CLI + local dashboard)
**Trigger:** User action on any of the three fronts — Telegram message,
`invest` CLI command, dashboard click (http://127.0.0.1:8765). All fronts
dispatch to ONE command layer (`ops/commands.py`, TASKS Phase 6ter):
action → UserDecisionEvent → Writeback — same gates, same audit trail.
Reads are direct on SQLite (WAL); the dashboard adds a read-only SQL
console and semantic search; full command list in TASKS Task 6ter.2.
**LLM policy:** UC9 uses the Worker model (Sonnet) with the same 3 bridged
read-only tools (`db_query`, `market_fetch`, `portfolio_check`) and the same
Worker system prompt plus a chat skill. It never writes directly — decisions
go through Planner Post → Writeback like any UC (UC5 path). This is
user-initiated, so it does not violate the "weekly = sole scheduled decision
cycle" rule; it may trigger at most **one ad-hoc UC8 re-run per day** —
which always starts with the UC1 catch-up prelude (fetch + regime + NAV,
mechanical, seconds) so the Worker never reasons on stale market data —
while the RANKING context stays the latest weekly snapshot (no mid-week
snapshot rewrite). `/status`
mid-week offers `/refresh` (same prelude, no UC8).
**What it does:** Conversational interface. Any decision stored via UC5.
Rule changes ("reduce max drawdown") update `user_profile` (binding rules);
strategy toggles update `Strategy.enabled`. Can trigger a new UC8 cycle if
the decision impacts the current state.

```
Examples:
  "Does your TIPS thesis hold if the Fed pivots in Q3?"
  "Reduce max drawdown to -10% from now"        → user_profile.max_drawdown_pct
  "Disable momentum-macro strategy"             → Strategy.enabled=false
  "How has the defender ranked over the last 8 weeks?"
```

**There are NO proposal buttons, on any front** — this paragraph specified
[ACCEPT PAPER-TEST]/[REJECT] callbacks until ADR-006 removed the
user-validation gate, and the amendment at the top of UC8 has said so since
M8 while this text kept describing them. A proposal that passes its gates IS
the paper-test: `writeback._insert_market_signal_proposal` sets
`paper_started` for that reason, `Proposal.user_response` and
`rejection_reason` are columns nothing writes, and `proposal_expiry_days`
retired with them (`mechanical/catchup.py`). Innovations (new
invariants/strategies) never had a button either — they integrate
mechanically and are only reported (ADR-006).

What the owner still decides, and it is the whole list: the drawdown rule,
the concentration cap, and whether a strategy is enabled. Those are
preferences, not theses; the agent adjudicates theses and never these
(`ops/commands.py`).

**Output:** UserDecisionEvent → EventLog.
**User action:** This IS the user action UC.

---

## Summary Table

| #  | UC                  | Trigger             | Output                                | Frequency        |
|----|---------------------|---------------------|---------------------------------------|------------------|
| 0  | Seed                | Manual CLI          | SeedEvent + full DB bootstrap         | Once at install  |
| 1  | Market Feed         | Sunday catch-up + on-demand | MarketData TS                         | Weekly           |
| 2  | (absorbed)          | —                   | catch-up + snapshot.market_context    | —                |
| 3  | Event Watch         | Weekly chain        | Document(kind=event) via ingester     | Weekly           |
| 4  | Knowledge Curation  | Weekly cron         | KnowledgeEvent                        | Weekly           |
| 5  | Knowledge Storage   | Any event with data | —                                     | Event-driven     |
| 6  | Portfolio Valuation | Weekly cron         | ValuationEvent                        | Weekly           |
| 7  | Portfolio Ranking   | Weekly cron         | RankingEvent + snapshot               | Weekly           |
| 8  | Cognitive cycle     | Weekly Worker cycle | WorkerReadingEvent + knowledge commit (no Proposal since ADR-012) | Weekly |
| 8b | Market-signal decision | Monthly anchor date | MarketSignalDecisionEvent + Proposal | Monthly |
| 9  | User interfaces     | Telegram / CLI / dashboard | UserDecisionEvent (one command layer) | On demand |

---

## What the Agent Never Does Without User Awareness

The V1 boundary is **real-world execution**, not a knowledge-validation gate
(ADR-006). The agent's internal cognition is fully autonomous; the weekly
digest provides awareness by REPORTING what changed — it never asks.

- **Execute an allocation change** in V1. V1 only ranks, digests, and proposes
  paper-mode switches and reallocations via Proposal vertices — application to
  the real portfolio is always the owner's manual act. THIS is the human
  boundary.
- **Change the owner's rules** (drawdown limit, concentration limit, strategy
  enabled) without UC9 — those are user preferences, never agent-overridden.
- Persist a **schema extension** (V2 — IMPROVEMENTS I-27).

(Creating AND mechanically integrating invariants/strategies is now
autonomous — matured over 35y, reported in the digest, no approval flow.)
