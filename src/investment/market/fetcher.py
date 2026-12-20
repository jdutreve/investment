"""Market fetcher (docs/TASKS.md Task 2.1) — Yahoo Finance + FRED/ALFRED.

Fetch primitives only; the 35y backfill / catch-up orchestration (which
tickers, which start dates, splice wiring) lives in the caller (UC0 seed
step 9 for now — docs/USE_CASES.md; the Monday catch-up job arrives at M9).

As-known-at-ts (ADR-003): `fetch_fred_series` dispatches revised series
(INDPRO, CPIAUCSL, UNRATE) to the ALFRED first-release path — indexed at
their true publication date (`realtime_start`) — and everything else to the
current-vintage path (non-revised in practice: ETF prices, T10Y2Y, WALCL and
the other liquidity components — ADR-003 consequences), dated at
`realtime_start` with an `availability_lag_days` fallback.
"""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable, Mapping
from datetime import date, timedelta
from typing import Any, Protocol

import aiohttp
import pandas as pd
import yfinance as yf

from investment.market.derivatives import YEAR_EARLIER

logger = logging.getLogger(__name__)

FRED_BASE_URL = "https://api.stlouisfed.org/fred/series/observations"
FRED_TIMEOUT_SECONDS = 30.0

# THE SOURCES A SERIES IS FETCHED FROM, read by the seed and the catch-up alike.
# Both named ('yahoo', 'fred') — the only two there were — until the CFTC arrived
# (CLAUDE.md "when a second one arrives"); Japan's Ministry of Finance since
# 2026-12-20. Composites are computed, never fetched.
FETCHED_SOURCES = frozenset({"yahoo", "fred", "cftc", "mof"})

# THE CFTC'S COMMITMENTS OF TRADERS (owner, 2026-11-19, the Worker's own
# proposal), through the CFTC's public API. Positions are as of Tuesday and
# released on Friday at 15:30 ET, so a week's value is knowable three days after
# its report date (ADR-003); the report is not revised.
CFTC_URL = "https://publicreporting.cftc.gov/resource/{dataset}.json"
# Each group a series may read: the report that carries it, and its long and short
# fields. Speculators are the legacy report's non-commercials (commodities);
# asset managers and leveraged funds come from the Traders in Financial Futures
# report, which separates them (see the COT_* rows in db/seed_data.py).
CFTC_TRADERS: dict[str, tuple[str, str, str]] = {
    "speculators": ("6dca-aqww", "noncomm_positions_long_all", "noncomm_positions_short_all"),
    "asset_managers": ("gpe5-46if", "asset_mgr_positions_long", "asset_mgr_positions_short"),
    "leveraged_funds": ("gpe5-46if", "lev_money_positions_long", "lev_money_positions_short"),
}
CFTC_TIMEOUT_SECONDS = 60.0
CFTC_PUBLICATION_LAG_DAYS = 3

# LBMA's own AM gold fixing feed — free, no key, genuinely daily
# (business-day, ~252/y). This is the same underlying data FRED used to
# redistribute as GOLDAMGBD228NLBM before discontinuing it (~2021 licensing
# change, docs/db/seed_data.py HISTORY_PROXIES) — straight from the source
# instead. Verified live at M2 build time against known price levels (the
# 1980-01-21 spike, 2008 GFC, 2020 COVID dip, 2022 Ukraine spike).
LBMA_GOLD_AM_URL = "https://prices.lbma.org.uk/json/gold_am.json"
LBMA_TIMEOUT_SECONDS = 30.0

RETRY_ATTEMPTS = 3
# Two, not one: a single lost series can be a dead endpoint (a retired FRED
# id, a delisted ticker) while the provider is fine. Two in a row is the
# provider (see `ProviderBreaker`).
BREAKER_LOST_IN_A_ROW = 2
RETRY_BACKOFF_BASE_SECONDS = 60.0
YAHOO_RATE_LIMIT_SECONDS = 0.5
# THE ONE PROVIDER WITHOUT A TIMEOUT UNTIL NOW. FRED and LBMA both go through
# `aiohttp.ClientTimeout` (`FRED_TIMEOUT_SECONDS`, `LBMA_TIMEOUT_SECONDS`
# above); `yfinance`'s `.history()` call had NOTHING bounding it, because it is
# a blocking library call run in an executor rather than an aiohttp session —
# a different shape of call that quietly fell outside the pattern the other two
# already followed. Found 2026-08-16: a Sunday catch-up took over 8 hours
# instead of ~15 minutes, with the gap between successive failing tickers
# GROWING (33 min, 51 min, then 3.5 HOURS) — not the ~3-minute ceiling
# `_with_retry`'s own 3-attempt/60s-120s backoff should produce. Yahoo was
# degrading through the session (unofficial scraping, sustained heavy use), and
# each unbounded `.history()` call simply took however long Yahoo felt like
# taking before finally erroring — the retry logic was doing its job three
# times over on top of a per-attempt wait with no ceiling of its own.
YAHOO_TIMEOUT_SECONDS = 30.0

# Meaningfully-revised FRED series (ADR-003) — backfilled via ALFRED
# first-release vintages. Everything else uses the current vintage, which
# for these series (non-revised in practice) IS the first release.
#
# GDP joins them for DEBT_TO_GDP's denominator: it is revised three times a
# quarter and then benchmarked, and its ALFRED vintages start 1991-12-04, so
# first-release dating costs no history. Its numerator TCMDODNS is revised
# too and is deliberately NOT here — ALFRED holds only 57 vintages of it,
# starting 2010-06-10, so this path would truncate the series to 2010; it
# takes the current-vintage path with an `availability_lag_days` instead
# (market/debt.py, "TWO SOURCES, TWO DATING PATHS").
REVISED_SERIES = frozenset({"INDPRO", "CPIAUCSL", "UNRATE", "GDP"})


async def _with_retry[T](
    fn: Callable[[], Awaitable[T]], *, label: str, attempts: int = RETRY_ATTEMPTS
) -> T:
    """3 attempts, exponential backoff off a 60s base (docs/TASKS.md Task
    2.1) — the caller decides the missing-data fallback on final failure.
    `attempts` is lowered to 1 only by an open `ProviderBreaker`."""
    last_exc: Exception | None = None
    for attempt in range(attempts):
        try:
            return await fn()
        except Exception as exc:
            last_exc = exc
            logger.warning(
                "fetch failed (%s), attempt %d/%d: %s", label, attempt + 1, attempts, exc
            )
            if attempt < attempts - 1:
                await asyncio.sleep(RETRY_BACKOFF_BASE_SECONDS * (2**attempt))
    assert last_exc is not None
    raise last_exc


class FetchRawFn(Protocol):
    """The shape of `fetch_raw_series`, which the catch-up's tests replace."""

    def __call__(
        self, ticker_row: Mapping[str, Any], api_key: str, start: date | None, *, attempts: int
    ) -> Awaitable[pd.Series]: ...


class ProviderBreaker:
    """Bounds the whole pass over one provider, not each series alone.

    WHY (2026-11-01). FRED answered 500 for most of a Sunday morning. Each
    series had its bound, 3 attempts over 3 minutes, and nothing bounded the
    provider: four series in a row were lost after their full 3 attempts, and
    the catch-up spent 12 of its 16 minutes waiting on a provider that was down.
    The retries were not the waste. Four other series failed once and came back
    on the second attempt, a minute later, among them T10Y2Y, an input of the
    monthly decision. So the patience stays, and only a provider that has
    plainly stopped answering loses it.

    After `BREAKER_LOST_IN_A_ROW` series of one source are lost in a row, every
    further series of that source gets ONE attempt, not zero, so a provider
    that comes back still delivers. One success closes the breaker and full
    retries resume. One per pass (`catchup.refresh_market_data`): the state of
    last Sunday's provider says nothing about today's."""

    def __init__(self) -> None:
        self._lost_in_a_row: dict[str, int] = {}

    def is_open(self, source: str) -> bool:
        return self._lost_in_a_row.get(source, 0) >= BREAKER_LOST_IN_A_ROW

    async def fetch(
        self,
        fetch_raw: FetchRawFn,
        ticker_row: Mapping[str, Any],
        api_key: str,
        start: date | None,
    ) -> pd.Series:
        """`fetch_raw` with the attempts this source has earned, recording
        the outcome. Re-raises a failure for the caller's skip logic."""
        source = str(ticker_row["source"])
        attempts = 1 if self.is_open(source) else RETRY_ATTEMPTS
        if attempts == 1:
            # Logged per series: the bound spent here is retries NOT made.
            logger.warning(
                "breaker open for %s: %s tried once, without retry", source, ticker_row["ticker"]
            )
        try:
            series = await fetch_raw(ticker_row, api_key, start, attempts=attempts)
        except Exception:
            self._lost_in_a_row[source] = self._lost_in_a_row.get(source, 0) + 1
            if self._lost_in_a_row[source] == BREAKER_LOST_IN_A_ROW:
                logger.warning(
                    "breaker OPEN for %s: %d series lost in a row after %d attempts each; "
                    "every further %s series gets one attempt until one succeeds",
                    source,
                    BREAKER_LOST_IN_A_ROW,
                    RETRY_ATTEMPTS,
                    source,
                )
            raise
        if self.is_open(source):
            logger.warning("breaker closed for %s: %s answered", source, ticker_row["ticker"])
        self._lost_in_a_row[source] = 0
        return series


def _to_naive_date_index(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    return idx.normalize()


def _series_from_date_map(rows: dict[date, float]) -> pd.Series:
    if not rows:
        return pd.Series(dtype=float)
    dates = sorted(rows)
    return pd.Series([rows[d] for d in dates], index=pd.DatetimeIndex(dates), dtype=float)


# -- Yahoo -------------------------------------------------------------------


def _fetch_yahoo_sync(ticker: str, start: date | None) -> pd.Series:
    kwargs: dict[str, object] = {"start": start.isoformat()} if start else {"period": "max"}
    df = yf.Ticker(ticker).history(auto_adjust=True, **kwargs)
    if df.empty:
        raise ValueError(f"no Yahoo data for {ticker!r}")
    idx = _to_naive_date_index(pd.DatetimeIndex(df.index))
    series = pd.Series(df["Close"].to_numpy(), index=idx, name=ticker)
    return series[~series.index.duplicated(keep="last")].sort_index()


async def fetch_yahoo_series(
    ticker: str, start: date | None = None, *, attempts: int = RETRY_ATTEMPTS
) -> pd.Series:
    """Adjusted close (dividends/splits folded in via `auto_adjust`), USD
    (or the pair's own quote currency for FX tickers like CHFUSD=X)."""

    async def _call() -> pd.Series:
        # `wait_for` bounds how long WE wait, not how long the executor thread
        # actually runs — a blocking `yf.Ticker().history()` call cannot be
        # cancelled once started, so a timeout here abandons that attempt's
        # thread rather than killing it. That is still strictly better than no
        # bound at all: the retry loop moves on (or gives up and lets the
        # caller's per-ticker skip logic take over) instead of the whole catch-up
        # job sitting behind one degraded provider for however long it feels
        # like taking (see YAHOO_TIMEOUT_SECONDS).
        return await asyncio.wait_for(
            asyncio.get_running_loop().run_in_executor(None, _fetch_yahoo_sync, ticker, start),
            timeout=YAHOO_TIMEOUT_SECONDS,
        )

    return await _with_retry(_call, label=f"yahoo:{ticker}", attempts=attempts)


# -- FRED / ALFRED ------------------------------------------------------------


async def fetch_fred_observations(
    series_id: str,
    api_key: str,
    *,
    output_type: int,
    observation_start: str,
    attempts: int = RETRY_ATTEMPTS,
) -> list[dict[str, str]]:
    params = {
        "series_id": series_id,
        "api_key": api_key,
        "file_type": "json",
        "output_type": str(output_type),
        "observation_start": observation_start,
    }
    if output_type == 2:
        # ALFRED first-release needs the FULL vintage history to find each
        # observation's earliest one — but FRED caps the response at 2000
        # vintage dates for the requested window; only widen the window for
        # output_type=2 (current-vintage output_type=1 needs no override at
        # all — its default realtime_start=today IS "current vintage").
        # A frequently-revised DAILY series (T10Y2Y: 3075 vintages over its
        # history) hits this cap even at output_type=1 if the window is
        # widened unconditionally — verified live at M2 build time (400
        # "exceeds the maximum number of vintage dates allowed").
        params["realtime_start"] = "1776-07-04"
        params["realtime_end"] = "9999-12-31"

    async def _call() -> list[dict[str, str]]:
        timeout = aiohttp.ClientTimeout(total=FRED_TIMEOUT_SECONDS)
        async with (
            aiohttp.ClientSession(timeout=timeout) as session,
            session.get(FRED_BASE_URL, params=params) as resp,
        ):
            resp.raise_for_status()
            data = await resp.json()
            return list(data["observations"])

    return await _with_retry(_call, label=f"fred:{series_id}", attempts=attempts)


def parse_fred_current(observations: list[dict[str, str]], lag_days: int) -> pd.Series:
    """Current-vintage series (`output_type=1`): every row shares the SAME
    `realtime_start` — the snapshot time (today), not each observation's
    own publication date — verified live at M2 build time. Using it as the
    dating key collapses the whole series onto one row (a real bug this
    fixes). Per-observation `realtime_start` is only meaningful for
    ALFRED's per-vintage `output_type=2` (see `parse_alfred_first_release`)
    — here the only dating available is reference date + the fixed
    `availability_lag_days` fallback (ADR-003).

    CLAMPED AT TODAY, because the fallback is an ESTIMATE and an estimate that
    overshoots dates a value in the FUTURE. The row is only ever fetched once
    FRED has published it, so "knowable" is true no later than today whatever
    the constant says — and a constant deliberately set above the measured
    maximum (M2SL is 60 against a measured max of 58, for holiday-shifted
    releases) overshoots by construction on every fast release.

    A future `ts` is not a cosmetic problem: `worker/tools.market_fetch`
    anchors its window on `(SELECT MAX(ts) FROM market_data)` — the GLOBAL
    maximum, not the requested ticker's — so one series dated ahead shortens
    the window for every OTHER ticker. Measured 2026-08-23 with WALCL and
    GLOBAL_LIQUIDITY already a day ahead; M2SL at lag 60 would have put it up
    to eleven, turning a `1m` fetch of SPY into twenty days of prices without
    saying so."""
    today = date.today()
    rows: dict[date, float] = {}
    for obs in observations:
        if obs["value"] == ".":
            continue
        ref_date = date.fromisoformat(obs["date"])
        rows[min(ref_date + timedelta(days=lag_days), today)] = float(obs["value"])
    return _series_from_date_map(rows)


def parse_alfred_first_release(observations: list[dict[str, str]]) -> pd.Series:
    """`output_type=2` ("Observations by Vintage Date, All Observations")
    is WIDE, not long, verified live at M2 build time against the real
    API (undocumented in FRED's own examples, which only show output_type
    1/3): one row per REFERENCE date, every non-'date' key named
    `<series_id>_<vintage_date YYYYMMDD>` holding the value as known as of
    that vintage. The first release is the value in the EARLIEST-dated
    column; that column's date suffix IS the true publication date
    (ADR-003).

    ONE VINTAGE CAN PUBLISH MANY REFERENCE DATES, which is what makes the
    naive `prices[pub_date] = value` wrong (found 2026-09-20 on GDP). A
    benchmark revision republishes history: BEA's 1992-12-22 vintage was the
    first to carry 1947 through 1958, so forty-eight reference dates shared
    that publication date and the dict kept whichever came last — a 1958 level
    of 472.3 stamped as what was known in December 1992, between 5967.1 and
    6061.9. The same collapse happens benignly at ALFRED's own floor
    (1991-12-04 carries 131 reference dates for GDP), where the last one IS the
    most recent and nobody noticed.

    So a publication date is recorded only when it brings a NEWER reference
    date than anything already known. Republishing old history is not news: it
    changes neither the newest reading nor the date it was learned, which is
    the only thing a level series means under ADR-003 — and emitting a point
    for it would invent an observation whose change is zero, on series whose
    derivative lookback is ONE OBSERVATION.

    Measured over all four revised series, this drops exactly one point and
    corrects one other, both on GDP (the 1992-12-22 vintage above); CPIAUCSL,
    INDPRO and UNRATE are identical either way.
    """
    triples: list[tuple[date, date, float]] = []
    # Every vintage of every reference date, for the year-earlier reading below.
    history: dict[date, list[tuple[date, float]]] = {}
    for row in observations:
        vintages = sorted(
            (_vintage_date(key.rsplit("_", 1)[-1]), float(value))
            for key, value in row.items()
            if key != "date" and value not in (".", None)
        )
        if not vintages:
            continue
        reference_date = date.fromisoformat(str(row["date"]))
        history[reference_date] = vintages
        pub_date, value = vintages[0]
        triples.append((pub_date, reference_date, value))

    prices: dict[date, float] = {}
    year_earlier: dict[pd.Timestamp, float] = {}
    latest_ref: date | None = None
    for pub_date, reference_date, observed in sorted(triples):
        if latest_ref is None or reference_date >= latest_ref:
            latest_ref = reference_date
            prices[pub_date] = observed
            known = _as_known_on(history.get(_a_year_before(reference_date), []), pub_date)
            if known is not None:
                year_earlier[pd.Timestamp(pub_date)] = known
    series = _series_from_date_map(prices)
    # THE SAME MONTH A YEAR EARLIER, AS THIS PUBLICATION KNEW IT (2026-10-17) —
    # what a reader computing the year-on-year change on the day would have
    # used, and the only reading that is right on both counts it failed on:
    #
    # - by MONTH, not by counting twelve publications back: the BLS never
    #   published October 2025's CPI, so from November 2025 every reading
    #   spanned thirteen months (September 2026: 4.00% against a true 3.68%);
    # - from the SAME VINTAGE, not from the earlier first release: the Fed's
    #   December 2025 revision re-based industrial production from ~104 to ~101,
    #   so first release against first release compared two bases and read
    #   2026 at about -1% when it was about +1.5%.
    #
    # Read by `derivatives.apply_transform`'s `yoy_pct`.
    series.attrs[YEAR_EARLIER] = year_earlier
    return series


def _vintage_date(stamp: str) -> date:
    """`YYYYMMDD`, the suffix ALFRED gives each vintage column."""
    return date(int(stamp[:4]), int(stamp[4:6]), int(stamp[6:8]))


def _a_year_before(reference_date: date) -> date:
    return reference_date.replace(year=reference_date.year - 1)


def _as_known_on(vintages: list[tuple[date, float]], on: date) -> float | None:
    """The value a reference date had in the latest vintage published on or
    before `on`; None when it had not been published yet."""
    known = [value for vintage, value in vintages if vintage <= on]
    return known[-1] if known else None


async def fetch_fred_series(
    series_id: str, api_key: str, start: date, lag_days: int, *, attempts: int = RETRY_ATTEMPTS
) -> pd.Series:
    observation_start = start.isoformat()
    if series_id in REVISED_SERIES:
        obs = await fetch_fred_observations(
            series_id,
            api_key,
            output_type=2,
            observation_start=observation_start,
            attempts=attempts,
        )
        return parse_alfred_first_release(obs)
    obs = await fetch_fred_observations(
        series_id, api_key, output_type=1, observation_start=observation_start, attempts=attempts
    )
    return parse_fred_current(obs, lag_days)


# -- CFTC (positioning) ------------------------------------------------------


def parse_cftc_net_positioning(rows: list[dict[str, str]], traders: str) -> pd.Series:
    """A group's net position as a percent of open interest, dated the Friday it
    was released. Positive: the group is net long."""
    _dataset, long_field, short_field = CFTC_TRADERS[traders]
    values: dict[date, float] = {}
    for row in rows:
        open_interest = float(row["open_interest_all"])
        if open_interest <= 0:
            continue
        net = float(row[long_field]) - float(row[short_field])
        report = date.fromisoformat(str(row["report_date_as_yyyy_mm_dd"])[:10])
        values[report + timedelta(days=CFTC_PUBLICATION_LAG_DAYS)] = 100.0 * net / open_interest
    return _series_from_date_map(values)


async def fetch_cftc_series(
    contract_code: str, traders: str, start: date | None, *, attempts: int = RETRY_ATTEMPTS
) -> pd.Series:
    dataset, long_field, short_field = CFTC_TRADERS[traders]
    where = f"cftc_contract_market_code='{contract_code}'"
    if start is not None:
        where += f" AND report_date_as_yyyy_mm_dd >= '{start.isoformat()}'"
    params = {
        "$select": f"report_date_as_yyyy_mm_dd,open_interest_all,{long_field},{short_field}",
        "$where": where,
        "$order": "report_date_as_yyyy_mm_dd",
        "$limit": "50000",
    }

    async def _call() -> pd.Series:
        timeout = aiohttp.ClientTimeout(total=CFTC_TIMEOUT_SECONDS)
        async with (
            aiohttp.ClientSession(timeout=timeout) as session,
            session.get(CFTC_URL.format(dataset=dataset), params=params) as resp,
        ):
            resp.raise_for_status()
            return parse_cftc_net_positioning(list(await resp.json()), traders)

    label = f"cftc:{contract_code}:{traders}"
    return await _with_retry(_call, label=label, attempts=attempts)


# -- Japan's Ministry of Finance (JGB yields) -------------------------------

# THE JAPANESE 10-YEAR YIELD (owner, 2026-12-20, the Worker's proposal of the
# same day, "Japan only": the Bund is not big enough). The ministry's own daily
# benchmark yields, 1974 to the day before: a history file closed at the end of
# last month, and this month's file. FRED's only Japanese 10-year series is the
# OECD's MONTHLY average, published 36 to 100 days after its month (measured on
# 43 ALFRED vintages, 2023-2026) — too late for the weekly reading it is for.
MOF_JGB_URLS = (
    "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv",
    "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv",
)
MOF_TIMEOUT_SECONDS = 60.0


def parse_mof_jgb_csv(text: str, tenor: str, lag_days: int) -> pd.Series:
    """One tenor's yield (`10Y`), dated `lag_days` after its session and
    clamped at today, as `parse_fred_current` dates a series with no vintages.

    The file opens with a title line, then the header (`Date,1Y,...,40Y`);
    a missing value is `-`, and it ends on notes in Japanese, skipped as rows
    that do not start with a date."""
    today = date.today()
    lines = text.splitlines()
    header = next(i for i, line in enumerate(lines) if line.startswith("Date,"))
    column = lines[header].split(",").index(tenor)
    rows: dict[date, float] = {}
    for line in lines[header + 1 :]:
        fields = line.split(",")
        try:
            year, month, day = (int(x) for x in fields[0].split("/"))
        except ValueError:
            continue
        if len(fields) <= column or fields[column] in ("", "-"):
            continue
        knowable = date(year, month, day) + timedelta(days=lag_days)
        rows[min(knowable, today)] = float(fields[column])
    return _series_from_date_map(rows)


async def fetch_mof_jgb(tenor: str, lag_days: int, *, attempts: int = RETRY_ATTEMPTS) -> pd.Series:
    """Both files, the current month's last so its rows win."""

    async def _call() -> str:
        timeout = aiohttp.ClientTimeout(total=MOF_TIMEOUT_SECONDS)
        texts = []
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for url in MOF_JGB_URLS:
                async with session.get(url) as resp:
                    resp.raise_for_status()
                    texts.append((await resp.read()).decode("latin-1"))
        return "\n".join(texts)

    text = await _with_retry(_call, label=f"mof:jgb:{tenor}", attempts=attempts)
    return parse_mof_jgb_csv(text, tenor, lag_days)


# -- LBMA (gold) -----------------------------------------------------------


def parse_lbma_gold_json(raw: bytes) -> pd.Series:
    """Each record is `{"d": "YYYY-MM-DD", "v": [usd, gbp, eur]}` (eur is
    null before 1999). USD (index 0) is what this project uses everywhere
    else — no publication-vintage concept here (unlike FRED/ALFRED): this
    is a live market fixing, known the same day it's set."""
    records = json.loads(raw)
    prices: dict[date, float] = {}
    for record in records:
        usd = record["v"][0]
        if usd is None:
            continue
        prices[date.fromisoformat(record["d"])] = float(usd)
    return _series_from_date_map(prices)


async def fetch_lbma_gold_daily(*, attempts: int = RETRY_ATTEMPTS) -> pd.Series:
    async def _call() -> pd.Series:
        timeout = aiohttp.ClientTimeout(total=LBMA_TIMEOUT_SECONDS)
        async with (
            aiohttp.ClientSession(timeout=timeout) as session,
            session.get(LBMA_GOLD_AM_URL) as resp,
        ):
            resp.raise_for_status()
            raw = await resp.read()
        return parse_lbma_gold_json(raw)

    return await _with_retry(_call, label="lbma:gold", attempts=attempts)


# -- shared --------------------------------------------------------------


def forward_fill_gaps(series: pd.Series, max_days: int = 5) -> pd.Series:
    """Missing-data convention (docs/DATA_MODELS.md 'Calculation
    conventions'): forward-fill up to `max_days` consecutive gaps; longer
    gaps are left as NaN for the caller to abort + ErrorEvent on.

    The year-earlier readings an ALFRED series carries are kept explicitly
    rather than left to pandas' experimental `attrs` propagation: losing them
    would silently bring back the wrong year-on-year."""
    filled = series.sort_index().ffill(limit=max_days)
    filled.attrs = dict(series.attrs)
    return filled


async def fetch_raw_series(
    ticker_row: Mapping[str, Any],
    api_key: str,
    start: date | None,
    *,
    attempts: int = RETRY_ATTEMPTS,
) -> pd.Series:
    """Dispatch by `allowed_tickers.source` — the shape UC0 seed step 9 and
    the future Monday catch-up job both loop over."""
    source = ticker_row["source"]
    ticker = str(ticker_row["ticker"])
    if source == "yahoo":
        return await fetch_yahoo_series(ticker, start, attempts=attempts)
    if source == "fred":
        lag_days = int(ticker_row.get("availability_lag_days") or 0)
        return await fetch_fred_series(
            ticker, api_key, start or date(1900, 1, 1), lag_days, attempts=attempts
        )
    if source == "lbma":
        return await fetch_lbma_gold_daily(attempts=attempts)
    if source == "mof":
        lag_days = int(ticker_row.get("availability_lag_days") or 0)
        return await fetch_mof_jgb(str(ticker_row["tenor"]), lag_days, attempts=attempts)
    if source == "cftc":
        return await fetch_cftc_series(
            str(ticker_row["contract"]), str(ticker_row["traders"]), start, attempts=attempts
        )
    raise ValueError(f"unsupported source for raw fetch: {source!r}")
