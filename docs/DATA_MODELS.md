# DATA_MODELS.md — Investment Agent MVP

See REVISION_NOTES.md for V1 scope, core concepts, and ranking rule.

> **ADR-017 (2026-12-13): the defender role and the Dalio bridge are retired.**
> Where this file speaks of a defender, a challenger, switch or reallocation
> proposals, their gates, the 0.4/0.6 blend, `replay.py` or `replay_report`, it
> describes what existed before that date. The ranking has no defender; a
> snapshot flags `breaches_drawdown_rule`; a proposal names its `book_id`; the
> engine every rotating book is priced on is `mechanical/book_nav.py`. The
> schema (`db/schema.py`) is the authority.


## Persistence principle

SQLite, single file (`~/data/investment/investment.db`), stdlib `sqlite3` —
see DECISIONS.md ADR-004. `journal_mode=WAL`, `synchronous=NORMAL`,
`foreign_keys=ON`, ONE connection. The agent is the sole writer — all calls
serialized via one asyncio executor path, writes **always inside explicit
transactions**. Binary sources (PDF, Kindle CSV) on filesystem, referenced
via `Document.source_path`.

**Conceptual → physical mapping (ADR-004):** the model below remains a
conceptual graph — entities ("vertices") and typed relations ("edges") —
because that is the right vocabulary for the domain. Physically, every entity is a SQLite **table**; a 1:N relation is a FK
column on the child, a M:N relation an association table
(`from_id, to_id, <properties>`) — every relation in this system is a
1-hop FK either way. Types: STRING→TEXT, FLOAT→REAL, MAP→TEXT (JSON1),
DATE/DATETIME→TEXT ISO-8601, FLOAT[dim]→BLOB (float32, 384 dims — see
TASKS Phase 1bis). Table names are
snake_case (`RegimeType` → `regime_type`).

**Mandatory rule:** any vertex with empty `trace` is rejected with `ValueError`.
Exemptions (`TRACE_EXEMPT = {"Passage", "RegimeType", "EventLog"}`):
Passage inherits provenance from its parent Document; RegimeType is static
seed data whose narrative lives in `description`; EventLog's payload IS the
trace.

**EventLog ordering rule:** every EventLog append must precede the
corresponding entity/relation commit. Pure TS writes (MarketData,
PortfolioNAV catch-up, ScenarioProbability weekly appends) are exempt — they commit no
vertex/edge.

**Units convention:**
- Performance indicator fields (`max_drawdown`, `drawdown`, `volatility`,
  `daily_return`, `return_*`, `total_return`, `vs_benchmark`, and their
  `*_delta` gap counterparts) are **decimal fractions**: `-0.062` = -6.2%.
- Fields suffixed `_pct` or `_rule`, plus `fx_usd_exposure` and `confidence`,
  are **percent points** on a 0–100 scale (`max_drawdown_rule: -15.0` = -15%).
- `allocation` MAPs are percent weights summing to 100.
- Percent formatting happens only at the Telegram display layer.

See IMPROVEMENTS.md for deferred schema elements (Benchmark, Hypothesis,
per-invariant floor override).

---

## Graph Schema — VERTEX types (13 in V1 — V2 adds Adaptation)

### Framework
*Lens used to interpret markets and design/refine strategies and portfolios.*

```
Framework {
  id          : STRING   PRIMARY KEY  -- '4seasons' | 'permanent' | 'liquidity-cycle'
  name        : STRING
  description : STRING
  enabled     : BOOLEAN
  accuracy    : FLOAT    -- updated as predictions confirmed (V2 driver)
  trace       : STRING   -- MANDATORY
  created_at  : DATETIME
}
```

Only `4seasons` enabled in V1. Other frameworks may be seeded as metadata
(`enabled=false`) for future use (see IMPROVEMENTS I-1).

---

### RegimeType
*Static definition of a possible regime within a framework. Seeded once; never mutated
by the agent. The FAVORS and DESIGNED_FOR edges live here, not on Regime instances,
because they represent multi-period aggregated knowledge about the type.
No `trace` (TRACE_EXEMPT) — the narrative lives in `description`.*

```
RegimeType {
  id           : STRING  PRIMARY KEY  -- 'falling-growth-rising-inflation' |
                                      --  'rising-growth-falling-inflation'  |
                                      --  'rising-growth-rising-inflation'   |
                                      --  'falling-growth-falling-inflation' |
                                      --  'uncertain'
  name         : STRING               -- human-readable label
  aliases      : STRING[]             -- ex: ['stagflation']
  framework_id : STRING               -- '4seasons' in V1
  description  : STRING               -- carries the regime narrative
  created_at   : DATETIME
}
```

5 RegimeTypes seeded for the `4seasons` framework. Deflation is never a RegimeType,
only a dynamic tag on Regime instances (when CPI YoY < 0).

---

### Regime
*A concrete occurrence of a RegimeType, bounded in time. Created/updated by the
regime detector's step() — one step per new monthly print, ONE code path,
four callers: UC0 35y materialization and the Phase 9 replay iterate it
over the archive; the Monday catch-up and the on-demand UC9 prelude call
it on the new prints since the last run. IN_REGIME edges point here.*

```
Regime {
  id              : STRING  PRIMARY KEY   -- ex: 'stagflation-2026-05-01'
                                          --   convention: <regimeType.alias>-<start_date>
  regime_type_id  : STRING                -- FK → RegimeType.id
  tags            : STRING[]              -- dynamic instance tags:
                                          --   'deflation' when CPI YoY < 0
                                          --   one of the four liquidity states
  start_date      : DATE
  end_date        : DATE                  -- null if currently active
  confidence      : FLOAT                 -- 0-100 (formula in ARCHITECTURE)
  is_current      : BOOLEAN               -- exactly one true at a time per framework
  events          : STRING[]              -- summarised numeric observations that
                                          --   triggered the regime (CPI level/speed/accel,
                                          --   growth composite ditto, liquidity ditto)
  trace           : STRING  -- MANDATORY
  created_at      : DATETIME
  updated_at      : DATETIME              -- a.k.a. as_of
}
```

Deflation is never a RegimeType, only a tag on Regime instances.
The static definition (name, aliases, framework_id) lives on RegimeType.

---

### Invariant
*Universal principle. The PRINCIPLE is invariant. The CONFIDENCE evolves.*

```
Invariant {
  id            : STRING  PRIMARY KEY
  title         : STRING
  description   : STRING            -- full statement (replaces former content+description)
  example       : STRING
  source        : STRING            -- free-text: real provenance (document+page, backtest,
                                    --   observation date), NOT an enum of provenance types
  author        : STRING            -- authority tier driving floor: 'dalio' | 'marks' |
                                    --   'system' (agent-discovery) | null
  status        : STRING            -- 'proposed' (INSUFFICIENT EVIDENCE — the
                                    --   only meaning; empties as N grows) |
                                    --   'integrated' (time-validated: N_min AND
                                    --   score ≥ θ AND the 0.50 null yields
                                    --   evidence this good ≤ 5% of the time —
                                    --   effect size AND evidence; not refuted) |
                                    --   'rejected' (refuted: score < 0.35 at
                                    --   N ≥ 4 — OR inadequate: a true rate of θ
                                    --   yields evidence this bad ≤ 5% of the
                                    --   time, i.e. demonstrably cannot reach the
                                    --   bar; ADR-006 M5/M5-bis amendments).
                                    --   Mechanical — no 'validated' human step
                                    --   (ADR-006). Two statuses outside the
                                    --   verdict: 'reference' (no condition, no
                                    --   effect: never measured) and 'literature'
                                    --   (a long-horizon idea two authors state,
                                    --   admitted automatically — ADR-006
                                    --   amendment 2026-11-15/17). The schema
                                    --   comment in db/schema.py is the authority.
  factored_into : STRING | null     -- FACTORED_INTO (below): the statement of
                                    --   its idea this note was factored into.
  tags          : STRING[]          -- THEMATIC / retrieval only (NOT the
                                    --   confrontation driver — that is `condition`).
                                    --   Namespaced where applicable: 'asset:GLD',
                                    --   'asset-class:fixed-income',
                                    --   'indicator:max_drawdown', 'phase:accumulation',
                                    --   'regime:<regime_type_id>';
                                    --   free thematic tags otherwise: 'economy',
                                    --   'rates', 'forex', 'credit', 'liquidity',
                                    --   'geopolitics', … (retrieval/curation)
  embedding     : FLOAT[384]        -- embedded text = title + "\n" + description
                                    --   (sentence-transformers, in-process,
                                    --    model pinned in .env); RE-ENCODED
                                    --   whenever title/description change

  condition     : JSON             -- WHEN the invariant is ACTIVE. Predicate[]
                                   --   ANDed over REGISTRY signals; empty ⇒ 'always'.
                                   --   Predicate = {signal, feature, op, value};
                                   --   signal ∈ collected MarketData series +
                                   --   DERIVED composites (real_rate = irx−inflation,
                                   --   GROWTH_COMPOSITE, GLOBAL_LIQUIDITY) + 'regime';
                                   --   feature ∈ level|speed|acceleration|type.
                                   --   Curator expresses the FUNDAMENTAL driver, not
                                   --   a surface correlate (e.g. real_rate<0, not
                                   --   regime=stagflation, for gold).
                                   --   Machine-readable so "is it active now?" is
                                   --   answerable and mature_invariant() can find
                                   --   its historical moments. Empty condition +
                                   --   no effect ⇒ reference knowledge.
  effect        : JSON             -- WHAT must hold when active — the VALUATION
                                   --   METHOD (drives veracity):
                                   --   {handle, metric, method, direction}
                                   --   handle ∈ asset:<t>|asset-class:<c>|strategy:<id>
                                   --     (INDEPENDENT of BACKED_BY);
                                   --   method ∈ cross_class|cross_strategy|absolute
                                   --     (cross_* read the MEDIAN of the OTHER
                                   --      benchmark_valuation rows; absolute vs 0);
                                   --   direction ∈ outperform|underperform.
                                   --   See ARCHITECTURE "Birth maturation".

  weight_initial   : FLOAT
  floor_weight     : FLOAT
  weight_effective : FLOAT  -- = max((weight_initial × 4 + confirmations) / (4 + N),
                            --        floor_weight), N = confirmations + infirmations.
                            --   weight_initial is a PRIOR worth 4 confrontations
                            --   (owner, 2026-10-03): unmeasured, the weight is
                            --   weight_initial; measured, it converges on the
                            --   record, above or below where it started.
                            --   TIMELESS: no date enters it (owner, 2026-10-03).
                            --   Whether the condition holds today is
                            --   applicability, not weight.

  confirmation_count : INT
  infirmation_count  : INT
  market_score       : FLOAT  -- confirmations / (confirmations + infirmations).
                              --   A confirmation is BASELINE-RELATIVE (the effect
                              --   beat what the handle does with the condition
                              --   IGNORED — ARCHITECTURE "Invariant confrontation
                              --   rule"), so this reads as a SKILL frequency, not
                              --   an absolute hit rate (which would just restate
                              --   the handle's base rate: ~0.70 for equities on the
                              --   risk premium alone). Its null is NEAR 0.50 and
                              --   measured per protocol (next field), not assumed.
                              --   Exception: an 'always' condition is scored
                              --   absolutely (it makes no conditional claim).
  null_confirmation_rate : FLOAT?  -- what a condition that knows nothing scores
                              --   on this invariant's protocol: confirmations
                              --   among the decided outcomes when EVERY date is
                              --   a moment. Written by the sweep; the verdict's
                              --   bars are computed against it (ARCHITECTURE
                              --   "TIME-VALIDATION VERDICT"). NULL until swept
                              --   and on an unconditional claim, where
                              --   invariant_null_score (0.50) applies.

  trace           : STRING  -- MANDATORY
  created_at      : DATETIME
  validated_at    : DATETIME  -- TIME-validation timestamp (mechanical: when it
                              --   first met N_min/θ, not refuted) — not a user
                              --   click; null while still a candidate (ADR-006)
  updated_at      : DATETIME  -- last confrontation
}
```

An Invariant with an **empty `condition` / no `effect`** (equivalently no
BACKED_BY edge) is **reference knowledge**: never confronted (market_score
stays 1.0) and carrying NO weight (`weight_effective` NULL, owner 2026-10-04:
a weight on what is not measured is not a measurement — retrieval places a
note by relevance, after the measured invariants); it informs Worker reasoning without
backing a strategy — intended, not an accident. A weighted (maturable)
invariant MUST carry a machine-readable `condition` + `effect` over known
signals; an observation not reducible to that is a ponctual fact, not an
invariant. **A ponctual fact is NOT a new entity**: a quantitative one is a
TS-derived confrontation moment (already an `invariant_confrontations` row —
that row IS its link to the invariant it confirms/refutes); a narrative one is
an event Document/Passage that may `SUPPORTS` the invariant it illustrates.
Invariants extracted from UC3 events or user notes carry `author=null` → the
'other corpus' tier.

The **author** tier sets the STARTING band of `weight_initial`, persisted at
creation: `dalio` 0.80-0.90, `marks` 0.75-0.85, `author=null` (other corpus)
0.40-0.70, `system` (agent-discovery) 0.15-0.25. The floor is 0.05 for every
tier (2026-09-21) — a visibility floor, not a reputation.

---

### Strategy
*Investment thesis or concept.*

```
Strategy {
  id             : STRING  PRIMARY KEY  -- seeded: 'four-seasons-rp' |
                                        --   'permanent-browne' | 'barbell-taleb' |
                                        --   'momentum-macro'.
                                        -- Regime-specific strategies follow
                                        --   <regimeType.alias>-<name>-<vN>
                                        --   (ex: 'stagflation-custom-v2').
                                        -- Strategy ids NEVER collide with
                                        --   Framework ids.
  title          : STRING
  description    : STRING               -- one-paragraph rationale of the thesis
  regime_type_id : STRING               -- FK → RegimeType.id; null for framework-neutral
  framework_id   : STRING               -- lens under which the strategy is evaluated
                                        --   in V1 ('4seasons'), not its origin
  conviction     : FLOAT                -- 0-100; the seed's starting value. No
                                       --   longer moved by evaluations (owner,
                                       --   2026-11-19: a reading is applied nowhere)
  enabled        : BOOLEAN              -- false = excluded from ranking and Worker context
  conditions     : STRING               -- must include ≥1 dimension orthogonal to regime;
                                        --   every referenced indicator must be computable
                                        --   from MarketData TS or Regime fields
  source         : STRING               -- 'corpus' | 'agent-discovery' (free text accepted)
  status         : STRING               -- 'proposed' | 'active' (auto-enabled
                                        --   after mechanical probation) | 'closed'.
                                        --   No 'validated' human step (ADR-006).
  date_opened    : DATE
  date_revised   : DATE
  trace          : STRING  -- MANDATORY
  created_at     : DATETIME
  updated_at     : DATETIME
}
```

Benchmarking is a Portfolio concern, not a Strategy one.

Agent-discovered strategies enter via
`ImprovementProposal(type=new_strategy)` as `status='proposed'`,
`enabled=false`; they enter a mechanical probation window
(`strategy_probation_weeks`, 12) and **auto-enable** if it passes — no user
gate (ADR-006) — creating their 3 Scenario vertices and BACKED_BY edges in
one transaction. Full lifecycle in ARCHITECTURE.md "System Evolution".
Revisions (`type=strategy_revision`, spec + `supersedes`) close the old
version (`status='closed'`, `enabled=false`, `date_revised` set) and open
`-v(N+1)`; the owner may still repoint HOLDS edges (UC9) as a preference
override. Every activated strategy (new or revision) runs its probation
measured mechanically — see ARCHITECTURE "Unified improvement cycle".

---

### Scenario
*Probabilities of bull/base/bear must always sum to 100 per Strategy.
HAS_SCENARIO is a 1:N relation → physically `scenario.strategy_id`
(mapping rule above).*

```
Scenario {
  id                : STRING  PRIMARY KEY
  name              : STRING  -- 'bull' | 'base' | 'bear'
  probability       : FLOAT   -- 0-100 (history in scenario_probability;
                              --   week-over-week shift computed on read)
  triggers          : STRING[]
  target_allocation : MAP     -- target allocation if this scenario realizes
  currency          : STRING  -- 'USD'
  trace             : STRING  -- MANDATORY
  updated_at        : DATETIME
}
```

---

### Evaluation

```
Evaluation {
  id               : STRING  PRIMARY KEY
  date             : DATE
  verdict          : STRING  -- 'confirms' | 'weakens' | 'invalidates' | 'neutral'
  conviction_delta : FLOAT
  events           : STRING[] -- triggering observations, same convention as
                              --   Regime.events (ex: "CPI level 3.1 (speed +0.30)")
                              --   — an array, not edges: MarketData is a TS,
                              --   not a vertex, so it cannot be an edge source
  reasoning        : STRING
  trace            : STRING  -- MANDATORY
  created_at       : DATETIME
}
```

---

### Backtest

```
Backtest {
  id              : STRING  PRIMARY KEY
  period          : STRING  -- ex: "2021-2022"
  date_start      : DATE
  date_end        : DATE
  sharpe_rolling  : FLOAT   -- USD, computed over the backtest period
                            --   (may be shorter than 36M — field name kept
                            --    uniform for query symmetry), rf = ^IRX
  sortino_rolling : FLOAT
  calmar_rolling  : FLOAT   -- annualized return / |max_drawdown| over the period
  max_drawdown    : FLOAT
  total_return    : FLOAT
  currency        : STRING  -- 'USD'
  trace           : STRING  -- MANDATORY
  created_at      : DATETIME
}
```

Every Backtest row is **mechanical by construction** — the Worker proposes
strategies and invariants but never computes numbers (non-negotiable rule);
a proposed strategy gets its backtests from the mechanical pipeline at the
next cycle, so results stay reproducible by the replay. Hence no
`source`/`status` columns.

---

### Proposal
*V1 paper-mode recommendation. Persisted per cycle when a gate is met.
Three kinds (`proposal_type`):*
- ***switch*** *— replace the defender with a challenger portfolio (retained
  Dalio bridge; no live cycle emits one since ADR-007).*
- ***reallocation*** *— adjust the defender's own allocation, Worker-proposed,
  Writeback-validated (retained bridge).*
- ***market-signal*** *— ADR-007's ADOPTED live allocation, emitted MONTHLY by
  `market_signal_cycle.py`. Mechanical, not Worker-proposed. `defender_id` is
  the book Portfolio now in force; `challenger_id`, `defender_rank`,
  `challenger_rank` and `gap` are NULL (ADR-008 — it has a signal state and a
  book, not a rank and a duel); `proposed_allocation` is the POST-overlay
  effective target. `market_context` carries the full decision record — both
  signals with their trailing medians and the date each became knowable
  (ADR-003), the hysteresis position, the sleeves below their moving average, and
  `held_allocation`, the post-overlay book actually held coming in. That last
  field is load-bearing, not informational: it is what
  `outcomes.evaluate_proposals` scores the +12w verdict against, because no
  weekly snapshot carries a post-overlay allocation. **Readers must branch on
  `proposal_type` before trusting the rank/gap columns.***

```
Proposal {
  id                  : STRING  PRIMARY KEY
  date                : DATE
  proposal_type       : STRING  -- 'switch' | 'reallocation' | 'market-signal'
  defender_id         : STRING  -- portfolio_id of current defender
  challenger_id       : STRING  -- portfolio_id of challenger (switch only; null
                                --   for reallocation)
  proposed_allocation : MAP     -- reallocation only: full target allocation for
                                --   the defender (percent weights, sum 100);
                                --   null for switch
  recommendation      : STRING  -- 'monitor' | 'paper-test'
                                --   ('maintain' never creates a Proposal vertex —
                                --    it exists only on snapshot rows)
  defender_rank       : INT
  challenger_rank     : INT     -- null for reallocation
  gap                 : MAP     -- {sharpe, sortino, calmar, max_drawdown,
                                --   allocation_diff}; for reallocation,
                                --   allocation_diff = proposed − current
  market_context      : MAP     -- {framework, regime, confidence, global_liquidity,
                                --   derivatives}
  reasoning           : STRING  -- Worker reasoning; for reallocation, must cite
                                --   the delta blend inputs (scenario target +
                                --   FAVORS anchor) and supporting invariants
  user_response       : STRING  -- DEAD since ADR-006 removed the user gate.
                                --   Nothing writes it; it kept the values
                                --   'pending'|'accepted'|'rejected'|'expired'
                                --   and the expiry sweep that set the last one.
                                --   Column retained, behaviour retired.
  rejection_reason    : STRING  -- DEAD with it (there is no [REJECT]). Still
                                --   READ by PlannerContext.recent_proposals,
                                --   where it can only ever be NULL.
  paper_started       : DATE    -- set by writeback when the proposal passes
                                --   every gate — that IS the paper-test
                                --   (ADR-006), no acceptance involved
  outcome             : MAP     -- {proposed_return, incumbent_return,
                                --   verdict: 'won'|'lost'|'pending'} — written
                                --   by evaluate_proposals() at
                                --   proposal_outcome_weeks (12)
                                --   (ARCHITECTURE "Unified improvement cycle")
  evaluated_at        : DATE    -- when outcome verdict was computed
  trace               : STRING  -- MANDATORY
  created_at          : DATETIME
}
```

Anti-repetition: Writeback refuses a new switch Proposal naming the same
challenger within `proposal_cooldown_weeks` (4) of a rejection, unless the
regime type changed in between.

No edge to Portfolio in V1 — `defender_id` and `challenger_id` as scalars. An
edge can be added in V2 when traversal becomes useful.

---

### Adaptation — V2 only (NOT created at UC0; documented here for V2)

Created together with the MODIFIES edge and the `adaptation_quality`
document type when V2 lands (`IF NOT EXISTS` makes the addition trivial).
V1 proposals live in `Proposal`.

```
Adaptation {
  id               : STRING  PRIMARY KEY
  date             : DATE
  delta            : MAP
  regime_id        : STRING
  drawdown_at_decision : FLOAT
  fx_usd_exposure  : FLOAT
  user_validated   : BOOLEAN
  auto_validated   : BOOLEAN -- V2 only
  learning_applied : BOOLEAN
  performance_1m   : FLOAT
  performance_3m   : FLOAT
  sharpe_delta     : FLOAT
  sortino_delta    : FLOAT
  reasoning        : STRING
  trace            : STRING  -- MANDATORY
  created_at       : DATETIME
}
```

---

### Portfolio
*Concrete ETF allocation. Ranking unit. `defender=true` marks the current defender.*

**Two exceptions to "a Portfolio is a fixed allocation", both ADR-009:**
- **`ms-stack`** is the market-signal stack as ONE continuous held series. Its
  `allocation` is not a target but a RECORD of the book currently in force,
  rewritten by `writeback.dispose_market_signal` whenever a decision commits;
  and its `portfolio_nav` is built by `replay.shadow_book_nav` from a
  change-point map, because `ratios.synthesize_nav`'s constant weights cannot
  express a rotating strategy. `db.seed_data.TIME_VARYING_PORTFOLIOS` names it,
  and both the seed's NAV loop and `replay._load_portfolios` read that set to
  exclude it from static-allocation handling.
- **`ms-growth-book` / `ms-inflation-book` / `ms-slowdown-book`** are
  `enabled=false`. They are the stack's COMPONENTS, not its competitors: each is
  held only when the signal selects it and never as written (the trend overlay
  rewrites it), so ranking one measures a portfolio nobody holds. Kept in the
  graph — their ids appear in committed EventLog payloads, and their NAV series
  stay useful for diagnostics.

```
Portfolio {
  id                   : STRING  PRIMARY KEY
  name                 : STRING  -- descriptive; never just "defender"
  framework_id         : STRING  -- references Framework vertex; ex: '4seasons'
  defender             : BOOLEAN -- true = current defender. Exactly one in V1.
  enabled              : BOOLEAN -- false = excluded from ranking
  currency             : STRING  -- USD end to end (owner, 2026-08-08): display,
                                 -- NAV and performance. Was CHF; the label
                                 -- contradicted every portfolio_nav row.
  benchmark            : STRING  -- benchmark ticker for this portfolio (Portfolio-level,
                                 --   not Strategy-level)
  allocation           : MAP     -- concrete ETF allocation, mandatory
  max_drawdown_rule    : FLOAT   -- may only be STRICTER than user_profile
                                 --   .max_drawdown_pct (binding rule)
  max_single_asset_pct : FLOAT   -- may only be STRICTER than user_profile
                                 --   .max_single_asset_pct (binding rule)
  phase                : STRING  -- 'accumulation'
  fx_usd_exposure      : FLOAT   -- informational

  -- Ranking indicators, calculated in USD, rolling 36M window
  sharpe_rolling       : FLOAT
  sortino_rolling      : FLOAT
  calmar_rolling       : FLOAT
  max_drawdown         : FLOAT
  volatility           : FLOAT

  -- Cumulative returns on calendar windows ending at updated_at
  return_3m            : FLOAT
  return_6m            : FLOAT
  return_1y            : FLOAT
  return_3y            : FLOAT
  return_5y            : FLOAT

  date_revised         : DATE
  trace                : STRING  -- MANDATORY
  updated_at           : DATETIME
}
```

The primary Strategy a Portfolio executes is reached via the `HOLDS` edge
(see edges). No scalar `strategy_id` on Portfolio (removed — was redundant
with the edge).

The Regime a Portfolio was designed for is reached via the `DESIGNED_FOR`
edge (nullable for framework-neutral portfolios). No scalar
`designed_regime_id` on Portfolio.

---

### Document

```
Document {
  id          : STRING  PRIMARY KEY
  title       : STRING
  author      : STRING
  kind        : STRING  -- 'book' | 'article' | 'note' (user one-liner) |
                        --   'event' (UC3 Event Watch — triaged + enriched)
  source_type : STRING  -- 'pdf' | 'kindle' | 'url' | 'text'
  source_path : STRING
  ingested_at : DATE
  chunk_count : INT
  trace       : STRING  -- MANDATORY
}
```

---

### Passage

```
Passage {
  id         : STRING  PRIMARY KEY
  content    : STRING
  page       : INT
  chunk_id   : STRING
  embedding  : FLOAT[384]
  created_at : DATETIME
  -- trace not required (TRACE_EXEMPT): inherits from parent Document
}
```

---

### EventLog
*Append-only audit spine (table `event_log`). No relations ever. No trace
(TRACE_EXEMPT) — the payload IS the trace. Indexed on (type) and
(event_date).*

```
EventLog {
  id         : STRING   PRIMARY KEY  -- app-generated MONOTONIC ULID
                                     --   (strictly increasing even within the
                                     --    same millisecond)
  ts         : DATETIME              -- wall-clock append time — INFORMATIONAL
  event_date : DATE                  -- DOMAIN date the event refers to
                                     --   (indexed — sortable/filterable
                                     --    independently of id and ts).
                                     --   = today for live events; = the
                                     --   historical date for backfilled or
                                     --   retrospective events (e.g. a seed
                                     --   backtest over 2021-2022 carries its
                                     --   period start)
  type       : STRING   -- SeedEvent |
                        --  KnowledgeEvent | ValuationEvent | RankingEvent |
                        --  ProposalEvent | InnovationEvent | UserDecisionEvent |
                        --  RegimeEvent (catch-up detector, on change only) |
                        --  IngestionEvent (inbox watcher, per batch) |
                        --  ErrorEvent (failed job in the weekly chain) |
                        --  EventTriageEvent (UC3, one per item judged and
                        --    DISCARDED as routine, with its reasoning — the
                        --    verdict that creates no Document; source_id =
                        --    the item URL, which is the dedupe key. Rows
                        --    before 2026-10-18 may carry needs_user_input:
                        --    a question, not a verdict, so not deduped) |
                        --  MarketSignalDriftEvent (the anti-drift verdict,
                        --    appended weekly whatever it says) |
                        --  ReplayEvent (Phase 9 shadow replay run) |
                        --  OutcomeEvent (weekly outcomes.py — payload.kind:
                        --    'proposal' | 'calibration' | 'probation') |
                        --  ConfrontationEvent | EvaluationEvent |
                        --  ScenarioEvent (the knowledge commit's three) |
                        --  MarketSignalDecisionEvent (ADR-007 — one per
                        --    monthly decision, moved or not) |
                        --  PlannerContextEvent (the Worker's INPUT, one per
                        --    UC8 cycle, appended BEFORE the Worker runs: the
                        --    exact context text, Call 1a's queries and zooms,
                        --    and Call 1b's selection beside the candidates
                        --    it was offered) |
                        --  WorkerReadingEvent (ADR-011 — the Worker's prose,
                        --    one per UC8 cycle, proposal or not; appended
                        --    BEFORE Planner Post, so it is an AUDIT of what
                        --    the Worker said and NOT proof the cycle
                        --    finished) |
                        --  CognitiveCycleCompletedEvent (the UC8 terminal
                        --    marker, appended after commit_knowledge
                        --    returned. `weekly.weekly_cycle_already_ran`
                        --    reads THIS to decide a retry may skip UC8 —
                        --    reading the WorkerReadingEvent instead made a
                        --    cycle that died mid-commit look done)
  source_uc  : STRING   -- 'UC0'..'UC9' | 'catch-up' | 'inbox-watcher' | 'system'
  source_id  : STRING   -- id of the entity or run that produced the event
  payload    : STRING   -- JSON (may reference older DOMAIN dates — that is
                        --   normal and does not affect ordering)
}
```

**Ordering semantics — three independent time axes:**
- `id` (monotonic ULID) = **append order, the canonical order** for replay,
  audit and the ordering invariant. The agent is the sole writer and all
  writes are serialized in one asyncio path, so append order is total.
- `ts` = wall-clock append time, informational only (can regress on NTP
  step-back without consequence).
- `event_date` = **domain time** ("when did it happen in the world") —
  indexed, so queries can sort/filter by business date independently of
  insertion order (e.g. `SELECT FROM EventLog WHERE event_date BETWEEN ...
  ORDER BY event_date` for a market-history view).

An event appended after another but carrying an older `event_date` is
therefore **normal** (backfills, retrospective jobs). The
append-before-commit invariant is causal and enforced by code sequence (the
append and its vertex/edge commit happen in the same serialized write path),
never by timestamp comparison.

---

## Graph Schema — RELATION types (11 conceptual in V1 — V2 adds MODIFIES)

**Physical mapping rule (composition):** the five 1:N relations below are
**compositions** — the child cannot exist without its parent (a Scenario
without its Strategy, a Passage without its Document…), so the relation is
constitutive of the child's identity: FK column **and relation properties
on the child row** (each child participates in exactly ONE instance of the
relation, so ownership is unambiguous; the spec still documents each
property under its relation). Only true M:N relations get an association
table (`from_id, to_id, properties`). Guiding principle: **complexify when
needed** — if a 1:N ever becomes M:N, creating the table then is a trivial
SQLite migration.

**1:N — FK columns on the child (6):**

```
Evaluation -[UPDATES]-> Strategy       → evaluation.strategy_id
  (conviction_delta and date already live on Evaluation itself)
Strategy -[HAS_SCENARIO]-> Scenario    → scenario.strategy_id
  (always 3 per active Strategy — bull/base/bear, probabilities sum 100)
Strategy -[TESTED_IN]-> Backtest       → backtest.strategy_id
  + backtest.is_primary : BOOLEAN
Backtest -[IN_REGIME]-> Regime         → backtest.regime_id
  + backtest.overlap_pct : FLOAT  -- percent points, 0-100
Document -[CONTAINS]-> Passage         → passage.document_id
  + passage.position : INT, passage.page : INT
Invariant -[FACTORED_INTO]-> Invariant → invariant.factored_into
  -- 2026-11-17 (writeback/literature.py): the same idea in several notes, or by
  -- several authors, is read once, through ONE statement. A note points to its
  -- statement; a statement merged into another points to that one.
```

**M:N — association tables (5):**

```
RegimeType -[FAVORS]-> Strategy
  -- Multi-period aggregated favorability across ALL historical Regime instances
  --   of this type. Updated after each weekly backtest cycle.
  sharpe_rolling  : FLOAT
  sortino_rolling : FLOAT
  calmar_rolling  : FLOAT
  max_drawdown    : FLOAT
  n_periods       : INT   -- total historical periods of this regime type
  last_updated    : DATE

Strategy -[BACKED_BY]-> Invariant
  strength : FLOAT
  added_at : DATE
  excerpt  : STRING  -- <100 chars

Portfolio -[HOLDS]-> Strategy
  primary : BOOLEAN  -- true for the main strategy a portfolio executes
  weight  : FLOAT
  since   : DATE

Portfolio -[DESIGNED_FOR]-> RegimeType
  -- Points to the type, not an instance; a portfolio may target several
  --   quadrants (see seed). Framework-neutral portfolios have no row.
  rationale : STRING

Passage -[SUPPORTS]-> Invariant
  strength : FLOAT
  excerpt  : STRING
  cited    : INT (0/1)
  -- TWO INDEPENDENT FACTS about one pair, and `cited` exists because they
  --   used to share one field (added 2026-09-20). A passage reaches an
  --   invariant two ways: the ingester's cosine scoring (`strength`,
  --   `excerpt`) and the curator having READ the claim from it (`cited`).
  --   A pair can be both, the primary key allows one row, and `create_edge`
  --   is INSERT OR REPLACE — so whichever was written last erased the other's
  --   meaning, and the only way to tell them apart was `excerpt IS NULL`, a
  --   consequence rather than a declaration.
  -- THAT IS WHY THE LOSS WAS INVISIBLE. `_replace_derived` deleted every edge
  --   of a re-ingested document and the loop rebuilt only the cosine ones, so
  --   the 2026-08-23 re-ingestion destroyed 13,411 citations and left ONE.
  --   Nothing in the schema claimed to be a citation, so nothing could notice
  --   they had gone. Rebuilt 2026-09-20 by batch segmentation on the
  --   `curated_passage.curated_at` boundaries (one KnowledgeEvent records the
  --   method); the ingester now clears only the cosine half and carries
  --   `cited` through a re-scoring.

# Proposal -[CITES]-> Invariant WAS HERE — the invariants a Worker reallocation
#   cited. No writer since ADR-012 (2026-08-14), no reader since 2026-10-04;
#   the table was dropped 2026-11-19 (db/schema.py DROPPED_TABLES).
```

**V2:** `Adaptation -[MODIFIES]-> Portfolio` (delta MAP, drawdown_before,
validated_at) — created with Adaptation when V2 lands.

---

## Time-Series types (3)

Plain SQLite tables, full daily granularity, composite PK on
(series id, ts). Ranges are read into pandas; ALL window math happens in
numpy — the engine only stores and serves rows.

```sql
CREATE TABLE IF NOT EXISTS market_data (
  ticker TEXT NOT NULL, asset_class TEXT NOT NULL, currency TEXT NOT NULL,
  ts TEXT NOT NULL,                -- as-known-at date (ADR-003)
  level REAL, speed REAL, acceleration REAL,
  PRIMARY KEY (ticker, ts));

CREATE TABLE IF NOT EXISTS scenario_probability (
  strategy_id TEXT NOT NULL, scenario TEXT NOT NULL, ts TEXT NOT NULL,
  probability REAL,
  PRIMARY KEY (strategy_id, scenario, ts));
-- Week-over-week shift = LAG on read; no stored derivative column.
-- Appended WEEKLY: 08:35 mechanical (numeric triggers) and possibly again
-- by Writeback after Worker adjustments — the POST-WORKER row is the
-- canonical weekly value; every read takes MAX(ts) within the week.

CREATE TABLE IF NOT EXISTS portfolio_nav (
  portfolio_id TEXT NOT NULL, currency TEXT NOT NULL, ts TEXT NOT NULL,
  nav REAL, daily_return REAL, sharpe_rolling REAL, sortino_rolling REAL,
  calmar_rolling REAL, drawdown REAL, vs_benchmark REAL,
  PRIMARY KEY (portfolio_id, ts));
```

**No downsampling policies** — the 756-trading-day rolling windows and the
35y Phase 9 replay require full daily granularity end to end; total volume
(~30 series × 35y daily) is trivial for the embedded engine.

`level` carries the canonical numeric reading (no separate close/volume
columns — volume is not used in any rule); the regime an observation belongs
to is reached via date lookup on Regime (start_date/end_date), never stored
per row.

The `level`/`speed`/`acceleration` columns are how the regime detector spots
early shifts: a value crossing a threshold *and* accelerating is a stronger
signal than the same level reached while decelerating.

### As-known-at-ts rule (ADR-003)

A MarketData row's `ts` is **the date the value became knowable**, and its
`level` is **the value as first known**: macro observations are indexed at
their publication date (ALFRED `realtime_start`; fallback `reference_date +
availability_lag_days`), and the 35y backfill stores ALFRED **first-release**
values for revised series (INDPRO first; CPIAUCSL, UNRATE second).
Composites and z-scores are computed from these as-known rows. The live
fetcher (Monday catch-up / on-demand) appends whatever is current at fetch
time — identical semantics; post-append revisions are ignored (the
`regime_confirm_prints` hysteresis absorbs
revision noise). This makes `materialize_history` and the Phase 9 replay
point-in-time by construction: they simply read `ts ≤ t`.

### MarketData semantics — what `level` contains per series

| ticker              | asset_class      | level =                                | speed / acceleration lookback |
|---------------------|------------------|----------------------------------------|-------------------------------|
| ETFs (TIP, TLT, …)  | per ticker       | adjusted close (USD)                   | `derivative_lookback_short` (30d) |
| ^IRX                | RISK_FREE        | annualized yield, percent points       | 30d                           |
| ^VIX                | VOLATILITY       | index close (sole VIX source)          | 30d                           |
| CHFUSD=X            | FX               | spot rate                              | 30d                           |
| CPIAUCSL            | MACRO            | **CPI YoY %** (computed from the index in derivatives.py) | 1 observation (monthly series): speed = Δ1m of YoY, accel = Δ of speed |
| T10Y2Y              | MACRO            | raw spread, percent points             | 30d                           |
| UNRATE              | MACRO            | raw rate, percent points               | 1 obs (monthly)               |
| INDPRO              | MACRO            | **YoY %** of the index                 | 1 obs (monthly)               |
| GROWTH_COMPOSITE    | MACRO            | composite index (see below)            | 1 obs (monthly)               |
| GLOBAL_LIQUIDITY    | GLOBAL_LIQUIDITY | composite index (see below)            | 7d (weekly components)        |
| TCMDODNS            | MACRO            | Z.1 domestic nonfinancial debt, millions USD | 1 obs (quarterly)       |
| GDP                 | MACRO            | GDP, billions USD SAAR                 | 1 obs (quarterly)             |
| TOTBKCR             | MACRO            | H.8 bank credit, billions USD          | 30d                           |
| DRSFRMACBS          | MACRO            | mortgage delinquency rate, percent points | 1 obs (quarterly)          |
| DEBT_TO_GDP         | MACRO            | composite, percent of GDP (see below)  | 1 obs (quarterly)             |
| CREDIT_GROWTH       | MACRO            | composite, YoY % of bank credit        | 30d                           |

A QUARTERLY series takes the 1-observation lookback for the same reason a
monthly one does: a 30-day window on a series that prints four times a year is
zero between prints. The set that carries this rule is
`derivatives.OBSERVATION_LOOKBACK_TICKERS` — named `MONTHLY_OBSERVATION_TICKERS`
until the debt leg arrived with a second cadence that needed it (2026-09-20).

### Composite series (computed in Python, stored as MarketData rows)

All four are DECLARED ONCE, in `market/composites.py` — ticker, asset class,
inputs and compute function — and built by one shared pair of functions that
both producers call (the UC0 seed and the weekly catch-up). Each producer keeps
only what genuinely differs: where the input series come from (memory at full
history for the seed, a read-back from SQLite for the catch-up), how far back
rows are kept, how the write is persisted, and how a missing input is reported.
Until 2026-09-21 each composite had a hand-written block in BOTH producers —
eight blocks that had to agree, and had already drifted. The FORMULAS stay in
the modules that own them (`growth.py`, `liquidity.py`, `debt.py`), each beside
the reasoning that justifies it.

**GROWTH_COMPOSITE** — the 4 Seasons growth axis (replaces ISM PMI, which has
no free perennial source — decision recorded in IMPROVEMENTS I-20):

```
z_indpro  = z-score of INDPRO YoY   over trailing 10y
z_unrate  = z-score of Δ3m(UNRATE)  over trailing 10y
raw       = (z_indpro − z_unrate) / 2        -- unemployment rising = growth falling
level     = 100 + 10 × raw                   -- >100 expansion, <100 contraction
```

**GLOBAL_LIQUIDITY** — composite of M2SL, WALCL, ECBASSETSW, JPNASSETS:

```
z_i    = z-score of component i (USD-converted) over trailing 5y
level  = 100 + 10 × mean(z_i)                -- the 5y norm is 100, not a level of liquidity
```

The index has no units of its own, so it is displayed restated as what it
measures: `level_in_sigma = (level − 100) / 10`, the mean component z-score.
95.8 is "the components average 0.42σ under their five-year norm". And it is a
PROXY — US M2 plus three central-bank balance sheets, no China, a money stock
mixed with balance sheets — named that way on every front.

**DEBT_TO_GDP** and **CREDIT_GROWTH** — the debt leg (`market/debt.py`, added
2026-09-20). They exist because a recall study of the corpus's largest book,
Dalio's *Big Debt Crises*, found the curator's reading COMPLETE and its yield
capped by the vocabulary instead: three of the eight reference notes one batch
produced were demoted with the same reason, "requires debt aggregates that do
not exist in the signal vocabulary". A book about debt cycles was being read by
an agent that measured no debt.

```
DEBT_TO_GDP   = 100 × (TCMDODNS ÷ 1000) / GDP      -- millions -> billions, then percent
CREDIT_GROWTH = 100 × (TOTBKCR / TOTBKCR[t−365d] − 1)
```

Observed 1991-2026: DEBT_TO_GDP runs 189.7 → 310.9 (the peak is 2020 Q2,
where GDP collapsed), which is where Dalio's "total debt-to-income around 300
percent of GDP at the top" is read; its `speed` is the quarter-on-quarter
change in points of GDP — median move 1.07 points — where "leveraging up 20 to
25 percent of GDP over three years" is read. CREDIT_GROWTH runs −5.5 → +12.4.

TWO DATING PATHS, deliberately. GDP is in `fetcher.REVISED_SERIES` (ALFRED
first release; its vintages start 1991-12-04, the whole window). TCMDODNS is
revised too but ALFRED holds only 57 vintages of it from 2010-06-10, so that
path would truncate 19 years — it is dated by `availability_lag_days` (165: a
quarterly observation is dated at the quarter's START and the Z.1 lands about
ten weeks after the quarter ENDS). Each leg is dated by when it became
KNOWABLE, as ADR-003 requires; they simply learn it by different means.

THE RATIO PRINTS ON THE NUMERATOR'S CALENDAR — one point per debt print,
against the GDP known then — and **not** on the union of the two. On the union
it sawtoothed by ±3 points, because each leg lifted its own side alone: a GDP
print pushed the ratio down, the next debt print pushed it back up, and `speed`
measured which leg had just published rather than whether debt was rising
against income. GDP for a quarter prints ~115 days after that quarter starts
and the debt figure ~165, so the debt print normally finds its own quarter's
GDP already waiting. When a release slips it does not — Q3 2025 GDP appeared
ten days AFTER that quarter's debt figure — so a GDP print more than
`debt.GDP_STALE_DAYS` (90) old is treated as a different quarter and the point
is skipped rather than guessed. Over 1991-2026 that rejects exactly one quarter
of 140.

CREDIT_GROWTH's year is a CALENDAR window, not `apply_transform`'s `yoy_pct`:
that transform is a 12-OBSERVATION shift, which is a year on a monthly series
and twelve weeks on this weekly one.

**The four states** (`market/liquidity.py`, `liquidity_state`) — THE one
definition, read by the Regime tag, the narrative event, the digest and the
dashboard. The composite has a STOCK (level vs its own 5y norm) and a MOVEMENT
(speed), the two are independent, and naming the state from either alone names
half of it:

| | `speed > 0` | `speed ≤ 0` |
|---|---|---|
| `level ≥ 100` | `liquidity-supportive` — abundant and improving | `liquidity-fading` — abundant but deteriorating |
| `level < 100` | `liquidity-repairing` — scarce but improving | `liquidity-restrictive` — scarce and deteriorating |

TOTAL by construction: every (level, speed) pair maps to exactly one state. The
two mixed states are the transitions, and they are the point — the earlier rule
tagged only the two where stock and flow agree, so an abundant composite that
was falling carried no tag at all while the narrative called it "tightening".
Boundaries: a level of exactly 100 sits on the abundant side (it is the norm,
not scarcity); a speed of exactly 0 counts as not improving (standing still is
not a tailwind).

Instances tagged BEFORE 2026-08-30 carry the retired two-value vocabulary
(`liquidity-tightening` / `liquidity-easing`) and are deliberately not migrated:
nothing queries a Regime by tag, and those instances were in fact labelled under
the old rule. The CURRENT instance heals itself — `regime.step` re-emits a
`RegimeUpdate` whenever the derived tags differ from the stored ones, which the
new vocabulary guarantees at the next monthly print.

**Role: context, never allocation.** The only invariant measuring this composite
(`inv-liquidity-tightening-risk`, `level < 100 AND speed < 0`) was REJECTED at
2/8 (docs/MILESTONES.md M5-bis). No book follows from the composite, and every
front says so on the line that shows it.

---

## Calculation conventions (pinned — implementations must match to the digit)

- **Calendar**: NYSE trading calendar. Annualization factor **252**.
  Scheduling timezone Europe/Zurich; TS timestamps are UTC dates.
- **Daily risk-free**: `rf_daily = (1 + IRX_level/100)^(1/252) − 1`
  (latest available ^IRX).
- **NAV synthesis** (seed backfill and daily update): constant target weights,
  **rebalanced monthly** on the first trading day of each month. The `cash`
  sleeve accrues daily at `rf_daily`. `NAV(t0) = 100`. Prices = MarketData
  `level` (adjusted close, USD).
- **daily_return**: `NAV(t)/NAV(t−1) − 1`.
- **Rolling window**: 756 trading days (36M) for all `*_rolling` indicators.
  If history < 756d, use all available history and flag
  `window_incomplete=true` in the snapshot trace. Sharpe, Sortino and Calmar
  are stored only from a portfolio's 63rd session of record
  (`ratios.MIN_ANNUALIZED_OBS`, owner 2026-12-06): before it they are NULL — a few days scaled to a year say nothing.
- **sharpe_rolling**: `mean(r − rf_daily) / std(r, ddof=1) × √252` over the window.
- **sortino_rolling**: `mean(r − rf_daily) / downside_dev × √252`, with
  `downside_dev = sqrt(mean(min(0, r − rf_daily)²))` (MAR = rf).
- **max_drawdown**: `min(NAV/cummax(NAV) − 1)` within the window (decimal fraction).
- **calmar_rolling**: `((NAV_end/NAV_start)^(252/window_days) − 1) / |max_drawdown|`.
- **volatility**: `std(r, ddof=1) × √252` over the window.
- **return_3m/6m/1y/3y/5y**: `NAV(t)/NAV(t − Nd) − 1` on calendar windows of
  91/182/365/1095/1826 days (nearest previous trading day).
- **Missing data**: forward-fill up to 5 trading days; longer gaps abort the
  affected computation and emit an ErrorEvent.

---

## Document types

Plain tables. Ids are generated in Python as ULIDs; structured values are
JSON columns (SQLite JSON1).

**Table criterion (guiding principle):** a table exists only for data that
**grows or changes at runtime** (confrontations, snapshots, calibration,
user-editable rules/thresholds). Bounded static config lives in code
constants (e.g. `EVENT_SOURCES`, `TRACE_EXEMPT`, `FORBIDDEN_SQL`) — promote
to a table only when it actually starts growing or needs runtime editing.

### Static

```sql
CREATE TABLE IF NOT EXISTS user_profile (...);
-- user_id STRING (PK, unique index), currency STRING, benchmark STRING,
-- max_drawdown_pct FLOAT (BINDING for defender role + proposal candidacy),
-- max_single_asset_pct FLOAT (BINDING),
-- phase STRING, horizon_years INTEGER, risk_tolerance STRING,
-- auto_validation_hours INTEGER (default 48 — V2 auto-validation timer),
-- telegram_chat_id STRING, created_at DATE, updated_at DATE

CREATE TABLE IF NOT EXISTS invariant_author_config (...);
-- author STRING (PK: 'dalio'|'marks'|'other'|'system'; 'other' is the sentinel
--   for Invariant.author = null), floor_weight FLOAT,
-- initial_weight_min FLOAT, initial_weight_max FLOAT, description STRING

CREATE TABLE IF NOT EXISTS allowed_tickers (...);
-- ticker STRING (PK), asset_class STRING, currency STRING,
-- source STRING ('yahoo'|'fred'|'composite'), transform STRING
--   ('none'|'yoy_pct'|'composite'),
-- availability_lag_days INTEGER (0 for market prices; publication lag for
--   monthly macro series — fallback dating when ALFRED realtime_start is
--   unavailable, see ADR-003),
-- description STRING, active BOOLEAN
-- Includes macro series and composites so market_fetch can expose them
--   to the Worker.

CREATE TABLE IF NOT EXISTS system_thresholds (...);
-- key STRING (PK), value FLOAT, description STRING, updated_at DATE
-- Seed includes regime thresholds, rolling window (756d),
-- vector similarity floor, proposal gate thresholds (switch AND reallocation),
-- proposal_expiry_days (seeded but UNWIRED — ADR-006, see mechanical/catchup.py),
-- invariant_checkpoint_spacing (10), invariant_checkpoint_last (320) and
--   invariant_time_validation_score (θ, 0.60) — the time-validation verdict,
--   judged at fixed checkpoints (ARCHITECTURE "Birth maturation"). NOT calibrated by the Phase 9 replay, despite the family
--   resemblance to the thresholds that are: Task 9.2's grid covers the
--   switch/ranking/blend/turnover knobs, and the mechanical replay is blind to
--   invariant weights anyway (switches gate on sortino/calmar; the realloc
--   blend is 0.4×scenario + 0.6×favors; invariants only filter Worker-CITED
--   reallocations, and the mechanical mode has no Worker). So θ/N_min have no
--   gradient to calibrate against there — they are owner-set, and the M8b
--   agentic replay is the first run where they bite (M5).
-- (See TASKS.md seed.)

CREATE TABLE IF NOT EXISTS detector_state (...);
-- Single row — persistent runtime state that must survive restarts (for
--   due-on-start). Holds the regime detector's hysteresis state AND the
--   weekly chain's last-success marker. candidate_type STRING,
--   consecutive_prints INTEGER, last_print_ts_growth TEXT,
--   last_print_ts_inflation TEXT,
--   last_chain_success TEXT (ISO-8601 — drives DUE-ON-START, a timestamp,
--     NOT a FLOAT config threshold, so it lives here and not in
--     system_thresholds), updated_at TEXT.
-- Runtime-changing state → table (criterion above).

```

Removed as redundant duplicates (single-engine rule — the graph vertex IS
the record): `invariant_weights` (all weight fields live on `Invariant`),
`regime_history` (all fields live on / are derivable from `Regime`
instances), `schema_extensions` (schema self-extension deferred to V2 —
IMPROVEMENTS I-27). (Per-period STRATEGY valuations are NOT redundant — they
live in `benchmark_valuation.strategy` as the `cross_strategy` benchmark;
`Backtest` is regime-type-aggregated, `FAVORS` too, so neither holds the
per-period series.)

### Analytical

```sql
CREATE TABLE IF NOT EXISTS invariant_confrontations (...);
-- id STRING (PK, ULID), invariant_id STRING, moment_context STRING,
--   -- moment_context: the regime type if the moment is regime-keyed, else a
--   --   compact descriptor of the condition that held (e.g. 'inflation:rising')
--   --   — a moment is any condition-occurrence, not only a regime
-- signal_date DATE, available_at DATE,
--   -- A PIECE OF EVIDENCE HAS TWO DATES (2026-10-04): the day the condition
--   --   held, and the day the outcome became KNOWABLE — signal + the
--   --   confrontation horizon for a backtest moment, the same day for an
--   --   evaluation, the verdict day for a proposal. ADR-003 applied to
--   --   evidence: the as-of replay bounds on available_at.
-- verdict STRING ('confirmed'|'refuted'|'neutral'|'no_data'), lift FLOAT,
--   -- lift: the handle's value beyond its baseline at a measured moment,
--   --   positive when in favour of the claim; NULL when nothing was measured
--   --   and on a reading. The verdict keeps the label; the lift is reported.
--   -- only confirmed/refuted count in N. 'neutral' = measured, inside the
--   --   margin; 'no_data' = not measurable. Stored so coverage is reportable.
-- source STRING ('backtest'|'forward'|'evaluation'|'adaptation' (V2)),
--   -- 'backtest' and 'forward' are the two MECHANICAL sources (the birth
--   --   sweep and its weekly continuation): unique per (invariant, source,
--   --   signal_date, definition), replaced together by a re-sweep, and the
--   --   ONLY sources an invariant's counts are taken from. 'evaluation' is
--   --   a Worker reading: recorded, never counted.
-- source_id STRING,
-- definition STRING
--   -- fingerprint of the (condition, effect) the row TESTED. An invariant's
--   --   counts are the confirmed/refuted rows of its CURRENT definition
--   --   (invariants.restate_invariant): a revised condition inherits nothing.

CREATE TABLE IF NOT EXISTS benchmark_valuation (...);
-- The pre-materialised BENCHMARK that effect.method reads at confrontation:
-- 'cross_class' → the asset-class rows; 'cross_strategy' → the strategy rows
-- (USE_CASES step 10b; "define and value the benchmarks before valuing
--  invariants"). Grows per period → a table (criterion).
-- The HANDLE's own metric is read here too, from the row matching its kind:
-- asset-class handle → its asset_class row; strategy handle → its strategy
-- row; asset handle → its asset row.
-- benchmark_kind STRING ('asset_class'|'strategy'|'asset'), benchmark_id STRING,
-- date DATE (unique index on (benchmark_kind, benchmark_id, date)),
-- return FLOAT, sortino_rolling FLOAT, max_drawdown FLOAT, volatility FLOAT
--   -- asset_class rows: per reference class (equities / bonds / inflation-
--   --   protected / gold-commodities / cash) from constituent ETF prices;
--   --   class membership = the pinned BENCHMARK_CLASSES mapping (TASKS seed)
--   --   over allowed_tickers.asset_class (fine → coarse).
--   -- strategy rows: per Strategy's prescribed allocation (synthetic NAV).
--   -- asset rows: per investable ticker (every constituent of a benchmark
--   --   class, plus the synthetic 'cash'), same construction as its class so
--   --   the two are directly comparable. These serve `asset:<ticker>`
--   --   handles, which the VALIDATION GATE admits with cross_class
--   --   ("cross_class ⇒ asset/class handle" — ARCHITECTURE). An asset is
--   --   confronted against the median of the OTHER coarse classes, EXCLUDING
--   --   its own (which contains it): GLD vs equities/bonds/inflation-
--   --   protected/cash, never vs 'gold-commodities'. This is what lets a
--   --   single-asset claim ("gold outperforms across asset classes") be
--   --   scored on gold rather than on a GLD+DJP+DBC blend.
--   -- Rebuilt over 35y at seed, extended weekly by the chain's
--   --   `benchmark-valuations` step (same call as the seed's).

CREATE TABLE IF NOT EXISTS portfolio_weekly_snapshot (...);
-- date DATE, portfolio_id STRING (unique index on (date, portfolio_id)),
-- defender BOOLEAN, framework_id STRING,
-- designed_regime_type_id STRING (denormalized from DESIGNED_FOR),
-- primary_strategy_id STRING (denormalized from HOLDS(primary=true)),
-- allocation MAP, rank INTEGER,
-- sharpe_rolling FLOAT, sortino_rolling FLOAT, calmar_rolling FLOAT,
-- max_drawdown FLOAT, volatility FLOAT,
-- return_3m FLOAT, return_6m FLOAT, return_1y FLOAT, return_3y FLOAT,
-- return_5y FLOAT,
-- gap_to_defender MAP, market_context MAP,
-- recommendation STRING,  -- 'maintain'/'monitor' written by UC7 (mechanical);
--                         --   upgraded to 'paper-test' by Writeback after the
--                         --   UC8 cycle when a proposal gate is met
-- trace STRING,           -- PER ROW, not one sentence copied across the batch:
--                         --   it names what the rules did to THIS portfolio
--                         --   (short record, drawdown breach) — EXAMPLE.md
--                         --   Step 8B shows the shape
-- excluded_from_candidacy BOOLEAN
--   The user-drawdown breach of the "Ranking rule" below: the row KEEPS its
--   rank and is excluded from the defender role and from proposal candidacy.
--   Evaluated against the STRICTER of user_profile.max_drawdown_pct and the
--   portfolio's own max_drawdown_rule (gates.effective_caps + gates.drawdown_ok
--   — the same predicate switch_gates refuses a challenger with, so the flag
--   shown and the gate that would block cannot disagree).
--   STORED, not derived at render time, because it is the only ranking verdict
--   that depends on a mutable EXTERNAL knob: the binding cap already moved once
--   (-15 -> -25, ADR-007) and DECISIONS.md keeps -30 on the table, while
--   `digest.build_digest` re-renders any past Monday. A derived flag would
--   re-judge a July row under December's cap.
--   NULL = not recorded (rows written before the column existed, 2026-08-02),
--   which is distinct from 0 = measured and within the rule.

CREATE TABLE IF NOT EXISTS scenario_calibration (...);
-- id STRING (PK, ULID), strategy_id STRING, date DATE,
-- dominant_scenario STRING, realized STRING ('bull'|'base'|'bear' mapped
--   from the realized regime/quadrant), score FLOAT (Brier-style)
-- Written weekly by score_scenarios() at +scenario_calibration_weeks;
-- summarized into the Worker context and the digest scoreboard.

CREATE TABLE IF NOT EXISTS replay_report (...);
-- id STRING (PK, ULID), run_at DATETIME, window_start DATE, window_end DATE,
-- kind STRING ('mechanical' | 'agentic')  -- 'mechanical' = Task 9.1 (go-live
--   evidence); 'agentic' = Task 9.4 (Planner+Worker, semi-PIT, NOT go-live)
-- thresholds MAP (the set replayed), acceptance_policy STRING,
-- nav_agent_follow MAP, nav_hold_defender MAP
--   (each: cagr, sortino, calmar, max_drawdown — decimal fractions),
-- n_switches INTEGER, avg_turnover FLOAT, hit_rate_12w FLOAT,
-- false_signal_rate FLOAT, cost_bps FLOAT, pit_assertions_passed BOOLEAN,
-- vintage_mode STRING ('first_release' expected — a go-live verdict obtained
--   on revised data is not valid evidence, ADR-003),
-- delta_vs_mechanical REAL   -- kind='agentic' only: A' − A (Worker's marginal
--   contribution over the mechanical core); labelled non-PIT
-- behavioral_log JSON        -- kind='agentic' only: per-date Worker decision +
--   reasoning + gate outcome, for owner inspection at crisis points
-- notes STRING
-- Written by Phase 9: kind='mechanical' (Task 9.1) is read by the AUTOMATED
--   main.py go-live gate; kind='agentic' (Task 9.4) is never the automated
--   gate but IS the necessary MANUAL pre-go-live STOP (M8b — best-case screen).
--   (nav_benchmark dropped with the 60/40 benchmark; vs_benchmark vs
--    ALL_WEATHER_BENCHMARK lives on the snapshot, not here.)

CREATE TABLE IF NOT EXISTS curated_passage (...);
-- passage_id STRING, fingerprint STRING (composite PK), curated_at DATETIME,
-- candidate_count INTEGER
-- The UC4 curation CHECKPOINT (M7) — what makes curation idempotent and
-- resumable. The curator has three callers (inbox watcher, Monday 08:10
-- sweep, ad-hoc), so without it every call re-spends a full corpus run and
-- mints duplicate candidates for passages already read.
-- Grain is the PASSAGE (what the LLM consumes; survives a change of batch
-- size). Written per batch, in the SAME transaction as the knowledge that
-- batch produced — a passage is never marked curated unless its output
-- committed.
-- `fingerprint` = prompt version + model + reasoning effort: everything that
-- would change the output for the same passage. It deliberately EXCLUDES the
-- signal registry — a new alias is a real reason to re-curate, but that must
-- be a decision (bump CURATION_PROMPT_VERSION), never a silent 45-minute
-- side effect of an edited seed. Composite PK keeps the history across
-- fingerprints instead of overwriting it.

CREATE TABLE IF NOT EXISTS innovation (...);
-- id STRING (PK), type STRING, title STRING, rationale STRING, spec JSON,
-- theme_id STRING (the first innovation of its cluster), source_id STRING
--   (the invariant/strategy it became, if any), embedding BLOB float32[384],
-- date DATE (the decision date it was proposed on), trace STRING, created_at
-- The RECURRENCE LEDGER (writeback/recurrence.py, 2026-08-11). Everything the
-- Worker proposes is filed here and clustered into a THEME by cosine over
-- `title + rationale`, at the corpus dedup's own 0.75 — one notion of "the
-- same claim" in the codebase, not two that drift.
-- Recurrence counts DISTINCT TITLES, never rows: two runs replaying one date
-- write the same sentence twice (one observation repeated), while six
-- wordings of one critique are six independent arrivals. At
-- `NOTABLE_RECURRENCE` distinct wordings the theme is surfaced in the digest.
-- Recurrence is not proof — two repeated M8b themes were measured and
-- rejected — it is a RANKING of where to look.

CREATE TABLE IF NOT EXISTS revision_measurement (...);
-- overrides_key STRING (canonical JSON of the override set), window_start
--   DATE, window_end DATE  (composite PK), overrides JSON, title STRING,
-- verdict STRING ('adopt'|'reject'|'unmeasurable'), sortino_delta REAL,
-- cagr_delta REAL, drawdown_delta REAL, measured_at DATETIME
-- WHAT HAS ALREADY BEEN MEASURED (mechanical/rule_revision.py, 2026-08-11), so
-- nothing measures it twice and the Worker stops re-proposing settled
-- questions: "add VCIT to the trend overlay" was re-derived three times
-- because each verdict died with the throwaway as-of snapshot that produced it.
-- Keyed on the EXPERIMENT (the override set), not the wording — five differently
-- worded haven proposals resolving to the same constants are ONE experiment.
-- The window is read off the PRICED NAV, never off the arguments: a measurement
-- run against an as-of snapshot bounded at t answers 1991..t, and recording it
-- under the full window would write a falsehood into the one table built to
-- stop questions being re-asked.

CREATE TABLE IF NOT EXISTS forecast (...);
-- id STRING (PK), reading_event_id STRING (the WorkerReadingEvent that made
--   it), made_on DATE, resolve_on DATE, statement STRING, ticker STRING,
-- side STRING ('above'|'below'), compared_with STRING ('value'|
--   'ten_year_median'|'moving_average'), threshold REAL, window_days INTEGER,
-- probability REAL, scored_on DATE, came_true BOOLEAN, observed REAL,
-- observed_on DATE, reference_value REAL, unscorable_reason STRING,
-- base_rate REAL, trace, created_at
-- THE WORKER'S FORECASTS (mechanical/forecasts.py, 2026-10-18), scored when
-- due on the last print knowable on `resolve_on` (ADR-003), against the
-- reference the rule itself computes. Written with the reading (after its
-- event), completed once when scored (after its ForecastScoredEvent). The
-- record — Brier score beside the 0.25 of saying 50% to everything — is read
-- back by the Worker every cycle and printed under its forecasts.
-- `base_rate` (2026-11-01): how often the same move, from the same distance to
-- the same reference, came true over the series' history known on `made_on`
-- (`forecasts.base_rate`), frozen at recording; the record shows its Brier
-- beside the Worker's, and the digest prints it beside each forecast.

CREATE TABLE IF NOT EXISTS literature_reading (...);
-- invariant_id STRING (PK, the reference note read), long_horizon BOOLEAN,
--   horizon_years INTEGER, canonical STRING, read_at TIMESTAMP
-- WHICH NOTES STATE A LONG-HORIZON CLAIM (writeback/literature.py, 2026-11-17),
-- read once per note by the curator's model; the canonical wording is what the
-- grouping reads to factor one idea stated in several notes or by several
-- authors (FACTORED_INTO).
```

Ranking rule (applies to snapshot rows):
1. primary key = `sortino_rolling` DESC
2. Sortino ties are **grouped, not compared pairwise**: walking down the
   Sortino-sorted list, a row stays in the current group while it is within
   `ranking_tiebreak_window` (0.02) of that **group's LEADER** (the group's
   highest Sortino); otherwise it opens a new group and becomes its leader
3. within a group = `calmar_rolling` DESC
4. final tie-break = `max_drawdown` (less negative wins)

The grouping in (2) is what makes this a total order, and is why ranking is not
implemented as a pairwise comparator. A pairwise "tied within 0.02" test is not
transitive — Sortinos 1.00 / 1.015 / 1.03: A ties B and B ties C, but C beats A
outright (0.03 > 0.02) — so the pairwise reading admits **no** consistent
ranking, and the output follows whatever order rows are compared in (measured
at M4: 3 different rankings from the same 5 portfolios, decided by SQLite's row
order). Anchoring each group to its leader reduces the rule to the plain sort
key `(group, −calmar_rolling, −max_drawdown)`: transitive by construction, and
reproducible — the Phase 9 replay calibrates thresholds on this output over
thousands of weekly rankings, so a ranking that can shuffle without a data
change is not evidence. `snapshots._valuation_rows` additionally pins its input
with `ORDER BY portfolio.id`, so rows tied on the whole key resolve stably too.

A portfolio with less than 36 months of NAV on record (756 days, the window the
indicators use) is ranked after every comparable one, whatever its figures;
several are ordered among themselves by the same rule (`snapshots.is_comparable`,
owner 2026-11-29). There is no Calmar floor in the ranking: until that day
`calmar_rolling < 1.0` sent a row to the bottom, which the owner removed as too
penalising. The bridge's proposal gate keeps its own (`proposal_calmar_min`).

A `max_drawdown` breaching the binding drawdown rule keeps the row in the
ranking but excludes the portfolio from the defender role and from proposal
candidacy. Two things about that rule, both of which have bitten:
- the cap is **-25%** since ADR-007, not the -15% this paragraph carried until
  2026-08-03. The figure is not a constant: DECISIONS.md records -30% as
  offered and declined, so it may move again;
- it binds on the **stricter** of `user_profile.max_drawdown_pct` and the
  portfolio's own `max_drawdown_rule`, which is not academic — the retained
  bridge's books carry -15% and `barbell-defensive` -10% under the -25% user
  cap, so reading the user cap alone under-reports every one of them.

Because the cap moves and `digest.build_digest` re-renders any past Monday, the
verdict is PERSISTED per row (`excluded_from_candidacy`) rather than re-derived
at render time — see that column above.

The `Strategy` vertex is the single source of truth for strategies — no
separate library document.

---

## Worker output models

```python
class ImprovementType(str, Enum):
    new_invariant   = "new_invariant"   # the canonical V1 innovation (EXAMPLE Step 6)
    new_strategy    = "new_strategy"    # complete strategy spec — see ARCHITECTURE
                                        #   "System Evolution" for the required
                                        #   spec fields and validation lifecycle
    strategy_revision = "strategy_revision"  # "better strategy": new_strategy spec
                                        #   + supersedes:<strategy_id>; on
                                        #   validation the old version is closed
                                        #   (date_revised set) — ARCHITECTURE
    process         = "process"
    data            = "data"            # new metric / threshold proposals
    # schema self-extension (new vertex/edge/property types) deferred to V2
    # — IMPROVEMENTS I-27: a schema element without code to use it is dead
    # weight.

class ImprovementProposal(BaseModel):
    type           : ImprovementType
    title          : str
    rationale      : str
    spec           : dict             # new_invariant: InvariantCandidate fields;
                                      #   new_strategy: full strategy spec incl.
                                      #   the 3 scenario definitions (ARCHITECTURE)
    source         : str = "agent-discovery"
    author         : str = "system"   # drives the floor tier, like Invariant.author
    status         : str = "proposed"
    weight_initial : float            # new_invariant only; ignored otherwise
    floor_weight   : float            # new_invariant only; ignored otherwise
    trace          : str

# ReallocationProposal WAS HERE — deleted by ADR-012 (the Worker does not
# allocate), along with `WorkerResult.reallocation_proposed`. It carried a
# proposed_allocation, the scenario/favors deltas behind the 0.4/0.6 blend, a
# blend_note and `supporting_invariants` — the citation list that fed gate 6,
# itself deleted 2026-08-14. The `proposal_cites` table it fed was dropped on
# 2026-11-19.

# WorkerResult must always include:
#   innovations_proposed : list[ImprovementProposal]  (an EMPTY LIST if none —
#                          required key, empty value: an omitted field
#                          validating as [] made "nothing to propose" and
#                          "forgot the field" the same answer)
# Full WorkerResult schema in ARCHITECTURE.md, authoritative in
# worker/result.py.
```

---

## Persistence Routing

*Planner Post decides what to persist. Writeback is a pure executor. EventLog
append always precedes vertex/edge commit.*

```
Invariant    → EventLog → vertex (all weight fields live here) → edges
              (SUPPORTS from passages; BACKED_BY from suggested_backed_by
              at birth) → mature_invariant() (35y) → FTS + vector
Evaluation   → EventLog → vertex (events[] filled) → UPDATES → FTS
Scenario     → EventLog → vertex update → ScenarioProbability TS (weekly)
Proposal V1  → mechanical gates (switch or reallocation) → EventLog
              → Proposal vertex → snapshot `recommendation` upgrade → Telegram
Adaptation V2 → concentration check → EventLog → vertex → Telegram timer
Portfolio    → vertex → HOLDS + DESIGNED_FOR edges → PortfolioNAV TS
Backtest     → EventLog → vertex → TESTED_IN + IN_REGIME → FAVORS
Regime       → EventLog (RegimeEvent, on change) → vertex (is_current updated)
Framework    → EventLog → vertex (seed only in V1)
ImprovementProposal → EventLog → vertex (status:proposed) → Telegram
Document/Passage (watcher) → EventLog (IngestionEvent, per batch)
              → vertices → CONTAINS + SUPPORTS
```

---

## Storage

```
One SQLite file: ~/data/investment/investment.db (WAL sidecar files
alongside). Dataset ≈ 100 MB — lives in the OS page cache after first read,
so reads are effectively in-memory.

Embeddings: float32×384 BLOBs on invariant/passage rows, loaded at startup
into an in-RAM numpy matrix (~15 MB at 10k passages) and APPENDED
INCREMENTALLY at runtime — the BLOB row is COMMITTED first, then the matrix
row appended (the matrix is a cache of committed state, rebuildable at any
restart); similarity =
brute-force cosine (<10 ms at this scale). No vector index, no FTS in V1
(FTS5 available natively if ever needed).

Backup after every chain/ingestion batch — sqlite3 .backup (WAL-safe); see TASKS.md Phase 7
```

---

## Regime detection thresholds

Loaded from `system_thresholds` — not hardcoded. Detection uses `level`,
`speed`, and `acceleration` from MarketData TS, not only static thresholds.
The formal detection algorithm (axis classification, confidence formula,
hysteresis) is specified in ARCHITECTURE.md.

Strategy `conditions` must reference at least one indicator NOT in the regime
threshold set, to avoid tautological self-confirmation, and every referenced
indicator must be mechanically computable from MarketData TS or Regime fields.
Manual check at seed time in V1 — see IMPROVEMENTS I-12 for automated check.
