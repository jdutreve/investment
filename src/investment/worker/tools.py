"""The Worker's ONLY access to the database — three bridged tools (Task 5.1).

PRINCIPLE OF LEAST PRIVILEGE. The Worker is an investment expert with no
standing in the system's plumbing: it does not know the Planner exists, it
cannot write, and it cannot read anything these three functions do not hand
it (CLAUDE.md "Architecture in one screen"). Everything here is a boundary,
not a convenience layer — each limit below exists because the caller is a
language model whose output is not trusted input.

WHY A BLACKLIST *AND* A TABLE GATE *AND* A ROW CAP *AND* A SINGLE-STATEMENT
RULE. None of them is sufficient alone:

- the keyword check stops the obvious write;
- the single-statement rule stops `SELECT 1; DROP TABLE invariant` — a
  blacklist scanning the whole string would catch that one, but not
  `SELECT 1; ATTACH DATABASE ...`, and enumerating every dangerous verb is
  a losing game;
- the table gate (`_names_hidden_table`) stops a perfectly well-formed
  read of something the Worker was never shown — `user_profile`, the
  `event_log`, or `sqlite_master` to find out what else exists;
- the row cap stops a `SELECT *` over `market_data` (200k rows) from
  blowing the context window, which is a denial-of-service on the Worker's
  own reasoning rather than on the database.

THE CONNECTION IS NOT READ-ONLY, and this file used to claim it was. `db` here
is the agent's ONE shared connection (ADR-004) — the writer's — because the
Worker's tools are bound to the same `InvestmentDB` every other caller uses.
The claim mattered: it was the stated reason the keyword blacklist could be
"defence in depth" rather than the only thing standing between a hallucinated
statement and the data. It is the only thing. Everything above is written on
that understanding.
"""

import functools
import logging
import re
import sqlite3
from collections.abc import Awaitable, Callable
from typing import Any

from pydantic_ai.exceptions import ModelRetry

from investment.db.seed_data import NON_PRICE_ASSET_CLASSES
from investment.db.sqlite import InvestmentDB

logger = logging.getLogger(__name__)

# Reject the statement outright if any of these appears as a WORD (see
# `_contains_keyword` — substring matching would reject `SELECT created_at`
# for containing "CREATE").
SQL_KEYWORD_BLACKLIST = frozenset(
    {
        "INSERT",
        "UPDATE",
        "DELETE",
        "CREATE",
        "DROP",
        "ALTER",
        "TRUNCATE",
        "GRANT",
        # Not in the spec's list, added deliberately: ATTACH reaches OUTSIDE
        # the single file ADR-004 defines as the whole database, PRAGMA can
        # re-enable writes, and VACUUM/REINDEX rewrite storage. A read-only
        # tool has no use for any of them.
        "ATTACH",
        "DETACH",
        "PRAGMA",
        "VACUUM",
        "REINDEX",
        "REPLACE",
    }
)

PORTFOLIO_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,49}$")

# Internals the Worker has no business querying, and whose presence in a schema
# listing would only invite it. `event_log` is the append-only journal of what
# the system DID (it is unaware of Writeback — worker/agent.py); the embedding
# blobs are unreadable to it; `user_profile` reaches the owner's private caps,
# which bind through the gates and not through the Worker's reasoning.
#
# HIDING A NAME IS NOT A BOUNDARY, which is the defect this set used to be.
# `describe_schema` omitted these tables and `validate_sql` let every one of
# them through: `SELECT * FROM user_profile` was a legal query, and so was
# `SELECT name FROM sqlite_master` — the Worker's own documented first move
# before the schema was handed to it, which is to say it had already found the
# way round. `_names_hidden_table` now refuses them, so the listing and the gate
# say the same thing (CLAUDE.md: "WHEN A SECOND ONE ARRIVES, FIND WHAT NAMED
# THE FIRST" — one set named the listing, and the gate never followed).
#
# `sqlite_master` and friends are included by `INTERNAL_TABLE_PREFIXES` below
# rather than listed: a query that can read the catalogue can find every table
# this set exists to keep out of the prompt.
SCHEMA_HIDDEN_TABLES = frozenset({"event_log", "user_profile", "sqlite_sequence"})

# The prefixes of SQLite's own catalogue, refused by prefix rather than listed
# because both families grow with the SQLite version and any member of either
# re-enumerates everything `SCHEMA_HIDDEN_TABLES` exists to hide.
#
# `pragma_` IS THE SECOND ONE, and it arrived after the rule was written for the
# first (CLAUDE.md: "WHEN A SECOND ONE ARRIVES, FIND WHAT NAMED THE FIRST").
# `PRAGMA` the STATEMENT is in the keyword blacklist above, which read as though
# pragmas were handled; the table-valued function spelling is a single word —
# `SELECT name FROM pragma_table_list` — so the keyword scan never saw it, and
# it lists every table in the file including the three hidden ones.
# `pragma_table_info(<table>)` reads their columns the same way.
INTERNAL_TABLE_PREFIXES = ("sqlite_", "pragma_")


async def describe_schema(db: InvestmentDB) -> str:
    """The tables and columns the Worker may query, as prompt text.

    READ FROM THE DATABASE, never listed by hand: a hard-coded schema is wrong
    the first time a migration lands, and wrong SILENTLY — the Worker would go
    back to guessing, which is the exact failure this repairs.

    WHY THIS EXISTS. Measured on the M8b run of 2026-08-06: with no schema in
    its context the Worker opened every cycle by enumerating `sqlite_master`,
    and — because `db_query` caps results at 20 rows — split that enumeration in
    two to see all the tables. Three to five tool calls per cycle spent
    rediscovering the database, every month, before a single question about
    markets. It exhausted a budget of 8, then one of 12 (16 calls requested).

    The budget was never the problem. A tool that does not say what can be
    queried forces the model to find out, and the finding-out is charged to the
    same budget as the thinking. Raising the cap chases a moving target; naming
    the tables removes the need."""
    rows = await db.query(
        "SELECT m.name AS tbl, group_concat(i.name) AS cols "
        "FROM sqlite_master m JOIN pragma_table_info(m.name) i "
        "WHERE m.type = 'table' AND m.name NOT LIKE 'sqlite_%' "
        "GROUP BY m.name ORDER BY m.name"
    )
    lines = [
        f"  {row['tbl']}({row['cols']})"
        for row in rows
        if str(row["tbl"]) not in SCHEMA_HIDDEN_TABLES
    ]
    return "\n".join(lines)


# What a portfolio row exposes to the Worker. An allowlist, not a denylist:
# a column added to `portfolio` later must be opted IN, so the default for
# anything new is invisible rather than leaked.
PORTFOLIO_EXPOSED_FIELDS = (
    "id",
    "name",
    "defender",
    "enabled",
    "allocation",
    "benchmark",
    "max_drawdown_rule",
    "max_single_asset_pct",
    "sharpe_rolling",
    "sortino_rolling",
    "calmar_rolling",
    "max_drawdown",
    "volatility",
    "return_3m",
    "return_6m",
    "return_1y",
    "return_3y",
    "return_5y",
)

DB_QUERY_MAX_ROWS = 20
MARKET_FETCH_MAX_ROWS = 30

# `period` -> calendar days back from the latest row. Named periods rather
# than free-form dates: the Worker asks for a HORIZON, and a date range it
# composes itself is one more thing that can be wrong in a way the tool
# cannot detect.
MARKET_PERIODS: dict[str, int] = {
    "1w": 8,
    "2w": 15,
    "1m": 31,
    "3m": 92,
    "6m": 183,
    "1y": 366,
    "3y": 1096,
    "5y": 1827,
}

_WORD_RE = re.compile(r"[A-Za-z_]+")

# The three forms SQLite accepts: `LIMIT n`, `LIMIT n OFFSET m`, `LIMIT m, n`.
_TRAILING_LIMIT_RE = re.compile(
    r"\bLIMIT\s+(?P<first>\d+)"
    r"(?:\s+OFFSET\s+(?P<offset>\d+)|\s*,\s*(?P<comma_rows>\d+))?\s*$",
    flags=re.IGNORECASE,
)

# `market_data.speed`/`acceleration` are ABSOLUTE differences in each series'
# own unit (market/derivatives.py), which is right for the DB and wrong for the
# only thing a reader does with two of them: compare. On a price series the unit
# is the price, so the number scales with the level and carries no meaning
# across tickers.
#
# Measured 2026-08-23, from a real Worker reading: "the strongest momentum in
# the cross-section is gold (GLD accel +1465)" — set against IEF's +3.4. Both
# figures were correct. GLD trades near 12,098 and IEF near 502, so the ratio it
# read as 430x is 18x once each is expressed against its own level. The
# conclusion happened to survive; the arithmetic behind it did not exist.
#
# NORMALISED ONLY FOR PRICE ROWS, and the exclusion is the load-bearing half.
# A rate series is already in percentage points — T10Y2Y at 0.50 with speed
# +0.14 is 14bp of steepening, a quantity directly comparable to BAA10Y's +0.04.
# Dividing those by their own level would produce "+28%" for a curve move,
# a number no rates reader has ever wanted and this codebase never means.
#
# The exclusion reads `NON_PRICE_ASSET_CLASSES` rather than testing for MACRO,
# which is what this first shipped as. MACRO is not the only non-price class:
# ^IRX is RISK_FREE, and it is a YIELD — the very thing the paragraph above
# says must not be divided by its own level. GLOBAL_LIQUIDITY (an index),
# VOLATILITY and FX are the same kind. The distinction already existed as prose
# beside `BENCHMARK_CLASSES` ("not investable sleeves"); it is a constant now
# so that this reader and that one cannot drift apart.
_PRICE_MOMENTUM_FIELDS = (("speed", "speed_pct"), ("acceleration", "acceleration_pct"))

# ONE rounding rule for every number that reaches the model, and it is one
# because the first attempt was three. FRED publishes 0.04; binary subtraction
# stores `0.039999999999999813`, which costs twenty tokens and invites a
# precision the series does not have. That defect was fixed twice on
# 2026-08-23 — in the prompt renderer and here, hours apart — at 4, 6 and 3
# decimals, so the same reading could reach the Worker two ways depending on
# which path it came down. Four decimals: past anything FRED or Yahoo
# publishes, and it still prints a price as 12098.15 rather than
# 12098.150033.
MODEL_NUMBER_DECIMALS = 4


def round_for_model(value: Any) -> Any:
    """A float as the model should see it. Non-numbers pass through untouched.

    Shared with `decision_cycle`'s prompt renderer deliberately: the tool result
    and the prompt are two doors into the same conversation, and a number that
    differs between them is a discrepancy the model has no way to resolve."""
    return round(value, MODEL_NUMBER_DECIMALS) if isinstance(value, float) else value


def _with_normalised_momentum(row: dict[str, Any]) -> dict[str, Any]:
    """One `market_fetch` row, with percent-of-level momentum added for PRICE
    series so the Worker can compare tickers. Raw fields are kept because every
    threshold in the DB is expressed in them, so dropping them would leave the
    Worker unable to compare a reading against the rule that reads it.

    They are NOT byte-identical to `db_query`'s, and the earlier wording here
    claimed they were: `round_for_model` trims binary noise on this path and
    `db_query` is a passthrough for arbitrary SQL, where rounding the caller's
    own projection would be a liberty. So `0.039999999999999813` from one and
    `0.04` from the other are the same number seen through two tools, and the
    difference is below anything FRED or Yahoo publishes."""
    out = {k: round_for_model(v) for k, v in row.items() if k != "asset_class"}
    if row.get("asset_class") in NON_PRICE_ASSET_CLASSES:
        return out
    # A PRICE ROW ALWAYS CARRIES THE KEYS, `None` included, because their
    # ABSENCE is what the persona teaches the Worker to read as "this is a rate
    # series, compare it raw". Three unrelated things can suppress a computed
    # percentage — a non-price class, a null/zero level, and a null speed or
    # acceleration during every series' derivative warm-up — and only the first
    # is what that instruction means. Emitting `None` here keeps the two
    # distinguishable: a missing key says "not a price", a null value says "not
    # computable yet", and a price row in warm-up can no longer read as a rate
    # and have its level-scaled `speed` compared across tickers.
    level = row.get("level")
    usable = isinstance(level, int | float) and level > 0
    for raw, pct in _PRICE_MOMENTUM_FIELDS:
        value = row.get(raw)
        out[pct] = (
            round_for_model(value / level * 100.0)
            if usable and isinstance(value, int | float) and isinstance(level, int | float)
            else None
        )
    return out


class ToolInputError(ModelRetry, ValueError):
    """A tool refused its input. Carries a message meant for the MODEL: it is
    returned to the Worker so it can correct itself, so it must say what was
    wrong and what is allowed, never merely 'invalid'.

    `ModelRetry` is what makes that docstring TRUE. PydanticAI hands the model
    back only `ModelRetry`; every other exception escapes the agent loop and
    aborts the run. Until 2026-08-05 this was a plain `ValueError`, so a tool
    call the Worker got slightly wrong killed the whole UC8 cycle instead of
    being corrected — measured with `market_fetch(period='6mo')`, a Yahoo-style
    literal one character from the allowed `6m`. The failure was invisible under
    a model that happened never to guess wrong; it is a property of the code,
    not of the model.

    `ValueError` is kept in the bases so the refusal is still an ordinary
    programming error to any caller that uses these validators OUTSIDE an agent
    (`validate_sql` is deliberately testable without a DB or a model).

    This does not weaken the boundary: a retry re-enters `WorkerTools`, so the
    SQL blacklist, the ticker allow-list and the row caps all run again, and
    the retry itself is bounded by the agent's `tool_calls_limit` (worker/
    agent.py `WORKER_TOOL_CALLS_LIMIT`). A Worker that cannot get its own tool
    call right still fails the cycle — it just no longer fails on the first
    typo."""


def _contains_keyword(stmt: str) -> str | None:
    """The first blacklisted keyword present as a whole word, else None.

    Word-boundary matching, not substring: `SELECT created_at FROM invariant`
    contains "CREATE" as a substring and is perfectly legitimate. Rejecting
    it would teach the model to avoid ordinary column names for reasons it
    cannot see."""
    for word in _WORD_RE.findall(stmt.upper()):
        if word in SQL_KEYWORD_BLACKLIST:
            return str(word)
    return None


def _names_hidden_table(stmt: str) -> str | None:
    """The first hidden or internal table named anywhere in `stmt`, else None.

    Word matching over the WHOLE statement rather than parsing its FROM clauses:
    a subquery, a CTE, a `JOIN`, a `pragma_table_info` argument and a
    `UNION SELECT` are all ways to reach a table, and enumerating the syntax is
    the losing game `_contains_keyword` already declines to play. The cost is
    that a column or an alias sharing a name with a hidden table is refused —
    none exists, and a refusal returns a message the model can act on."""
    words = {word.lower() for word in _WORD_RE.findall(stmt)}
    for hidden in sorted(SCHEMA_HIDDEN_TABLES):
        if hidden in words:
            return hidden
    return next((word for word in sorted(words) if word.startswith(INTERNAL_TABLE_PREFIXES)), None)


def _split_statements(stmt: str) -> list[str]:
    """Statements separated by `;`, ignoring a trailing one and empties.

    Deliberately naive — it does NOT parse strings or comments, so
    `SELECT ';'` counts as two. That errs toward REFUSING a legitimate query,
    which costs the Worker one retry; the opposite error costs a second
    statement executing unchecked."""
    return [part.strip() for part in stmt.split(";") if part.strip()]


def validate_sql(stmt: str) -> str:
    """The read-only gate for `db_query`, separated from the DB call so it is
    testable without a database. Returns the statement with a LIMIT enforced."""
    text = stmt.strip()
    if not text:
        raise ToolInputError("empty query")

    statements = _split_statements(text)
    if len(statements) > 1:
        raise ToolInputError(
            f"one statement per call, got {len(statements)}. "
            "Split them into separate db_query calls."
        )
    text = statements[0]

    keyword = _contains_keyword(text)
    if keyword is not None:
        raise ToolInputError(
            f"{keyword} is not allowed — db_query is READ-ONLY. "
            "Use SELECT ... only; the agent writes, you read."
        )
    if not text.upper().startswith(("SELECT", "WITH")):
        raise ToolInputError("query must start with SELECT or WITH")

    hidden = _names_hidden_table(text)
    if hidden is not None:
        raise ToolInputError(
            f"{hidden} is not queryable — it is not part of the schema you were given. "
            "Everything you may read is listed in that schema; ask for it by name."
        )

    return _enforce_limit(text)


def _enforce_limit(text: str) -> str:
    """Append or tighten `LIMIT` so no call can return more than the cap.

    A model-supplied LIMIT is honoured when it is SMALLER, replaced when it is
    larger or absent. `_enforce_limit` never trusts the number it reads: the
    cap protects the Worker's own context window, so "the model asked for
    1000" is precisely the case that must not win.

    PAGING IS KEPT: `LIMIT n OFFSET m` and SQLite's `LIMIT m, n` are how the
    Worker reads past the cap, one page per call. Only a bare trailing `LIMIT n`
    was recognised until 2026-11-29, so a page got a second LIMIT appended and
    came back as a syntax error, three calls in one cycle."""
    match = _TRAILING_LIMIT_RE.search(text)
    if match is None:
        return f"{text} LIMIT {DB_QUERY_MAX_ROWS}"
    if match["comma_rows"] is not None:
        rows, offset = int(match["comma_rows"]), match["first"]
    else:
        rows, offset = int(match["first"]), match["offset"]
    if rows <= DB_QUERY_MAX_ROWS:
        return text
    page = f" OFFSET {offset}" if offset is not None else ""
    return f"{text[: match.start()].rstrip()} LIMIT {DB_QUERY_MAX_ROWS}{page}"


def visible_refusal[**P, T](tool: Callable[P, Awaitable[T]]) -> Callable[P, Awaitable[T]]:
    """Log a refused tool call, then re-raise it unchanged.

    A REFUSAL COSTS A TURN AND LEFT NO TRACE, which made the tool budget
    impossible to reason about. `validate_sql` raises before `db_query` reaches
    its `logger.info`, so the log showed only the calls that SUCCEEDED while
    `tool_calls_limit` counted every attempt including the corrected ones.

    Measured 2026-08-09 at 2008-10-01 of the on-stack run: the limit reported
    15 tool calls, the log carried 7 — seven sensible, non-repeating queries and
    eight invisible refusals. A whole day was spent theorising about that
    budget (thoroughness? a loop? the new prompt?) from a log that could not
    show what was consuming it. The retries were doing their job; nothing said
    so.

    Kept as INFO rather than WARNING: a corrected tool call is the designed
    behaviour of `ToolInputError` being a `ModelRetry`, not a fault. It only
    has to be COUNTABLE."""

    @functools.wraps(tool)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
        try:
            return await tool(*args, **kwargs)
        except ToolInputError as exc:
            logger.info("worker %s REFUSED (costs a turn): %s", tool.__name__, exc)
            raise

    return wrapper


class WorkerTools:
    """The three bridged tools, bound to one database connection.

    A class rather than free functions because PydanticAI registers BOUND
    methods as the agent's tools: the Worker calls `db_query(stmt)` and never
    sees the connection, which is what keeps it unaware of the storage layer
    it is not supposed to know exists."""

    def __init__(self, db: InvestmentDB) -> None:
        self._db = db

    @visible_refusal
    async def db_query(self, stmt: str) -> list[dict[str, Any]]:
        """Run a READ-ONLY SQL query. SELECT/WITH only, one statement, at most
        20 rows returned."""
        safe = validate_sql(stmt)
        logger.info("worker db_query: %s", safe)
        try:
            # Cut HERE too: a trailing `--` or `/*` comments out the LIMIT that
            # `validate_sql` appends, and the cap must hold whatever the SQL says.
            return (await self._db.query(safe))[:DB_QUERY_MAX_ROWS]
        except sqlite3.OperationalError as exc:
            # `validate_sql` checks SHAPE (read-only, one statement, LIMIT); it
            # cannot check MEANING, so a query naming a column that does not
            # exist reaches SQLite and comes back as OperationalError. That is a
            # fault in model-authored input, the same kind as a bad period
            # literal — and the message ("no such column: c") is precisely what
            # the model needs to fix it. Measured 2026-08-06: it aborted a whole
            # cycle instead.
            #
            # Deliberately NOT discriminated from the infrastructure
            # OperationalErrors ("database is locked", "disk I/O error"). A
            # message-matched exclusion list would be the fragile half of this
            # function, and it buys nothing: a genuinely unavailable database
            # fails the retry too, exhausts `WORKER_TOOL_CALLS_LIMIT` and aborts
            # the cycle with the SQLite text intact. The cost of guessing wrong
            # is a few wasted turns; the cost of the message-matching going
            # stale is a real fault silently reclassified.
            raise ToolInputError(
                f"the query failed: {exc}. Check names against the schema"
            ) from exc

    @visible_refusal
    async def market_fetch(self, tickers: list[str], period: str) -> list[dict[str, Any]]:
        """Recent market data for known tickers: (ts, ticker, level, speed,
        acceleration), most recent first, at most 30 rows in total. PRICE rows
        also carry `speed_pct`/`acceleration_pct` — use THOSE to compare
        momentum across tickers. `period` is one of 1w, 2w, 1m, 3m, 6m, 1y,
        3y, 5y."""
        if not tickers:
            raise ToolInputError("no tickers requested")
        if period not in MARKET_PERIODS:
            raise ToolInputError(
                f"unknown period {period!r} — use one of {', '.join(MARKET_PERIODS)}"
            )

        active = {
            str(row["ticker"])
            for row in await self._db.query("SELECT ticker FROM allowed_tickers WHERE active = 1")
        }
        unknown = [t for t in tickers if t not in active]
        if unknown:
            # Naming the offender, not just refusing: the Worker can only
            # correct a ticker it is told is wrong.
            raise ToolInputError(
                f"not in the allowed universe: {', '.join(sorted(unknown))}. "
                "Query allowed_tickers via db_query to see what exists."
            )

        # Logged like `db_query`: every accepted call spends the same
        # `WORKER_TOOL_CALLS_LIMIT`, so one left out makes the budget unreadable.
        logger.info("worker market_fetch: %s over %s", ", ".join(tickers), period)
        placeholders = ", ".join(f":t{i}" for i in range(len(tickers)))
        params: dict[str, Any] = {f"t{i}": t for i, t in enumerate(tickers)}
        params["days"] = MARKET_PERIODS[period]
        params["cap"] = MARKET_FETCH_MAX_ROWS
        rows = await self._db.query(
            "SELECT ts, ticker, asset_class, level, speed, acceleration FROM market_data "
            f"WHERE ticker IN ({placeholders}) "
            "  AND ts >= date((SELECT MAX(ts) FROM market_data), '-' || :days || ' days') "
            "ORDER BY ts DESC, ticker LIMIT :cap",
            **params,
        )
        return [_with_normalised_momentum(row) for row in rows]

    @visible_refusal
    async def portfolio_check(self, portfolio_id: str) -> dict[str, Any]:
        """One portfolio's exposed fields. Returns `{}` if no such portfolio."""
        if not PORTFOLIO_ID_RE.match(portfolio_id):
            raise ToolInputError(
                f"malformed portfolio id {portfolio_id!r} — "
                "lowercase letters, digits and hyphens, max 50 characters"
            )
        logger.info("worker portfolio_check: %s", portfolio_id)
        columns = ", ".join(PORTFOLIO_EXPOSED_FIELDS)
        rows = await self._db.query(
            f"SELECT {columns} FROM portfolio WHERE id = :pid", pid=portfolio_id
        )
        return rows[0] if rows else {}
