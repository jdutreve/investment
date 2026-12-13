# TASKS.md — Investment Agent MVP

See REVISION_NOTES.md for V1 scope and core concepts.

> **ADR-017 (2026-12-13): the defender role and the Dalio bridge are retired.**
> Where this file speaks of a defender, a challenger, switch or reallocation
> proposals, their gates, the 0.4/0.6 blend, `replay.py` or `replay_report`, it
> describes what existed before that date. The ranking has no defender; a
> snapshot flags `breaches_drawdown_rule`; a proposal names its `book_id`; the
> engine every rotating book is priced on is `mechanical/book_nav.py`. The
> schema (`db/schema.py`) is the authority.


> **ADR-007 pivot (accepted 2026-07-20) — read `docs/V1_STRATEGY.md` FIRST.**
> This file was written BEFORE the pivot and specifies the Dalio 4-quadrant
> ranking path in full detail: the defender/challenger duel, the 5 switch gates,
> the scenario-driven weekly reallocation and its 0.4/0.6 blend.
>
> **That is the RETAINED BRIDGE, not the live allocation path.** V1's adopted
> strategy is the market-signal monthly countercyclical stack (market-priced
> credit-spread/slope regime → 3 concentrated books → trend overlay →
> binding caps), deciding MONTHLY. The bridge is kept as fallback, benchmark and
> knowledge factory, and is not deleted until forward paper-mode earns the
> switch.
>
> Everything specified here remains ACCURATE for what it describes. What it no
> longer states correctly is which path is LIVE. Sections governing the
> superseded live path carry an inline `> **RETAINED BRIDGE**` marker; sections
> governing the caps, the indicators, the schema, the ops layer and the
> knowledge factory bind unchanged. **Where this file and `V1_STRATEGY.md`
> disagree about what runs, `V1_STRATEGY.md` wins.**
>
> Before implementing any task below, check whether it carries that marker. A
> task that does is bridge work — legitimate, but it must not be wired into the
> live allocation decision.

> **Execution order: see MILESTONES.md** — this file specifies WHAT to
> build (phases/tasks); MILESTONES.md sequences it into owner-verifiable
> increments with Definition-of-Verified checklists and STOP points
> (M3 regime history, M6 replay premise gate, M7 invariant quality).

## Objective

Build capital (10-20 year horizon) via a self-improving expert investment agent.
Phase 1: accumulation only.

V1 delivers a weekly portfolio ranking and digest engine. V2 adds auto-adaptive
execution and automatic learning from real allocation changes.

V1 mechanisms:
1. Market context — 4 Seasons regime + global liquidity, with
   level/speed/acceleration on MarketData TS. Growth axis = GROWTH_COMPOSITE.
2. Knowledge seed — Documents/notes → Passages → Invariants.
3. Portfolio universe seed — Strategies as theses; Portfolios as concrete
   ETF allocations.
4. Ranking — all enabled portfolios, including the defender, using USD
   `sharpe_rolling`, `sortino_rolling`, `calmar_rolling`, `max_drawdown`,
   `volatility`, plus cumulative `return_3m / 6m / 1y / 3y / 5y`.
5. Digest/proposal — Telegram weekly digest + optional Proposal vertex
   (switch or reallocation, both paper-mode).

See IMPROVEMENTS.md for deferred V2 features.

---

## Scope MVP

| Component       | Detail                                                        |
|-----------------|---------------------------------------------------------------|
| DB              | SQLite (stdlib), WAL, single file (single engine — ADR-004: graph + vector + FTS + TS + documents) |
| Graph           | 13 entities (incl. EventLog); 11 relations = 6 M:N tables     |
|                 | + 5 FK columns (composition rule)                             |
| Time-Series     | MarketData + ScenarioProbability + PortfolioNAV               |
| LLM Framework   | PydanticAI (model-agnostic)                                   |
| Planner         | `PLANNER_MODEL` via OpenRouter, thinking=512/1024 (.env decides) |
| Worker          | `WORKER_MODEL` via OpenRouter (.env decides; every role routes there — owner decision 2026-07-21) |
| Corpus          | PDF parser direct → Passages → Invariants                     |
| Veille          | UC3 Event Watch (pinned Fed/ECB/BoJ press) + world events (Wikipedia Current events, 2026-11-08) + user deposits |
| Market data     | Yahoo Finance prices + FRED macro + GROWTH_COMPOSITE + GLOBAL_LIQUIDITY |
| Backfill        | 35y macro (→1991); tradable ~1991 via HISTORY_PROXIES         |
|                 | (commodity TR the verify-gate); TIPS 2000, liquidity 2002     |
| Risk-free rate  | 3-Month T-Bill (^IRX) — USD                                   |
| Currency        | USD for all indicators; CHFUSD=X for display only             |
| Ingestion       | Telegram bot + local drop → inbox/ (watcher, ~5 min)          |
| Notification    | Telegram weekly digest (Mon 09:30) + Proposal alerts          |
| Timezone        | Europe/Zurich (APScheduler)                                   |
| Deployment      | local MacBook Pro M5 24 GB, launchd (ADR-002)                          |

**Out of scope (see IMPROVEMENTS.md):** I-0 through I-26.

---

## Phase 0 — Local installation (macOS ARM64 — MacBook Pro M5, 24 GB)
*Estimated: 0.5 day (incl. the ~1h Task 0.5 SQLite smoke test)*

The system runs locally on the user's MacBook (see DECISIONS.md ADR-002).
Implications handled below: launchd instead of systemd, local inbox instead
of SCP, and **laptop sleep** — scheduled jobs must survive a closed lid
(Task 0.7 / Phase 7 due-on-start policy).

### Task 0.1 — System prerequisites

```bash
# Homebrew assumed present
brew install python@3.13 uv git gh tmux

gh auth login
git clone https://github.com/jdutreve/investment ~/projets/investment
```

**Done when:** python3.13, uv, gh OK.

---

### Task 0.2 — Data directories

```bash
mkdir -p ~/data/investment/{inbox,sources/corpus,sources/kindle,backups,logs}
```

---

### Task 0.3 — Environment variables

```bash
cat > ~/projets/investment/.env << 'EOF'
# LLMs
ANTHROPIC_API_KEY=sk-ant-...
OPENROUTER_API_KEY=sk-or-...
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
PLANNER_MODEL=REPLACE_ME      # no default in code: .env decides
PLANNER_REASONING_EFFORT=high # required too: Pre and Post
WORKER_MODEL=REPLACE_ME       # no default in code: .env decides
WORKER_REASONING_EFFORT=high  # required too
CURATOR_MODEL=REPLACE_ME      # curator + both event triages
CURATOR_REASONING_EFFORT=high # required too
EMBEDDING_MODEL=all-MiniLM-L6-v2   # sentence-transformers, in-process, 384 dims

# SQLite ($HOME expanded by config.py)
DB_PATH=$HOME/data/investment/investment.db

# Scheduling
TZ=Europe/Zurich

# Ingestion
INBOX_PATH=$HOME/data/investment/inbox
SOURCES_PATH=$HOME/data/investment/sources/corpus

# Market data
FRED_API_KEY=...   # free key — required for FRED/ALFRED REST (first-release vintages)
MARKET_BACKFILL_YEARS=35   # MACRO/regime backfill (→1991, adds the 1994 bond crash). Tradable/benchmark reaches ~1991 too via HISTORY_PROXIES (proxies span to 1968-86, margin). TIPS floor 2000, liquidity 2002 (those signals only).
# The fetch universe (tickers/sources/transforms/lags) and the composite +
# derived-signal definitions are NOT env-driven: they live in db/seed_data.py
# (ALLOWED_TICKERS is authoritative — see Task 2.1: the fetcher is "driven by
# the allowed_tickers documents"). A future env-configurable fetch is deferred
# (docs/IMPROVEMENTS.md).

# Local ops
LOCAL_API_PORT=8765   # bound to 127.0.0.1 only

# Telegram
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...

# User profile defaults (BINDING rules — see REVISION_NOTES.md)
USER_CURRENCY=CHF
USER_MAX_DRAWDOWN_PCT=-15
USER_MAX_SINGLE_ASSET_PCT=40
USER_BENCHMARK=all-weather-USD   # All Weather static reference (see ALL_WEATHER_BENCHMARK) — 60/40 dropped (structurally short duration-risk, flatters in rising rates, no skill signal)
USER_PHASE=accumulation
USER_AUTO_VALIDATION_HOURS=48
EOF
chmod 600 ~/projets/investment/.env
```

Notes: VIX comes from Yahoo `^VIX` only (VIXCLS dropped — single source).
`ECBASSETSW` and `JPNASSETS` are the FRED ids for ECB and BoJ total assets;
their USD conversion uses FRED `DEXUSEU`/`DEXJPUS` (from 1999/1971 — longer than
Yahoo's ~2003 FX, so WALCL 2002 stays the composite's binding floor).

---

### Task 0.4 — Python setup

```bash
cd ~/projets/investment
uv init --package --name investment .   # init in place, src layout, no nested dir

uv add pydantic-ai anthropic openai \
       apscheduler pydantic pydantic-settings python-dotenv \
       python-telegram-bot python-ulid

uv add yfinance pandas-datareader pandas numpy scipy \
       sentence-transformers pypdf aiofiles aiohttp \
       feedparser   # UC3 Event Watch only (pinned RSS/Atom press feeds)

uv add --dev pytest pytest-asyncio httpx

uv run python -c "import sqlite3; print(sqlite3.sqlite_version)"
```

---

### Task 0.5 — SQLite smoke test (~1 hour — ADR-004)

The former ArcadeDB GO/NO-GO spike (ADR-001) is superseded: SQLite is in the
Python stdlib, its capabilities are not in question. What remains is a short
sanity script `spike_sqlite.py` (throwaway):

```
1. Open ~/data/investment/investment.db with journal_mode=WAL,
   synchronous=NORMAL, foreign_keys=ON; create the full schema (Task 1.1).
2. Transaction test: event_log append + entity insert in ONE transaction;
   force a failure between the two → verify full rollback (the
   append-before-commit invariant is atomic).
3. Throughput: insert ~200 000 market_data rows in batched transactions;
   read a 756-row range per ticker into pandas. Targets: backfill < 2 min,
   range read < 50 ms.
4. Embeddings: write 1 000 float32×384 BLOBs; load into a numpy matrix;
   brute-force cosine top-20 < 10 ms.
5. asyncio harness: all calls via run_in_executor on ONE connection;
   10 000 mixed read/writes without deadlock.
```

**Done when:** all five pass (expected: trivially); numbers recorded in the
commit message.

---

### Task 0.6 — Project structure

Everything lives under `src/` (uv package layout). Entry points are modules,
not root scripts — no path ambiguity.

```
~/projets/investment/
├── pyproject.toml
├── src/
│   └── investment/
│       ├── main.py               ← APScheduler entry: python -m investment.main
│       ├── seed.py               ← UC0 CLI entry:     python -m investment.seed
│       ├── config.py             ← pydantic-settings, ALL env vars typed here
│       ├── models/
│       │   ├── entities.py       ← Pydantic: Framework, RegimeType, Regime,
│       │   │                       Invariant, Strategy, Scenario, Evaluation,
│       │   │                       Backtest, Proposal, Portfolio,
│       │   │                       Document, Passage, EventLog (V2: Adaptation)
│       │   ├── command.py        ← PlannerContext, QueryStrategies
│       │   └── result.py         ← WorkerResult, ImprovementProposal,
│       │                           PostPlannerResult (ReallocationProposal
│       │                           deleted — ADR-012)
│       ├── db/
│       │   ├── sqlite.py
│       │   ├── schema.py
│       │   ├── seed_data.py      ← seed constants (this file's Phase 1ter)
│       │   └── queries.py
│       ├── planner/
│       │   ├── pre.py
│       │   ├── post.py
│       │   └── skills/
│       │       ├── skill-plan-context.md    ← Call 1a contract
│       │       └── skill-build-context.md   ← Call 1b contract
│       ├── worker/
│       │   ├── worker.py
│       │   ├── tools.py
│       │   └── skills/
│       │       ├── skill-evaluate-strategy.md
│       │       ├── skill-rank-portfolios.md
│       │       ├── skill-compare-vs-defender.md
│       │       ├── skill-propose-reallocation.md
│       │       ├── skill-curate-knowledge.md    ← curator
│       │       └── skill-triage-events.md       ← UC3 event triage
│       ├── writeback/
│       │   └── writeback.py      ← gates + persistence executor
│       ├── corpus/
│       │   ├── ingester.py       ← single pipeline (watcher AND UC0 seed)
│       │   ├── watcher.py        ← inbox poll 60s + 5-min quiet period
│       │   └── embedding.py      ← InProcessEmbedder (sentence-transformers)
│       ├── market/
│       │   ├── fetcher.py
│       │   ├── derivatives.py    ← level/speed/acceleration + transforms
│       │   ├── growth.py         ← GROWTH_COMPOSITE
│       │   ├── liquidity.py      ← GLOBAL_LIQUIDITY composite
│       │   └── regime.py
│       ├── mechanical/
│       │   ├── ratios.py
│       │   ├── scenarios.py
│       │   ├── invariants.py     ← weights + confrontation rule
│       │   ├── backtests.py
│       │   ├── snapshots.py      ← portfolio_weekly_snapshot writer
│       │   ├── replay.py         ← Phase 9 replay harness (live chain accelerated):
│       │   │                       include_worker=False = mechanical/go-live gate,
│       │   │                       True = agentic/M8b best-case screen
│       │   └── learning.py       ← V2 only (stub)
│       ├── watch/
│       │   └── event_watch.py    ← UC3 (pinned sources + bounded fetch)
│       ├── ops/
│       │   ├── api.py            ← aiohttp localhost API (127.0.0.1:8765)
│       │   ├── commands.py       ← ONE command layer (Telegram/CLI/dashboard)
│       │   ├── cli.py            ← `invest` console script
│       │   └── dashboard/        ← React+TS source, built to static assets
│       └── telegram/
│           ├── digest.py         ← weekly digest renderer
│           └── bot.py            ← UC9 chat + proposal/innovation callbacks
tests/
```

---

### Task 0.7 — launchd LaunchAgent (replaces systemd)

```bash
cat > ~/Library/LaunchAgents/com.jp.investment-agent.plist << 'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.jp.investment-agent</string>
  <key>ProgramArguments</key><array>
    <string>/Users/jp/projets/investment/.venv/bin/python</string>
    <string>-m</string><string>investment.main</string>
  </array>
  <key>WorkingDirectory</key>
  <string>/Users/jp/projets/investment</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>StandardOutPath</key>
  <string>/Users/jp/data/investment/logs/agent.log</string>
  <key>StandardErrorPath</key>
  <string>/Users/jp/data/investment/logs/agent.error.log</string>
</dict></plist>
EOF
launchctl load ~/Library/LaunchAgents/com.jp.investment-agent.plist
# Load after UC0 seed completes. .env is read by config.py (python-dotenv);
# launchd has no EnvironmentFile equivalent.
```

**Laptop sleep policy (binding for Phase 7 — ADR-002):** the Mac sleeps at
night and may be off at Monday 08:00, so there is NO nightly cron and no
reliance on cron firing at all. Two mechanisms only:
1. **Event-driven ingestion** — inbox watcher (60s poll; 5-min quiet
   period) → ingestion batch → curation. Runs whenever the Mac is awake;
   on start, the watcher's first scan drains anything deposited while off.
2. **DUE-ON-START weekly chain** — `run_if_due()` at app launch, on wake,
   and Monday 08:00 while running: if the last successful chain predates
   the most recent Monday 08:00 → run the chain now, exactly once
   (guarded by the `last_chain_success` TEXT column in `detector_state` —
   an ISO-8601 timestamp, not a config threshold).
   A multi-week gap still runs ONE chain: the catch-up covers all missing
   days and prints, but missed Mondays leave no retroactive snapshots
   (gaps in the ranking history — accepted); outcomes are keyed on
   Proposal dates and are unaffected.
No caffeinate hack — correctness must not depend on the lid.

---

### Task 0.8 — Local inbox aliases (replaces SCP)

```bash
INBOX=~/data/investment/inbox
alias feed-pdf='f() { cp "$1" $INBOX/; }; f'
alias feed-url='f() { echo "$1" > $INBOX/$(date +%s).url; }; f'
```

---

## Phase 1 — SQLite Schema
*Estimated: 1 day*

### Task 1.1 — Schema creation

**`src/investment/db/schema.py`**

```python
SCHEMA_SQL = """
-- Conceptual model unchanged (13 entities, 11 relations — see DATA_MODELS.md).
-- Physical mapping (ADR-004): entity → table, relation → association table
-- (they are all 1-hop FKs with properties), snake_case names.
-- Types: STRING→TEXT, FLOAT→REAL, MAP→TEXT (JSON1), DATE/DATETIME→TEXT ISO-8601,
-- FLOAT[dim]→BLOB (384, from EMBEDDING_MODEL). V2 adds adaptation + modifies.

-- ENTITY TABLES (13)
CREATE TABLE IF NOT EXISTS framework    (...);
CREATE TABLE IF NOT EXISTS regime_type  (...);
CREATE TABLE IF NOT EXISTS regime       (...);
CREATE TABLE IF NOT EXISTS invariant    (...);
CREATE TABLE IF NOT EXISTS strategy     (...);
CREATE TABLE IF NOT EXISTS scenario     (...);
CREATE TABLE IF NOT EXISTS evaluation   (...);
CREATE TABLE IF NOT EXISTS backtest     (...);
CREATE TABLE IF NOT EXISTS proposal     (...);   -- V1 paper-mode (switch|reallocation)
CREATE TABLE IF NOT EXISTS portfolio    (...);
CREATE TABLE IF NOT EXISTS document     (...);
CREATE TABLE IF NOT EXISTS passage      (...);
CREATE TABLE IF NOT EXISTS event_log    (       -- append-only audit spine
  id TEXT PRIMARY KEY,                          --   monotonic ULID = append order
  ts TEXT NOT NULL, event_date TEXT NOT NULL,
  type TEXT NOT NULL, source_uc TEXT NOT NULL,
  source_id TEXT, payload TEXT NOT NULL);       --   payload = JSON

-- RELATION TABLES — M:N only (5). The five 1:N relations are FK columns
-- on the child (DATA_MODELS mapping rule): scenario.strategy_id,
-- passage.document_id, evaluation.strategy_id, backtest.strategy_id,
-- backtest.regime_id (+overlap_pct, is_primary on backtest).
CREATE TABLE IF NOT EXISTS favors       (...);  -- regime_type ↔ strategy
CREATE TABLE IF NOT EXISTS backed_by    (...);  -- strategy ↔ invariant
CREATE TABLE IF NOT EXISTS holds        (...);  -- portfolio ↔ strategy (primary flag)
CREATE TABLE IF NOT EXISTS designed_for (...);  -- portfolio ↔ regime_type
CREATE TABLE IF NOT EXISTS supports     (...);  -- passage ↔ invariant

-- DOCUMENT TABLES (see DATA_MODELS.md for columns)
CREATE TABLE IF NOT EXISTS user_profile              (...);
CREATE TABLE IF NOT EXISTS invariant_author_config   (...);
CREATE TABLE IF NOT EXISTS allowed_tickers           (...);
CREATE TABLE IF NOT EXISTS system_thresholds         (...);
CREATE TABLE IF NOT EXISTS detector_state             (...);  -- hysteresis + chain last-success marker (1 row)
CREATE TABLE IF NOT EXISTS invariant_confrontations  (...);
CREATE TABLE IF NOT EXISTS benchmark_valuation        (...);  -- cross_class/cross_strategy benchmark (step 10b)
CREATE TABLE IF NOT EXISTS portfolio_weekly_snapshot (...);
CREATE TABLE IF NOT EXISTS scenario_calibration      (...);  -- outcomes.py
CREATE TABLE IF NOT EXISTS replay_report             (...);  -- Phase 9

-- TIME-SERIES TABLES (3) — full daily granularity, no downsampling
CREATE TABLE IF NOT EXISTS market_data (
  ticker TEXT NOT NULL, asset_class TEXT NOT NULL, currency TEXT NOT NULL,
  ts TEXT NOT NULL, level REAL, speed REAL, acceleration REAL,
  PRIMARY KEY (ticker, ts));
CREATE TABLE IF NOT EXISTS scenario_probability (
  strategy_id TEXT NOT NULL, scenario TEXT NOT NULL, ts TEXT NOT NULL,
  probability REAL, PRIMARY KEY (strategy_id, scenario, ts));
CREATE TABLE IF NOT EXISTS portfolio_nav (
  portfolio_id TEXT NOT NULL, currency TEXT NOT NULL, ts TEXT NOT NULL,
  nav REAL, daily_return REAL, sharpe_rolling REAL, sortino_rolling REAL,
  calmar_rolling REAL, drawdown REAL, vs_benchmark REAL,
  PRIMARY KEY (portfolio_id, ts));

-- INDEXES
CREATE INDEX IF NOT EXISTS ix_regime_current    ON regime (is_current);
CREATE INDEX IF NOT EXISTS ix_invariant_status  ON invariant (status);
CREATE INDEX IF NOT EXISTS ix_strategy_status   ON strategy (status);
CREATE INDEX IF NOT EXISTS ix_strategy_enabled  ON strategy (enabled);
CREATE INDEX IF NOT EXISTS ix_portfolio_defender ON portfolio (defender);
CREATE INDEX IF NOT EXISTS ix_portfolio_enabled ON portfolio (enabled);
CREATE INDEX IF NOT EXISTS ix_proposal_date     ON proposal (date);
CREATE INDEX IF NOT EXISTS ix_proposal_response ON proposal (user_response);
CREATE INDEX IF NOT EXISTS ix_eventlog_type     ON event_log (type);
CREATE INDEX IF NOT EXISTS ix_eventlog_edate    ON event_log (event_date);
CREATE INDEX IF NOT EXISTS ix_snapshot_date     ON portfolio_weekly_snapshot (date);
"""

# Embeddings (ADR-004): invariant.embedding / passage.embedding are BLOBs
# (float32 × 384, InProcessEmbedder). Loaded at startup into an in-RAM numpy
# matrix and appended incrementally at runtime — COMMIT the BLOB row first,
# then append to the matrix (cache of committed state, rebuilt on restart).
# Similarity = brute-force cosine.
# No vector index, no FTS in V1 (FTS5 is available natively if ever needed).

# PRAGMAs at connection open:
#   journal_mode=WAL, synchronous=NORMAL, foreign_keys=ON
```

**Done when:** schema created without error; 13 entity + 11 relation + 3 TS +
13 document tables present; a cosine query over seeded embeddings returns
ranked passages.

---

### Task 1.2 — SQLite client wrapper

**`src/investment/db/sqlite.py`**

```python
import sqlite3
from ulid import ULID

TRACE_EXEMPT = {"passage", "regime_type", "event_log"}

class InvestmentDB:
    """SQLite wrapper — agent sole writer, ONE connection, all calls
    serialized through asyncio run_in_executor. Explicit transactions."""

    def __init__(self, db_path: str):
        self._con = sqlite3.connect(db_path)
        for pragma in ("journal_mode=WAL", "synchronous=NORMAL",
                       "foreign_keys=ON"):
            self._con.execute(f"PRAGMA {pragma}")

    async def query(self, lang: str, stmt: str, **params) -> list[dict]: ...
    async def command(self, lang: str, stmt: str, **params) -> None:
        # wraps in transaction
        ...
    async def create_vertex(self, type: str, props: dict) -> str:
        if type not in TRACE_EXEMPT and not props.get("trace"):
            raise ValueError(f"trace mandatory for {type}")
        ...
    async def create_edge(self, type: str, from_id: str, to_id: str,
                          props: dict = {}) -> None: ...
    async def upsert_vertex(self, type: str, id: str, props: dict) -> str: ...
    async def append_event(self, type: str, source_uc: str,
                           source_id: str, payload: dict,
                           event_date: date | None = None) -> str:
        """EventLog append — MUST be called before the related vertex/edge
        commit, in the same serialized write path. id = MONOTONIC ULID
        (ulid.monotonic) — the canonical order key; ts is informational;
        event_date = domain date (defaults to today; pass the historical
        date for backfilled/retrospective events). See DATA_MODELS.md
        'Ordering semantics'."""
    async def append_ts(self, type: str, ts: datetime, tags: dict,
                        fields: dict) -> None: ...
    async def query_ts(self, type: str, where: str, limit: int) -> list[dict]: ...

    def close(self):
        self._con.close()
```

---

### Task 1.3 — Seed reference data (document types)

**`src/investment/db/seed_data.py` — reference portion**

```python
SYSTEM_THRESHOLDS = {
    # ranking + proposal gates
    "rolling_window_days": 756.0,        # 36M window for ALL *_rolling indicators
    "ranking_tiebreak_window": 0.02,
    "proposal_sortino_gap_min": 0.02,    # switch gate
    "proposal_calmar_min": 1.5,          # switch gate (absolute threshold)
    "proposal_min_allocation_change_pts": 5.0,   # switch gate 5 + realloc gate 3
    "proposal_max_turnover_pct": 30.0,   # realloc gate 4: Σ|delta|/2
    "proposal_expiry_days": 14.0,        # pending → expired
    "inbox_quiet_seconds": 300.0,        # watcher: quiet period before a batch
    "curation_sanity_ceiling": 40.0,     # candidates/document → stricter re-merge + flag
    "proposal_outcome_weeks": 12.0,      # maturation before outcome verdict
    "proposal_cooldown_weeks": 4.0,      # anti-repetition after user rejection
    "proposal_invariant_weight_min": 0.10,  # realloc gate 6: cited-invariant floor
    "invariant_refuted_min_confrontations": 4.0,  # gate 6: refutation test arms after N
    "invariant_refuted_score": 0.35,     # gate 6: market_score below → ineligible
    "strategy_probation_weeks": 12.0,    # new/revised strategy probation window
    "scenario_calibration_weeks": 4.0,   # scenario probability scoring horizon
    # invariants
    "confrontation_margin": 0.10,        # effect-vs-benchmark no-op band (±)
    "vector_similarity_min": 0.35,
    # regime detection (see ARCHITECTURE formal algorithm)
    "regime_cpi_stagflation": 2.5,
    "regime_cpi_noise": 0.05,
    "regime_cpi_deflation": 0.0,
    "regime_cpi_speed_scale": 0.3,
    "regime_growth_noise": 0.15,
    "regime_growth_speed_scale": 1.0,
    "regime_vix_stress": 25.0,
    "regime_confirm_prints": 2.0,        # hysteresis: consecutive monthly
                                         #   observations per axis (both axes
                                         #   are monthly series — days would
                                         #   be trivially satisfied)
    # scenarios / misc
    "scenario_shift_trigger": 10.0,
    "min_backtest_periods": 3.0,
    "derivative_lookback_short": 30.0,
    # shadow replay (Phase 9 — go-live gate)
    "replay_cost_bps": 10.0,             # bps per side; cost = Σ|Δweight| × bps
                                         #   (round-trip; full switch ⇒ 20bps).
                                         #   Trade fees only — taxes out of scope.
    "replay_confirmation_weeks": 2.0,    # acceptance policy in the replay
}

INVARIANT_AUTHOR_CONFIG = [
    {"author": "dalio",  "floor_weight": 0.05,                 # one visibility floor
     "initial_weight_min": 0.80, "initial_weight_max": 0.90},
    {"author": "marks",  "floor_weight": 0.05,                 # for every tier
     "initial_weight_min": 0.75, "initial_weight_max": 0.85},
    {"author": "other",  "floor_weight": 0.05,                 # sentinel for
     "initial_weight_min": 0.40, "initial_weight_max": 0.70},  # Invariant.author=null
    {"author": "system", "floor_weight": 0.05,
     "initial_weight_min": 0.15, "initial_weight_max": 0.25},  # agent-discovery
]

ALLOWED_TICKERS = [
    # Yahoo ETFs / indices (transform 'none' = adjusted close in `level`)
    {"ticker": "TIP",  "asset_class": "US_TIPS",          "currency": "USD", "source": "yahoo", "transform": "none"},
    {"ticker": "TLT",  "asset_class": "US_LONG_TREASURY", "currency": "USD", "source": "yahoo", "transform": "none"},
    {"ticker": "IEF",  "asset_class": "US_TREASURY_7_10", "currency": "USD", "source": "yahoo", "transform": "none"},
    {"ticker": "GLD",  "asset_class": "GOLD",             "currency": "USD", "source": "yahoo", "transform": "none"},
    {"ticker": "DJP",  "asset_class": "COMMODITIES",      "currency": "USD", "source": "yahoo", "transform": "none"},
    {"ticker": "SPY",  "asset_class": "US_EQUITY",        "currency": "USD", "source": "yahoo", "transform": "none"},
    {"ticker": "VTI",  "asset_class": "US_EQUITY",        "currency": "USD", "source": "yahoo", "transform": "none"},
    {"ticker": "QQQ",  "asset_class": "US_EQUITY",        "currency": "USD", "source": "yahoo", "transform": "none"},
    {"ticker": "EFA",  "asset_class": "INTL_EQUITY",      "currency": "USD", "source": "yahoo", "transform": "none"},
    {"ticker": "EEM",  "asset_class": "EM_EQUITY",        "currency": "USD", "source": "yahoo", "transform": "none"},
    {"ticker": "SHY",  "asset_class": "US_TREASURY_1_3",  "currency": "USD", "source": "yahoo", "transform": "none"},
    {"ticker": "DBC",  "asset_class": "COMMODITIES",      "currency": "USD", "source": "yahoo", "transform": "none"},
    {"ticker": "^IRX", "asset_class": "RISK_FREE",        "currency": "USD", "source": "yahoo", "transform": "none"},
    {"ticker": "^VIX", "asset_class": "VOLATILITY",       "currency": "USD", "source": "yahoo", "transform": "none"},
    {"ticker": "CHFUSD=X", "asset_class": "FX",           "currency": "USD", "source": "yahoo", "transform": "none"},
    # FRED macro (transforms per DATA_MODELS.md "MarketData semantics";
    # availability_lag_days = publication lag, ADR-003 — yahoo rows: 0)
    {"ticker": "CPIAUCSL", "asset_class": "MACRO", "currency": "USD", "source": "fred", "transform": "yoy_pct", "availability_lag_days": 13},
    {"ticker": "T10Y2Y",   "asset_class": "MACRO", "currency": "USD", "source": "fred", "transform": "none",    "availability_lag_days": 1},
    {"ticker": "UNRATE",   "asset_class": "MACRO", "currency": "USD", "source": "fred", "transform": "none",    "availability_lag_days": 7},
    {"ticker": "INDPRO",   "asset_class": "MACRO", "currency": "USD", "source": "fred", "transform": "yoy_pct", "availability_lag_days": 16},
    # Composites (computed in Python — see market/growth.py, market/liquidity.py)
    {"ticker": "GROWTH_COMPOSITE", "asset_class": "MACRO",            "currency": "USD", "source": "composite", "transform": "composite"},
    {"ticker": "GLOBAL_LIQUIDITY", "asset_class": "GLOBAL_LIQUIDITY", "currency": "USD", "source": "composite", "transform": "composite"},
]
# Macro/composite tickers are exposed to the Worker's market_fetch but are
# NEVER valid allocation assets (Writeback realloc gate 5 checks asset_class).

# BENCHMARK CLASS TAXONOMY (pinned) — the 5 coarse classes that
# benchmark_valuation.asset_class rows use for effect.method='cross_class'.
# Maps the fine allowed_tickers.asset_class values → coarse benchmark class:
BENCHMARK_CLASSES = {
    "equities":            ["US_EQUITY", "INTL_EQUITY", "EM_EQUITY"],
    "bonds":               ["US_LONG_TREASURY", "US_TREASURY_7_10", "US_TREASURY_1_3"],
    "inflation-protected": ["US_TIPS"],
    "gold-commodities":    ["GOLD", "COMMODITIES"],
    "cash":                ["US_TBILL"],
}
# US_TBILL carries no fetchable ticker: the synthetic 'cash' asset (accrues at
# rf_daily from ^IRX, floors 1960) represents this sleeve, and the cash
# cross_class benchmark reads that series. BIL (the former US_TBILL ETF) was
# retired — same role, 2007 floor, no viable HISTORY_PROXIES splice.
# Excluded (not investable sleeves): MACRO, GLOBAL_LIQUIDITY, VOLATILITY, FX,
# RISK_FREE (^IRX is the risk-free RATE, not an asset).

# DERIVED SIGNALS (pinned) — composites materialized into the MarketData TS at
# seed step 10b, usable in invariant `condition` predicates (the signal
# registry = collected series + these + 'regime'):
DERIVED_SIGNALS = {
    "GROWTH_COMPOSITE": "INDPRO,UNRATE (see market/growth.py)",
    "GLOBAL_LIQUIDITY": "M2SL,WALCL,ECBASSETSW,JPNASSETS",
    "real_rate":        "irx − CPIAUCSL(yoy_pct)   # nominal short rate minus inflation",
    "DEBT_TO_GDP":      "TCMDODNS/GDP (see market/debt.py)   # percent of GDP, quarterly",
    "CREDIT_GROWTH":    "TOTBKCR yoy on a CALENDAR year      # weekly bank credit",
}

# CORPUS DEPOSITS (owner, 2026-09-21) — a book names its author in its own
# filename, `Author + Title.ext`, read by BOTH entry points (the inbox watcher
# and the UC0 seed) via `corpus/ingester.author_from`. The author sets the
# invariant STARTING BAND (dalio 0.80-0.90, marks 0.75-0.85, else 0.40-0.70;
# the floor is 0.05 for every tier), and no
# separator means no author, which is the conservative tier.
#   Ray Dalio + Principles_For_Navigating_Big_Debt_Crises.pdf
# The spaces around "+" are load-bearing: a bare "+" occurs inside a real
# corpus filename. `-` and `_` cannot serve — the title cleanup turns both into
# spaces. The author prefix is stripped from the title, so `document_id` (a
# hash of the TITLE) is unchanged by declaring one: a book can be renamed and
# re-ingested into the same document rather than forked into a second copy.

# SIGNAL ALIASES (pinned) — the readable `signal` names usable in invariant
# `condition` predicates, resolved to the underlying series/derived id:
SIGNAL_ALIASES = {   # MIRROR of db/seed_data.py, which is authoritative
    "inflation":          "CPIAUCSL",                # yoy_pct transform
    "growth":             "GROWTH_COMPOSITE",
    "liquidity":          "GLOBAL_LIQUIDITY",
    "irx":                "^IRX",
    "real_rate":          "real_rate",               # derived (see DERIVED_SIGNALS)
    "real_yield":         "real_yield_10y",          # derived
    "broad_money":        "m2_yoy",                  # DEPOSIT money (M2), not central-bank liquidity
    "broad_money_accel":  "m2_accel_12m",
    "equity_trend":       "equity_trend",
    "regime":             "regime",                  # special: feature='type' vs a RegimeType id
    "credit_spread":      "BAA10Y",                  # market-priced business cycle, primary
    "yield_slope":        "T10Y2Y",                  # market-priced business cycle, secondary
    "gold_10y_dev":       "gold_10y_dev",            # gold/10y ratio vs its 7y trend
    "debt_to_gdp":        "DEBT_TO_GDP",             # the debt leg (2026-09-20, see market/debt.py)
    "credit_growth":      "CREDIT_GROWTH",           # the debt leg
    "delinquency":        "DRSFRMACBS",              # the debt leg
}
# The signal registry = SIGNAL_ALIASES ∪ any raw allowed_tickers series.
# The Writeback VALIDATION GATE rejects a condition signal not in the registry.

# ALL_WEATHER_BENCHMARK (pinned) — the static reference for USER_BENCHMARK and
# portfolio.vs_benchmark (replaces 60/40 everywhere). Classic Dalio All Weather
# allocation, regime-agnostic by design (a fair yardstick in any regime):
ALL_WEATHER_BENCHMARK = {          # id "all-weather-USD"; monthly-rebalanced, USD
    "VTI": 0.30,                   # equities
    "TLT": 0.40,                   # long-term bonds
    "IEF": 0.15,                   # intermediate bonds
    "GLD": 0.075,                  # gold
    "DJP": 0.075,                  # commodities (DJP, not DBC — DBC's OY roll tracks
                                   #   ^BCOM only 0.878 and no seeded portfolio holds it;
                                   #   DJP splices cleanly to 1991 and IS what portfolios hold)
}
# vs_benchmark = portfolio total_return − ALL_WEATHER_BENCHMARK total_return
# over the same window (same NAV conventions as any portfolio).

# HISTORY_PROXIES (as SHIPPED — mirror of db/seed_data.py, which is the
# authoritative source) — longer-history TOTAL-RETURN series spliced BEFORE each
# ETF's inception so the tradable backtest/benchmark/replay can reach back to
# ~1991 (35y: dot-com cycle + the 1994 bond crash), not ETF inception (~2004-06).
# BACKTEST-ONLY: proxies are mutual funds / indices, NOT tradable — the LIVE
# fetcher uses the ETF only. All entries below were verified live at M2 build
# time (several pre-build guesses were corrected then — see the per-line notes).
HISTORY_PROXIES = {                 # etf : (proxy, source, inception)
    "SPY": ("VFINX", "yahoo", 1976),  # Vanguard 500 (total-return fund) — older than SPY
    "VTI": ("VFINX", "yahoo", 1976),  #   (equity class proxy)
    "TLT": ("VUSTX", "yahoo", 1986),  # Vanguard Long-Term Treasury
    "IEF": ("VFITX", "yahoo", 1986),  # Vanguard Intermediate-Term Treasury (was VBMFX —
                                      #   VFITX is a cleaner 7-10y match, 0.945 vs 0.911)
    "SHY": ("VFISX", "yahoo", 1991),  # Vanguard Short-Term Treasury — validated at MONTHLY
                                      #   resolution (0.963); daily too noisy at SHY's low vol
    "TIP": ("VIPSX", "yahoo", 2000),  # Vanguard Inflation-Protected — HARD floor
                                      #   (US TIPS did not exist before 1997)
    "GLD": ("LBMA_GOLD_AM", "lbma", 1968),  # LBMA AM gold fixing, own feed (FRED's
                                      #   GOLDAMGBD228NLBM was discontinued ~2021) — validated
                                      #   at MONTHLY resolution (0.957; fixing-time daily noise)
    "DBC": ("^BCOM", "yahoo", 1991),  # Bloomberg Commodity Index (SPGSCITR unavailable free;
    "DJP": ("^BCOM", "yahoo", 1991),  #   DBC's own OY roll only 0.878 → DBC held by nothing)
    "EFA": ("FDIVX", "yahoo", 1991),  # Fidelity Diversified Intl — clears the standard 0.95
}                                     #   bar (0.954), no exception needed
# (No BIL entry: the US_TBILL sleeve is the synthetic 'cash' asset, not an ETF —
#  BIL was retired, no viable proxy at any resolution tested.)
# SPLICE RULE: work in RETURNS, not levels. series(t) = proxy total-return for
#   t < ETF.inception, ETF adjusted-close return for t >= inception; then
#   cumulate. RATIO-CHAIN at the join (rescale so the level is continuous — no
#   step). ARTIFACT GATE (#3, verified at M2): in the OVERLAP window (proxy AND
#   ETF both live, ≥1y after inception) assert return correlation ≥ 0.94 (0.95
#   standard; the relaxed 0.94 covers only the named IEF/TIP mutual-fund-tracking
#   cases) and the 99.9th-percentile |return gap| ≤ 3σ of the pair's own return
#   volatility; a failing pair is rejected (fall back to a shorter floor) rather
#   than silently splicing an artifact. GLD/SHY validate on a MONTHLY-resampled
#   view (daily returns too noisy) but construct from NATIVE daily data.
# TRADABLE FLOOR (as shipped): equities 1976 · long/intermediate bonds 1986 ·
#   gold 1968 · commodities 1991 (^BCOM) · intl equity 1991 (EFA) → the All
#   Weather benchmark (VTI/TLT/IEF/GLD/DJP, no TIPS) clears 1991 with MARGIN.
#   TIPS-holding portfolios floor at 2000; liquidity-conditioned invariants at
#   ~2002 (WALCL). The synthetic 'cash' sleeve accrues from ^IRX, floors 1960.
```

---

## Phase 1bis — LLM runtime + embeddings (thin — no homemade abstraction)
*Estimated: 0.25 day*

**PydanticAI IS the abstraction** (stack table): no `BaseLLMClient` ABC, no
client factory, no wrapper layer. Two `pydantic_ai.Agent` instances
configured from `.env`:

- **Planner agent** — `PLANNER_MODEL` via OpenRouter (OpenAI-compatible
  provider), thinking budgets per call; structured outputs
  (`QueryStrategies`, `PlannerContext`, `PostPlannerResult`).
- **Worker agent** — `WORKER_MODEL` via OpenRouter; output_type=`WorkerResult`;
  the 3 bridged tools registered as PydanticAI tools with deps injection
  (`_db` lives in deps, never exposed — same least-privilege guarantees).

**Robustness policy (small-model reality, referenced as "Phase 1bis policy"):**
every structured output is Pydantic-validated; on validation error retry
once with the error message appended; on second failure raise
`PlannerOutputError` → chain aborts with ErrorEvent — never silently
continue.

### Task 1bis.1 — `corpus/embedding.py` (in-process, no daemon)

`InProcessEmbedder.encode(texts) -> np.ndarray` — `sentence-transformers`,
model pinned in `.env` (`EMBEDDING_MODEL`, default `all-MiniLM-L6-v2`,
**384 dims**; swap for a multilingual variant if French deposits dominate —
dimension is read from the model, stored in `system_thresholds` at seed and
asserted at startup). Invariant embedding input = `title + "\n" +
description`. Replaces the former Ollama service — one moving part less
(no daemon to run, nothing to be dead after a laptop wake).

**Done when:** Worker agent round-trip with a recorded fixture returns a
valid `WorkerResult`; `encode()` returns a 384-dim vector; cosine floor
`vector_similarity_min` re-calibrated on a 20-pair sanity set at seed.

---

## Phase 1ter — UC0 Seed (graph + corpus + first snapshot)
*Estimated: 1.5 days*

Run: `uv run python -m investment.seed [--no-curate]` — idempotent (UPSERT on
all vertices and edges). Full step list in USE_CASES.md UC0 (14 steps,
including **historical Regime materialization** — step 10 — and the
**initial curation pass** — step 6b, DEFAULT when a corpus is present, the
only LLM step in UC0: extracts author-tiered invariant candidates from the
deposited books/articles, matured mechanically over 35y — no user validation
(ADR-006)).

### Task 1ter.1 — Framework seed

```python
FRAMEWORKS = [
    {"id": "4seasons", "name": "Ray Dalio 4 Seasons",
     "description": "Growth × inflation matrix",
     "enabled": True, "accuracy": None,
     "trace": "Primary framework for V1 — see Dalio Principles."},
    # Optional metadata-only (enabled=false):
    {"id": "permanent",        "name": "Browne Permanent",
     "enabled": False, "accuracy": None,
     "trace": "Reference framework; not yet active in V1."},
    {"id": "liquidity-cycle",  "name": "Global Liquidity Cycle",
     "enabled": False, "accuracy": None,
     "trace": "Reference framework; not yet active in V1."},
]
```

### Task 1ter.2 — RegimeType seed (5 types, seeded once, never mutated)

```python
# `description` carries the narrative (RegimeType is TRACE_EXEMPT).
# Growth axis = GROWTH_COMPOSITE (not PMI — see IMPROVEMENTS I-20 resolution).
REGIME_TYPES = [
    {"id": "rising-growth-falling-inflation", "name": "Goldilocks",
     "framework_id": "4seasons", "aliases": [],
     "description": "Growth composite rising and CPI YoY decelerating — goldilocks."},
    {"id": "rising-growth-rising-inflation",  "name": "Overheating",
     "framework_id": "4seasons", "aliases": ["overheating"],
     "description": "Growth composite rising with CPI YoY accelerating — late cycle."},
    {"id": "falling-growth-rising-inflation", "name": "Stagflation",
     "framework_id": "4seasons", "aliases": ["stagflation"],
     "description": "Growth composite falling with CPI YoY > 2.5 and accelerating."},
    {"id": "falling-growth-falling-inflation","name": "Disinflation/Recession",
     "framework_id": "4seasons", "aliases": [],
     "description": "Growth composite falling and CPI YoY decelerating; deflation may layer as tag."},
    {"id": "uncertain",                        "name": "Uncertain",
     "framework_id": "4seasons", "aliases": [],
     "description": "Contradictory or straddled indicators (any flat axis)."},
]
```

### Task 1ter.3 — Invariant seed (6 minimum, status=proposed → matured at M5)

Each seeded invariant carries a machine-readable `condition` + `effect` (the
confrontation driver — ARCHITECTURE "Birth maturation"). They are seeded
`status='proposed'`; M5 birth maturation over 35y promotes them to
`integrated` iff they pass (N_min/θ, not refuted) — belief does not grant
integration, history does (ADR-006). `regime:*` tags, if present, use
RegimeType ids but are THEMATIC/retrieval only, NOT the confrontation driver.

```python
INVARIANTS = [
    {"id": "inv-inflation-persistence-tips",
     "title": "Persistent inflation favors TIPS, commodities, and gold",
     "description": "When CPI YoY > 2.5% and speed > 0, real yields fall and "
                    "TIPS/gold/commodities outperform nominal bonds.",
     "example": "2021-2022: TIP +2.3% while TLT -26%.",
     "source": "Dalio — Principles for Navigating Big Debt Crises, ch. inflation",
     "author": "dalio", "status": "proposed",
     "condition": [{"signal": "inflation", "feature": "level", "op": ">", "value": 2.5},
                   {"signal": "inflation", "feature": "speed", "op": ">", "value": 0}],
     "effect": {"handle": "asset-class:inflation-protected", "metric": "return",
                "method": "cross_class", "direction": "outperform"},
     "tags": ["tips", "inflation", "gold",
              "asset:TIP", "asset:GLD", "indicator:real-yield",
              "regime:falling-growth-rising-inflation",
              "regime:rising-growth-rising-inflation"],
     "weight_initial": 0.85, "floor_weight": 0.05,
     "trace": "Dalio Principles; chapter on inflation hedges."},
    {"id": "inv-falling-growth-duration",
     "title": "Falling growth favors duration and cash-like defense",
     "description": "Contracting growth with rate-cut expectations supports long "
                    "duration (TLT) and the cash sleeve.",
     "example": "2008 H2, 2019 H2: TLT strongly positive as growth rolled over.",
     "source": "Dalio — Principles for Navigating Big Debt Crises, ch. recession",
     "author": "dalio", "status": "proposed",
     "condition": [{"signal": "growth", "feature": "speed", "op": "<", "value": 0}],
     "effect": {"handle": "asset-class:bonds", "metric": "return",
                "method": "cross_class", "direction": "outperform"},
     "tags": ["duration", "recession",
              "asset:TLT", "asset:cash",
              "regime:falling-growth-falling-inflation"],
     "weight_initial": 0.80, "floor_weight": 0.05,
     "trace": "Dalio Principles; recession playbook."},
    {"id": "inv-rising-growth-equities",
     "title": "Rising growth favors equity exposure",
     "description": "Expanding growth with positive earnings revisions supports "
                    "broad equity beta (SPY/VTI).",
     "example": "2016-2018, 2023-2024 expansions.",
     "source": "Standard cycle finance; multi-decade empirical regularity",
     "author": "dalio", "status": "proposed",
     "condition": [{"signal": "growth", "feature": "speed", "op": ">", "value": 0}],
     "effect": {"handle": "asset-class:equities", "metric": "return",
                "method": "cross_class", "direction": "outperform"},
     "tags": ["equities", "growth",
              "asset:SPY", "asset:VTI",
              "regime:rising-growth-falling-inflation",
              "regime:rising-growth-rising-inflation"],
     "weight_initial": 0.80, "floor_weight": 0.05,
     "trace": "Standard cycle finance."},
    {"id": "inv-liquidity-tightening-risk",
     "title": "Tightening global liquidity pressures risk assets",
     "description": "GLOBAL_LIQUIDITY level < 100 with speed < 0 historically "
                    "compresses risk-asset multiples.",
     "example": "2018 QT, 2022 tightening.",
     "source": "Howard Marks — memos on cycles and liquidity (multiple, 2008-2023)",
     "author": "marks", "status": "proposed",
     "condition": [{"signal": "liquidity", "feature": "level", "op": "<", "value": 100},
                   {"signal": "liquidity", "feature": "speed", "op": "<", "value": 0}],
     "effect": {"handle": "asset-class:equities", "metric": "return",
                "method": "cross_class", "direction": "underperform"},
     "tags": ["liquidity", "risk",
              "indicator:global-liquidity"],
     "weight_initial": 0.75, "floor_weight": 0.05,
     "trace": "Howard Marks memos on cycles and liquidity."},
    {"id": "inv-liquidity-easing-risk",
     "title": "Easing global liquidity supports risk assets",
     "description": "GLOBAL_LIQUIDITY speed > 0 historically expands risk-asset "
                    "multiples.",
     "example": "2020-2021 QE.",
     "source": "Howard Marks — memos on cycles and liquidity (multiple, 2008-2023)",
     "author": "marks", "status": "proposed",
     "condition": [{"signal": "liquidity", "feature": "speed", "op": ">", "value": 0}],
     "effect": {"handle": "asset-class:equities", "metric": "return",
                "method": "cross_class", "direction": "outperform"},
     "tags": ["liquidity", "risk",
              "indicator:global-liquidity"],
     "weight_initial": 0.75, "floor_weight": 0.05,
     "trace": "Howard Marks memos on cycles and liquidity."},
    {"id": "inv-diversification-drawdown",
     "title": "Diversification lowers drawdown but dilutes upside",
     "description": "Cross-asset diversification reduces max_drawdown at the "
                    "cost of upside capture in single-regime bull runs.",
     "example": "2008: 60/40 -30% vs All Weather ~-12%.",
     "source": "Dalio — All Weather framework documentation",
     "author": "dalio", "status": "proposed",
     "condition": [],
     "effect": {"handle": "strategy:four-seasons-rp", "metric": "max_drawdown",
                "method": "cross_strategy", "direction": "outperform"},
     "tags": ["diversification", "drawdown",
              "indicator:max_drawdown", "phase:accumulation"],
     "weight_initial": 0.70, "floor_weight": 0.05,
     "trace": "Dalio Principles; All Weather chapter (always-clock; lower "
              "drawdown than the other strategies)."},
]
```

### Task 1ter.4 — Strategy seed (`seed_data.STRATEGIES`, all enabled)

Strategy ids never collide with Framework ids. `framework_id` = evaluation
lens (single active framework in V1), not intellectual origin. Every
`conditions` indicator is computable from MarketData/Regime, with ≥1
orthogonal to the regime definition.

```python
STRATEGIES = [
    {"id": "four-seasons-rp",
     "title": "4 Seasons Dalio Risk Parity",
     "description": "Risk-parity baseline allocating across stocks, long bonds, "
                    "TIPS, gold and commodities to perform in every quadrant.",
     "regime_type_id": None, "framework_id": "4seasons",
     "status": "active", "enabled": True, "conviction": 65,
     "conditions": "applicable to all regimes; orthogonal: ^VIX level < 30",
     "trace": "Risk parity baseline."},
    {"id": "permanent-browne",
     "title": "Permanent Portfolio Browne",
     "description": "Browne 25/25/25/25 across stocks, long bonds, gold and cash; "
                    "simplicity baseline with low historical drawdown.",
     "regime_type_id": None, "framework_id": "4seasons",
     "status": "active", "enabled": True, "conviction": 55,
     "conditions": "regime = uncertain OR regime confidence < 60; "
                   "orthogonal: ^VIX level > 20",
     "trace": "Simplicity baseline; low historical drawdown."},
    {"id": "barbell-taleb",
     "title": "Barbell Taleb",
     "description": "~85% safety (short/intermediate Treasuries plus cash, split "
                    "across SHY/cash/IEF to respect the 40% single-asset cap) + ~15% "
                    "convexity (equity sleeve) to capture upside while bounding downside.",
     "regime_type_id": None, "framework_id": "4seasons",
     "status": "active", "enabled": True, "conviction": 45,
     "conditions": "orthogonal: ^VIX level > 25 (tail risk elevated)",
     "trace": "85% safety + 15% convexity."},
    {"id": "momentum-macro",
     "title": "Momentum Macro",
     "description": "Dynamic rotation by detected regime; tilts toward the "
                    "asset class with strongest current macro momentum.",
     "regime_type_id": None, "framework_id": "4seasons",
     "status": "active", "enabled": True, "conviction": 50,
     "conditions": "regime stable >= 60 days; orthogonal: SPY 90d return > 0",
     "trace": "Dynamic rotation by detected regime."},
]

BACKED_BY_EDGES = [
    ("four-seasons-rp",  "inv-diversification-drawdown"),
    ("four-seasons-rp",  "inv-inflation-persistence-tips"),
    ("permanent-browne", "inv-diversification-drawdown"),
    ("barbell-taleb",    "inv-falling-growth-duration"),
    ("momentum-macro",   "inv-rising-growth-equities"),
    ("momentum-macro",   "inv-liquidity-easing-risk"),
]
```

### Task 1ter.5 — Scenario seed (3 per Strategy = 12)

```python
SCENARIOS = [
    # four-seasons-rp (strategy_id used only to build the HAS_SCENARIO edge)
    {"id": "sc-4s-bull", "strategy_id": "four-seasons-rp", "name": "bull",
     "probability": 35,
     "triggers": ["CPI_YOY < 2.5", "GROWTH_COMPOSITE > 102", "Fed dovish"],
     "target_allocation": {"SPY": 35, "TLT": 25, "GLD": 15, "TIP": 15, "DJP": 5, "cash": 5},
     "currency": "USD", "trace": "Goldilocks scenario for 4 Seasons."},
    {"id": "sc-4s-base", "strategy_id": "four-seasons-rp", "name": "base",
     "probability": 45,
     "triggers": ["CPI_YOY 2.5-3.5", "Fed pause"],
     "target_allocation": {"SPY": 30, "TLT": 30, "GLD": 10, "TIP": 20, "DJP": 7.5, "cash": 2.5},
     "currency": "USD", "trace": "Base case for 4 Seasons."},
    {"id": "sc-4s-bear", "strategy_id": "four-seasons-rp", "name": "bear",
     "probability": 20,
     "triggers": ["^VIX > 25", "CPI_YOY > 4 AND GROWTH_COMPOSITE < 98"],
     "target_allocation": {"TIP": 30, "GLD": 25, "DJP": 15, "SPY": 10, "TLT": 10, "cash": 10},
     "currency": "USD", "trace": "Stagflation/stress scenario."},
    # ... 9 more for permanent-browne, barbell-taleb, momentum-macro
]
# Numeric triggers follow the grammar "<TICKER|ALIAS> <op> <number>" and are
# evaluated by the weekly Monday 08:35 job; free-text triggers ("Fed dovish")
# are Worker-interpreted weekly (IMPROVEMENTS I-22).
```

### Task 1ter.6 — Portfolio seed (7 portfolios, exactly one defender=true)

**All allocations comply with the binding user caps. Per-portfolio rules may
only be STRICTER, which is what the 40% / -15% written on every row below now
is: ADR-007 raised the user caps to max single asset 50% / max drawdown -25%
for the deliberately concentrated market-signal books and the
accumulation-horizon stack (CLAUDE.md "Binding caps" is authoritative). The
seeded Dalio portfolios keep the tighter pair they were calibrated with — they
are the retained bridge, not the live path — so nothing below changes, but
"the BINDING user caps" is no longer what these two numbers are.**

```python
PORTFOLIOS = [
    {"id": "4s-balanced-defender",
     "name": "4 Seasons Balanced Defender",
     "framework_id": "4seasons", "defender": True, "enabled": True,
     "currency": "CHF", "benchmark": "all-weather-USD",
     "allocation": {"TIP": 20, "TLT": 30, "GLD": 10, "DJP": 7.5, "SPY": 30, "cash": 2.5},
     "max_drawdown_rule": -15.0, "max_single_asset_pct": 40.0,
     "phase": "accumulation", "fx_usd_exposure": 97.5,
     "trace": "Initial defender — standard 4 Seasons balanced."},
    {"id": "4s-stagflation-defensive",
     "name": "4 Seasons Stagflation Defensive",
     "framework_id": "4seasons", "defender": False, "enabled": True,
     "currency": "CHF", "benchmark": "all-weather-USD",
     "allocation": {"TIP": 30, "GLD": 25, "DJP": 15, "SPY": 10, "TLT": 10, "cash": 10},
     "max_drawdown_rule": -15.0, "max_single_asset_pct": 40.0,
     "phase": "accumulation", "fx_usd_exposure": 97.5,
     "trace": "Designed for falling-growth-rising-inflation."},
    {"id": "4s-rising-growth-equities",
     "name": "4 Seasons Rising-Growth Equity Tilt",
     "framework_id": "4seasons", "defender": False, "enabled": True,
     "currency": "CHF", "benchmark": "all-weather-USD",
     "allocation": {"SPY": 40, "EFA": 10, "TLT": 15, "GLD": 10, "TIP": 15, "DJP": 5, "cash": 5},
     "max_drawdown_rule": -15.0, "max_single_asset_pct": 40.0,
     "phase": "accumulation", "fx_usd_exposure": 95.0,
     "trace": "Designed for rising-growth quadrants. SPY capped at the "
              "binding 40% user rule; EFA adds intl diversification."},
    {"id": "4s-falling-growth-defensive",
     "name": "4 Seasons Falling-Growth Defensive",
     "framework_id": "4seasons", "defender": False, "enabled": True,
     "currency": "CHF", "benchmark": "all-weather-USD",
     "allocation": {"TLT": 40, "IEF": 20, "GLD": 15, "SPY": 15, "cash": 10},
     "max_drawdown_rule": -15.0, "max_single_asset_pct": 40.0,
     "phase": "accumulation", "fx_usd_exposure": 95.0,
     "trace": "Designed for falling-growth-falling-inflation."},
    {"id": "permanent-balanced",
     "name": "Permanent Portfolio Balanced",
     "framework_id": "4seasons", "defender": False, "enabled": True,
     "currency": "CHF", "benchmark": "all-weather-USD",
     "allocation": {"SPY": 25, "TLT": 25, "GLD": 25, "cash": 25},
     "max_drawdown_rule": -15.0, "max_single_asset_pct": 30.0,   # stricter — OK
     "phase": "accumulation", "fx_usd_exposure": 75.0,
     "trace": "Browne 25/25/25/25; framework-neutral."},
    {"id": "barbell-defensive",
     "name": "Barbell Taleb Defensive",
     "framework_id": "4seasons", "defender": False, "enabled": True,
     "currency": "CHF", "benchmark": "all-weather-USD",
     "allocation": {"SHY": 35, "cash": 30, "IEF": 20, "SPY": 15},
     "max_drawdown_rule": -10.0,          # stricter than user rule — OK
     "max_single_asset_pct": 40.0,        # was 70 — now complies with binding cap
     "phase": "accumulation", "fx_usd_exposure": 100.0,
     "trace": "85% safety split across SHY/cash/IEF (binding 40% cap) + 15% convex."},
    {"id": "momentum-macro-rotation",
     "name": "Momentum Macro Rotation",
     "framework_id": "4seasons", "defender": False, "enabled": True,
     "currency": "CHF", "benchmark": "all-weather-USD",
     "allocation": {"SPY": 40, "TLT": 30, "GLD": 15, "DJP": 10, "cash": 5},
     "max_drawdown_rule": -15.0, "max_single_asset_pct": 40.0,
     "phase": "accumulation", "fx_usd_exposure": 100.0,
     "trace": "Dynamic; current allocation reflects last regime."},
]

HOLDS_EDGES = [
    ("4s-balanced-defender",       "four-seasons-rp",  True),
    ("4s-stagflation-defensive",   "four-seasons-rp",  True),
    ("4s-rising-growth-equities",  "four-seasons-rp",  True),
    ("4s-falling-growth-defensive","four-seasons-rp",  True),
    ("permanent-balanced",         "permanent-browne", True),
    ("barbell-defensive",          "barbell-taleb",    True),
    ("momentum-macro-rotation",    "momentum-macro",   True),
]

DESIGNED_FOR_EDGES = [
    ("4s-stagflation-defensive",   "falling-growth-rising-inflation",  "Designed for stagflation regime."),
    ("4s-rising-growth-equities",  "rising-growth-rising-inflation",   "Designed for rising-growth quadrants."),
    ("4s-rising-growth-equities",  "rising-growth-falling-inflation",  "Designed for rising-growth quadrants."),
    ("4s-falling-growth-defensive","falling-growth-falling-inflation", "Designed for disinflation/recession."),
    # 4s-balanced-defender, permanent-balanced, barbell-defensive,
    # momentum-macro-rotation: no DESIGNED_FOR edge (framework-neutral or dynamic).
]
```

### Task 1ter.7 — Time-series, historical regimes, and snapshot bootstrap

```python
# 1. MarketData TS backfill: 35y for FRED/composites (→1991); ETFs from
#    inception (SPY 1993, GLD/TLT/TIP 2002-04, DJP 2006), SPLICED with
#    HISTORY_PROXIES (as shipped — db/seed_data.py: VFINX 1976; VUSTX/VFITX
#    1986; LBMA gold feed 1968; commodities ^BCOM 1991) back to ~1991 for the
#    tradable/benchmark layer. The US_TBILL sleeve is the synthetic 'cash'
#    asset (no ETF splice). Apply per-series transforms
#    (DATA_MODELS.md), compute level/speed/acceleration.
#    GROWTH_COMPOSITE (market/growth.py) and GLOBAL_LIQUIDITY
#    (market/liquidity.py) computed over the full history.
#
# 2. HISTORICAL REGIME MATERIALIZATION: run RegimeDetector over the full
#    35y macro backfill (→1991). One Regime vertex per episode (is_current=false,
#    end_date set, confidence from the formula, events filled from the
#    triggering rows). Set is_current=true on the ongoing final instance.
#    → This is what makes IN_REGIME edges and FAVORS n_periods meaningful.
#
# 3. Backtests: for each (Strategy × RegimeType) cell with >=
#    min_backtest_periods historical instances: synthetic backtest of the
#    strategy's prescribed allocation over each instance (NAV conventions of
#    DATA_MODELS.md) → Backtest vertex + TESTED_IN + IN_REGIME edges;
#    aggregate into RegimeType -[FAVORS]-> Strategy (mean of per-instance
#    indicators, n_periods = instance count).
#
# 4. PortfolioNAV TS: synthetic NAV per portfolio from the date all
#    constituents exist — constant weights, MONTHLY rebalancing, cash accrues
#    at ^IRX (pinned conventions). daily_return, sharpe/sortino/calmar_rolling
#    (756d), drawdown, vs_benchmark.
#
# 5. portfolio_weekly_snapshot: one row per enabled Portfolio for the seed
#    date; rank by sortino_rolling DESC, tie-break calmar_rolling DESC then
#    max_drawdown; a record under 36 months last; market_context, returns,
#    gap_to_defender (null for defender), recommendation='maintain'.
#
# 6. SeedEvent → EventLog with full inventory and schema_version.
```

**Done when:** schema populated; historical Regime instances exist; FAVORS
edges have n_periods ≥ 1; first snapshot row visible; SeedEvent in EventLog.

---

## Phase 2 — Market Data (catch-up)
*Estimated: 1 day*

### Task 2.1 — Market fetcher

**`src/investment/market/fetcher.py`** — Yahoo Finance + FRED, driven by the
`allowed_tickers` documents (source + transform + availability_lag_days
columns). 35y backfill + catch-up incremental (all days since last run —
Monday chain 08:00, and on-demand as the UC9 prelude). `time.sleep(0.5)` between Yahoo
tickers (rate limit). Retry 3× with exponential backoff (60s base); on final
failure → ErrorEvent + Telegram alert, and the affected series keeps its
last value (forward-fill ≤ 5 trading days per the missing-data convention).

**As-known-at-ts dating (ADR-003):** the backfill fetches ALFRED
**first-release** vintages for the revised series (INDPRO; CPIAUCSL, UNRATE)
via `fetch_alfred_first_release(series)` (same FRED API,
`realtime_start/realtime_end` parameters), and indexes every macro
observation at its publication date (`realtime_start`; fallback
`reference_date + availability_lag_days`). The incremental catch-up path needs
no special handling — what it fetches at publication IS the first release.
Composites (GROWTH_COMPOSITE, GLOBAL_LIQUIDITY) are computed from these
as-known rows.

### Task 2.2 — Derivatives + composites

**`derivatives.py`**
```python
def compute_derivatives(series: pd.Series, lookback_days: int) -> pd.DataFrame:
    """level, speed (1st diff over lookback), acceleration (diff of speed).
    Monthly series (CPI, UNRATE, INDPRO, composites): lookback = 1 observation.
    Daily series: lookback = derivative_lookback_short (30d)."""

def apply_transform(series: pd.Series, transform: str) -> pd.Series:
    """'none' | 'yoy_pct' (12m percent change) | 'composite' (passthrough)."""
```

**`growth.py`** — GROWTH_COMPOSITE (the 4 Seasons growth axis; replaces ISM
PMI — automatic, free, perennial):
```python
def compute_growth_composite(indpro: pd.Series, unrate: pd.Series) -> pd.Series:
    """z(INDPRO YoY, 10y trailing) − z(Δ3m UNRATE, 10y trailing), halved,
    rebased: level = 100 + 10 × raw. >100 expansion, <100 contraction."""
```

**`liquidity.py`** — GLOBAL_LIQUIDITY:
```python
def compute_global_liquidity(components: dict[str, pd.Series]) -> pd.Series:
    """Per component: USD-convert, z-score over 5y trailing. level = 100 +
    10 × mean(z). Persisted as MarketData ticker='GLOBAL_LIQUIDITY'."""
```

### Task 2.3 — Regime detector

**`regime.py`** — implements the formal algorithm in
ARCHITECTURE.md (axis classification, hysteresis
`regime_confirm_prints`, confidence formula, tag derivation, is_current
uniqueness in one transaction). Emits **RegimeEvent → EventLog BEFORE**
touching the Regime vertex, and only when regime/confidence-band/tags change.
ONE state-machine step per NEW monthly print — `detector.step(print_set)`
with candidate state persisted in `detector_state`; PIT by construction. FOUR callers: UC0 35y
materialization and the Phase 9 replay iterate step() over the archive;
the Monday 08:00 catch-up and the on-demand UC9 prelude call it on the
prints that arrived since the last run (usually 0-1 — the axes only change
on print days, so processing-time detection is exact, not approximate).

**Done when:** `detector.detect(db)` creates/updates a Regime vertex with
`is_current=true`, hysteresis verified on synthetic flip-flop data, and
iterated step() yields ≥ 10 episodes on the 35y backfill and, on a 7-day
window, produces byte-identical Regime state to a hypothetical daily run.

---

## Phase 3 — Corpus Parser + Knowledge Search
*Estimated: 1 day*

### Task 3.1 — `corpus/ingester.py` + `corpus/watcher.py` (single pipeline: watcher AND UC0 seed)

```python
class CorpusIngester:
    async def ingest_file(self, path: Path) -> Document:
        """Dispatch by extension: .pdf (pypdf), .txt/.md, .url (fetch + strip
        boilerplate), kindle .csv. Chunking: ~1000 chars, 150 overlap,
        page-tracked. Embeddings via InProcessEmbedder (384).
        Order per batch: IngestionEvent → Document vertex → Passage vertices
        (+ CONTAINS) → SUPPORTS edges."""

    async def link_supports(self, passage) -> None:
        """cosine over the in-RAM invariant embedding matrix; similarity >=
        vector_similarity_min (0.35) → SUPPORTS edge (strength=similarity,
        excerpt=first 100 chars)."""
```

**`corpus/watcher.py`** — event-driven, no nightly cron (ADR-002): asyncio
task polling `INBOX_PATH` every 60s. When new files appear AND the newest
mtime is ≥ `inbox_quiet_seconds` (300) old — the quiet period lets a batch
of drops finish — ingest the batch, move processed files to `SOURCES_PATH`,
then invoke the curator if ≥1 new Document was created. First scan
at app start drains deposits made while the Mac was off. Failures move the
file to `inbox/failed/` + ErrorEvent (never crash the loop).

### Task 3.2 — `watch/event_watch.py` (UC3 Event Watch)

NOT a feed vacuum (general RSS stays out — I-9/I-26): a narrow weekly watch
over PINNED official sources — a static `EVENT_SOURCES` constant in
`event_watch.py` (`[{name, url, domain}]`, seeded Fed/ECB/SNB press
endpoints, the BoJ replacing the SNB on 2026-11-08; URLs pinned at implementation, never guessed). Changing sources
= editing the constant; complexify to a runtime table only if editing via
UC9 ever becomes a real need (guiding principle). Flow per USE_CASES UC3:
fetch new items (dedupe by URL hash against existing Document
source_paths — no state table) →
LLM triage via the curator (`skill-triage-events.md`: major vs
routine, routine discarded) → major → Document(kind=event) with summary,
entities, and enrichment (the official page's text via the **bounded fetch**
restricted to the EVENT_SOURCES domains + model knowledge; nothing asked of
the owner — 2026-10-18) → ingested SYNCHRONOUSLY via CorpusIngester so the UC4
sweep sees it minutes later.

The user note channel stays as a complement: the Telegram bot saves any
plain-text message as `inbox/<ts>-note.md` (kind=note) — picked up by the
watcher within ~5 min.

**Done when:** a Dalio PDF produces Document + Passages with embeddings, and
≥1 SUPPORTS edge lands on a seeded invariant; a plain-text Telegram note
becomes a Document(kind=note) with Passages.

---

## Phase 4 — Planner
*Estimated: 2 days*

### Task 4.1 — `planner/pre.py`

Implements the 4 steps of ARCHITECTURE "Detailed Planner Steps":

```python
class PlannerPre:
    async def run(self, trigger: str, history: list) -> tuple[PlannerContext, dict]:
        # PYTHON — BASELINE (mechanical, no LLM): asyncio.gather (5 queries):
        #   ① Current Regime + global liquidity latest row
        #   ② Ranked snapshot rows (LATEST date — Monday's ranking when
        #      re-run ad-hoc mid-week)
        #   ③ Scenarios + week-over-week shift (LAG on scenario_probability)
        #   ④ Invariants, 3 RELEVANCE buckets (integrated first, then the
        #      'proposed' candidates a checkpoint has judged; K=8 each,
        #      ≤20 after dedup): tag regime:<current> | asset:/asset-class:
        #      matching defender+challenger allocations | global top by
        #      weight_effective — weight alone would surface the same Dalio
        #      heavyweights forever, regime-blind
        #   ⑤ Last 3 Proposals (any status, incl. outcomes/rejections)
        #   ⑥ UC3 events read in the last 35 days (≤15): source, date, title,
        #      summary — in the Worker's context whatever Call 1a searches
        #      (owner, 2026-10-18)
        # CALL 1a — the Planner model sees baseline SUMMARY, forced tool_use
        #   "QueryStrategies" — the VARIABLE margin only:
        #   corpus_queries: list[str] (≤3)  — what to search in the corpus
        #     THIS week (regime shift? refuted invariant? rejected proposal?)
        #   zooms: list[Zoom] (≤3, whitelisted enum — never raw SQL):
        #     strategy_history(id) | invariant_confrontations(id) |
        #     regime_history(window) | proposal_thread(id)
        # PYTHON — embed corpus_queries → cosine over BOTH matrices:
        #   • passage matrix → top-k passages (+ their SUPPORTS-linked
        #     invariants)
        #   • invariant matrix DIRECTLY → top-k invariants — surfaces
        #     reference knowledge and agent-discovery invariants that have
        #     NO supporting passage (no SUPPORTS link to ride on)
        #   execute whitelisted zooms
        # CALL 1b — assemble_context tool → PlannerContext
        #   (contract: planner/skills/skill-build-context.md below)
        # Bridged tool closures built HERE (_db captured — never given to Worker);
        # returns (PlannerContext, tool_registry)
```

```python
class PlannerContext(BaseModel):
    regime: dict                  # type, aliases, confidence, tags, events
    global_liquidity: dict        # level, speed, state
    ranking: list[dict]           # snapshot rows incl. allocations
    scenarios: list[dict]         # per strategy, with computed shift
    top_invariants: list[dict]    # id, title, weight_effective, tags, author,
                              #   active (condition holds NOW)
                              #   — 3 relevance buckets (ACTIVE-now (condition
                              #   true) / assets / global weight), plus
                              #   SUPPORTS-linked invariants of the retrieved
                              #   passages. `active` lets the Worker weight what
                              #   applies to today's market.
    recent_proposals: list[dict]  # incl. outcome verdicts and
                              #   rejection_reason — the Worker sees how its
                              #   past proposals fared and why rejections
                              #   happened
    passages: list[dict]          # id, excerpt, similarity
    notes: str                    # Call 1b free-text framing
```

**Planner skill contracts** (`planner/skills/`):

- `skill-plan-context.md` (Call 1a) — pick corpus_queries from THIS week's
  deltas: regime change or candidate, biggest invariant weight movers,
  rejected/lost proposals, fresh event documents. Zooms only when the
  baseline summary shows an anomaly worth depth; **empty lists are valid
  answers** (a quiet week needs no extra context).
- `skill-build-context.md` (Call 1b) — inclusion rules for
  `top_invariants`: (i) ALWAYS include invariants cited by pending or
  recently-judged proposals (continuity with outcomes); (ii) prioritize
  invariants whose weight moved this week (fresh confrontations); (iii)
  dedupe across buckets and channels; (iv) final budget ~12-15, each with
  a one-line "why included" in `notes`; (v) NEVER invent — only ids present
  in the fetched pool. PlannerPre validates mechanically that every id in
  PlannerContext exists in the pool (unknown id → Phase 1bis retry policy).

Key queries (fixed):
```sql
-- FAVORS for the current regime:
SELECT s.*, f.sortino_rolling, f.sharpe_rolling, f.calmar_rolling
FROM regime r
JOIN favors f    ON f.from_id = r.regime_type_id
JOIN strategy s  ON s.id = f.to_id
WHERE r.is_current = 1 AND s.enabled = 1
ORDER BY f.sortino_rolling DESC;

-- Defender:
SELECT p.*, h.to_id AS primary_strategy, d.to_id AS designed_regime_type
FROM portfolio p
LEFT JOIN holds h        ON h.from_id = p.id AND h."primary" = 1
LEFT JOIN designed_for d ON d.from_id = p.id
WHERE p.defender = 1 AND p.enabled = 1;

-- Ranking:
SELECT * FROM portfolio_weekly_snapshot
WHERE date = (SELECT MAX(date) FROM portfolio_weekly_snapshot)
ORDER BY rank ASC;  -- latest ranking: today's on Monday; last Monday's for
                    -- an ad-hoc mid-week UC8 re-run (no snapshot rewrite)
```

### Task 4.2 — `planner/post.py`

CALL 2 (async, thinking=1024): input = WorkerResult + PlannerContext; forced
tool_use `extract_knowledge` → `PostPlannerResult {evaluations,
scenario_updates, confrontations, innovations, regime_notes}`. Rejects any
vertex payload with missing `trace` (ValueError). Pydantic validation with
1 retry (Phase 1bis policy).

**Guardrail contract (this is where hallucinations die):**
- every EvaluationDraft verdict must cite ≥1 `events` entry that matches a
  data point actually present in PlannerContext — a verdict with no
  traceable evidence is DOWNGRADED to 'neutral' and flagged in
  regime_notes;
- any reference to an unknown id (strategy, invariant, portfolio) is
  dropped and flagged;
- scenario_adjustments must name the qualitative trigger they interpret;
- contradictions between WorkerResult claims and baseline data → flagged
  in regime_notes (the digest shows them);
- irrecoverable incoherence → PlannerOutputError → ErrorEvent: the UC8
  step aborts (no proposals this week — digest says so), the chain's
  earlier mechanical steps stand.

**Done when:** on the seeded DB with a mocked LLM, PlannerContext builds in
<5s and PostPlannerResult round-trips.

---

## Phase 5 — Worker
*Estimated: 1.5 days*

### Task 5.1 — `worker/tools.py` (principle of least privilege)

```python
SQL_KEYWORD_BLACKLIST = {"INSERT", "UPDATE", "DELETE", "CREATE", "DROP",
                         "ALTER", "TRUNCATE", "GRANT"}  # reject if present
PORTFOLIO_ID_RE = r"^[a-z0-9][a-z0-9-]{0,49}$"
PORTFOLIO_EXPOSED_FIELDS = [
    "id", "name", "defender", "enabled", "allocation", "benchmark",
    "max_drawdown_rule", "max_single_asset_pct",
    "sharpe_rolling", "sortino_rolling", "calmar_rolling",
    "max_drawdown", "volatility",
    "return_3m", "return_6m", "return_1y", "return_3y", "return_5y",
]

async def db_query(stmt: str) -> list[dict]:
    """SQLite SQL, READ only (keyword blacklist); LIMIT enforced/injected
    at 20 rows."""

async def market_fetch(tickers: list[str], period: str) -> list[dict]:
    """tickers ⊆ allowed_tickers(active=true) — macro & composites included;
    max 30 rows total; returns (ts, ticker, level, speed, acceleration)."""

async def portfolio_check(portfolio_id: str) -> dict:
    """id regex-validated; returns PORTFOLIO_EXPOSED_FIELDS only."""
```

### Task 5.2 — `worker/worker.py` + skills

PydanticAI agent, model `WORKER_MODEL`, system prompt from ARCHITECTURE,
skills (markdown files) concatenated into the system context, output type
`WorkerResult` (schema in ARCHITECTURE). Tool-call budget `WORKER_TOOL_CALLS_LIMIT` (50 since 2026-11-29; 8 in the original spec, raised 2026-08-06 after the M8b run lost a decision date to a 9th call that was thoroughness, not a runaway). The number is per-MODEL, not per-spec (`worker/agent.py`). A spent budget gets ONE closing turn without tools, to answer from what was gathered (2026-12-13: the 51st call had thrown the paid run away); a closing turn that still calls a tool fails the step.

Skill files (each: purpose, inputs, method, output contract).

> **SUPERSEDED SHAPE (ADR-007) — the shipped set is THREE (four until 2026-10-04), not five, and leads
> with a skill this list does not contain.** The five below are one-per-capability
> of the PRE-PIVOT Worker, when the ranked defender/challenger duel WAS the
> allocation decision. It therefore has a skill for comparing challengers and
> NONE for reading the mechanical market-signal decision — which is now the
> Worker's only contribution to the live allocation (ADR-011). Implementing this
> list literally weights the prompt toward the path that no longer decides.
>
> Shipped in `worker/skills/`, ordered by `agent.SKILL_ORDER`:
> 1. `skill-read-market-signal.md` — NEW, the live path: read the mechanical
>    decision, say what the instrument cannot see, route a disagreement with the
>    RULE (not the month) into `innovations_proposed` as a `strategy_revision`.
>    Never re-pick the book or its weights.
> 2. `skill-evaluate-strategy.md` — unchanged below; the knowledge factory is
>    framework-agnostic and survives the pivot intact.
> 3. `skill-the-retained-bridge.md` — the other THREE merged: they are one job
>    (keeping the fallback honest) and decide nothing, so they get one file's
>    worth of the Worker's attention rather than three.

Original list, kept for the contracts it pins:
- `skill-evaluate-strategy.md` — verdict per enabled strategy from regime,
  FAVORS, scenario shifts, invariants → EvaluationDrafts. **Verdict
  contract** (verdicts feed confrontations, i.e. move invariant weights —
  hence written criteria): 'confirms' = current-regime data consistent with
  the strategy's conditions AND supportive FAVORS, with cited numbers;
  'invalidates' = explicit contradicting data (ticker + value cited);
  'weakens' = directional evidence against, not conclusive; 'neutral' =
  default when evidence is thin (never force a verdict);
  conviction_delta ∈ [-10, +10]; every non-neutral verdict cites ≥1
  concrete data point in events[].
- `skill-rank-portfolios.md` — EXPLAIN the mechanical ranking (never re-rank);
  flag records too short to compare and drawdown-rule exclusions.
- `skill-compare-vs-defender.md` — challenger gaps, downside-profile flags,
  switch commentary folded into `reasoning` (used as Proposal reasoning).
  > **RETAINED BRIDGE (ADR-007).** No live cycle emits a switch: the ranked
  > defender/challenger duel was superseded. Bridge/benchmark only.
- `skill-propose-reallocation.md` — WHEN active-scenario probability shifted
  > scenario_shift_trigger OR allocation drift vs blend target > 5pts:
  build proposed_allocation = current + 0.4×scenario_delta + 0.6×favors_delta,
  rounded to 2.5, renormalized to 100; cite ≥1 supporting invariant; explain
  the blend in reasoning. Otherwise return null.
  > **DELETED BY ADR-012 — the Worker does not allocate.** The paragraph above
  > describes a skill instruction that no longer ships: there is no
  > `reallocation_proposed` to fill, no `ReallocationProposal`, and no
  > `dispose_reallocation` to gate it. ADR-011's gate 0 (which refused any
  > cognitive reallocation aimed at a `TIME_VARYING_PORTFOLIOS` row) is subsumed
  > rather than repealed: with no cognitive allocation expressible, sovereignty
  > holds by construction. The blend itself survives as mechanics for the
  > retained bridge's replay (`gates.blend_allocation`). The Worker's whole
  > contribution is `market_signal_assessment` (a reading) plus
  > `innovations_proposed` (a rule challenge measured under ADR-006).
- `skill-interpret-invariants.md` — DELETED 2026-10-04. Its one live
  instruction (a `dormant` invariant is not evidence about today) is a sentence
  of the Worker's system prompt; the rest described an authority floor that no
  longer exists, tiers and reference notes the Worker is never handed, and a
  citation rule for the gate ADR-012 removed.

### Task 5.3 — UC4 knowledge curator (LLM)

`worker/curator.py` — same Worker model, NO bridged tools (input assembled
mechanically): new Passages since last run + their SUPPORTS-linked invariants
+ top invariants by weight. Skill: `skill-curate-knowledge.md`.

**Single-flight:** an asyncio lock serializes curator invocations — a
watcher batch landing during the Monday chain waits its turn.

**Re-embedding rule:** any curation that touches `title` or `description`
re-encodes the invariant's embedding in the SAME transaction (embedded text
= title + description — a stale vector degrades dedup and retrieval exactly
on the most active invariants).

**Four callers, one curator:**
1. event-driven — right after a watcher ingestion batch that created new
   Documents (a deposited book yields candidates within minutes);
2. weekly UC3 event triage (`skill-triage-events.md` — major/routine
   verdict + enrichment draft, Task 3.2);
3. weekly Monday 08:10 — sweep + re-curation of existing invariants;
4. UC0 seed batch (step 6b, default) — whole corpus, matured mechanically
   over 35y (no user gate — ADR-006).

Output:

```python
class InvariantCandidate(BaseModel):
    title: str
    description: str
    example: str
    source: str               # real provenance: "document#id, passage#id, p.N"
    author: Optional[str]     # = Document.author tier (dalio/marks/None) for
                              #   corpus extraction; 'system' ONLY for
                              #   market-pattern discoveries
    tags: list[str]           # incl. regime:<regime_type_id> when applicable
    condition: list[dict]     # WHEN active — ANDed predicates over REGISTRY
                              #   signals, {signal, feature, op, value}; empty
                              #   ⇒ 'always'. Express the FUNDAMENTAL driver, not
                              #   a surface correlate (real_rate<0, not
                              #   regime=stagflation). Derived signals (real_rate,
                              #   composites) are in the registry. If it cannot be
                              #   reduced to valid predicates over registry
                              #   signals → NOT a weighted invariant (ponctual fact)
    effect: Optional[dict]    # WHAT must hold when active — the VALUATION METHOD:
                              #   {handle, metric, method, direction}
                              #   handle ∈ asset:<t>|asset-class:<c>|strategy:<id>;
                              #   method ∈ cross_class|cross_strategy|absolute;
                              #   direction ∈ outperform|underperform.
                              #   empty ⇒ reference knowledge. Writeback VALIDATION
                              #   GATE demotes a malformed effect. See ARCHITECTURE
                              #   "Birth maturation" + DATA_MODELS Invariant
    supporting_passages: list[str]
    weight_initial: float     # proposed by the CURATOR (not the
                              #   Planner/Worker) within the author band
                              #   [initial_weight_min, initial_weight_max]
                              #   per evidence strength; Writeback CLAMPS
                              #   to the band
    suggested_backed_by: list[dict]  # [{strategy_id, strength}] — strength
                              #   proposed by the curator (default 0.5,
                              #   Writeback clamps to [0,1]); Writeback creates
                              #   the BACKED_BY edges at birth, mechanically
                              #   (without this, new invariants would never
                              #   enter the confrontation loop)

class CurationResult(BaseModel):
    curations: list[dict]     # AUTONOMOUS: description/example enrichment,
                              #   new SUPPORTS links on existing INTEGRATED
                              #   invariants (never weights directly — weights
                              #   are mechanical)
    invariant_candidates: list[InvariantCandidate]  # → DEDUP GATE (Writeback)
                              #   → status=proposed; floor from
                              #   invariant_author_config[author];
                              #   weight_initial clamped to the author band
    innovations_proposed: list[ImprovementProposal] # new_invariant /
                              #   new_strategy / schema / metric proposals
```

Persisted via Writeback (KnowledgeEvent → EventLog first). Curation vs
Innovation boundary and author-tier rule per ../CLAUDE.md. The same curator
serves the four callers above — for all of them the candidates mature
MECHANICALLY over 35y (no user validation — ADR-006); the UC0 seed pass runs
the same way (default; skip with `--no-curate` — see USE_CASES.md step 6b).

**Quality contract (`skill-curate-knowledge.md`) — what makes a candidate:**
- **falsifiable**: a condition → measurable effect, not a factual summary of
  a passage — and reducible to a machine-readable `condition` + `effect` over
  registry signals (else it is a ponctual fact, not a weighted invariant).
  Generalise to the FUNDAMENTAL driver + a valuation method, handle in the
  reference universe, picking the class with the CLEANEST relationship:
  "cash leads when real rates rise" → condition `[{real_rate, speed, >, 0}]`,
  effect `{asset-class:cash, return, cross_class, outperform}` (cash reprices
  up while duration/valuation classes are hurt — a crisper cross_class signal
  than "bonds underperform", since gold/TIPS suffer too);
- **general**: holds across ≥2 historical episodes, or carries an explicit
  rationale for why it should;
- **tagged**: ≥1 tag — namespaced where applicable (`regime:`, `asset:`,
  `asset-class:`, `indicator:`, `phase:`), free thematic otherwise
  (`economy`, `rates`, `forex`, `credit`, `liquidity`, `geopolitics`, …).
  Tags are THEMATIC/retrieval + context selection only; mechanical
  confrontation keys on `condition`/`effect`, NOT on tags;
- **evidenced**: a dated example + real provenance.
A candidate failing the contract is not emitted. This is what makes
candidates proportional to PRINCIPLES, not to chunks.

**Two-phase consolidation (multi-batch documents — UC0 seed, big deposits):**
extract per batch, then a CONSOLIDATION pass re-reads ALL of the document's
candidates, merges near-duplicates and re-ranks by evidence strength.
**NO hard cap** — a book with 30 genuine principles yields 30 candidates
(the quality contract + dedup gate are the convergence pressure, never an
arbitrary limit). Sanity alert: > `curation_sanity_ceiling` (40) candidates
for one document → consolidation re-runs with stricter merging and the
batch is FLAGGED in the digest / EventLog (paraphrase inflation likely) —
candidates are never silently dropped.

**Done when:** on the seeded DB, the Worker produces a complete WorkerResult
using only the 3 bridged tools; the curator enriches an existing invariant from
a new fixture passage without touching its weight. (The original wording asked
for `reallocation_proposed` populated by a bear-scenario fixture — ADR-012
removed the field, so completeness now means every REQUIRED key present, with
`innovations_proposed = []` said rather than omitted.)

---

## Phase 5bis — Mechanical Jobs
*Estimated: 1.5 days*

- `ratios.py` (Monday 08:00 catch-up) — NAV per pinned conventions
  (constant weights, monthly rebalance, cash at ^IRX) + all `*_rolling`
  indicators for EVERY day since the last run → PortfolioNAV TS (same
  numbers as a daily job, by construction — the conventions are
  deterministic). UC6 (08:45): update Portfolio vertices + ValuationEvent.
- `scenarios.py` (weekly Monday 08:35) — evaluate NUMERIC triggers only
  (grammar `<TICKER|ALIAS> <op> <number>`; unparseable → skipped,
  Worker-only); append current probabilities to ScenarioProbability TS
  (week-over-week shift = LAG on read, no stored column). Weekly:
  probability VALUES change only via Worker `scenario_adjustments`.
- `backtests.py` (weekly 08:30) — synthetic backtests per (Strategy ×
  RegimeType) over historical Regime instances; refresh FAVORS aggregates;
  extend benchmark_valuation (asset_class + strategy rows) with the new period.
- `invariants.py` (weekly 08:40 + event-driven) — implements the mechanical
  confrontation rule (ARCHITECTURE): CONDITION-gated, effect evaluated by its
  method vs benchmark_valuation (cross_class/cross_strategy) on completed
  condition-moments; + Evaluation/Proposal verdict propagation (condition-
  gated) → invariant_confrontations → update_invariant_weights() →
  Invariant.updated_at. Also runs mature_invariant() on every new birth.
- `snapshots.py` (weekly 08:50) — ranking per REVISION_NOTES rule
  (sortino DESC, calmar tie-break 0.02, max_drawdown final; a record
  under 36 months last; user-drawdown breach = defender/proposal exclusion flag) →
  snapshot rows + RankingEvent.
- `outcomes.py` (weekly 08:52) — the unified improvement cycle's measuring
  arm (full spec in ARCHITECTURE): `evaluate_proposals()` (outcome verdicts
  at +proposal_outcome_weeks, net of replay_cost_bps, → OutcomeEvent
  kind=proposal → Proposal.outcome;
  weekly paper-test tracking from paper_started), `score_scenarios()`
  (calibration at +scenario_calibration_weeks → scenario_calibration docs +
  OutcomeEvent kind=calibration), `strategy_probation_check()` (FAVORS
  percentile at +strategy_probation_weeks → OutcomeEvent kind=probation,
  verdict 'keep'|'review'; 'review' → Telegram closure proposal).
- `learning.py` — V2 stub raising NotImplementedError.

**Done when:** the full Monday pre-processing chain (08:00→08:52 steps) runs
on the seeded DB and produces a fresh ranked snapshot.

---

## Phase 6 — Writeback
*Estimated: 1 day*

**`writeback/writeback.py`** — pure executor + mechanical gates. EventLog
append ALWAYS precedes vertex/edge commits.

```python
def effective_caps(user_profile, portfolio) -> tuple[float, float]:
    """Binding rule: stricter of user_profile and portfolio caps."""
    return (min(user.max_single_asset_pct, p.max_single_asset_pct),
            max(user.max_drawdown_pct, p.max_drawdown_rule))  # both negative

# A — switch gate (from snapshot rows, after Worker cycle):
#   RETAINED BRIDGE (ADR-007): no LIVE cycle emits a switch. `switch_gates`
#   survives because the bridge replay still runs it; `dispose_switch` was
#   deliberately never built. Do NOT wire this into the live path.
#   PRE-GATE: challenger not user-rejected within proposal_cooldown_weeks
#     (unless regime type changed since the rejection)
#   challenger rank < defender rank
#   AND sortino gap >= proposal_sortino_gap_min
#   AND challenger calmar_rolling >= proposal_calmar_min
#   AND challenger max_drawdown within binding user drawdown rule
#   AND max(challenger allocation) <= binding single-asset cap
#   AND max per-asset |challenger − defender| >= proposal_min_allocation_change_pts
#   → Proposal(proposal_type='switch', recommendation='paper-test'|'monitor',
#              reasoning=WorkerResult.reasoning)

# B — reallocation gate. DELETED FROM THE LIVE PATH BY ADR-012 (no
#     `reallocation_proposed` to read); the rules below survive in
#     `gates.reallocation_gates`, run mechanically by the bridge's replay:
#   sum(proposed_allocation) == 100 ± 0.1
#   AND every ticker in allowed_tickers(active, non-MACRO asset_class) or 'cash'
#   AND max(proposed_allocation) <= binding single-asset cap
#   AND max per-asset |delta| >= proposal_min_allocation_change_pts
#   AND Σ|delta|/2 <= proposal_max_turnover_pct
#   AND every supporting_invariant is status='integrated' with
#       weight_effective >= proposal_invariant_weight_min AND NOT measurably
#       refuted (confrontations >= invariant_refuted_min_confrontations AND
#       market_score < invariant_refuted_score → ineligible, floor or not)
#       AND its condition is ACTIVE now (or 'always') — dormant ⇒ ineligible
#       (gate 6)
#   → Proposal(proposal_type='reallocation', recommendation='paper-test',
#              proposed_allocation=..., reasoning=ReallocationProposal.reasoning)

# On pass: ProposalEvent → Proposal vertex → snapshot recommendation upgrade
#          → telegram.send_proposal(...)
# On block: ⛔ Telegram note with the failed gate + Worker reasoning; no vertex.
# DEDUP GATE (mechanical, before any candidate/innovation becomes proposed —
#   applies to ALL curation callers, incl. the UC0 seed CLI batch):
#   STRUCTURE ALONE (owner, 2026-10-04 — `knowledge.find_duplicate`): the same
#   predicates and the same effect as an EXISTING invariant (ALL statuses) or a
#   candidate of the same batch → merged into it (SUPPORTS edges accrue on the
#   incumbent) — no duplicate is ever proposed. Prose similarity no longer
#   proposes a merge: with a co-occurrence test it deleted distinct definitions
#   ("inflation > 3" vs "inflation > 5"). `invariant_merge_threshold` is gone.
# Innovations (fully mechanical — no user gate, ADR-006):
#   InnovationEvent → vertex(status=proposed).
#   type=new_invariant → Invariant vertex → mature_invariant() (35y) →
#     status=integrated iff time-validated (N_min/θ, not refuted), else stays
#     proposed. Digest reports it.
#   type=new_strategy  → Strategy vertex (enabled=false) → mechanical probation
#     (strategy_probation_weeks); on probation PASS, ONE transaction
#     auto-enables (status=active + 3 Scenarios + HAS_SCENARIO + BACKED_BY
#     edges — spec in ARCHITECTURE "System Evolution"); Backtests/FAVORS
#     follow at the next weekly cycle.
#   type=strategy_revision → same as new_strategy + in the SAME transaction
#     the superseded vertex gets status='closed', enabled=false,
#     date_revised=today; HOLDS repointing stays a user preference (UC9).
#   Every activated strategy (new or revision) enters probation
#     (strategy_probation_weeks — outcomes.py).
# Expiry: catch-up sweep (Monday 08:00) sets user_response='expired' after
#   proposal_expiry_days.
```

V2 adaptation flow (auto-validation timer) remains documented but inactive.

**Done when:** both gates covered by tests (pass + block paths), EventLog
ordering asserted.

---

## Phase 6bis — Telegram (digest + UC9 bot)
*Estimated: 1 day*

### Task 6bis.1 — `telegram/digest.py`

Renders the Monday 09:30 digest from snapshot rows + Proposal + innovations
(templates in EXAMPLE.md Steps 8A/8B): regime header, ranked table with
Sortino/Calmar, defender star, key invariants with weights, proposal block
(switch: both portfolios + gaps; reallocation: old vs new allocation table +
blend reasoning), **scoreboard block** (cumulative proposal hit-rate,
paper-tests in progress with proposed-vs-incumbent to date, strategies in
probation, scenario calibration flags), cumulative returns line. Percent
formatting happens HERE only (decimal fractions everywhere else).

### Task 6bis.2 — `telegram/bot.py` (UC9)

python-telegram-bot application:
- New invariants/strategies are REPORTED, never validated (ADR-006): one
  grouped message per curation run lists what integrated / stayed candidate /
  was rejected mechanically, each with a one-line rationale. No yes/no
  buttons — the owner reads; the market and time decide.
- All handlers dispatch to `ops/commands.py` (Phase 6ter) — the bot is a
  thin front of the same command layer as the CLI and dashboard; it
  exposes a SUBSET of the commands (full set: Task 6ter.2).
- Callbacks: `[ACCEPT PAPER-TEST]/[REJECT]` → UserDecisionEvent →
  Proposal.user_response (+ paper_started on accept; on reject, prompt for
  an optional one-line rejection_reason). No invariant/strategy callback —
  their integration is mechanical (ADR-006), reported not clicked.
- Chat handler: Worker model + same 3 bridged tools + chat skill; decisions
  persist via Planner Post → Writeback; max ONE ad-hoc UC8 re-run per day
  (enforced by counting today's ad-hoc UC8 EventLog rows before running),
  always preceded by the UC1 catch-up prelude; `/refresh` = prelude alone.
- Commands: `/status`, `/ranking`, `/disable <strategy_id>`,
  `/enable <strategy_id>`, `/drawdown <pct>` (updates user_profile — binding).
- Document/URL/plain-text messages are saved to `INBOX_PATH` (text →
  `<ts>-note.md`, the qualitative-event channel — Task 3.2); picked up by the ingester).

**Done when:** digest renders from a seeded snapshot; buttons mutate state
via Writeback with EventLog-first ordering; `/drawdown -10` updates
user_profile and is reflected in the next gate evaluation.

---

## Phase 6ter — Local ops: CLI + web dashboard (daily exploitation)
*Estimated: 1.5 days*

Simple, relevant exploitation is vital: three fronts, ONE command layer.
Telegram (remote), `invest` CLI (terminal), dashboard (browser) all call
the same `ops/commands.py` — validate → UserDecisionEvent → Writeback —
so every user action, whatever the front, follows the same audited path
and the same gates. No new framework: aiohttp (already a dependency)
serves a localhost-only API + the dashboard. See DECISIONS.md ADR-005.

**Read/write rule (single-writer preserved) — offline matrix:**
- READS: direct SQLite — WAL allows concurrent readers; the CLI and
  dashboard read the live file with zero coordination. `invest digest`
  works offline too (the renderer is importable, snapshots are readable).
- ALWAYS AVAILABLE, agent up or down: `feed` and `note` (FILESYSTEM drops
  into the inbox — not DB writes; the watcher's first scan drains them at
  next start) and `backup` (reads the source file).
- AGENT REQUIRED: DB-mutating commands (enable/disable, drawdown, cap —
  there is no accept/reject, ADR-006), manual runs, and `chat` (LLM keys live in the
  agent) — all through the localhost API → `ops/commands.py` → serialized
  asyncio write path. Agent stopped → explicit refusal message.

### Task 6ter.1 — `ops/api.py` + `ops/commands.py`

aiohttp.web server bound to **127.0.0.1** only, port `LOCAL_API_PORT`
(8765), started by main.py alongside the scheduler/watcher/bot.

**Auth (CSRF — localhost binding does NOT protect against the browser):**
any web page can POST to 127.0.0.1, so every API call requires the header
`X-Ops-Token`, whose value is generated at startup into
`~/data/investment/ops_token` (chmod 600). A custom header forces a CORS
preflight, which fails cross-origin; the dashboard (same-origin) embeds
the token, the CLI reads the file. No token → 403.

**Long operations are async jobs:** `POST /api/cmd` for {catchup, chain,
uc8, replay} returns `job started` immediately; the heavy compute runs in
an executor (the API/watcher/bot stay responsive); progress is visible via
`invest status` and EventLog.
- `GET /api/...` — JSON reads (status, ranking, invariants, proposals,
  outcomes, events, nav, regime history, semantic search over both
  embedding matrices).
- `GET /api/sql?q=` — READ-ONLY free SQL (keyword blacklist incl.
  INSERT/UPDATE/DELETE/DROP/ALTER **and ATTACH/PRAGMA**; single statement;
  NO 20-row cap — local trusted user; sanity LIMIT 5000).
- `POST /api/cmd` — actions, dispatched to `ops/commands.py` (shared with
  the Telegram bot handlers — the bot becomes a thin front too).

**`ops/commands.py` invariants:**
- **Idempotent across fronts**: acting on a state already reached (the cap
  set to 60 on the dashboard, then `/cap 60` on Telegram) returns its
  current state — "the concentration cap is already 60%" — and appends NO
  second UserDecisionEvent.
- **Run-lock (single-flight)**: {catchup, chain, uc8, replay} share one
  lock — a concurrent request is refused with "already running: <step>".
  Covers the Monday chain vs manual runs vs the ad-hoc UC9 UC8.

### Task 6ter.2 — `ops/cli.py` — the `invest` command

Console script (`[project.scripts] invest = "investment.ops.cli:main"`).
Thin client of the API; falls back to direct read-only SQLite when the
agent is down.

```
READ
  invest status                     regime, defender, last chain, pending items
  invest ranking [--date D]         snapshot table
  invest digest                     re-render the latest digest in the terminal
  invest scoreboard                 hit-rate, paper-tests, probations, calibration
  invest invariants [--regime R] [--tag T] [--status S] [--top N]
  invest invariant <id>             detail + confrontation history + weight curve
  invest proposals [--pending]      incl. outcome verdicts
  invest regime [--history]
  invest nav <portfolio_id>         NAV series (sparkline in terminal)
  invest events [--type T] [--since D]   EventLog tail
  invest search "query"             semantic search (passages + invariants)
  invest sql "SELECT ..."           read-only, uncapped (LIMIT 5000)

WRITE (via agent — every action = UserDecisionEvent → Writeback)
  invest accept <proposal_id> | reject <proposal_id> [--reason "..."]
  invest feed <file|url>            deposit into inbox
  invest note "one-line event"      qualitative note (kind=note)
  invest disable|enable <strategy_id>
  invest drawdown <pct>             binding user rule
  invest chat "question"            one-shot UC9 (Worker + bridged tools)

OPS
  invest run catchup|chain|uc8|replay   manual triggers (uc8: 1/day rule applies)
  invest backup                     immediate sqlite3 .backup
```

### Task 6ter.3 — `ops/dashboard/` — local web dashboard

Served by the same aiohttp server at `http://127.0.0.1:8765`, as **static
assets built by Vite from React + TypeScript** (ADR-005 amendment, M10): no
CDN, no dev server in the shipped path, same-origin with the API so the
`X-Ops-Token` scheme holds. **The features and the per-phase success criteria
live in docs/Dashboard.md** — that file is the spec, this task is the API and
command-layer contract underneath it. Pages:

1. **Overview** — alerts (critical first), regime (type, confidence, tags),
   market-signal stack standing, defender + NAV sparkline, scoreboard,
   latest proposal, last chain run.
2. **Ranking & portfolios** — snapshot table (sortable), portfolio detail
   with NAV chart and allocation grouped by asset class.
3. **Market-signal stack** — the LIVE allocation path (ADR-007): decision
   timeline off `MarketSignalDecisionEvent`, signal reads vs their 10y
   medians with `knowable_at`, trend overlay, hysteresis, the binding cap
   actually applied, the gate outcome (a blocked decision rendered LOUD),
   and the Worker's reading of it with its own decision date.
4. **Invariants** — filterable table (tag/status/author/weight); detail =
   description, provenance, SUPPORTS passages, BACKED_BY strategies,
   confrontation timeline, weight_effective curve. Three verdicts, never
   two: `proposed` reads as INSUFFICIENT EVIDENCE (ADR-006).
5. **Knowledge** — documents/passages browser + semantic search box.
6. **Proposals & outcomes** — the ledger with +12w verdicts, hit-rate,
   paper-tests in progress, strategies in probation. **No ACCEPT/REJECT
   buttons: ADR-006 removed the user gate, so a proposal that passes its
   gates IS the paper-test** (`ops/commands.py` documents that absence).
7. **EventLog** — filterable audit tail (type, source_uc, date), ULID order.
8. **SQL console** — read-only textarea → table (the power-user escape
   hatch; same guard as /api/sql).
9. **Actions panel** — the owner's rules and only those: strategy
   enable/disable, drawdown rule, concentration cap, feed/note upload,
   manual runs with the run-lock holder shown while held.

**Done when:** with the agent running, `invest status` answers in <1s; a
cap or drawdown change on the dashboard produces the same
UserDecisionEvent → row as the Telegram `/cap` command, and repeating it
from the other front appends NO second event; with the agent stopped,
reads still work and writes fail with the explicit message.

---

## Phase 7 — Main process + APScheduler
*Estimated: 0.5 day*

```python
# src/investment/main.py — UC1 onwards. UC0 runs via `python -m investment.seed`.

async def main():
    db = InvestmentDB(settings.db_path)
    await db.init_schema()
    if not await db.query("SELECT 1 FROM framework WHERE id='4seasons'"):
        raise RuntimeError("Seed not run. Execute `uv run python -m investment.seed` first.")

    scheduler = AsyncIOScheduler(timezone="Europe/Zurich")
    # NO nightly cron (ADR-002 — the Mac sleeps at night). Two mechanisms:
    # 1. inbox watcher task (corpus/watcher.py): 60s poll, 5-min quiet
    #    period → ingestion batch → curator (only on new docs).
    # 2. Weekly chain, DUE-ON-START: run_if_due() called at startup, on
    #    wake (macOS wake notification or a 5-min heartbeat comparing
    #    monotonic vs wall clock), and by the Monday 08:00 cron while
    #    running — runs monday_chain() once if last success predates the
    #    most recent Monday 08:00.
    # monday_chain() — runs UC3 event watch → UC4 →
    #   catch-up (fetcher → regime step per new print → ratios → expiry sweep) →
    #   backtests → scenarios.py → invariant weights → UC6 → UC7 → outcomes.py →
    #   (V2 learning) → UC8 → digest SEQUENTIALLY. Each step awaited; on exception: ErrorEvent →
    #   Telegram alert → abort remaining steps (never rank on stale data).
    # Retries: fetchers 3× exponential backoff; LLM calls per Phase 1bis policy.
```

Backup: `sqlite3 .backup` (online, WAL-safe) →
`~/data/investment/backups/investment-<date>.db` after every successful
Monday chain and every ingestion batch; keep 14 files. No clock-based
backup — data only changes through those two paths (plus UC9 decisions,
which ride the next backup).

---

## Phase 8 — Integration tests
*Estimated: 1 day*

```python
async def test_uc0_seed_idempotent():        # run twice → no duplicates; 2 SeedEvents
async def test_schema_complete():            # 13 entity + 6 M:N relation + 3 TS +
                                             # 13 doc tables; 5 FK-column relations
async def test_seed_respects_binding_caps(): # every seed allocation ≤ its OWN portfolio's
                                             # max_single_asset_pct, itself ≤ the user cap
                                             # (50% since ADR-007; the Dalio rows keep 40%)
async def test_historical_regimes_seeded():  # ≥10 Regime instances; exactly 1 is_current
async def test_nav_conventions_golden():     # NAV/sharpe/sortino/calmar on a fixed
                                             # 3-asset fixture == pinned golden numbers
async def test_corpus_ingestion():           # PDF → Document + Passages; vector search works
async def test_regime_detection_hysteresis():# flip-flop input does not switch before
                                             # regime_confirm_prints consecutive
                                             # concordant monthly prints per axis
async def test_portfolio_ranking():          # all enabled ranked; short record last;
                                             # gap_to_defender null only for defender
async def test_favors_targets_strategy():    # RegimeType -[FAVORS]-> Strategy only
async def test_holds_primary():              # exactly one HOLDS primary=true per Portfolio
# The four gate tests below now cover gates.py directly (tests/test_gates.py),
# not a live disposition: ADR-007 retired the switch, ADR-012 the cognitive
# reallocation. What they pin is what the BRIDGE's replay runs.
async def test_switch_gate():                # challenger passes 5 gates → passed
async def test_switch_gate_blocked_caps():   # binding user cap violation → blocked
async def test_reallocation_gate():          # well-formed target → passed
async def test_reallocation_gate_turnover(): # Σ|delta|/2 > 30 → blocked
async def test_invariant_confrontation():    # active-condition invariant: effect beats
                                             # benchmark (method) → confirmation row +
                                             # weight_effective recomputed
async def test_agent_innovation():           # born proposed → matured 35y → integrated
                                             #   iff time-validated; no user gate (ADR-006)
async def test_invariant_dedup_gate():       # candidate cosine ≥ 0.80 vs existing →
                                             # converted to curation (no duplicate);
                                             # vs pending candidate → merged
async def test_curation_consolidation():     # 3-batch fixture doc → duplicates merged,
                                             # no silent drop; >ceiling → flagged batch
async def test_new_strategy_innovation():    # new_strategy probation PASS → Strategy(active)
                                             # + 3 Scenarios + BACKED_BY in one tx;
                                             # probation FAIL → status=closed, enabled=false;
                                             # next weekly cycle produces its FAVORS (no user gate)
async def test_strategy_revision():          # revision probation PASS → -v(N+1) active AND
                                             # superseded closed + date_revised in one
                                             # tx; HOLDS untouched; mechanical, no user gate
async def test_proposal_outcome():           # Proposal aged 12w → outcome.verdict set,
                                             # confrontation rows source='proposal' for
                                             # cited invariants; younger → still pending
async def test_realloc_gate_invariant_weight(): # cited invariant weight_effective <
                                             # threshold (or not integrated) → blocked
async def test_proposal_cooldown():          # same challenger re-gated within 4 weeks
                                             # of rejection → skipped, unless regime
                                             # type changed
async def test_scenario_calibration():       # dominant scenario vs realized quadrant
                                             # → scenario_calibration row + score
async def test_strategy_probation():         # strategy below median FAVORS at +12w →
                                             # OutcomeEvent kind=probation
                                             # verdict 'review' + Telegram
async def test_event_watch():               # routine item discarded; major item →
                                             # Document(kind=event) + Passages;
                                             # enrichment fetch refuses non-whitelisted
                                             # domains; insufficient → Telegram flag
async def test_watcher_curation_trigger():  # deposit → batch after 5-min quiet →
                                             # curation runs → InvariantCandidate with
                                             # author = document author tier +
                                             # suggested_backed_by; no new Document
                                             # → curator not invoked
async def test_due_on_start():               # app starts Wednesday, last chain 9 days
                                             # old → chain runs ONCE at startup;
                                             # restart same day → no second run
async def test_eventlog_event_date_query():  # backfilled event sortable by event_date
                                             # independently of append order
async def test_eventlog_precedes_commit():   # for every audited change (UC0 seed
                                             # exempt — closing SeedEvent), the EventLog
                                             # append happens before the vertex commit
                                             # IN APPEND ORDER (monotonic ULID id) —
                                             # never compare wall-clock ts
async def test_eventlog_id_monotonic():      # two appends in the same millisecond →
                                             # strictly increasing ids; a backdated
                                             # payload date does not disturb ordering
async def test_monday_chain_aborts():        # UC6 failure → no UC7 snapshot, ErrorEvent
async def test_command_layer_single_path():  # same action via bot handler and /api/cmd
                                             # → identical UserDecisionEvent + Writeback rows
async def test_cli_readonly_offline():       # agent down → reads + feed/note/backup OK,
                                             # DB-mutating commands refuse explicitly
async def test_ops_auth_token():             # API call without X-Ops-Token → 403;
                                             # with the file's token → 200
async def test_run_lock():                   # run chain while chain in flight →
                                             # "already running", no second cycle
async def test_command_idempotent():         # same accept via dashboard then Telegram
                                             # → one UserDecisionEvent, second returns state
```

---

## Phase 9 — Shadow Replay (meta-backtest of the agent — GO-LIVE GATE)
*Estimated: 1.5 days*

**Principle:** the mechanical core produces COMPLETE decisions on its own —
switches are fully mechanical (5 gates), and reallocation has a mechanical
blend the Worker only *nuances* (qualitative scenario reading). So the
mechanical core can be **replayed standalone, week by week over the 35y
backfill** to measure whether it would have beaten holding the defender, net
of costs — BEFORE the service goes live. (The Worker's added nuance is
measured separately by the agentic mode, Task 9.4.)
This is also what turns every hand-picked threshold (Sortino gap 0.02,
Calmar 1.5, blend 0.4/0.6, turnover 30, 36M window) from an opinion into a
calibrated value.

### Task 9.1 — `mechanical/replay.py`

This is the `replay(..., include_worker=False)` mode of the ONE shared harness
(the live chain accelerated — see Task 9.4). Task 9.1 = mechanical mode (the
automated go-live gate); Task 9.4 = agentic mode. Shown here as `shadow_replay`
for the PIT detail; the two are the same function, two flags.

```python
async def shadow_replay(db, start: date, end: date,
                        thresholds: dict | None = None) -> ReplayReport:
    """replay(include_worker=False): the mechanical live chain, accelerated,
    for every Monday in [start, end]. START DEFAULTS TO THE EARLIEST TRADABLE
    DATE (~1991, the proxy floor) — BOTH replays run the full window to exploit
    all 35y (the 1994 crash, dot-com, 2008, 2020, 2022).

    POINT-IN-TIME DISCIPLINE (non-negotiable — a leak invalidates everything):
      - MarketData/derivatives: only rows with ts <= t. Rows are PIT by
        construction (as-known-at-ts rule, ADR-003: first-release vintages,
        publication-dated). Record replay_report.vintage_mode='first_release';
        a verdict obtained on revised data is not valid go-live evidence.
      - Regime state as-of t: the historical instances are PIT by construction
        (materialize_history runs the detector forward chronologically with
        hysteresis). Visibility is keyed on the CONFIRMATION date — Regime
        `created_at` (the commit after the `regime_confirm_prints` hysteresis =
        when it was
        KNOWN), NOT on start_date (which is back-dated to the data): assert no
        instance whose created_at > t is visible — a regime begun before t but
        not yet confirmed at t must stay invisible, else a few weeks of
        look-ahead leak.
      - FAVORS as-of t: aggregate ONLY over regime instances created_at ≤ t
        AND end_date < t (recomputed incrementally, never read from the live
        seeded edges).
      - Portfolio indicators: rolling windows ending at t.

    Per simulated Monday t:
      1. rank enabled portfolios (same snapshots.py code path, shadow output)
      2. run the SWITCH gates → hypothetical Proposal; acceptance policy =
         'accept-after-2-weeks-confirmation' (configurable) → the shadow
         defender switches
      3. run the REALLOCATION path mechanically: numeric scenario triggers
         only (the Worker's qualitative judgment is NOT simulated — flag as
         a conservative approximation in the report)
      4. apply trade costs: cost = Σ|Δweight| × replay_cost_bps  (= round-trip:
         Σ|Δ| already counts sell+buy, = 2 × turnover; do NOT also ×2). A full
         switch (Σ|Δ|=2.0) ⇒ 20 bps. TRADE FEES ONLY — taxes are deliberately
         out of scope (assume a tax-advantaged wrapper); if the real account is
         taxable, cap-gains dwarf this and the value-add bar is much higher.
      5. record the shadow book NAV

    Outputs ReplayReport (persisted as replay_report doc + ReplayEvent →
    EventLog with event_date = t range) comparing TWO NAVs over [start,end].
    A and B START FROM THE SAME seeded defender (four-seasons-rp) at t=start —
    they diverge ONLY because A applies the mechanical proposals. The gate
    isolates the marginal value of adaptation, nothing else:
      A. agent-follow          (accept every gated proposal)
      B. hold-initial-defender (never switch)
    B is a FAIR baseline because four-seasons-rp is All Weather / risk parity
    — regime-AGNOSTIC by design, so holding it across 35y of regime change is
    "do nothing", not "hold a bet on the 2000 regime". (No 60/40 benchmark: it
    is structurally short duration-risk, so beating it proves nothing about
    regime skill — dropped as noise.)
    Metrics: CAGR, sortino, calmar, max_drawdown, n_switches, avg turnover,
    proposal hit-rate at +12 weeks, false-signal rate (proposal whose
    challenger underperforms the defender over the following 12 weeks).

    WHAT M6 VALIDATES: the founding mantra — "adapt to the current regime".
    Concretely, MECHANICAL REGIME-ROTATION OVER A FIXED PORTFOLIO MENU (the 7
    seeded portfolios) + reallocation weight-tweaks, vs a STATIC All Weather,
    net of costs. If flat, adapting-to-regime does not pay mechanically → do
    not pay for the LLM.
    SCOPE (honest bounds — see REVISION_NOTES): the replay evolves market data,
    regimes (PIT) and the defender's allocation, but the portfolio/strategy
    UNIVERSE is FIXED (no forward discovery), invariant weights are NOT in the
    mechanical path (no Worker), and the quality of the 7 seeded portfolios is
    half of what M6 measures. M6 produces the only PIT-clean GO-LIVE
    performance evidence. The Worker layer is exercised separately by the
    AGENTIC replay (Task 9.4) — behavioral evidence + the Worker's marginal
    contribution over M6, NOT go-live performance (semi-PIT). Its real
    performance validation is FORWARD, the 3-month paper-mode.
    """
```

### Task 9.2 — Threshold calibration (walk-forward)

Grid search over `proposal_sortino_gap_min`, `proposal_calmar_min`,
`ranking_tiebreak_window`, blend weights, `proposal_max_turnover_pct`.
**Walk-forward split: calibrate on the first ~25y (→~2016), validate on the
last ~10y** (never calibrate and judge on the same window). The pre-2001
spliced portion is lower-quality (more splice joins) so it is CALIBRATION
only; the held-out ~10y runs on clean native-ETF data. Winning set written to
`system_thresholds` only after user confirmation via Telegram.

### Task 9.3 — Go-live gate in `main.py` — RETIRED as a runtime switch (ADR-013)

> **The startup gate below is NOT built.** Its predicate — "do the agent's
> proposed ALLOCATIONS destroy value?" — lost its object when ADR-012 stopped
> UC8 allocating, and the path that does move money (the market-signal stack)
> was never covered by it. `main.py` runs the full chain; forward paper-mode is
> the go-live gate (ADR-007 §5), and the anti-drift check plus the binding caps
> are what watch the allocator. The rest of this task — `replay_cost_bps`,
> `ReplayEvent`, the `replay_report` table, and the mechanical replay itself as
> M6's STOP point — stands unchanged. Read docs/DECISIONS.md ADR-013.


At startup, `main.py` refuses to enable the weekly proposal cycle unless the
latest `replay_report` **with kind='mechanical'** (Task 9.1 — the agentic
kind='agentic' is never the AUTOMATED gate; it is the manual M8b STOP) shows
**agent-follow ≥ hold-initial-defender
on the validation window, net of costs** (override: `--force-live`). Gate closed ≠
system idle: the chain runs FULLY (catch-up, event watch, curation,
ranking, outcomes keep accumulating history) — only UC8 is skipped, and the
digest states "proposal cycle disabled (replay gate)". Telegram
summary on every replay run:
"35y replay: agent-follow +X.X%/y vs defender +Y.Y%/y | Sortino A vs B |
N switches, hit-rate Z% at +12w, false signals W%".

Add to `system_thresholds`: `replay_cost_bps: 10.0`,
`replay_confirmation_weeks: 2.0`. Add `ReplayEvent` to the EventLog type enum
and `replay_report` to the document types.

**Done when:** `uv run python -m investment.mechanical.replay` produces a
full 35y report with zero point-in-time assertions failed; go-live gate
blocks on a fixture where the ruleset destroys value; calibration writes
nothing without user confirmation.

Tests:
```python
async def test_replay_point_in_time():   # injecting a future-dated row must not
                                         # change any decision before its date
async def test_replay_go_live_gate():    # value-destroying fixture → main.py
                                         # refuses weekly cycle without --force-live
```

### Task 9.4 — Agentic shadow replay (Planner + Worker — the pre-go-live BEST-CASE screen)

Validates the LLM layer that Task 9.1 deliberately omits. A NECESSARY
pre-go-live screen: since it runs the full Worker with the corpus known from
t=start (a mild look-ahead ADVANTAGE), it is a **best-case** run — **if even
this cannot beat All Weather, the real-time system has no chance → do not go
live.** It is not a *sufficient* proof (semi-PIT, look-ahead-advantaged, LLM
non-determinism) — real-time performance is proven only FORWARD (paper-mode).

The Worker adds value through TWO channels; the replay must surface BOTH:
- **decisions** → the NAV delta `A' − A`. NOTE: the SWITCH is mechanical in
  both A and A' (identical), so the delta isolates the Worker's contribution
  to the REALLOCATION path (qualitative scenario interpretation + gate 6 on
  cited invariants), NOT the whole Worker.
- **improvements** → the innovations the Worker proposes (new invariants,
  strategies, evaluations). These are LOGGED for inspection but NOT fed
  forward in the replay (forward discovery is excluded, = V2), so they do NOT
  move A' — judge them qualitatively in the behavioral log. So A' ≈ A does NOT
  mean "the Worker is worthless" — its improvement channel is off-NAV.

**One harness, two modes — the replay IS the live chain accelerated.** Task
9.1 and Task 9.4 are the SAME function with an `include_worker` flag; it drives
the SAME live weekly chain over history, never a reimplemented decision loop
(so replay logic cannot DRIFT from live logic — the classic replay bug):

```python
async def replay(db, start, end, *, include_worker: bool,
                 cadence='monthly', thresholds=None) -> ReplayReport:
    """The live weekly chain run ACCELERATED over [start, end] — start defaults
    to the earliest tradable date (~1991, proxy floor); both modes run the FULL
    window. Same code path as live (catch-up → regime → ranking → UC8 →
    Writeback gates). Modes:
      include_worker=False → MECHANICAL (Task 9.1, kind='mechanical', the
        AUTOMATED go-live gate): UC8 uses the switch gates + mechanical
        reallocation blend, no LLM.
      include_worker=True  → AGENTIC (Task 9.4, kind='agentic', the M8b manual
        best-case STOP): full UC8 incl. Planner Pre → Worker → Planner Post
        before the SAME Writeback gates.
    ONLY differences from live: (a) a SIMULATED clock stepping `cadence` over
    [start,end]; (b) data is PIT-as-of-t from the backfill, not a live fetch;
    (c) accepted proposals move a SHADOW BOOK, not emitted; (d) digest logged.
    READ-ONLY on the live DB: the chain READS the already-materialised regimes/
    backtests/invariants (PIT, as-of-t) and WRITES only the shadow book +
    behavioral_log + the one replay_report row — it never commits fake
    events/vertices to the live graph (that would poison history).

    PIT (BOTH modes): MarketData ts<=t; regimes created_at<=t; FAVORS +
      benchmark_valuation as-of t; invariant market_score AS-OF-T (confrontations
      dated <=t → PIT, evolves chronologically); active = condition holds at t.
    SEMI-PIT (agentic only — the residual look-ahead, WHY kind='agentic' is not
      go-live evidence): corpus invariants/passages exist from t=start (Dalio/
      Marks sources postdate the window); agent-discovery EXCLUDED (discovery is
      in-sample); LLM temp low/fixed, deltas DIRECTIONAL. The Worker's proposed
      innovations are LOGGED only, never fed forward (forward discovery = V2).
    cadence: 'weekly' | 'monthly' (default, bounds LLM cost) | 'episodes'.
    """
```

**Outputs & reading.** Run BOTH modes over the SAME dates (lockstep — a cadence
mismatch would confound "Worker vs mechanical" with "monthly vs weekly"):
- **A' agentic** vs **A mechanical** vs **B hold-initial-defender** (All Weather).
- HEADLINE 1 — best-case screen: does A' beat B at all? (necessary pre-go-live.)
- HEADLINE 2 — `delta = A' − A`. Switches are mechanical in BOTH modes, so this
  isolates the Worker's REALLOCATION contribution (+ gate 6), not the whole
  Worker. Labelled "semi-PIT, NOT go-live performance".
- IMPROVEMENT channel: the logged innovations, judged qualitatively — off-NAV.
- Behavioral log (agentic): per date, Worker decision + reasoning + gate
  outcome + proposed innovations — the owner reads 2008 / 2020 / stagflation.
      Coherence metrics: Worker-proposal vs what the mechanical core would have
        proposed (agreement %); how often the Worker's reallocation beat the
        mechanical blend at +12w; false-signal rate; ranking agreement.
    """
```

**Relationship to the gates:** it is NOT the AUTOMATED main.py gate — that
stays on the mechanical M6 replay (kind='mechanical', cheap, re-runnable at
every startup). It IS a NECESSARY MANUAL pre-go-live STOP (M8b): the owner
proceeds to live only if the best-case run beats All Weather and the Worker
reads coherent. Two premise gates, then: M6 (automated, mechanical, PIT) and
M8b (manual, best-case, semi-PIT).

**Cost:** monthly ≈ 300 dates × ~4 LLM calls ≈ ~1.2k calls; 'episodes' mode
≈ 20 episodes → ~100 calls. Configurable; default 'monthly'. Same harness,
same `replay_cost_bps` / `replay_confirmation_weeks` as Task 9.1.

**Schema:** reuse `replay_report` with a `kind STRING ('mechanical'|'agentic')`
discriminator + `delta_vs_mechanical REAL` + `behavioral_log JSON` (no new doc
table — count stays 10). `ReplayEvent` gains the same `kind`.

**Done when:** `uv run python -m investment.mechanical.replay --agentic
--cadence episodes` produces A'/A/B + the behavioral log; every output is
labelled non-PIT; `test_agentic_replay_semipit` asserts invariant weights are
read as-of-t (a confrontation dated after t must not change a weight before t);
agent-discovery invariants are absent from the run.

---

## Notes for Claude Code

1. **SQLite single file** (ADR-004) — WAL, synchronous=NORMAL,
   foreign_keys=ON; ONE connection; writes in explicit transactions.
2. **Entry points** — `python -m investment.main` (service) and
   `python -m investment.seed` (UC0). No root-level scripts.
3. **Sequential writes** — all DB calls through one asyncio executor path.
4. **Mandatory trace** — `create_vertex` raises ValueError on empty trace,
   EXCEPT `TRACE_EXEMPT = {Passage, RegimeType, EventLog}`.
5. **EventLog first** — every event_log append precedes the related
   entity/relation commit, in the same transaction path.
6. **Time-series** — plain tables, full daily granularity, PK (ticker, ts);
   ranges read into pandas (all window math in numpy).
7. **Embeddings** — float32 BLOBs → in-RAM numpy matrix at startup;
   brute-force cosine. No vector index, no FTS in V1.
8. **Risk-free rate** — fetch ^IRX daily; use in Sharpe/Sortino
   (`rf_daily = (1+IRX/100)^(1/252)−1`).
9. **Rolling window** — 756 trading days (36M) for ALL `*_rolling`
   indicators, from `system_thresholds.rolling_window_days`. All other
   formulas pinned in DATA_MODELS.md "Calculation conventions".
10. **Currency** — USD for indicators. CHFUSD=X for user display only.
11. **No recency in the weight** — an invariant is timeless (owner,
    2026-10-03); `weight_effective = max((weight_initial × 4 + confirmations) /
    (4 + N), floor)` — the starting weight is a prior, not a ceiling.
12. **Floor on Invariant vertex** — set at creation from `author` tier
    (dalio=0.40, marks=0.35, null=0.20, system=0.05). `source` is real provenance.
13. **Growth axis** — GROWTH_COMPOSITE (INDPRO YoY, UNRATE Δ3m), never PMI.
    VIX from Yahoo ^VIX only.
14. **Binding caps** — user_profile rules bind; per-portfolio rules only
    stricter; Writeback uses `effective_caps()`.
15. **Worker proposes, Writeback disposes** — all proposal gates (switch AND
    reallocation) are mechanical, in Writeback.
16. **Innovation status** — mechanical: `proposed` → `integrated` iff
    time-validated (N_min/θ, not refuted) → `rejected` iff refuted. No
    `user_validated` (ADR-006).
17. **Timezone** — Europe/Zurich everywhere (APScheduler + cron semantics).
18. **Monday = one chain** — sequential, abort on failure, ErrorEvent + alert.
19. **YFinance rate limit** — `time.sleep(0.5)` between tickers.
20. **FAVORS direction** — RegimeType → Strategy. Not Portfolio, not Regime instance.
21. **DESIGNED_FOR** — Portfolio → RegimeType, nullable. **HOLDS** —
    Portfolio → Strategy with `primary BOOLEAN`; no `strategy_id` scalar.
22. **Ids** — ULIDs for generated ids (EventLog, confrontations, proposals).

**Total estimated effort:** ~15 days for MVP (incl. Phase 9 shadow replay) —
matches the MILESTONES.md per-increment sum.

---

## Definition of Done (V1) — moved from CLAUDE.md

1. UC0 seed produces the 13 entity tables, 6 M:N relation tables (the
   other 5 relations are FK columns), 3 TS tables and 13 document tables
   (incl. `benchmark_valuation`, the cross_class/cross_strategy benchmark);
   historical Regime instances from the 35y backfill; seed data; invariants
   MATURED over 35y and scenario probabilities WARM-STARTED over 35y (go-live
   with matured knowledge, not cold); a clean invariant-contradiction check;
   and the first `portfolio_weekly_snapshot` row.
2. `update_ratios()` (Monday 08:00 catch-up) populates PortfolioNAV TS for
   every trading day (USD).
3. `detect_regime()` creates/updates a Regime vertex with `is_current=true`
   using level/speed/acceleration, with hysteresis and a computed confidence.
4. After Dalio corpus ingestion + the default seed curation pass (skip
   with `--no-curate`): 10+ Passage vertices, and extracted Invariants
   carrying `author='dalio'` (starting band 0.80-0.90), each with a machine-readable
   `condition`+`effect`, matured over 35y (market_score set), linked by
   SUPPORTS edges — no user validation (ADR-006).
5. Full weekly cycle: MarketData/EventLog ingestion → Worker → Evaluation →
   Scenario update → Proposal (if gate passed).
6. `source=agent-discovery` Invariant is persisted, matured mechanically over
   35y like any other, and surfaced in the digest — no user-validation gate
   (ADR-006).
7. `weight_effective` of an agent-discovery invariant grows after mechanical
   market confirmations (ARCHITECTURE "Invariant confrontation rule").
8. `learn_from_adaptations()` (V2) propagates `performance_3m` to BACKED_BY invariants.
9. Every EventLog append precedes its corresponding entity/relation commit.
10. Writeback blocks any Proposal (switch or reallocation) whose implied
    allocation violates the binding user caps.
11. The Worker can emit a reallocation Proposal for the defender that passes
    the mechanical gates and renders in the digest with old vs new
    allocation and reasoning.
12. The Phase 9 shadow replay produces a 35y `replay_report` with zero
    point-in-time violations, and `main.py` refuses to enable the weekly
    proposal cycle when the report shows no net value-add on the validation
    window (override `--force-live`).
13. A Proposal older than `proposal_outcome_weeks` carries an
    `outcome.verdict` (won/lost), and the digest
    renders the scoreboard (hit-rate, paper-tests, probations).
