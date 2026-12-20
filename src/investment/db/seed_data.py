"""Seed constants (docs/TASKS.md Task 1.3, 1ter.1-1ter.6).

Reference-table data plus the static UC0 seed (Framework, RegimeType,
Invariant, Strategy, Scenario, Portfolio) — the graph vertices that do not
depend on market data, regime materialization, or corpus ingestion. This is
what M1 seeds; see docs/MILESTONES.md "Incremental seed" for the steps that
later milestones add.
"""

SYSTEM_THRESHOLDS: dict[str, float] = {
    # ranking
    "rolling_window_days": 756.0,  # trading-day lookback for ranking indicators
    "ranking_tiebreak_window": 0.02,  # sortino fraction: join current tie group vs open a new one
    "proposal_expiry_days": 14.0,  # pending Proposal -> user_response='expired' after this (UNWIRED)
    "inbox_quiet_seconds": 300.0,  # inbox watcher: quiet time after last drop before a batch (UNWIRED)
    # Corpus/embedding (M7). `embedding_dims` is meant to be the CONTRACT
    # between stored vectors and the live model — compared against
    # `InProcessEmbedder.dims` so swapping EMBEDDING_MODEL for a different-
    # dimension variant fails loudly instead of writing vectors that can never
    # be compared to the existing ones. That check has NO HOST YET (there is no
    # main.py/startup path before M8), so all three are seeded and UNWIRED, per
    # this table's convention: the value is pinned now so the ingester and the
    # eventual startup assertion read one source, not three literals.
    "embedding_dims": 384.0,  # dims the pinned EMBEDDING_MODEL produces (UNWIRED)
    "chunk_size_chars": 1000.0,  # ingester: target passage length — docs/TASKS.md Task 3.1 (UNWIRED)
    "chunk_overlap_chars": 150.0,  # ingester: overlap between consecutive passages (UNWIRED)
    # Curator triage weights (owner-specified 2026-07-21, worker/curator.py).
    # The score is TRIAGE, never verdict: it picks WHICH candidates survive
    # curation_sanity_ceiling, and never touches weight, status or maturation
    # (ADR-006 — belief does not grant integration). Seeded rather than
    # hardcoded because they are an unvalidated prior: re-ranking an existing
    # corpus with different weights must not cost an LLM call.
    # NOTE they sum to 1.0 WITHOUT temporal_robustness, which the curator
    # collects but does not weight — an explicit gap, see UNWEIGHTED_DIMENSIONS.
    "curator_weight_generalizability": 0.30,  # (UNWIRED)
    "curator_weight_testability": 0.25,  # (UNWIRED)
    "curator_weight_actionability": 0.20,  # (UNWIRED)
    "curator_weight_evidence_quality": 0.15,  # (UNWIRED)
    "curator_weight_novelty": 0.10,  # (UNWIRED)
    "curation_sanity_ceiling": 40.0,  # candidate invariants per document above which -> flagged (UNWIRED)
    "proposal_outcome_weeks": 12.0,  # THE confrontation horizon (backtests, proposal verdicts)
    # Weeks a new/revised Strategy runs before auto-keep/close
    # (outcomes.strategy_probation_check). Also the unit of the unmeasurable
    # backstop: 2x this with no FAVORS at all closes the candidate. Read by the
    # job, which nothing schedules yet — the Monday wiring is M9.
    "strategy_probation_weeks": 12.0,
    "scenario_calibration_weeks": 4.0,  # horizon at which a dominant Scenario is scored vs reality (UNWIRED)
    # invariants
    # Default effect-vs-benchmark no-op band, used for any metric without an
    # explicit per-metric override below.
    "confrontation_margin": 0.10,  # fallback margin for any metric with no per-metric override below
    # Per-metric margins (M5). ONE absolute band cannot serve metrics on
    # incommensurable scales: measured over the real 35y benchmark_valuation,
    # four-seasons-rp's max_drawdown differs from the median of the other
    # strategies by at most +-0.041, so the 0.10 default swallowed 100% of
    # 1812 moments (0 confirmations AND 0 infirmations) and made
    # inv-diversification-drawdown permanently unmaturable. Bands are sized
    # to each metric's observed dispersion; Phase 9 calibrates them like every
    # other threshold.
    # Sized to the CONFRONTATION HORIZON (proposal_outcome_weeks = 12w), not
    # to the 756d ranking window: 2pts over a quarter is ~8.7%/y annualized —
    # an economically meaningful edge — and it sits below the median
    # cross-class dispersion of |handle - benchmark| measured on the real 35y
    # data (0.015 inflation-protected .. 0.049 equities), so moments actually
    # resolve. The inherited 0.10 was a 3y-window value: over 12w it swallowed
    # 99.4% of inflation-protected moments and left
    # inv-inflation-persistence-tips with 0 confrontations, unmaturable.
    "confrontation_margin_return": 0.02,  # no-op band (fraction) for the 'return' metric
    "confrontation_margin_max_drawdown": 0.01,  # no-op band (fraction) for the 'max_drawdown' metric
    "confrontation_margin_sortino_rolling": 0.15,  # no-op band for the 'sortino_rolling' metric
    "confrontation_margin_volatility": 0.02,  # no-op band (fraction) for the 'volatility' metric
    "vector_similarity_min": 0.35,  # curation: min embedding cosine sim to create a SUPPORTS edge (UNWIRED)
    # time-validation verdict (ARCHITECTURE.md "Birth maturation";
    # `invariants.checkpoint_verdict`). A record is judged at FIXED CHECKPOINTS
    # — every `spacing` decided moments up to `last` — and nowhere between
    # (owner decision D5; the rule and the spacing were chosen on the bench of
    # docs/research/2026-10-05-verdict-calibration). `last` is 320 because no
    # record comes near it: 35 years of a condition that never rests is about
    # 150 moments at a 12-week horizon.
    "invariant_checkpoint_spacing": 10.0,
    "invariant_checkpoint_last": 320.0,
    "invariant_time_validation_score": 0.60,  # theta: no bar is below this share of its checkpoint
    # ONE confidence, both bars, both over the WHOLE LIFE of a record.
    # `1 - confidence` is the probability that a claim which knows nothing is
    # integrated at least once, and the probability that a claim exactly at
    # theta is rejected at least once (`invariants.rejection_bars`, which is
    # what empties the dead middle below theta: "Nothing stays proposed
    # forever").
    "invariant_verdict_confidence": 0.95,
    # The null of an UNCONDITIONAL claim, and the fallback of a row not yet
    # swept. A conditional claim is judged against the MEASURED every-date
    # rate of its own protocol (`invariant.null_confirmation_rate`): 0.50 holds
    # for an asset class against the others and not for one strategy against
    # the others (invariants.py `null_confirmation_rate`).
    "invariant_null_score": 0.50,
    # regime detection (see docs/ARCHITECTURE.md formal algorithm)
    # Calibrated at M3 by a grid search over the REAL 35y history (the
    # pre-M2 hand-guessed values produced 23% whipsaws and an "Overheating"
    # call spanning the Sep-Oct 2008 Lehman collapse): every
    # (noise x confirm_prints x smoothing) combo was replayed over 1991-2026
    # and scored against 7 historical episodes the detector MUST register
    # (1994 rate shock, 1997-98 Asia/LTCM, 2000-01 dot-com recession, the
    # 2008 stagflation leg, the 2009 deflation leg, the 2020 COVID crash,
    # the 2021-22 stagflation), maximizing hits then minimizing whipsaws.
    # Winner: 7/7 events, 90 episodes, 4% whipsaw rate, no blackout > 14mo.
    # The design point that wins is LOW noise thresholds (sensitivity
    # preserved) with the chop suppressed by SMOOTHING + a 3-print
    # confirmation — not a wide noise band, which just goes blind for years
    # (a 0.9 growth-noise variant spent 1991-2001 in one "uncertain").
    # speed_scale = p90 of the SMOOTHED |speed| distribution (confidence
    # normalization only, no effect on detection).
    "regime_cpi_stagflation": 2.5,  # CPI YoY (pct) above which rising speed reads 'rising' unconditionally
    "regime_cpi_noise": 0.04,  # dead-band on smoothed CPI YoY speed below which direction reads 'flat'
    "regime_cpi_deflation": 0.0,  # CPI YoY (pct) below which the 'deflation' tag is applied to a Regime
    "regime_cpi_speed_scale": 0.4,  # normalization scale (p90 smoothed CPI speed) for inflation confidence
    "regime_growth_noise": 0.3,  # dead-band on smoothed GROWTH_COMPOSITE speed below which direction reads 'flat'
    "regime_growth_speed_scale": 3.0,  # normalization scale (p90 smoothed growth speed) for growth confidence
    "regime_vix_stress": 25.0,  # ^VIX level above which the 'stress' tag is applied to the detected Regime
    "regime_confirm_prints": 3.0,  # consecutive monthly prints required (hysteresis) to commit/flip a Regime
    # The detector classifies DIRECTION from a trailing moving average of
    # speed (the persisted market_data level/speed/acceleration stay exactly
    # as TASKS.md Task 2.2 pins them — only the detector's own read is
    # smoothed): a bare 1-month diff of the z-amplified composite is
    # dominated by single-month noise — a lone +6.3 bounce inside the 2008
    # collapse reads as "rising growth" at ANY noise threshold otherwise.
    "regime_speed_smoothing_months": 4.0,
    # scenarios / misc
    "scenario_shift_trigger": 10.0,  # dominant-scenario prob-pt shift that triggers an off-cycle UC8 (UNWIRED)
    "min_backtest_periods": 3.0,  # min completed Regime instances before a RegimeType gets Backtest/FAVORS rows
    "derivative_lookback_short": 30.0,  # days: growth/inflation derivative lookback + benchmark_valuation lookback
    # Per-side trading cost. 23 bps = Saxo's actual per-order commission
    # (owner, 2026-08-02); no FX leg, every portfolio is USD in a USD account.
    # MUST equal `ratios.TRADING_COST_BPS` (ADR-010): the replay that validates
    # a strategy and the ranking that compares it have to charge the same rate,
    # or the comparison measures arithmetic rather than strategies.
    "replay_cost_bps": 23.0,
}

# NOTORIETY SETS WHERE A CLAIM STARTS, NOT WHERE IT STOPS (owner, 2026-09-21).
#
# `initial_weight_min/max` are the notoriety bands: a claim read out of Dalio
# opens at 0.80-0.90, one from an unranked author at 0.40-0.70. That is the
# prior, and it is a judgment the owner is entitled to make.
#
# `floor_weight` is NOT that judgment, and used to be: it was 0.40 for dalio,
# 0.35 for marks, 0.20 otherwise — a reputation the data could not reach.
# Measured 2026-09-21, across 4,452 confrontations, the four books of the
# corpus confirm at 0.506 to 0.536 and every pairwise comparison is
# indistinguishable (p 0.19-0.98); Dalio's rate is the closest to chance of the
# four and the most precisely measured. Meanwhile his floor BOUND 78% of his
# invariants (58 of 74), so the reputation was not a safety net under the
# measurement — it WAS the weight, four times out of five.
#
# So the floor flattens to one author-independent value, the lowest already in
# use, whose job is now only to keep a contradicted claim faintly visible
# instead of letting it vanish from retrieval. Notoriety still buys the head
# start; history is free to take it all back. "Belief does not grant
# integration, history does" (CLAUDE.md) now holds for the weight too.
VISIBILITY_FLOOR = 0.05

INVARIANT_AUTHOR_CONFIG: list[dict[str, object]] = [
    {
        "author": "dalio",
        "floor_weight": VISIBILITY_FLOOR,
        "initial_weight_min": 0.80,
        "initial_weight_max": 0.90,
    },
    {
        "author": "marks",
        "floor_weight": VISIBILITY_FLOOR,
        "initial_weight_min": 0.75,
        "initial_weight_max": 0.85,
    },
    {
        "author": "other",
        "floor_weight": VISIBILITY_FLOOR,
        "initial_weight_min": 0.40,
        "initial_weight_max": 0.70,
    },
    {
        "author": "system",
        "floor_weight": VISIBILITY_FLOOR,
        "initial_weight_min": 0.15,
        "initial_weight_max": 0.25,
    },
]

ALLOWED_TICKERS: list[dict[str, object]] = [
    {
        "ticker": "TIP",
        "asset_class": "US_TIPS",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "TLT",
        "asset_class": "US_LONG_TREASURY",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "IEF",
        "asset_class": "US_TREASURY_7_10",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "GLD",
        "asset_class": "GOLD",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "DJP",
        "asset_class": "COMMODITIES",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "SPY",
        "asset_class": "US_EQUITY",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "VTI",
        "asset_class": "US_EQUITY",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "QQQ",
        "asset_class": "US_EQUITY",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "EFA",
        "asset_class": "INTL_EQUITY",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "EEM",
        "asset_class": "EM_EQUITY",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    # Small-cap VALUE (a factor tilt, not a size class): the single largest
    # alpha source in the countercyclical state of the art (Verdad/Rasmussen —
    # docs/Countercyclical+Investing; ~40% of its growth sleeve, the whole
    # crisis-recovery thesis). VALUE and SIZE are orthogonal — the menu had
    # broad SPY/VTI and QQQ (large GROWTH, the opposite tilt) but no value
    # factor at all. IWN = Russell 2000 Value, the closest liquid match to the
    # paper's Fama-French small value. Spliced to DFSVX (1993, corr 0.966) —
    # see HISTORY_PROXIES.
    {
        "ticker": "IWN",
        "asset_class": "US_SMALL_VALUE",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "SHY",
        "asset_class": "US_TREASURY_1_3",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    # Investment-grade CORPORATE credit — the market-signal slowdown sleeve's co-leader
    # (docs/Countercyclical+Investing, Q4: 50% DJ IG bonds), the credit-spread
    # carry that government treasuries lack. VCIT (Vanguard Intermediate-Term
    # Corporate, 2009) — a closer match to the paper's intermediate "IG bonds"
    # than broad LQD, and it splices cleanly where LQD does not: LQD's broad
    # duration mismatches every long-history proxy (monthly corr ~0.91, below
    # the gate), while VCIT tracks its own-issuer proxy VFICX at monthly 0.978.
    # Uses RESAMPLED (monthly) splice validation (seed.py) — the same lens as
    # GLD: daily 0.835 is duration-noise, monthly is the real fit.
    {
        "ticker": "VCIT",
        "asset_class": "US_IG_CREDIT",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "DBC",
        "asset_class": "COMMODITIES",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    # Onboarded for `mechanical/momentum_minvar.py` (AAAF-R, a refused-to-propose
    # benchmark — see PORTFOLIOS "aaaf-r-USD"). NO `HISTORY_PROXIES` entry for
    # either: the owner chose the TRADABLE-ONLY window over researching a
    # pre-inception splice, so AAAF-R's backtest starts wherever these two
    # actually have Yahoo history (IYR ~2000-06), not 1991 like the rest of the
    # system. That is a deliberate, narrower window, not a gap to fill later.
    {
        "ticker": "IWM",
        # Broad, same bucket as SPY/VTI/QQQ — this taxonomy has no size/cap
        # class distinct from IWN's deliberate VALUE tilt (see IWN above), and
        # IWM (Russell 2000 blend) carries no such tilt.
        "asset_class": "US_EQUITY",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "IYR",
        # A new class: REITs are a genuinely distinct risk factor, not a
        # sub-bucket of US_EQUITY. Absent from `BENCHMARK_CLASSES` on purpose,
        # same precedent as IWN's US_SMALL_VALUE — a sleeve held by only one
        # strategy needs no cross_class benchmark entry.
        "asset_class": "US_REAL_ESTATE",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "^IRX",
        "asset_class": "RISK_FREE",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "^VIX",
        "asset_class": "VOLATILITY",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "CHFUSD=X",
        "asset_class": "FX",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    # Revised macro series (ADR-003): fetched as ALFRED first-release vintages
    # (market/fetcher.py REVISED_SERIES), so each observation is dated at its
    # true vintage publication date — NO availability_lag_days applies (it is a
    # fallback only for the current-vintage path, which these never take).
    {
        "ticker": "CPIAUCSL",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "yoy_pct",
    },
    {
        "ticker": "UNRATE",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
    },
    {
        "ticker": "INDPRO",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "yoy_pct",
    },
    # Non-revised (current-vintage fetch): dated at reference date + availability_lag_days.
    {
        "ticker": "T10Y2Y",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 1,
    },
    # Credit spread (Moody's Baa corporate yield minus the 10y Treasury) — the
    # market-priced, contemporaneous business-cycle signal (Verdad/Rasmussen,
    # docs/Countercyclical+Investing; the Fama-French "default spread"): wide =
    # crisis/frozen credit = contrarian risk-ON; tight = complacent = watch
    # inflation via the curve slope (T10Y2Y, above). NOT the paper's exact HY
    # OAS (BAMLH0A0HYM2): ICE restricted historical redistribution, so FRED now
    # exposes only a ~3y rolling window of the BAML* OAS family — useless for a
    # 35y backtest.
    #
    # RE-MEASURED 2026-08-07, because the M8b Worker proposed adding
    # BAMLH0A0HYM2 twice (2020-01-02, both runs) and the constraint deserved a
    # date rather than a recollection. Still true: BAMLH0A0HYM2 returns 787
    # points from 2023-08-08, against BAA10Y's 8898 from 1991-01-02. Its stated
    # rationale was also wrong on its own terms — the invariant it wanted to
    # unblock (01KY2Q6ZQY2WH5Q32W29QVD0BK) has an empty condition and no effect,
    # so it is reference knowledge and no series could confront it. A
    # well-formed credit-spread claim already has a handle: `credit_spread` is
    # aliased to BAA10Y in SIGNAL_ALIASES.
    #
    # RE-VERIFIED 2026-08-14 (third time the question has been asked — the M8b
    # Worker twice, then the owner): BAMLH0A0HYM2 still returns 787 points from
    # 2023-08-15. The restriction is current, not a stale note.
    #
    # AND THE OBTAINABLE ALTERNATIVE WAS MEASURED, so the answer stops resting on
    # availability alone. Baa MINUS Aaa (DBAA - DAAA, 10189 daily points from
    # 1986, no ICE licence) is the purer CREDIT-QUALITY spread: both legs are
    # corporate and of similar duration, so the Treasury leg and most of the
    # duration mismatch cancel — exactly the mixture BAA10Y is criticised for
    # carrying. Substituted as the credit signal with everything else unchanged:
    #
    #     full 1991-2026   sortino 1.237 -> 1.081   CAGR 11.27% -> 10.17%  reject
    #     train            trade-off (better drawdown, much worse sortino/CAGR)
    #     valid            sortino 1.076 -> 1.043   CAGR  9.48% ->  8.93%  reject
    #
    # The theoretical objection is sound and the correction does not pay:
    # removing the duration/liquidity mixture removes information with it.
    # BAA10Y stays for a MEASURED reason now, not for want of an alternative.
    #
    # BAA10Y is IG- not HY-grade but carries the same credit-
    # stress cycle, is daily from 1986 (before the ~1991 floor), and is not
    # ICE-licensed. DATA-LAYER availability only: wiring it into regime
    # CLASSIFICATION is the detector rework (I-38, measure-first), not this row.
    {
        "ticker": "BAA10Y",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 1,
    },
    # 10-year constant-maturity yield — the LEVEL, which T10Y2Y (a 10y-2y
    # spread) does not carry and ^IRX (13-week bill) is the wrong maturity
    # for. Fetched for the `real_yield_10y` derived signal below: the LONG
    # real yield is what gold's opportunity-cost claim is stated against, and
    # it partitions history very differently from the short real rate
    # (irx - CPI YoY sits below 2.5% for 88% of 1991-2026).
    {
        "ticker": "DGS10",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 1,
    },
    # THE THREE METALS AS INDICATORS (owner, 2026-11-08: "add silver and copper
    # as indicators on the same footing as gold, and comparators between gold,
    # silver and copper"). Front-month futures, in their natural units — gold
    # and silver in USD per troy ounce, copper in USD per pound — because the
    # comparators are read as prices of one another (gold/silver near 80), and
    # GLD's stored level is a total-return index, no quote. Daily from
    # 2000-08-30; a roll between contracts shows as a small step. Class METAL:
    # a price (its momentum is read in percent), never a sleeve.
    {
        "ticker": "GC=F",
        "asset_class": "METAL",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "SI=F",
        "asset_class": "METAL",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "HG=F",
        "asset_class": "METAL",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    # The 5-year REAL yield, the TIPS market yield (percent, daily from
    # 2003-01-02 — a narrower window than 1991, like IYR's). Owner, 2026-11-08:
    # one of the two legs of the digest's gold switch
    # (`mechanical/gold_switch.py`); and the MARKET's real rate, where
    # `real_yield_10y` is DGS10 minus lagged CPI. Lag measured that day against
    # FRED first-release vintages, 264 observations: min 1, median 1, p95 3,
    # max 6 — 5 is the p95 plus two days, JPNASSETS' rule.
    {
        "ticker": "DFII5",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 5,
    },
    # THE JAPANESE 10-YEAR YIELD (owner, 2026-12-20, "Japan only": the Worker
    # proposed it with the Bund and US breakevens). Japan is the largest foreign
    # holder of Treasuries, and the Bank of Japan's hikes pull its savers' money
    # home: the spillover the stack's IEF book cannot see in US prices alone.
    # The Ministry of Finance's daily benchmark (market/fetcher.py
    # `fetch_mof_jgb`). A session is posted the next business day, a Friday's on
    # Monday; 7 days covers the Golden Week and New Year closures, and the
    # live tail is clamped at the fetch date, so only history is dated late.
    {
        "ticker": "JGB10Y",
        "asset_class": "MACRO",
        "currency": "JPY",
        "source": "mof",
        "tenor": "10Y",
        "transform": "none",
        "availability_lag_days": 7,
    },
    # THE DOLLAR AND THE FED'S EXPECTED PATH (owner, 2026-11-13: "yes, add them
    # and run the study", after reading a newsletter's macro panel against what
    # the tape already held). The tape carried two exchange rates, feeding
    # GLOBAL_LIQUIDITY, and no dollar index; the 2-year yield only inside the
    # 10y-2y slope; the policy rate not at all.
    #
    # The ICE dollar index (DXY: a basket weighted toward the euro, the yen and
    # sterling), daily from 1971. A price index: its momentum is read in percent.
    # Class DOLLAR, its own, so it is an indicator the freshness alert watches
    # and never a sleeve (FX is neither).
    {
        "ticker": "DX-Y.NYB",
        "asset_class": "DOLLAR",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    # THE OWNER'S OWN FUNDS (owner, 2026-11-22): what they hold outside the system,
    # read for its trend so the digest says each Sunday where it stands against the
    # overlay's lines — see OWNER_FUNDS. Quoted in the fund's own currency, EUR,
    # the one exception to "USD end to end": the owner's decision is taken on the
    # price they hold, and the dollar moved that price's trend line on 2026-11-22
    # (below its 300-day average in USD, above it in EUR). Never a sleeve.
    #
    # The owner's fund is BNP Paribas Easy MSCI ACWI EUR Acc (LU3243907741, Yahoo
    # EEAB.DE), listed 2026-02: too young for a 300-day average. The series read is
    # the same index in the same currency, iShares MSCI ACWI on Xetra in EUR
    # (IUSQ.DE, daily from 2011-10) — the trend of an index, not of a wrapper.
    {
        "ticker": "IUSQ.DE",
        "asset_class": "OWNER_FUND",
        "currency": "EUR",
        "source": "yahoo",
        "transform": "none",
    },
    # The 2-year Treasury yield (daily from 1976) and the effective federal funds
    # rate (daily from 1954): the first prices the policy rate the market expects
    # over two years, the second is that rate today — `fed_path_2y` below.
    # Lags measured on 2026-11-13 against FRED first releases over a year, both
    # series alike: min 1, median 1, p95 3, max 6 — 5 is the p95 plus two days,
    # JPNASSETS' rule (the p95 is a Friday print published on Monday).
    {
        "ticker": "DGS2",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 5,
    },
    {
        "ticker": "DFF",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 5,
    },
    # THE FOMC'S TARGET (2026-12-13), the input of `fed_funds_policy`: the single
    # rate until 2008-12-15, the range's two bounds since. Class POLICY_RATE, not
    # MACRO: they are read through the policy rate they make, so neither the
    # tape nor the freshness alert lists them — DFEDTAR ended in 2008 and would
    # read as overdue forever, and `fed_funds_policy` itself stops, and is
    # flagged, if the range stops. Lag measured 2026-12-13 against first-release
    # vintages, 377 observations of DFEDTARU: min -1, median 0, p95 0, max 2;
    # 2 is the p95 plus two days. Before 1994 the FOMC did not announce its
    # target, so DFEDTAR dates a change a day or so before anyone was sure of it.
    {
        "ticker": "DFEDTAR",
        "asset_class": "POLICY_RATE",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 2,
    },
    {
        "ticker": "DFEDTARL",
        "asset_class": "POLICY_RATE",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 2,
    },
    {
        "ticker": "DFEDTARU",
        "asset_class": "POLICY_RATE",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 2,
    },
    # Crude oil, WTI spot (USD per barrel, daily from 1986) — THE WORKER'S OWN
    # PROPOSAL, the first system idea applied (innovation of 2026-11-08,
    # owner: "oui ajoute le pétrole"). Its case: the Hormuz shock drives the
    # inflation that decides whether the stack's bonds come back, and nothing
    # the system read priced oil — DBC/DJP blend it with every other commodity.
    # MACRO, not a sleeve: it is a signal, never held. Taken as quoted: one
    # print went NEGATIVE (2020-04-20, -36.98, a contract-expiry squeeze), so
    # its speed is a difference in dollars, never a percentage.
    #
    # ITS LAG IS MEASURED, and the first guess was the dangerous direction: 1 day,
    # as for BAA10Y, while the EIA publishes spot prices about weekly. Measured on
    # 2026-11-08 against FRED first-release vintages, 262 observations over a
    # year: min 1, median 6, p95 8, max 13 days. 10 is the p95 plus two days,
    # JPNASSETS' rule; shorter dates a price before it was known, which is
    # lookahead in the 35y sweep of every invariant written on `oil`.
    {
        "ticker": "DCOILWTICO",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 10,
    },
    # SAME-DAY CRUDE (owner, 2026-12-20, the shadow Workers' proposal): FRED
    # posts the WTI spot about five days late (DCOILWTICO above), so the Gulf
    # tanker attacks of 2026-12-17 were not yet in it on 2026-12-20. Brent, the
    # seaborne benchmark Hormuz moves, and WTI, both front-month futures with a
    # close knowable the day it is made: Brent from 2007-07, WTI from 2000-08.
    # MACRO like the spot: CL=F printed NEGATIVE on 2020-04-20, so its speed is
    # a difference in dollars, never a percentage.
    {
        "ticker": "BZ=F",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    {
        "ticker": "CL=F",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "yahoo",
        "transform": "none",
    },
    # POSITIONING (owner, 2026-11-19 — the Worker's proposal of that day, to test
    # its crowding and forced-liquidation readings against positions rather than
    # infer them from prices). The CFTC's Commitments of Traders: a group's net
    # position as a percent of open interest, weekly, dated the Friday of its
    # release (market/fetcher.py `fetch_cftc_series`). `contract` is the CFTC's
    # code, `traders` the group read.
    #
    # FINANCIAL CONTRACTS READ TWO GROUPS, from the Traders in Financial Futures
    # report (2006 on): ASSET MANAGERS, whose positions are directional, and
    # LEVERAGED FUNDS. The legacy report's single "speculators" group merged them,
    # and in Treasuries it read the hedge funds' basis trade — long cash bonds,
    # short futures, no view — as a bet against bonds: a deep net short that is
    # the norm since about 2018, not a signal (owner, 2026-11-19, on reading it
    # against the Worker's long-duration book). Commodities keep the legacy
    # report, whose non-commercials there are the speculators, from 1986.
    {
        "ticker": "COT_ES_AM",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "13874A",  # S&P 500 e-mini
        "traders": "asset_managers",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_ES_LF",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "13874A",  # S&P 500 e-mini
        "traders": "leveraged_funds",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_ZN_AM",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "043602",  # 10-year Treasury note
        "traders": "asset_managers",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_ZN_LF",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "043602",  # 10-year Treasury note
        "traders": "leveraged_funds",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_ZT_AM",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "042601",  # 2-year Treasury note
        "traders": "asset_managers",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_ZT_LF",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "042601",  # 2-year Treasury note
        "traders": "leveraged_funds",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_DX_AM",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "098662",  # US dollar index
        "traders": "asset_managers",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_DX_LF",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "098662",  # US dollar index
        "traders": "leveraged_funds",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_JY_AM",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "097741",  # Japanese yen
        "traders": "asset_managers",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_JY_LF",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "097741",  # Japanese yen
        "traders": "leveraged_funds",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_VX_AM",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "1170E1",  # VIX futures
        "traders": "asset_managers",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_VX_LF",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "1170E1",  # VIX futures
        "traders": "leveraged_funds",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_GC",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "088691",  # gold
        "traders": "speculators",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_SI",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "084691",  # silver
        "traders": "speculators",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_HG",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "085692",  # copper
        "traders": "speculators",
        "transform": "none",
        "availability_lag_days": 3,
    },
    {
        "ticker": "COT_CL",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "cftc",
        "contract": "067651",  # WTI crude oil
        "traders": "speculators",
        "transform": "none",
        "availability_lag_days": 3,
    },
    # GLOBAL_LIQUIDITY components (market/liquidity.py) — non-revised
    # in practice (ADR-003 consequences), current-vintage fetch.
    #
    # ALL FOUR ARE MEASURED against ALFRED first-release vintages (2026-08-23),
    # over each series' vintage-covered period — before that period a series'
    # apparent lag is the coverage boundary, not a publication delay, and reads
    # in the thousands of days:
    #   M2SL       n=222  min 37 p50 (era-dependent, see below) max 58  -> 60
    #   JPNASSETS  n=160  min 29 p50 34 p95 38 max 65                   -> 40
    #   WALCL      n=788  min  1 p50  1 p95  1 max  8                   ->  5 (unchanged)
    #   ECBASSETSW n=337  min  4 p50  4 p95  5 max 11                   ->  5 (unchanged)
    #
    # WALCL and ECBASSETSW were estimates and turned out to be right, so they
    # are LEFT ALONE deliberately. WALCL at 5 against a typical 1 is four days
    # conservative and ECBASSETSW at 5 sits on its own p95; both admit a rare
    # few days of anticipation in their thin tails. Moving them would buy a
    # handful of days on two weekly components of one composite and cost a full
    # re-seed, which shifts GLOBAL_LIQUIDITY and the regime history with it.
    # Not worth it — but now it is a decision on numbers rather than an
    # unexamined default.
    #
    # The ALFRED path itself was considered for all four and DECLINED
    # (docs/IMPROVEMENTS.md I-56): vintages start 2011 for WALCL, 2013 for
    # JPNASSETS and 2020 for ECBASSETSW, so it would date the recent tail
    # exactly and leave the constant in place for most of the sample — a
    # discontinuity partway through every 35-year walk, in the four inputs of
    # one composite.
    #
    # The two below were ESTIMATED until 2026-08-23 and both were too SHORT,
    # which is the
    # dangerous direction: a lag shorter than reality dates a value before it
    # existed, and `ts <= t` is the point-in-time filter of the replay AND of
    # the 35y invariant sweep — so the understatement is lookahead, and it
    # inflates whatever it touches.
    #
    # Measured from ALFRED first-release vintages (`output_type=3` over a
    # bounded realtime window — `output_type=2` with the 1776 window that
    # `fetch_fred_observations` forces returns HTTP 500 for these two):
    #   M2SL, 222 monthly observations 2008-2026, in two release regimes —
    #     the H.6 went weekly -> monthly in Feb 2021:
    #       before: n=157, min 37, median 42, max 46
    #       since:  n=65,  min 49, median 55, max 58
    #     Was 17. Concretely: obs 2026-06-01 first published 2026-07-28, and
    #     the DB dated it 2026-06-18 — 40 days before it existed, more than a
    #     full monthly decision cycle.
    #   JPNASSETS, 162 observations: min 29, median 34, p95 38, max 65.
    #     Was 30 — BELOW the median, so about half the series was early.
    #
    # 60 covers M2SL's worst case (58) with two days for a holiday-shifted
    # release. 40 covers JPNASSETS' p95 and deliberately NOT its two 63/65d
    # outliers (2015-06 and 2021-06, both June observations published in
    # August): covering them would cost a month of systematic staleness on
    # 98.8% of observations, on a series feeding the liquidity composite that
    # regime detection reads. The residual is named rather than hidden — 2
    # months in 162 with at most ~25 days of anticipation, on one component
    # of a four-part composite.
    #
    {
        "ticker": "M2SL",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 60,
    },
    {
        "ticker": "WALCL",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 5,
    },
    {
        "ticker": "ECBASSETSW",
        "asset_class": "MACRO",
        "currency": "EUR",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 5,
    },
    {
        "ticker": "JPNASSETS",
        "asset_class": "MACRO",
        "currency": "JPY",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 40,  # measured; see the M2SL note above
    },
    # THE TWO DRAINS ON THE FED'S BALANCE SHEET (2026-11-13), the inputs of
    # `net_liquidity` below: the Treasury's account at the Fed (WTREGEN, millions,
    # Wednesday level from 2002-12, the H.4.1 release WALCL comes from) and the
    # overnight reverse repo (RRPONTSYD, billions, daily from 2003-02). Measured
    # that day against FRED first releases over a year: WTREGEN min 1, p95 1,
    # max 2 — the same as WALCL, so it takes WALCL's 5 and the two legs of one
    # release are dated alike; RRPONTSYD 0 on all 257 prints (the New York Fed
    # publishes the operation the same afternoon) — 2 is the p95 plus two days.
    {
        "ticker": "WTREGEN",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 5,
    },
    {
        "ticker": "RRPONTSYD",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 2,
    },
    # FX helpers for the GLOBAL_LIQUIDITY USD-conversion (market/liquidity.py
    # usd_convert). FRED, not Yahoo: DEXUSEU (USD per EUR, from 1999) and DEXJPUS
    # (JPY per USD, from 1971) reach back far enough that WALCL (2002) — not the
    # FX feed — sets the composite's floor; Yahoo's EURUSD=X/JPY=X only start
    # ~2003 and would have gated the composite two years late (skipna=False).
    #
    # WEEKLY, NOT DAILY, in publication: the Fed's H.10 release carries a week of
    # daily rates every Monday. Measured 2026-12-13 against first-release
    # vintages, 254 observations of each over a year: min 3, median 5, p95 7,
    # max 13 days. 9 is the p95 plus two days; the 1 it replaced dated a rate up
    # to twelve days before it was published, and made a normal week between
    # releases read as a frozen feed.
    {
        "ticker": "DEXUSEU",
        "asset_class": "FX",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 9,
    },
    {
        "ticker": "DEXJPUS",
        "asset_class": "FX",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 9,
    },
    # THE DEBT LEG (2026-09-20) — see market/debt.py for why these exist and
    # why GDP alone takes the ALFRED first-release path.
    #
    # availability_lag_days is measured from the OBSERVATION date, and FRED
    # dates a quarterly observation at the quarter's START, so the lag spans
    # the quarter plus the release delay. Z.1 lands about ten weeks after the
    # quarter ends: Q2 2026 is dated 2026-04-01 and published ~2026-09-10,
    # hence 165. Verified against the live series on 2026-09-20 (Q2 present,
    # Q3 absent).
    {
        "ticker": "TCMDODNS",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 165,
        "description": "Z.1 domestic nonfinancial debt, millions USD (DEBT_TO_GDP numerator)",
    },
    # GDP is in REVISED_SERIES (market/fetcher.py): its ALFRED vintages start
    # 1991-12-04, which covers the whole backfill window, so it is dated by
    # true first release and needs no lag.
    {
        "ticker": "GDP",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 0,
        "description": "GDP, billions USD SAAR (DEBT_TO_GDP denominator)",
    },
    # H.8 is weekly, published Fridays for the week ending the prior Wednesday.
    {
        "ticker": "TOTBKCR",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 10,
        "description": "Bank credit, all commercial banks, billions USD (CREDIT_GROWTH input)",
    },
    # Delinquency lands about eight weeks after the quarter ends; same
    # quarter-start dating as Z.1, hence 150. Dalio's early-top marker: "the
    # riskiest debtors start to miss payments, lenders begin to worry".
    {
        "ticker": "DRSFRMACBS",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "fred",
        "transform": "none",
        "availability_lag_days": 150,
        "description": "Single-family residential mortgage delinquency rate, percent",
    },
    {
        "ticker": "GROWTH_COMPOSITE",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "composite",
        "transform": "composite",
    },
    {
        "ticker": "GLOBAL_LIQUIDITY",
        "asset_class": "GLOBAL_LIQUIDITY",
        "currency": "USD",
        "source": "composite",
        "transform": "composite",
    },
    # The debt leg's two composites. A row here is NOT decoration: it is what
    # exposes a series to the Worker's `market_fetch` (worker/tools.py gates on
    # `active = 1` in this table) and what keeps `seed._prune_retired_series`
    # from deleting the series on every run — its keep-set is this table plus
    # DERIVED_SIGNALS, and a composite in neither is pruned, then silently left
    # missing if its inputs fail to fetch. HOW they are built is
    # market/composites.py's business; this row is what makes them visible.
    {
        "ticker": "DEBT_TO_GDP",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "composite",
        "transform": "composite",
    },
    {
        "ticker": "CREDIT_GROWTH",
        "asset_class": "MACRO",
        "currency": "USD",
        "source": "composite",
        "transform": "composite",
    },
]
# Macro/composite tickers are exposed to the Worker's market_fetch but are
# NEVER valid allocation assets (Writeback realloc gate 5 checks asset_class).

# The 5 coarse classes benchmark_valuation.asset_class rows use for
# effect.method='cross_class'. Maps fine allowed_tickers.asset_class -> coarse.
BENCHMARK_CLASSES: dict[str, list[str]] = {
    "equities": ["US_EQUITY", "INTL_EQUITY", "EM_EQUITY"],
    "bonds": ["US_LONG_TREASURY", "US_TREASURY_7_10", "US_TREASURY_1_3"],
    "inflation-protected": ["US_TIPS"],
    "gold-commodities": ["GOLD", "COMMODITIES"],
    "cash": ["US_TBILL"],
}
# US_SMALL_VALUE (IWN) is DELIBERATELY absent here. It is a portfolio SLEEVE
# (held in tilt books, priced directly from market_data), not a cross_class
# benchmark. Adding it as a benchmark class — folded into 'equities' OR on its
# own — would shift the cross_class comparator of EVERY existing invariant: the
# benchmark for method='cross_class' is the median of the OTHER classes
# (invariants.py `_median_asof_forward`), so a 6th class moves that median for
# all of them, silently re-scoring settled confrontations. When a small-value
# INVARIANT is eventually written, add the class THEN, with that re-scoring in
# view. A sleeve needs no benchmark class (macro/FX/VIX tickers are investable-
# excluded the same way); the reallocation gate checks allowed_tickers, not
# benchmark membership.
# The US_TBILL sleeve carries no fetchable ticker: it is represented by the
# synthetic 'cash' asset, which accrues at rf_daily from ^IRX (docs/TASKS.md
# NAV conventions; reallocation gate allows "... or 'cash'") and floors at
# 1960. BIL (the former US_TBILL ETF) was retired — same economic role, worse
# history (2007), and no viable HISTORY_PROXIES splice at any resolution
# tested. The cash cross_class benchmark (M5) reads that synthetic series.
# Excluded (not investable sleeves) — see NON_PRICE_ASSET_CLASSES below.

# THE CLASSES WHOSE `level` IS NOT A PRICE. This lived as prose in the comment
# above until 2026-08-23, and a second reader then needed it: `worker/tools.py`
# normalises `speed`/`acceleration` to percent-of-level so the Worker can
# compare momentum across tickers, which is right for a price and a category
# error for a rate. Written from the comment's memory it would have said
# `MACRO` alone and silently reported "^IRX +2.3%" for a 10bp move in the
# risk-free rate, since ^IRX is class RISK_FREE — the distinction was recorded,
# just not anywhere code could read it (CLAUDE.md: encode the rule, not a note).
#
# An EXCLUSION list, not a whitelist of price classes, because new classes here
# are overwhelmingly new price sleeves (US_REAL_ESTATE and US_SMALL_VALUE were
# the last two) and those are then correct by default. A new RATE-like class
# must be added here, which is why it sits beside BENCHMARK_CLASSES: the same
# review that decides a class is not an investable sleeve decides this.
#
# NOT the same set as "not an investable sleeve", which is why it took a second
# pass to get right. FX was in it on that reasoning and does not belong: an FX
# quote IS a price, and its absolute speed scales with its level exactly like a
# share price — DEXJPUS trades near 148 and CHFUSD=X near 1.13, so the same 1%
# move shows as 1.5 against 0.011, the 136x artefact this normalisation exists
# to remove. Not investable and not a price are different questions.
#
# The three that remain are each non-price for their OWN reason, and the reason
# matters because a single sentence about them would be false for two:
#   MACRO / RISK_FREE — already percentage points (a yield, a spread, a slope);
#   VOLATILITY        — annualised vol points, not a tradable level;
#   GLOBAL_LIQUIDITY  — `100 + 10 x mean(z)` over a trailing 5y window
#                       (market/liquidity.py), a z-score index whose zero point
#                       is arbitrary, so a percentage OF it means nothing.
#   POLICY_RATE       — the FOMC's target, percentage points like MACRO; its own
#                       class only so the tape and the alert leave it out.
NON_PRICE_ASSET_CLASSES: frozenset[str] = frozenset(
    {"MACRO", "RISK_FREE", "VOLATILITY", "GLOBAL_LIQUIDITY", "POLICY_RATE"}
)

# The classes NO allocation may hold: the non-price ones and FX. The
# question the paragraph above separates from "is it a price". Two gates used
# `asset_class != 'MACRO'` until 2026-11-08, which named the only non-sleeve
# class there was when they were written and let ^VIX, ^IRX and the FX quotes
# through as holdable.
NON_SLEEVE_ASSET_CLASSES: frozenset[str] = NON_PRICE_ASSET_CLASSES | {
    "FX",
    "METAL",
    "DOLLAR",
    "OWNER_FUND",
}

# The funds the owner holds outside the system (class OWNER_FUND), by the name the
# owner knows them under: the MSCI ACWI their retirement plan (PER) returns to.
OWNER_FUNDS: dict[str, str] = {
    "IUSQ.DE": "MSCI ACWI in EUR — the index of your PER's BNP fund LU3243907741"
}

# The series the Worker reads as INDICATORS on its macro tape, and whose
# freshness is watched. VOLATILITY and RISK_FREE joined MACRO on 2026-11-08
# (owner: the VIX "at the same level of information as oil"): ^VIX and ^IRX were
# fetched and listed among the fetchable series, yet absent from the tape the
# Worker reasons on.
INDICATOR_ASSET_CLASSES: tuple[str, ...] = (
    "MACRO",
    "VOLATILITY",
    "RISK_FREE",
    "METAL",
    "DOLLAR",
)

# THE MACRO TAPE BY FAMILY (owner, 2026-11-08: "oil, volatility, liquidity,
# gold, rates are all macro indicators that let you understand the present and
# anticipate the future — tell the Worker so it uses them"). Each family is a
# question the Worker can put to the tape; a series of an indicator class that
# no family names is still printed, under "other", so a new one is never
# dropped. GLD is the one PRICE here: gold is read as an indicator as well as
# held as a sleeve.
MACRO_INDICATOR_FAMILIES: dict[str, tuple[str, ...]] = {
    "rates and the yield curve": (
        "DGS10",
        "T10Y2Y",
        "DGS2",
        "DFF",
        "fed_funds_policy",
        "fed_path_2y",
        "^IRX",
        "DFII5",
        "real_yield_10y",
        "real_rate",
        "JGB10Y",
    ),
    "credit and debt": (
        "BAA10Y",
        "CREDIT_GROWTH",
        "DRSFRMACBS",
        "DEBT_TO_GDP",
        "TOTBKCR",
        "TCMDODNS",
    ),
    "inflation and growth": (
        "CPIAUCSL",
        "INDPRO",
        "UNRATE",
        "sahm_rule",
        "GROWTH_COMPOSITE",
        "GDP",
    ),
    "liquidity": (
        "WALCL",
        "WTREGEN",
        "RRPONTSYD",
        "net_liquidity",
        "ECBASSETSW",
        "JPNASSETS",
        "M2SL",
        "m2_yoy",
        "m2_accel_12m",
    ),
    "the dollar": ("DX-Y.NYB",),
    "energy": ("DCOILWTICO", "CL=F", "BZ=F", "brent_wti_spread"),
    "volatility": ("^VIX",),
    "positioning": (
        "COT_ES_AM",
        "COT_ES_LF",
        "COT_ZN_AM",
        "COT_ZN_LF",
        "COT_ZT_AM",
        "COT_ZT_LF",
        "COT_DX_AM",
        "COT_DX_LF",
        "COT_JY_AM",
        "COT_JY_LF",
        "COT_VX_AM",
        "COT_VX_LF",
        "COT_GC",
        "COT_SI",
        "COT_HG",
        "COT_CL",
    ),
    "metals: gold, silver, copper": (
        "GLD",
        "GC=F",
        "SI=F",
        "HG=F",
        "gold_silver_ratio",
        "copper_gold_ratio",
        "gold_10y_dev",
    ),
    "equities": ("equity_trend",),
}

# The derived series that are NOT composites. The four composites used to be
# listed here too — two of them, anyway, which is how DEBT_TO_GDP and
# CREDIT_GROWTH came to be in neither this map nor ALLOWED_TICKERS and were
# pruned on every seed run. They are declared in market/composites.py and
# carried in ALLOWED_TICKERS above, so this map no longer names any of them
# rather than naming half of them.
DERIVED_SIGNALS: dict[str, str] = {
    # THE METALS' COMPARATORS (owner, 2026-11-08), each the price of one metal in
    # units of another, on the days both futures print. Gold/silver RISES when
    # gold outpaces silver — the defensive metal over the half-industrial one;
    # copper/gold RISES when the industrial metal outpaces the defensive one,
    # the market's growth-versus-fear gauge. Those readings are the customary
    # ones, not measured here.
    "gold_silver_ratio": "GC=F / SI=F  # ounces of silver one ounce of gold buys",
    # Per THOUSAND, so the figure reads 1.5 rather than 0.0015, whose speed the
    # four decimals every number reaches the Worker with would round away.
    "copper_gold_ratio": "1000 x HG=F / GC=F  # copper USD/lb per 1000 USD/oz of gold",
    # THE BRENT-WTI GAP (owner, 2026-12-20, proposed the same day by the Opus 5.5
    # and GPT-6.3 Astra shadow Workers): seaborne crude less US inland crude,
    # USD a barrel, on the days both futures print. Customarily read as a
    # seaborne supply scare when it widens and a demand scare when both legs
    # fall together; that reading is the custom, not measured here.
    "brent_wti_spread": "BZ=F - CL=F  # Brent less WTI front-month futures, USD/bbl",
    # THE SAHM RULE (owner, 2026-12-20): measured that day as the reading that
    # sees a US recession first with the fewest false alarms
    # (docs/research/2026-12-20-recession-detectors). At 0.50 or more,
    # `alerts.recession_alert` tells the owner.
    "sahm_rule": "avg3(UNRATE) - min of avg3(UNRATE) over the 12 prior prints  # pp",
    "real_rate": "irx - CPIAUCSL(yoy_pct)   # nominal SHORT rate minus inflation",
    # THE FED'S EXPECTED PATH (2026-11-13): what the 2-year yield prices above
    # the policy rate today, in percentage points. Customarily read as hikes
    # priced when positive and cuts when negative — a term premium sits in it
    # too, so zero is the custom, not a measured neutral. Read on DGS2's
    # calendar, DFF as last known (it prints on weekends).
    "fed_path_2y": "DGS2 - DFF  # 2-year yield minus the effective fed funds rate",
    # THE POLICY RATE (2026-11-14): DFF is the EFFECTIVE rate, whose daily
    # spikes made a 30-day fall of 0.10 point fire on 89 days of 1997, a year
    # without a cut. Since 2026-12-13 the FOMC's own target, which has no spikes
    # and moves the day a decision is known (it was the median of the last 20
    # DFF prints, 13 days late: docs/FED_POLICY_RATE_TIMING.md);
    # `fed_funds.speed < -0.20` reads "the Fed cut within the month".
    "fed_funds_policy": "DFEDTAR, then midpoint of DFEDTARL/DFEDTARU  # the FOMC target",
    # THE FED'S NET LIQUIDITY (2026-11-13), billions USD: the balance sheet less
    # the two accounts that hold its reserves away from the banks. Read on the
    # H.4.1 Wednesdays WALCL is dated by. A day without a reverse repo
    # operation is ZERO, not the last one: before the standing facility opened
    # in 2013-09 operations were rare tests, and carrying 2008's 26 bn forward
    # for five years would invent a drain.
    "net_liquidity": "WALCL/1000 - WTREGEN/1000 - RRPONTSYD  # Fed assets less TGA and RRP",
    # The LONG real yield — a distinct signal, not a refinement of real_rate:
    # opportunity-cost claims (gold vs a yielding alternative) are stated
    # against the 10y, and the two disagree on most of the sample (the short
    # real rate is < 2.5% for 88% of 1991-2026; the long one is not).
    "real_yield_10y": "DGS10 - CPIAUCSL(yoy_pct)  # nominal 10y yield minus inflation",
    # BROAD-MONEY family. Distinct from GLOBAL_LIQUIDITY, which is a 5y
    # z-score of CENTRAL-BANK balance sheets + M2: base money and broad money
    # diverge hard (QE inflates CB assets without proportional deposit
    # growth), GLOBAL_LIQUIDITY floors at 2003 on WALCL, and its speed/
    # acceleration are 7-DAY (a wiggle) where a money-growth claim is annual.
    # M2 is the ONLY live broad aggregate: every US M3 series is discontinued
    # (OECD MABMM301USM189S ends 2023-11; the Fed's own M3 died in 2006), so
    # an M3-conditioned invariant cannot be evaluated forward at all.
    "m2_yoy": "M2SL year-over-year %  # broad money GROWTH, monthly, from 1959",
    "m2_accel_12m": "m2_yoy - m2_yoy(12m ago)  # is money growth FASTER than a year ago",
    # Time-series momentum / tactical-allocation trend filter (Faber;
    # Moskowitz-Ooi-Pedersen): >0 iff price sits above its 10-month SMA.
    # Confirms that liquidity is actually transmitting into risk-asset prices.
    "equity_trend": "SPY / SMA10m(SPY) - 1  # equity price vs its 10-month average",
    # Gold priced in units of the 10y nominal yield (GLD / DGS10), as a log
    # deviation from its own 7-year (84-month) trend. >0 = the ratio sits
    # above its 7y average; its `speed` feature (6-month lookback,
    # market/derivatives.py) is the owner's momentum leg. Owner note (2026-07)
    # proposed it as a regime-TRANSITION feature at a 12-24m horizon; the
    # engine can only score a handle over one 12w horizon, so what is matured
    # here is its measurable kernel — a short-horizon gold tilt
    # (inv-gold-ratio-trend-tilt). The edge survives with the low-real-yield
    # regime removed (0.727 on N=33), so it is NOT a surface proxy of
    # inv-gold-low-real-yield (CURATOR RULE 2).
    "gold_10y_dev": "log(GLD / DGS10 / SMA84m(GLD / DGS10))  # gold/10y-yield ratio vs its 7y trend",
}

SIGNAL_ALIASES: dict[str, str] = {
    "inflation": "CPIAUCSL",
    "growth": "GROWTH_COMPOSITE",
    "liquidity": "GLOBAL_LIQUIDITY",
    "irx": "^IRX",
    "real_rate": "real_rate",
    "real_yield": "real_yield_10y",
    # 'liquidity' is CENTRAL-BANK liquidity (GLOBAL_LIQUIDITY); 'broad_money'
    # is DEPOSIT money (M2). Not variants — see ARCHITECTURE CURATOR RULE 2.
    "broad_money": "m2_yoy",
    "broad_money_accel": "m2_accel_12m",
    "equity_trend": "equity_trend",
    "regime": "regime",
    # The two market-priced business-cycle signals (Verdad state of the art):
    # the credit spread (primary — growth/crisis) and the yield-curve slope
    # (secondary — inflation direction). Both are contemporaneous, unlike the
    # lagged CPI/GDP the detector currently classifies on (I-38). Friendly
    # aliases; the raw tickers are already valid signals via allowed_tickers.
    "credit_spread": "BAA10Y",
    "yield_slope": "T10Y2Y",
    # Gold/10y-yield ratio vs its 7y trend (see DERIVED_SIGNALS) — the signal
    # backing inv-gold-ratio-trend-tilt.
    "gold_10y_dev": "gold_10y_dev",
    # THE DEBT LEG (2026-09-20). A recall study of the corpus's largest book —
    # Dalio on big debt cycles — found the curator's reading complete and its
    # yield capped by this vocabulary instead: it kept writing "requires debt
    # aggregates that do not exist in the signal vocabulary" as its reason for
    # demoting a claim to a reference note. The agent now measures the thing
    # the book is about. See market/debt.py for what each series answers.
    "debt_to_gdp": "DEBT_TO_GDP",
    "credit_growth": "CREDIT_GROWTH",
    "delinquency": "DRSFRMACBS",
    # Equity fear (2026-11-08): the Worker wrote a claim on `^VIX` and the
    # sweep demoted it to a reference note — the series was fetched and named
    # nowhere in the vocabulary.
    "vix": "^VIX",
    # The energy shock (2026-11-08), the Worker's own proposal: see the
    # DCOILWTICO row in ALLOWED_TICKERS.
    "oil": "DCOILWTICO",
    # Same-day crude (2026-12-20): see the BZ=F and CL=F rows and DERIVED_SIGNALS.
    "brent": "BZ=F",
    "wti": "CL=F",
    "brent_wti": "brent_wti_spread",
    # The Sahm rule (2026-12-20): see DERIVED_SIGNALS.
    "sahm": "sahm_rule",
    # The market's 5-year real yield (2026-11-08): see the DFII5 row.
    "real_yield_5y": "DFII5",
    # Japan's 10-year government yield (2026-12-20): see the JGB10Y row.
    "jgb_10y": "JGB10Y",
    # The metals' comparators (2026-11-08): see DERIVED_SIGNALS.
    "gold_silver": "gold_silver_ratio",
    "copper_gold": "copper_gold_ratio",
    # The dollar and the Fed (2026-11-13): see their ALLOWED_TICKERS rows and
    # DERIVED_SIGNALS.
    "dollar": "DX-Y.NYB",
    "fed_path": "fed_path_2y",
    # The Fed's own decisions, not the bill market's anticipation of them
    # (`irx`): owner, 2026-11-14.
    "fed_funds": "fed_funds_policy",
    "net_liquidity": "net_liquidity",
    # Positioning, a group's net percent of open interest (2026-11-19): see the
    # COT_* rows in ALLOWED_TICKERS.
    "asset_mgr_equities": "COT_ES_AM",
    "lev_funds_equities": "COT_ES_LF",
    "asset_mgr_10y": "COT_ZN_AM",
    "lev_funds_10y": "COT_ZN_LF",
    "asset_mgr_2y": "COT_ZT_AM",
    "lev_funds_2y": "COT_ZT_LF",
    "asset_mgr_dollar": "COT_DX_AM",
    "lev_funds_dollar": "COT_DX_LF",
    "asset_mgr_yen": "COT_JY_AM",
    "lev_funds_yen": "COT_JY_LF",
    "asset_mgr_vix": "COT_VX_AM",
    "lev_funds_vix": "COT_VX_LF",
    "spec_gold": "COT_GC",
    "spec_silver": "COT_SI",
    "spec_copper": "COT_HG",
    "spec_oil": "COT_CL",
}
# THE SIGNAL REGISTRY IS SIGNAL_ALIASES, and nothing else: the 35y sweep loads a
# condition's series through it, and the VALIDATION GATE demotes a signal it
# does not hold to a reference note. One name per signal, so two spellings of
# one claim cannot both be born (the dedup compares names). This comment said
# "union any raw allowed_tickers series" until 2026-11-08, which the sweep never
# did: two Worker claims written on a raw ticker (`T10Y2Y`, `^VIX`) were demoted
# for it. A raw ticker that HAS an alias is now written as that alias at the
# write boundary (`canonical_signal`).
TICKER_SIGNALS: dict[str, str] = {ticker: alias for alias, ticker in SIGNAL_ALIASES.items()}
assert len(TICKER_SIGNALS) == len(SIGNAL_ALIASES), "two aliases name one series"


def canonical_signal(name: str) -> str:
    """The registry's name for a signal: a raw ticker that has an alias is that
    alias (`^VIX` -> `vix`, `BAA10Y` -> `credit_spread`); anything else is
    returned unchanged for the gate to judge."""
    return name if name in SIGNAL_ALIASES else TICKER_SIGNALS.get(name, name)


# Static reference for USER_BENCHMARK and portfolio.vs_benchmark (replaces
# 60/40 everywhere). Classic Dalio All Weather allocation, regime-agnostic
# by design (a fair yardstick in any regime). Id "all-weather-USD";
# monthly-rebalanced, USD.
#
# Commodity sleeve is DJP, not DBC (verified live at M2 build time): DBC's
# "Optimum Yield" roll strategy diverges persistently from every available
# free commodity-index proxy (correlation ~0.88 with ^BCOM even excluding
# outlier days, checked year by year over its whole history — not a
# fixable data-quality issue) and DBC isn't held by any actual seeded
# portfolio anyway. DJP tracks the plain Bloomberg Commodity Index, splices
# cleanly with ^BCOM back to 1991, and IS what the seeded portfolios hold —
# using it here too means the benchmark's own floor stops being held back
# by an unused ticker.
ALL_WEATHER_BENCHMARK: dict[str, float] = {
    "VTI": 0.30,
    "TLT": 0.40,
    "IEF": 0.15,
    "GLD": 0.075,
    "DJP": 0.075,
}

# Longer-history TOTAL-RETURN series spliced BEFORE each ETF's inception so
# the tradable backtest/benchmark/replay can reach back to ~1991. Used at M2
# (market/fetcher.py + market/splice.py).
#
# Verified at M2 build time (docs/TASKS.md "VERIFY availability + inception"):
# every proxy below round-trips live except the originally-pinned gold/
# commodity sources. GOLDAMGBD228NLBM (FRED's redistribution of the LBMA
# gold fixing) was discontinued (~2021 licensing change) — GLD now sources
# straight from LBMA's own public feed instead (market/fetcher.py
# LBMA_GOLD_AM_URL; free, no key, genuinely daily, verified live back to
# 1968-01-02 against known price levels). SPGSCITR ("index" source) is not
# freely available — commodities use the pinned fallback, ^BCOM (Bloomberg
# Commodity Index, Yahoo, verified live back to 1991), not the 1970 GSCI
# floor originally hoped for.
#
# IEF: VFITX (Vanguard Intermediate-Term TREASURY), not VBMFX (Vanguard
# Total Bond Market — a broad aggregate fund with corporate/MBS exposure,
# a worse conceptual match for IEF's pure 7-10y treasury band) — tested
# both live, VFITX wins (0.945 vs 0.911 correlation) though still needs
# the relaxed MIN_RETURN_CORR (splice.py) to clear the gate.
# SHY: same proxy, but routed through splice.splice_with_resampled_
# validation (see seed.py RESAMPLED_VALIDATION_TICKERS) — SHY's own
# ultra-low volatility makes daily-return correlation noisy regardless of
# proxy choice; validated at monthly resolution instead (0.963).
# (BIL, the former US_TBILL ETF, was retired rather than spliced: no working
# proxy at any resolution tested — TB3MS monthly/daily-compounded 0.23/0.30,
# VFISX direct/monthly 0.09/0.27 — and the synthetic 'cash' asset already
# covers the same sleeve with a 1960 floor. See BENCHMARK_CLASSES above.)
HISTORY_PROXIES: dict[str, tuple[str, str, int]] = {
    "SPY": ("VFINX", "yahoo", 1976),
    "VTI": ("VFINX", "yahoo", 1976),
    "TLT": ("VUSTX", "yahoo", 1986),
    "IEF": ("VFITX", "yahoo", 1986),
    "SHY": ("VFISX", "yahoo", 1991),
    "TIP": ("VIPSX", "yahoo", 2000),
    "GLD": ("LBMA_GOLD_AM", "lbma", 1968),
    "DBC": ("^BCOM", "yahoo", 1991),
    "DJP": ("^BCOM", "yahoo", 1991),
    # FDIVX (Fidelity Diversified International, since 1991-12-27) — clears
    # the STANDARD 0.95 correlation bar (0.954), no exception needed. Beat
    # SCINX/PRITX/VWIGX/AEPGX (all older but 0.91-0.94, would need the
    # named 0.94 exception) and VGTSX (cleaner at 0.961 but only 1996).
    "EFA": ("FDIVX", "yahoo", 1991),
    # DFSVX (DFA US Small Cap Value, since 1993-02) — daily-return corr 0.966
    # with IWN over their 2000-2026 overlap, clearing MIN_RETURN_CORR (0.94)
    # comfortably; the furthest-reaching small-value proxy (VISVX cleaner at
    # 0.975 but only 1998). Floors the small-value sleeve at 1993 — 2y after
    # the ~1991 backfill floor; a book holding IWN starts 1993, which the
    # ragged-start NAV synthesis handles. No older investable small-value fund
    # exists (the factor's live vehicles postdate the Fama-French research).
    "IWN": ("DFSVX", "yahoo", 1993),
    # VFICX (Vanguard Intermediate-Term IG, since 1993-11) — same issuer/segment
    # as VCIT, so monthly return corr 0.978 (RESAMPLED validation, see seed.py
    # RESAMPLED_VALIDATION_TICKERS). Floors IG credit at 1993, matching the
    # small-value sleeve.
    "VCIT": ("VFICX", "yahoo", 1993),
}

# ---------------------------------------------------------------------------
# UC0 static seed — Framework, RegimeType, Invariant, Strategy, Scenario,
# Portfolio (docs/TASKS.md Task 1ter.1-1ter.6; docs/USE_CASES.md UC0 steps
# 1-5, 7, 8 — the M1 scope).
# ---------------------------------------------------------------------------

FRAMEWORKS: list[dict[str, object]] = [
    {
        "id": "4seasons",
        "name": "Ray Dalio 4 Seasons",
        "description": "Growth x inflation matrix",
        "enabled": True,
        "accuracy": None,
        "trace": "Primary framework for V1 — see Dalio Principles.",
    },
    {
        "id": "permanent",
        "name": "Browne Permanent",
        "enabled": False,
        "accuracy": None,
        "trace": "Reference framework; not yet active in V1.",
    },
    {
        "id": "liquidity-cycle",
        "name": "Global Liquidity Cycle",
        "enabled": False,
        "accuracy": None,
        "trace": "Reference framework; not yet active in V1.",
    },
    {
        # NOT A LENS, and that is why it is disabled: a framework here
        # "interprets markets and designs strategies", and buying the index
        # interprets nothing. It exists because `portfolio.framework_id` is NOT
        # NULL and a passive yardstick has to live somewhere — filing SPY under
        # `4seasons` or `market-signal` would attribute it to a design it does
        # not follow, which is worse than a framework with one member.
        "id": "passive",
        "name": "Passive (no view)",
        "enabled": False,
        "accuracy": None,
        "trace": "Home for benchmark books that express no market view. Holds "
        "`spy-USD`; carries no strategy and never will.",
    },
    {
        "id": "market-signal",
        "name": "Market-Signal Countercyclical",
        "description": "Market-priced credit-spread + yield-slope regime selecting "
        "concentrated books, with a trend-following overlay (after "
        "Verdad/Rasmussen).",
        "enabled": True,
        "accuracy": None,
        "trace": "V1 adopted allocation framework — ADR-007; docs/V1_STRATEGY.md.",
    },
    {
        # NOT FILED UNDER `passive`: that framework's own rationale is "expresses
        # no market view", and AAAF-R does — a monthly momentum + shrunk
        # min-variance rule is an active interpretation, just one that has not
        # cleared its own adoption bar (db/seed_data.py "aaaf-r-USD"). `enabled`
        # is False for the reason it is on `passive` and `market-signal` is True:
        # this framework drives no live proposal path, ever — its only member is
        # a refused-to-propose benchmark.
        "id": "aaaf-r",
        "name": "AAAF-R (momentum + shrunk min-variance)",
        "description": "Monthly 180-session momentum top-5 of a 9-ETF universe, "
        "weighted by minimum-variance on a Ledoit-Wolf-shrunk 63-session "
        "covariance, bounded 10-40% per asset.",
        "enabled": False,
        "accuracy": None,
        "trace": "Refinement of a published rotation recipe "
        "(info.recipeinvesting.com/recipe/t.aaaf.html), seeded 2026-08-18 as a "
        "permanent benchmark. Holds `aaaf-r-USD`; carries no strategy.",
    },
    {
        # ADR-016 (owner, 2026-11-19): the Worker's own judgement, as a book.
        # Disabled like `aaaf-r`: it drives no proposal path; its one member is
        # measured and ranked, nothing more.
        "id": "worker",
        "name": "The Worker's own book",
        "description": "Allocated by the Worker each cycle over the system's "
        "investable tickers and cash, long only.",
        "enabled": False,
        "accuracy": None,
        "trace": "ADR-016, 2026-11-19: holds `worker-portfolio`; carries no strategy.",
    },
]

REGIME_TYPES: list[dict[str, object]] = [
    {
        "id": "rising-growth-falling-inflation",
        "name": "Goldilocks",
        "framework_id": "4seasons",
        "aliases": [],
        "description": "Growth composite rising and CPI YoY decelerating — goldilocks.",
    },
    {
        "id": "rising-growth-rising-inflation",
        "name": "Overheating",
        "framework_id": "4seasons",
        "aliases": ["overheating"],
        "description": "Growth composite rising with CPI YoY accelerating — late cycle.",
    },
    {
        "id": "falling-growth-rising-inflation",
        "name": "Stagflation",
        "framework_id": "4seasons",
        "aliases": ["stagflation"],
        "description": "Growth composite falling with CPI YoY > 2.5 and accelerating.",
    },
    {
        "id": "falling-growth-falling-inflation",
        "name": "Disinflation/Recession",
        "framework_id": "4seasons",
        "aliases": [],
        "description": "Growth composite falling and CPI YoY decelerating; deflation may layer as tag.",
    },
    {
        "id": "uncertain",
        "name": "Uncertain",
        "framework_id": "4seasons",
        "aliases": [],
        "description": "Contradictory or straddled indicators (any flat axis).",
    },
]

INVARIANTS: list[dict[str, object]] = [
    {
        "id": "inv-inflation-persistence-tips",
        "title": "Persistent inflation favors TIPS, commodities, and gold",
        "description": "When CPI YoY > 2.5% and speed > 0, real yields fall and "
        "TIPS/gold/commodities outperform nominal bonds.",
        "example": "2021-2022: TIP +2.3% while TLT -26%.",
        "source": "Dalio — Principles for Navigating Big Debt Crises, ch. inflation",
        "author": "dalio",
        "status": "proposed",
        "condition": [
            {"signal": "inflation", "feature": "level", "op": ">", "value": 2.5},
            {"signal": "inflation", "feature": "speed", "op": ">", "value": 0},
        ],
        "effect": {
            "handle": "asset-class:inflation-protected",
            "metric": "return",
            "method": "cross_class",
            "direction": "outperform",
        },
        "tags": [
            "tips",
            "inflation",
            "gold",
            "asset:TIP",
            "asset:GLD",
            "indicator:real-yield",
            "regime:falling-growth-rising-inflation",
            "regime:rising-growth-rising-inflation",
        ],
        "weight_initial": 0.85,
        "floor_weight": VISIBILITY_FLOOR,
        "trace": "Dalio Principles; chapter on inflation hedges.",
    },
    {
        "id": "inv-falling-growth-duration",
        "title": "Falling growth favors duration and cash-like defense",
        "description": "Contracting growth with rate-cut expectations supports long "
        "duration (TLT) and the cash sleeve.",
        "example": "2008 H2, 2019 H2: TLT strongly positive as growth rolled over.",
        "source": "Dalio — Principles for Navigating Big Debt Crises, ch. recession",
        "author": "dalio",
        "status": "proposed",
        "condition": [{"signal": "growth", "feature": "speed", "op": "<", "value": 0}],
        "effect": {
            "handle": "asset-class:bonds",
            "metric": "return",
            "method": "cross_class",
            "direction": "outperform",
        },
        "tags": [
            "duration",
            "recession",
            "asset:TLT",
            "asset:cash",
            "regime:falling-growth-falling-inflation",
        ],
        "weight_initial": 0.80,
        "floor_weight": VISIBILITY_FLOOR,
        "trace": "Dalio Principles; recession playbook.",
    },
    {
        "id": "inv-rising-growth-equities",
        "title": "Rising growth favors equity exposure",
        "description": "Expanding growth with positive earnings revisions supports "
        "broad equity beta (SPY/VTI).",
        "example": "2016-2018, 2023-2024 expansions.",
        "source": "Standard cycle finance; multi-decade empirical regularity",
        "author": "dalio",
        "status": "proposed",
        "condition": [{"signal": "growth", "feature": "speed", "op": ">", "value": 0}],
        "effect": {
            "handle": "asset-class:equities",
            "metric": "return",
            "method": "cross_class",
            "direction": "outperform",
        },
        "tags": [
            "equities",
            "growth",
            "asset:SPY",
            "asset:VTI",
            "regime:rising-growth-falling-inflation",
            "regime:rising-growth-rising-inflation",
        ],
        "weight_initial": 0.80,
        "floor_weight": VISIBILITY_FLOOR,
        "trace": "Standard cycle finance.",
    },
    {
        "id": "inv-liquidity-tightening-risk",
        "title": "Tightening global liquidity pressures risk assets",
        "description": "GLOBAL_LIQUIDITY level < 100 with speed < 0 historically "
        "compresses risk-asset multiples.",
        "example": "2018 QT, 2022 tightening.",
        "source": "Howard Marks — memos on cycles and liquidity (multiple, 2008-2023)",
        "author": "marks",
        "status": "proposed",
        "condition": [
            {"signal": "liquidity", "feature": "level", "op": "<", "value": 100},
            {"signal": "liquidity", "feature": "speed", "op": "<", "value": 0},
        ],
        "effect": {
            "handle": "asset-class:equities",
            "metric": "return",
            "method": "cross_class",
            "direction": "underperform",
        },
        "tags": ["liquidity", "risk", "indicator:global-liquidity"],
        "weight_initial": 0.75,
        "floor_weight": VISIBILITY_FLOOR,
        "trace": "Howard Marks memos on cycles and liquidity.",
    },
    # Owner-supplied revision (2026-07-15) after independent 1991-2025
    # validation. Conformed on entry; every departure is mechanical:
    #   signal 'liquidity'      -> 'broad_money' + 'broad_money_accel'. The
    #     trace specifies OECD M3 YoY with a 12-MONTH acceleration; our
    #     'liquidity' is a 5y z-score of CB balance sheets + M2 whose
    #     speed/acceleration are 7-DAY. Measured: the two readings of the
    #     submitted condition disagree on 42.7% of days, and GLOBAL_LIQUIDITY
    #     floors at 2003 (WALCL), halving the cited window. M3 itself is
    #     UNUSABLE — every US series is discontinued (OECD MABMM301USM189S
    #     ends 2023-11, the Fed's own M3 died 2006), so an M3 condition could
    #     never be evaluated forward. Owner chose M2 (live, 1959+) as the
    #     broad-money aggregate: same SHAPE (growth positive + accelerating
    #     year-over-year), different aggregate, so the 9/10 evidence below
    #     does NOT transfer and the engine's sweep is an INDEPENDENT test.
    #   signal 'equity-trend'   -> 'equity_trend' (registry key; the new
    #     SPY/SMA10m-1 derived signal, added for this invariant)
    #   metric 'relative_return'-> 'return' (the computed indicator;
    #     cross_class is ALREADY what makes it relative — third submission
    #     carrying this; the gate now demotes it rather than crashing)
    #   weight_initial 0.70     -> 0.75 (the 'marks' band opens at 0.75)
    #   floor_weight   0.40     -> VISIBILITY_FLOOR (one floor for every tier)
    # STRIPPED (ADR-006 — belief does not grant integration):
    #   status 'integrated' -> 'proposed'; validated_at -> null;
    #   market_score 0.90 / counts 9-1 / weight_effective 0.63 -> birth
    #   defaults. The submitted evidence stays in `source`/`trace`.
    {
        "id": "inv-liquidity-easing-risk",
        "title": "Accelerating broad money confirmed by positive equity trend favors equities",
        "description": "When broad money growth is positive and accelerating year-over-year, "
        "and the equity market remains above its long-term trend, equities tend "
        "to outperform cash and usually nominal government bonds. The "
        "market-trend condition confirms that monetary liquidity is effectively "
        "transmitting into risk-asset prices.",
        "example": "1991-2025 owner validation (on OECD M3, not the M2 this invariant now "
        "reads): 10 independent annual signals; the following year's S&P 500 total "
        "return beat 3-month bills in 10/10 and beat both bills and 10y Treasuries "
        "in 9/10. Mean 19.4%, worst +5.5%. The UNCONFIRMED liquidity signal gave "
        "13/16 and included a -36.6% outcome — the trend filter is what removes it.",
        "source": "Howard Marks — memos on cycles and liquidity; OECD/FRED broad money; "
        "Damodaran historical returns; Moskowitz, Ooi and Pedersen — Time Series "
        "Momentum; Faber — A Quantitative Approach to Tactical Asset Allocation",
        "author": "marks",
        "status": "proposed",
        "condition": [
            {"signal": "broad_money", "feature": "level", "op": ">", "value": 0},
            {"signal": "broad_money_accel", "feature": "level", "op": ">", "value": 0},
            {"signal": "equity_trend", "feature": "level", "op": ">", "value": 0},
        ],
        "effect": {
            "handle": "asset-class:equities",
            "metric": "return",
            "method": "cross_class",
            "direction": "outperform",
        },
        "tags": [
            "liquidity",
            "risk",
            "equities",
            "trend",
            "momentum",
            "asset:SPY",
            "indicator:broad-money",
            "indicator:equity-trend",
            "comparator:cash",
            "comparator:nominal-bonds",
            "trend:sma10",
            "horizon:12m",
            "validation:1991-2025",
        ],
        "weight_initial": 0.75,
        "floor_weight": VISIBILITY_FLOOR,
        "trace": "Owner validation on 416 monthly observations 1991-2025 using OECD M3 YoY "
        "(October reading, 2-month publication lag) and SPY/SMA10m: 10/10 vs bills, "
        "9/10 vs bills AND 10y (market_score 0.90), mean next-year return 19.4%, "
        "worst +5.5%, present in every decade. Fisher exact one-sided p ~0.064 vs "
        "cash, ~0.077 vs both; strong but not conclusive at N=10, and OECD values are "
        "current-vintage (later revisions possible). Credit spreads were tested and "
        "dropped: their first derivative shrank the sample and added instability. "
        "CAVEATS on the engine's own re-test: (a) it reads M2, not M3 — every US M3 "
        "series is discontinued, so the cited evidence does not transfer and this is "
        "an independent test; (b) the engine confronts at proposal_outcome_weeks "
        "(12 WEEKS), not the 12-MONTH horizon validated here (docs/IMPROVEMENTS.md "
        "I-32).",
    },
    {
        "id": "inv-diversification-drawdown",
        "title": "Diversification lowers drawdown but dilutes upside",
        "description": "Cross-asset diversification reduces max_drawdown at the "
        "cost of upside capture in single-regime bull runs.",
        "example": "2008: 60/40 -30% vs All Weather ~-12%.",
        "source": "Dalio — All Weather framework documentation",
        "author": "dalio",
        "status": "proposed",
        "condition": [],
        "effect": {
            "handle": "strategy:four-seasons-rp",
            "metric": "max_drawdown",
            "method": "cross_strategy",
            "direction": "outperform",
        },
        "tags": ["diversification", "drawdown", "indicator:max_drawdown", "phase:accumulation"],
        "weight_initial": 0.70,
        "floor_weight": VISIBILITY_FLOOR,
        "trace": "Dalio Principles; All Weather chapter (always-clock; lower "
        "drawdown than the other strategies).",
    },
    # Owner-supplied, revised 2026-07-15 after independent 1991-2026 validation.
    # Conformed to the schema/registry on entry; every departure is mechanical:
    #   signal 'real-yield'        -> 'real_yield' (registry key -> the NEW
    #                                 real_yield_10y derived signal, added for
    #                                 this invariant: the trace pins "10-year
    #                                 nominal minus CPI YoY", which no existing
    #                                 signal carried. NOT 'real_rate' — that is
    #                                 the 13-week bill and partitions history
    #                                 differently)
    #   metric 'relative_return'   -> 'return'     (the computed indicator;
    #                                 method=cross_class is ALREADY what makes
    #                                 it relative)
    #   author 'world-gold-council'-> null         ('other corpus' tier —
    #                                 CLAUDE.md pins 4 tiers; WGC is not one)
    #   weight_initial 0.80        -> 0.70         ('other' tier ceiling;
    #                                 0.80 is the DALIO band)
    #   floor_weight   0.40        -> VISIBILITY_FLOOR (one floor for every tier)
    # STRIPPED (ADR-006: belief does not grant integration, history does — a
    # supplied verdict is precisely what the engine exists to withhold):
    #   status 'integrated'  -> 'proposed'  (birth status; the engine rules)
    #   validated_at         -> null        (set mechanically iff integrated)
    #   market_score 0.78    -> 1.0         (pre-confrontation default; note
    #                                        0.78 also disagrees with the
    #                                        supplied 4/(4+2)=0.667 counts)
    #   confirmation/infirmation_count 4/2 -> 0/0  (the engine's own sweep)
    #   weight_effective 0.624 -> derived from the engine's market_score
    # The submitted evidence is preserved in `source`/`trace` as provenance.
    # handle stays asset:GLD (NOT asset-class:gold-commodities): the claim is
    # about GOLD, and that class blends GLD with DJP/DBC.
    {
        "id": "inv-low-real-yields-favor-gold",
        "title": "Low real yields favor gold versus cash and nominal bonds",
        "description": "When the US 10-year real yield is below 2.5%, gold's expected "
        "absolute return improves materially relative to high-real-yield "
        "regimes, and gold tends to outperform cash and nominal Treasury "
        "bonds. Relative outperformance versus equities is weaker and not "
        "systematic. Negative real yields do not provide a stronger signal "
        "than real yields between 0% and 2.5%.",
        "example": "1991-2026: when the 10-year real-yield proxy was below 2.5%, gold "
        "returned 9.8% annualized versus 5.9% for the S&P 500 price index, "
        "4.1% for a rolling 10-year Treasury proxy, and 1.9% for 3-month "
        "bills. Above 2.5%, gold returned 3.1% versus 15.0%, 6.7%, and 4.0%, "
        "respectively. Average forward 12-month gold return was 12.0% below "
        "2.5% versus 2.3% above.",
        "source": "Independent market validation, 1991-08 to 2026-04; World Bank Pink "
        "Sheet gold prices; Federal Reserve H.15 Treasury yields; BLS CPI; "
        "Shiller/FRED S&P 500 data",
        "author": None,
        "status": "proposed",
        "condition": [{"signal": "real_yield", "feature": "level", "op": "<", "value": 2.5}],
        "effect": {
            "handle": "asset:GLD",
            "metric": "return",
            "method": "cross_class",
            "direction": "outperform",
        },
        "tags": [
            "gold",
            "real-yield",
            "interest-rates",
            "asset:GLD",
            "indicator:real-yield",
            "comparator:cash",
            "comparator:nominal-bonds",
            "comparator:equities",
            "regime:low-real-rates",
            "validation:1991-2026",
        ],
        "weight_initial": 0.70,
        "floor_weight": VISIBILITY_FLOOR,
        "trace": "Owner-supplied backtest on 416 monthly observations 1991-08..2026-04. "
        "Real-yield proxy = US 10-year nominal Treasury yield minus prior-month "
        "CPI YoY. A real yield below 2.5% increased average forward 12-month "
        "gold return by 9.7pp vs the high-yield regime (HAC p=0.021). Regime "
        "differential: +14.4pp vs S&P 500 price (p=0.031), +14.8pp vs rolling "
        "10y Treasuries (p=0.001), +11.9pp vs 3-month bills (p=0.005). Negative "
        "real yields did NOT beat the 0-2.5% regime (4.2% vs 15.2%): the "
        "'especially negative' clause and universal equity outperformance were "
        "both rejected. NOTE the horizon mismatch: that evidence is forward "
        "12-MONTH, this engine confronts at proposal_outcome_weeks (12 WEEKS) — "
        "see docs/IMPROVEMENTS.md I-32.",
    },
    # The two invariants below come from ONE source figure: Faber, "Global Asset
    # Allocation" (2015), Figure 48 (data: Credit Suisse Global Investment
    # Returns Yearbook, 1900-2014). The book states two claims about it:
    # stocks AND bonds do well below ~3% inflation and "fall off a cliff" above
    # 5%; and both love real rates above 3%, while "stocks hold up okay with
    # lower real interest rates, bonds get clobbered".
    #
    # THRESHOLDS ARE NOT THE BOOK'S — this is the departure to be explicit about
    # (CLAUDE.md "State assumptions explicitly"). Faber's figure spans 1900-2014
    # and leans on the 1970s; our market_data starts 1991-08, post-Volcker.
    # Measured on the live DB: `inflation > 5` is true on 5.7% of prints and
    # `real_rate > 3` on 2.7% of days — both too rare here to accumulate
    # confrontations, so seeding the book's literal cut-offs would seed
    # invariants that can never reach a verdict. Each condition is therefore set
    # at the book's OTHER stated cut-off, the one our window populates:
    # `inflation > 3` (31.5% of prints) and `real_rate < 0` (50.8% of days,
    # median -0.03). Same claimed DIRECTION, a weaker threshold, so the engine's
    # sweep is a genuinely independent — and harder — test than the book's.
    # Deliberately NOT `real_rate < 2.5`: that holds on 88% of the window and
    # chatters (invariants.py `sample_moments`).
    {
        "id": "inv-high-inflation-equities",
        "title": "Inflation above 3% erodes equities, not just bonds",
        "description": "Equities are commonly treated as an inflation pass-through, but "
        "real equity returns deteriorate once inflation runs above ~3% and "
        "collapse above 5%. Under sustained inflation equities underperform "
        "the median asset class, alongside nominal bonds rather than opposite "
        "them.",
        "example": "Faber Figure 48 (Credit Suisse, 1900-2014): real stock and bond "
        "returns are highest with inflation below 3% and fall off a cliff "
        "above 5%. Chapter 11 corroborates on portfolios: through the "
        "inflationary 1973-1981, the two equity-heavy allocations carrying no "
        "real assets were the two worst (60/40 -4.05%/yr real, Buffett "
        "-3.48%), while the real-asset-heavy Marc Faber (+2.25%) and "
        "Permanent (+0.92%) were the only positive ones.",
        "source": "Faber — Global Asset Allocation (2015), Figure 48 and ch. 11; "
        "underlying data Credit Suisse Global Investment Returns Yearbook",
        # NULL is how the 'other' tier is spelled on an invariant row (schema.py:
        # "'dalio'|'marks'|'system'|NULL ('other')"); 'other' is only the key of
        # invariant_author_config. floor 0.20 / weight 0.60 are that tier's band.
        "author": None,
        "status": "proposed",
        "condition": [{"signal": "inflation", "feature": "level", "op": ">", "value": 3.0}],
        "effect": {
            "handle": "asset-class:equities",
            "metric": "return",
            "method": "cross_class",
            "direction": "underperform",
        },
        "tags": [
            "inflation",
            "equities",
            "asset:SPY",
            "asset:VTI",
            "indicator:cpi",
            "regime:falling-growth-rising-inflation",
            "regime:rising-growth-rising-inflation",
            "source:faber-gaa",
        ],
        "weight_initial": 0.60,
        "floor_weight": VISIBILITY_FLOOR,
        "trace": "Faber, Global Asset Allocation (2015), Figure 48 (Credit Suisse "
        "1900-2014) + ch. 11 decade table. Threshold set to the book's 3% "
        "cut-off rather than its 5% cliff because `inflation > 5` is true on "
        "only 5.7% of our 1991-2026 prints (measured) — too rare to confront. "
        "This invariant CONTRADICTS the seeded inv-rising-growth-equities "
        "whenever growth is rising AND inflation is above 3%; that overlap is "
        "left standing deliberately, since the engine scores both mechanically "
        "and the disagreement is exactly what confrontation is meant to settle.",
    },
    {
        "id": "inv-low-real-rate-nominal-bonds",
        "title": "Negative real rates clobber nominal bonds while equities hold up",
        "description": "When the short real rate is negative, nominal bonds underperform "
        "the median asset class: the coupon no longer compensates for "
        "inflation. Equities are damaged far less, so the asymmetry — not a "
        "general risk-off — is the claim.",
        "example": "Faber Figure 48 (Credit Suisse, 1900-2014): stocks and bonds both "
        "do well with real rates above 3%, but as real rates fall stocks hold "
        "up okay while bonds get clobbered.",
        "source": "Faber — Global Asset Allocation (2015), Figure 48; underlying data "
        "Credit Suisse Global Investment Returns Yearbook",
        "author": None,  # 'other' tier — see inv-high-inflation-equities above
        "status": "proposed",
        "condition": [{"signal": "real_rate", "feature": "level", "op": "<", "value": 0.0}],
        "effect": {
            "handle": "asset-class:bonds",
            "metric": "return",
            "method": "cross_class",
            "direction": "underperform",
        },
        "tags": [
            "real-rates",
            "nominal-bonds",
            "asset:IEF",
            "asset:TLT",
            "indicator:real-rate",
            "regime:low-real-rates",
            "source:faber-gaa",
        ],
        "weight_initial": 0.60,
        "floor_weight": VISIBILITY_FLOOR,
        "trace": "Faber, Global Asset Allocation (2015), Figure 48 (Credit Suisse "
        "1900-2014). Threshold is 0, not the book's 3%: `real_rate > 3` holds "
        "on 2.7% of our 1991-2026 window (measured, median -0.03), so the "
        "book's high-real-rate side is unobservable here; the low side is "
        "tested instead at its natural sign change, active on 50.8% of days. "
        "Related to inv-gold-low-real-yield (same low-real-rate state, gold "
        "handle, and the `real_yield` 10y signal rather than `real_rate`): "
        "that one claims gold WINS, this one claims nominal bonds LOSE. Both "
        "can hold; they are scored independently.",
    },
    {
        "id": "inv-gold-ratio-trend-tilt",
        "title": "Gold/10y-yield above its 7y trend and rising favours gold-commodities",
        "description": "When gold priced in units of the 10y nominal yield (GLD / DGS10) "
        "sits above its own 7-year trend AND that deviation is still rising "
        "over the trailing 6 months, gold-commodities outperform the median "
        "of the other asset classes over the following horizon. A momentum/"
        "trend claim on gold itself, not a macro-regime classification.",
        "example": "Owner note (2026-07): Gold/US10Y crossing above its 7y moving average "
        "with positive 6-month momentum flags 'inflation building'. Scored "
        "here on gold's forward return, the only claim the engine can measure.",
        "source": "owner note (2026-07) — 'Gold/US10Y vs 7y moving average', reduced from "
        "a proposed 12-24m regime-TRANSITION feature to its measurable "
        "short-horizon gold-tilt kernel",
        "author": None,  # 'other'/null tier (no book/marks/dalio provenance)
        "status": "proposed",
        "condition": [
            {"signal": "gold_10y_dev", "feature": "level", "op": ">", "value": 0.0},
            {"signal": "gold_10y_dev", "feature": "speed", "op": ">", "value": 0.0},
        ],
        "effect": {
            "handle": "asset-class:gold-commodities",
            "metric": "return",
            "method": "cross_class",
            "direction": "outperform",
        },
        "tags": [
            "gold",
            "gold-commodities",
            "trend",
            "asset:GLD",
            "indicator:gold-10y-ratio",
            "source:owner-note",
        ],
        "weight_initial": 0.50,
        "floor_weight": VISIBILITY_FLOOR,
        "trace": "Owner note (2026-07), 'Gold / US10Y vs 7y moving average'. The note "
        "framed it as a regime-TRANSITION feature at a 12-24m horizon; that "
        "claim is UNMATURABLE here (the engine confronts a handle over one "
        "12w horizon, and the ~28y the 7y-SMA leaves yields only 11-14 "
        "non-overlapping 12-24m moments — never enough evidence). What is "
        "matured is the measurable kernel: gold's forward outperformance when "
        "the ratio is above its 7y trend and rising. Ice-cored before wiring "
        "(scratchpad): 0.659 on N=41 at 12w, and 0.727 on N=33 with the "
        "low-real-yield regime removed — so it carries signal INDEPENDENT of "
        "inv-gold-low-real-yield, not a surface proxy of it. The note's "
        "disinflation leg (D<0 -> gold underperforms) is DROPPED: the engine "
        "scores it 0.474/proposed and rejects it (0.200) at longer horizons. "
        "In-sample by construction (ADR-003): this market_score is a weight "
        "prior, not out-of-sample proof; the edge leans on the 2001-2011 / "
        "2019-2026 gold bulls.",
    },
]

STRATEGIES: list[dict[str, object]] = [
    {
        "id": "four-seasons-rp",
        "title": "4 Seasons Dalio Risk Parity",
        "description": "Risk-parity baseline allocating across stocks, long bonds, "
        "TIPS, gold and commodities to perform in every quadrant.",
        "regime_type_id": None,
        "framework_id": "4seasons",
        "status": "active",
        "enabled": True,
        "conviction": 65,
        "conditions": "applicable to all regimes; orthogonal: ^VIX level < 30",
        "source": "corpus",
        "trace": "Risk parity baseline.",
    },
    {
        "id": "permanent-browne",
        "title": "Permanent Portfolio Browne",
        "description": "Browne 25/25/25/25 across stocks, long bonds, gold and cash; "
        "simplicity baseline with low historical drawdown.",
        "regime_type_id": None,
        "framework_id": "4seasons",
        "status": "active",
        "enabled": True,
        "conviction": 55,
        "conditions": "regime = uncertain OR regime confidence < 60; orthogonal: ^VIX level > 20",
        "source": "corpus",
        "trace": "Simplicity baseline; low historical drawdown.",
    },
    {
        "id": "barbell-taleb",
        "title": "Barbell Taleb",
        "description": "~85% safety (short/intermediate Treasuries plus cash, split "
        "across SHY/cash/IEF to respect the 40% single-asset cap) + ~15% "
        "convexity (equity sleeve) to capture upside while bounding downside.",
        "regime_type_id": None,
        "framework_id": "4seasons",
        "status": "active",
        "enabled": True,
        "conviction": 45,
        "conditions": "orthogonal: ^VIX level > 25 (tail risk elevated)",
        "source": "corpus",
        "trace": "85% safety + 15% convexity.",
    },
    {
        "id": "momentum-macro",
        "title": "Momentum Macro",
        "description": "Dynamic rotation by detected regime; tilts toward the "
        "asset class with strongest current macro momentum.",
        "regime_type_id": None,
        "framework_id": "4seasons",
        "status": "active",
        "enabled": True,
        "conviction": 50,
        "conditions": "regime stable >= 60 days; orthogonal: SPY 90d return > 0",
        "source": "corpus",
        "trace": "Dynamic rotation by detected regime.",
    },
    # ADR-007 — the ADOPTED V1 strategy (docs/V1_STRATEGY.md). One Strategy;
    # its 3 concentrated books are Portfolios below. The book<->regime map, the
    # trend overlay and the switch hysteresis live in
    # mechanical/market_signal.py (pinned 11.57%/yr, Sortino 1.30, -20.61%,
    # 1991-2026 backtest), NOT in a static regime_type_id: the market-signal
    # regimes are a different axis from the 5 macro RegimeTypes, so this
    # Strategy carries none.
    {
        "id": "market-signal-stack",
        "title": "Market-Signal Countercyclical Stack",
        # Book names kept in sync with BOOKS (ADR-007 third addendum): this
        # prose is Worker-visible context, so the old growth/inflation/slowdown
        # names were the exact reasoning hazard that addendum removed from the
        # code — it renamed the portfolios and missed this field (fixed
        # 2026-08-01). The ENTITY IDs stay frozen; only the prose tracks BOOKS.
        #
        # IT DRIFTED AGAIN, the same way (fixed 2026-09-06): this said "one of
        # three" and named `credit-spread-wide`, a book that stopped existing on
        # 2026-08-14 when the wide side split into its own flat/steep pair. The
        # books are ONE PER CELL OF THE 2x2 and always were — stated that way
        # here so the next cell cannot leave a count behind, with `BOOKS` the
        # authority on the names (CLAUDE.md, "when a second one arrives").
        "description": "Market-priced credit-spread(BAA10Y)/slope(T10Y2Y) regime "
        "selects ONE concentrated book per cell of the 2x2 — credit-spread "
        "wide|tight x yield-curve flat|steep, and the book names are those four "
        "cells (credit-spread-<wide|tight>-yield-curve-<flat|steep>); "
        "a trend overlay redirects every checked sleeve — and the haven itself — "
        "to intermediate Treasuries, or to cash when the haven is also below "
        "trend. A book switch waits for 3 confirming monthly decisions; the "
        "overlay does not wait. MONTHLY. The windows, the checked set and the "
        "thresholds live in mechanical/market_signal.py and are stated to the "
        "Worker from the constants — this prose deliberately names none of them.",
        "regime_type_id": None,
        "framework_id": "market-signal",
        "status": "active",
        "enabled": True,
        "conviction": 70,
        "conditions": "market-signal regime (BAA10Y/T10Y2Y vs 10y trailing medians), "
        "switch confirmed over 3 monthly decisions; trend overlay on the checked "
        "sleeves and the haven, unconfirmed — see mechanical/market_signal.py",
        "source": "corpus",
        "trace": "ADR-007 adopted V1 strategy; backtest 11.57%/yr, Sortino 1.30, "
        "maxDD -20.61% (1991-2026, the pinned pair as of 2026-08-11 — 11.26% was "
        "the post-hysteresis pair and 9.85% the un-damped one the pivot was signed "
        "on; mechanical/market_signal.py holds the full supersession history and "
        "is the authority). Forward paper-mode (M9) is the go-live gate.",
    },
]

BACKED_BY_EDGES: list[tuple[str, str]] = [
    ("four-seasons-rp", "inv-diversification-drawdown"),
    ("four-seasons-rp", "inv-inflation-persistence-tips"),
    ("permanent-browne", "inv-diversification-drawdown"),
    ("barbell-taleb", "inv-falling-growth-duration"),
    ("momentum-macro", "inv-rising-growth-equities"),
    ("momentum-macro", "inv-liquidity-easing-risk"),
    # The trend overlay IS the stack's drawdown-control mechanism (ADR-007).
    ("market-signal-stack", "inv-diversification-drawdown"),
]

# 3 per BRIDGE Strategy = 12, and `market-signal-stack` carries NONE: Scenarios
# are the bridge's tactical-tilt mechanism, and the stack's allocation comes from
# the market-priced signal instead (its `regime_type_id` is None for the same
# reason). "3 per Strategy" named what existed when four strategies did; the
# fifth arrived with ADR-007 and the rule did not follow it (CLAUDE.md, "when a
# second one arrives"). four-seasons-rp per docs/TASKS.md Task 1ter.5; the
# other 9 (permanent-browne, barbell-taleb, momentum-macro) were left as
# "... 9 more" in the spec — drafted and owner-approved for M1 (see the
# git history for the approval). permanent-browne keeps a fixed allocation
# across scenarios (Browne's own philosophy: no tactical tilting); barbell-
# taleb tilts modestly (the barbell protects by construction, not by
# timing); momentum-macro rotates fully (its explicit mandate), capped at
# the 40% single-asset user rule.
SCENARIOS: list[dict[str, object]] = [
    # A Scenario's trigger LIST is a DISJUNCTION; one STRING ANDs its own
    # predicates (mechanical/scenarios.py `evaluate_trigger_series`, matching
    # docs/ARCHITECTURE.md "Strategy '4 Seasons' — example"). So a bull case —
    # a conjunction of good things CO-OCCURRING ("goldilocks" IS low inflation
    # AND high growth) — is ONE string; a bear case — alternative routes to
    # the same damage (panic OR stagflation) — is several. M5 seeded the bulls
    # as separate items while the code ANDed the whole list, which read the
    # same either way; under the corrected OR they would have become "low
    # inflation OR high growth", so they are merged here.
    # four-seasons-rp
    {
        "id": "sc-4s-bull",
        "strategy_id": "four-seasons-rp",
        "name": "bull",
        "probability": 35,
        "triggers": ["CPI_YOY < 2.5 AND GROWTH_COMPOSITE > 102", "Fed dovish"],
        "target_allocation": {"SPY": 35, "TLT": 25, "GLD": 15, "IEF": 15, "DJP": 5, "cash": 5},
        "currency": "USD",
        "trace": "Goldilocks scenario for 4 Seasons.",
    },
    {
        "id": "sc-4s-base",
        "strategy_id": "four-seasons-rp",
        "name": "base",
        "probability": 45,
        "triggers": ["CPI_YOY 2.5-3.5", "Fed pause"],
        "target_allocation": {"SPY": 30, "TLT": 30, "GLD": 10, "IEF": 20, "DJP": 7.5, "cash": 2.5},
        "currency": "USD",
        "trace": "Base case for 4 Seasons.",
    },
    {
        "id": "sc-4s-bear",
        "strategy_id": "four-seasons-rp",
        "name": "bear",
        "probability": 20,
        "triggers": ["^VIX > 25", "CPI_YOY > 4 AND GROWTH_COMPOSITE < 98"],
        "target_allocation": {"IEF": 30, "GLD": 25, "DJP": 15, "SPY": 10, "TLT": 10, "cash": 10},
        "currency": "USD",
        "trace": "Stagflation/stress scenario.",
    },
    # permanent-browne — fixed allocation across scenarios, by design
    {
        "id": "sc-pb-bull",
        "strategy_id": "permanent-browne",
        "name": "bull",
        "probability": 30,
        "triggers": ["GROWTH_COMPOSITE > 102 AND CPI_YOY < 2.5"],
        "target_allocation": {"SPY": 25, "TLT": 25, "GLD": 25, "cash": 25},
        "currency": "USD",
        "trace": "Browne fixed allocation — bull macro view.",
    },
    {
        "id": "sc-pb-base",
        "strategy_id": "permanent-browne",
        "name": "base",
        "probability": 45,
        "triggers": ["CPI_YOY 2.5-3.5"],
        "target_allocation": {"SPY": 25, "TLT": 25, "GLD": 25, "cash": 25},
        "currency": "USD",
        "trace": "Browne fixed allocation — base macro view.",
    },
    {
        "id": "sc-pb-bear",
        "strategy_id": "permanent-browne",
        "name": "bear",
        "probability": 25,
        "triggers": ["^VIX > 25", "GROWTH_COMPOSITE < 98"],
        "target_allocation": {"SPY": 25, "TLT": 25, "GLD": 25, "cash": 25},
        "currency": "USD",
        "trace": "Browne fixed allocation — bear macro view.",
    },
    # barbell-taleb — modest tilt (the barbell protects by construction)
    {
        "id": "sc-bt-bull",
        "strategy_id": "barbell-taleb",
        "name": "bull",
        "probability": 30,
        "triggers": ["^VIX < 15 AND GROWTH_COMPOSITE > 102"],
        "target_allocation": {"SHY": 30, "cash": 25, "IEF": 20, "SPY": 25},
        "currency": "USD",
        "trace": "Calm bull — slightly more convex sleeve.",
    },
    {
        "id": "sc-bt-base",
        "strategy_id": "barbell-taleb",
        "name": "base",
        "probability": 45,
        "triggers": ["^VIX 15-25"],
        "target_allocation": {"SHY": 35, "cash": 30, "IEF": 20, "SPY": 15},
        "currency": "USD",
        "trace": "Base case — matches seed allocation.",
    },
    {
        "id": "sc-bt-bear",
        "strategy_id": "barbell-taleb",
        "name": "bear",
        "probability": 25,
        "triggers": ["^VIX > 25"],
        "target_allocation": {"SHY": 40, "cash": 35, "IEF": 20, "SPY": 5},
        "currency": "USD",
        "trace": "Tail risk — more safety sleeve.",
    },
    # momentum-macro — full tactical rotation, capped at the 40% user rule.
    # Its bull/bear are NOT merged into one AND-string like the others: "SPY
    # 90d return" is outside the numeric grammar (I-22), and a string is
    # unparseable as a WHOLE if any conjunct is — merging would leave bull
    # with no parseable disjunct at all, and with 'base' already qualitative
    # that is two triggerless scenarios, which defeats the single-residual
    # rule and hands bear 100%. Left as a disjunction whose SPY branch simply
    # drops out: the rate reads on GROWTH_COMPOSITE alone, as it did at M5.
    {
        "id": "sc-mm-bull",
        "strategy_id": "momentum-macro",
        "name": "bull",
        "probability": 35,
        "triggers": ["SPY 90d return > 0", "GROWTH_COMPOSITE > 102"],
        "target_allocation": {"SPY": 40, "TLT": 20, "GLD": 15, "DJP": 20, "cash": 5},
        "currency": "USD",
        "trace": "Strong momentum — equity-tilted, capped at 40%.",
    },
    {
        "id": "sc-mm-base",
        "strategy_id": "momentum-macro",
        "name": "base",
        "probability": 40,
        "triggers": ["regime stable"],
        "target_allocation": {"SPY": 40, "TLT": 30, "GLD": 15, "DJP": 10, "cash": 5},
        "currency": "USD",
        "trace": "Base case — matches seed allocation.",
    },
    {
        "id": "sc-mm-bear",
        "strategy_id": "momentum-macro",
        "name": "bear",
        "probability": 25,
        "triggers": ["SPY 90d return < 0", "^VIX > 25"],
        "target_allocation": {"SPY": 15, "TLT": 40, "GLD": 20, "DJP": 5, "cash": 20},
        "currency": "USD",
        "trace": "Negative momentum — bond/gold-tilted, capped at 40%.",
    },
]

PORTFOLIOS: list[dict[str, object]] = [
    {
        "id": "4s-balanced",
        "name": "4 Seasons Balanced (trend-filtered)",
        "framework_id": "4seasons",
        "enabled": True,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"IEF": 20, "TLT": 30, "GLD": 10, "DJP": 7.5, "SPY": 30, "cash": 2.5},
        "max_drawdown_rule": -15.0,
        "max_single_asset_pct": 40.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "Standard 4 Seasons balanced (the bridge's defender until ADR-017). TIP swapped "
        "for IEF (docs/MILESTONES.md M2 DoV): TIPS didn't exist "
        "before 1997, so no free proxy can extend TIP's own history "
        "past its 2003 ETF inception (VIPSX/VAIPX/PRTNX/ACITX all "
        "tried, none clear the splice gate cleanly) — IEF is the "
        "closest behavioral match found (corr 0.77 vs TIP, similar "
        "vol/drawdown; gold/commodities correlate at only 0.09-0.26 "
        "and are 3x more volatile) and already reaches 1991.",
    },
    {
        # DISABLED (owner, 2026-08-18) — a deliberate deviation from ADR-014's
        # "seven ranked comparators" count, documented rather than silent
        # (CLAUDE.md: "never contradict an accepted ADR silently"). This book
        # was ranked WHOLE-WINDOW (`ratios.backfill_nav`: the same fixed
        # allocation held from 1991 to today), which is not what "designed for
        # falling-growth-rising-inflation" means — nothing in the live system
        # ever held it only during stagflation, so its Sortino/CAGR in the
        # Ranking table measured a strategy nobody runs. It is not what feeds
        # FAVORS either: `backtests._primary_portfolio_id` reads ONE portfolio
        # per strategy (`holds.is_primary`), and `4s-balanced` is that
        # one (see `HOLDS_EDGES` below) — exactly the `market-signal-stack`
        # pattern, where only `ms-stack` is enabled and its four component
        # books are not. `enabled=False` does not remove its NAV: seed step 12
        # backfills every `PORTFOLIOS` row regardless, so it stays available if
        # a future regime-conditioned FAVORS (I-xx) ever wants it — it just
        # stops cluttering the ranking with a number that reads as a verdict on
        # a book nothing in the system holds.
        "id": "4s-stagflation-defensive",
        "name": "4 Seasons Stagflation Defensive",
        "framework_id": "4seasons",
        "enabled": False,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"IEF": 30, "GLD": 25, "DJP": 15, "SPY": 10, "TLT": 10, "cash": 10},
        "max_drawdown_rule": -15.0,
        "max_single_asset_pct": 40.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "Designed for falling-growth-rising-inflation.",
    },
    {
        # DISABLED — same reason as `4s-stagflation-defensive` above.
        "id": "4s-rising-growth-equities",
        "name": "4 Seasons Rising-Growth Equity Tilt",
        "framework_id": "4seasons",
        "enabled": False,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"SPY": 40, "EFA": 10, "TLT": 15, "GLD": 10, "IEF": 15, "DJP": 5, "cash": 5},
        "max_drawdown_rule": -15.0,
        "max_single_asset_pct": 40.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "Designed for rising-growth quadrants. SPY capped at the "
        "binding 40% user rule; EFA adds intl diversification.",
    },
    {
        # DISABLED — same reason as `4s-stagflation-defensive` above.
        "id": "4s-falling-growth-defensive",
        "name": "4 Seasons Falling-Growth Defensive",
        "framework_id": "4seasons",
        "enabled": False,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"TLT": 40, "IEF": 20, "GLD": 15, "SPY": 15, "cash": 10},
        "max_drawdown_rule": -15.0,
        "max_single_asset_pct": 40.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "Designed for falling-growth-falling-inflation.",
    },
    {
        "id": "permanent-balanced",
        "name": "Permanent Portfolio Balanced (trend-filtered)",
        "framework_id": "4seasons",
        "enabled": True,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"SPY": 25, "TLT": 25, "GLD": 25, "cash": 25},
        "max_drawdown_rule": -15.0,
        "max_single_asset_pct": 30.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "Browne 25/25/25/25; framework-neutral.",
    },
    {
        "id": "barbell-defensive",
        "name": "Barbell Taleb Defensive (trend-filtered)",
        "framework_id": "4seasons",
        "enabled": True,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"SHY": 35, "cash": 30, "IEF": 20, "SPY": 15},
        "max_drawdown_rule": -10.0,
        "max_single_asset_pct": 40.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "85% safety split across SHY/cash/IEF (binding 40% cap) + 15% "
        "convex. BIL swapped for 'cash' (docs/MILESTONES.md M2 DoV): "
        "'cash' accrues at rf_daily from ^IRX directly (no ETF fetch, "
        "no splice needed, floors at 1960) — the exact same economic "
        "role BIL played, and BIL itself has no viable proxy at any "
        "resolution tested (TB3MS monthly/daily-compounded, VFISX "
        "direct/monthly: 0.09-0.30 correlation, all rejected).",
    },
    {
        "id": "momentum-macro-rotation",
        "name": "Momentum Macro Rotation (trend-filtered)",
        "framework_id": "4seasons",
        "enabled": True,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"SPY": 40, "TLT": 30, "GLD": 15, "DJP": 10, "cash": 5},
        "max_drawdown_rule": -15.0,
        "max_single_asset_pct": 40.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "Dynamic; current allocation reflects last regime.",
    },
    # ADR-007 — the market-signal books (docs/V1_STRATEGY.md), one per cell of
    # the 2x2 signal. THREE when this comment was written and FOUR since
    # `ms-wide-flat-book` arrived 2026-08-14; `market_signal.BOOK_PORTFOLIO_IDS`
    # is the authority on the mapping, not a count in prose. These are the
    # BASE above-trend allocations; the trend overlay (which redirects
    # SPY/GLD to IEF below trend, and can concentrate IEF to ~90% in risk-off)
    # is applied at DECISION time by mechanical/market_signal.py and is NOT
    # reflected in these static rows.
    #
    # `enabled = False` since ADR-009, and it is the point rather than a
    # detail: `enabled` drives the UC7 ranking and UC6 valuation, and ranking a
    # book standalone measures a portfolio NOBODY HOLDS — each is held only when
    # the signal selects it, and never as written. Left in the graph (not
    # deleted) because they remain the components the decision names, their NAV
    # series stay useful for diagnostics, and their ids are referenced by
    # committed EventLog payloads. The row that competes in the ranking is
    # `ms-stack`, the strategy as one continuous held series. Per-portfolio caps = the binding user caps
    # (50% single-asset, -25% drawdown — ADR-007 addenda); they may not be
    # looser. The 50% SPY/VCIT sleeves are why the single-asset cap is 50.
    {
        # IDs are FROZEN at their original growth/inflation/slowdown spelling
        # even though the books were renamed (2026-07-20 addendum): these ids
        # already appear in committed EventLog payloads (ValuationEvent,
        # RankingEvent), which are append-only. Rewriting them is forbidden, and
        # leaving the log pointing at ids the tables no longer hold is the exact
        # audit-trail/state divergence EventLog-first exists to prevent. Only the
        # human- and LLM-facing surface (name, trace, and the decision keys in
        # mechanical/market_signal.py BOOKS) is renamed.
        "id": "ms-growth-book",
        "name": "Market-Signal Book — Credit Spread Wide, Yield Curve Steep",
        "framework_id": "market-signal",
        "enabled": False,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"SPY": 50, "IWN": 40, "GLD": 10},
        "max_drawdown_rule": -25.0,
        "max_single_asset_pct": 50.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "Market-signal 'credit-spread-wide-yield-curve-steep' book (credit spread "
        "WIDE vs its 10y median — stress is priced, so the countercyclical response "
        "is to buy risk — with the slope STEEP). Held both wide curve states until "
        "the 2x2 split of 2026-08-13, which left this allocation untouched because "
        "its state's sleeve ranking inverts between the halves of the sample. ADR-007; "
        "renamed from 'growth' by the 2026-07-20 addendum (docs/IMPROVEMENTS.md "
        "I-39: the signal is orthogonal to CPI, the old name asserted a macro "
        "reading the book does not have).",
    },
    {
        # THE FOURTH BOOK, 2026-08-13. The wide branch used to ignore the slope,
        # so `ms-growth-book` above served both curve states; the 2x2 split them
        # and this row is the half that took a NEW allocation. A new vertex
        # rather than a redefinition of ms-growth-book, for the reason that row
        # states at length: its id is in committed EventLog payloads, and what a
        # committed id points at must not change under it.
        #
        # IWN 50 / SPY 50 is the one book change the two halves of the sample
        # agree on — IWN ranks first in both, SPY second in both, and GLD is
        # negative in both, which the old SPY 50 / IWN 40 / GLD 10 contradicted
        # three times over (mechanical/market_signal.py BOOKS carries the table).
        "id": "ms-wide-flat-book",
        "name": "Market-Signal Book — Credit Spread Wide, Yield Curve Flat",
        "framework_id": "market-signal",
        "enabled": False,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"IWN": 50, "SPY": 50},
        "max_drawdown_rule": -25.0,
        "max_single_asset_pct": 50.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "Market-signal 'credit-spread-wide-yield-curve-flat' book (spread "
        "WIDE, slope FLAT vs their 10y medians) — also the warm-up default before "
        "10y of signal history. Created by the 2x2 split of 2026-08-13: the wide "
        "branch had never consulted the slope, and the two states it merged rank "
        "the sleeves in opposite orders out of sample.",
    },
    {
        "id": "ms-inflation-book",  # frozen id — see ms-growth-book above
        "name": "Market-Signal Book — Credit Spread Tight, Yield Curve Flat",
        "framework_id": "market-signal",
        "enabled": False,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        # SPY 60 since 2026-08-14 — the equity dial's Sortino peak. Its own cap
        # follows to 60 because the market-signal gate takes the STRICTER of
        # three (user, ms-stack, the book), so leaving it at 50 would refuse the
        # book the strategy now holds 47% of the time.
        "allocation": {"SPY": 60, "GLD": 40},
        "max_drawdown_rule": -25.0,
        "max_single_asset_pct": 60.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "Market-signal 'credit-spread-tight-yield-curve-flat' book (spread TIGHT, slope FLAT vs their "
        "10y medians). ADR-007; renamed from 'inflation' by the 2026-07-20 "
        "addendum — measured over 418 monthly decisions this book averaged CPI "
        "YoY 2.99 vs 2.23 for the credit-spread-wide book and spent 33.0% of its time "
        "above 3% against a 31.3% base rate, i.e. it does NOT track inflation "
        "(docs/IMPROVEMENTS.md I-39).",
    },
    {
        "id": "ms-slowdown-book",  # frozen id — see ms-growth-book above
        "name": "Market-Signal Book — Credit Spread Tight, Yield Curve Steep",
        "framework_id": "market-signal",
        "enabled": False,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        # VCIT 50 / IEF 50 since 2026-10-17, down from VCIT 50 / IEF 40 / IWN 10:
        # the IWN sleeve measured as a tie against every alternative, and a tie
        # is decided by simplicity (mechanical/market_signal.py BOOKS).
        "allocation": {"VCIT": 50, "IEF": 50},
        "max_drawdown_rule": -25.0,
        "max_single_asset_pct": 50.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "Market-signal 'credit-spread-tight-yield-curve-steep' book (spread TIGHT, slope STEEP vs their "
        "10y medians). ADR-007; renamed from 'slowdown' by the 2026-07-20 "
        "addendum (docs/IMPROVEMENTS.md I-39).",
    },
    {
        # THE STACK — the only market-signal object anyone actually holds. The 3
        # books above are held CONDITIONALLY (when the signal selects them) and
        # never as written (the trend overlay rewrites them), so ranking a book
        # standalone measures a portfolio with no owner. This row is the whole
        # strategy as one continuous series, and it is what belongs in the
        # ranking, in the digest, and under the -25% drawdown rule.
        #
        # `allocation` is NOT a fixed target, unlike every other row here: it is
        # STATE — the BOOK IN FORCE, i.e. which book the strategy is in. It is
        # rewritten at each monthly decision that emits a proposal, inside
        # `writeback.dispose_market_signal`'s transaction, and it is what
        # `snapshots.py` and the ranking read.
        #
        # NOT the same thing as the OWNER'S POSITION, and the two must not be
        # conflated: what the owner actually holds is the last emitted
        # market-signal Proposal, which is EMPTY until the opening entry (V1
        # executes nothing — the owner holds what the digest told them to buy).
        # `market_signal_cycle.held_allocation` therefore reads the proposal
        # chain and never this column; reading this one would compare the target
        # against a position nobody has and could suppress the opening order
        # entirely. The two agree from the first emitted proposal onward
        # (same transaction) and legitimately disagree before it.
        #
        # The value below is therefore only the INITIAL book in force —
        # `seed._seed_portfolios` keeps it on first insert and never writes it
        # over an existing row, or a re-seed would reset the live one. It is the
        # credit-spread-wide book because that is `classify_regime`'s documented
        # warm-up default, i.e. the book the strategy is in before 10y of signal
        # history exists.
        # Its NAV is likewise built by a different
        # producer (`shadow_book_nav`, a change-point map) — `synthesize_nav`'s
        # constant weights cannot express a strategy that rotates.
        "id": "ms-stack",
        "name": "Market-Signal Stack (ADR-007)",
        "framework_id": "market-signal",
        "enabled": True,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"SPY": 50, "IWN": 40, "GLD": 10},
        "max_drawdown_rule": -25.0,
        # 60 with the user profile (2026-08-14): this row is the stricter-of gate
        # every book passes through, so a stack cap of 50 would veto SPY 60
        # whatever the user profile says.
        "max_single_asset_pct": 60.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "The market-signal monthly stack as ONE holdable series: signal "
        "-> book -> trend overlay, priced on shadow_book_nav. ADR-007. The 3 "
        "ms-*-book rows are its components, not its competitors — they are never "
        "held as written, so only this row carries the strategy's realized "
        "drawdown, which is what the -25% cap binds.",
    },
    {
        # THE STACK'S CONTROL ARM, seeded 2026-08-13 — the opponent ADR-007 never
        # had. The pivot was signed on +3.80pp/yr against All Weather, a PASSIVE
        # portfolio; the attribution measured on 2026-08-13 asked the harder
        # question — the same 300d overlay on a book that never rotates — and the
        # signal's whole marginal contribution turned out to be +0.24pp of CAGR
        # and +0.20 of Sortino, against the overlay's 30 points of drawdown
        # (docs/V1_STRATEGY.md "The attribution").
        #
        # It is seeded rather than computed on demand for the reason ms-stack is:
        # the ranking, the digest and the 36M drawdown all read `portfolio_nav`,
        # so a control with no row is a control nobody looks at. `allocation` is
        # the book it freezes (market_signal.TREND_BASELINE_BOOK, the one the
        # signal itself holds 47.1% of the time) and, exactly like ms-stack, is
        # only the INITIAL value — the overlay rewrites it every month, which is
        # why this id joins TIME_VARYING_PORTFOLIOS below.
        "id": "ms-trend-baseline",
        "name": "Trend Baseline (control arm, no credit signal)",
        "framework_id": "market-signal",
        "enabled": True,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"SPY": 60, "GLD": 40},
        "max_drawdown_rule": -25.0,
        "max_single_asset_pct": 60.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "The market-signal stack with its SIGNAL LAYER REMOVED: the "
        "credit-spread-tight-yield-curve-flat book frozen, the same graduated "
        "trend overlay and IEF/cash haven chain, the same ADR-010 cost rate. It "
        "exists to answer whether the credit/slope read earns its complexity. "
        "Measured 2026-08-14 over 1991-2026: stack 11.58% CAGR / 1.330 Sortino "
        "/ -16.50% against control 10.50% / 1.158 / -16.50%, i.e. the signal "
        "earns +1.08pp and +0.172 — not the +3.80 the pivot was signed on "
        "against a PASSIVE benchmark, which is the comparison this row replaces. "
        "Restate this only from a fresh measurement: it named 300d and +0.24pp "
        "for a day after both stopped being true.",
    },
    {
        # THE FIRST BENCHMARK, GIVEN THE SAME SHAPE AS THE SECOND (owner,
        # 2026-08-15). All Weather had been a NAV under a reserved id with no
        # `portfolio` row: never ranked, never in a digest, its `vs_benchmark`
        # delta read only by `invest`'s CSV export. When SPY arrived as a second
        # benchmark the first version of this seeded it as a ranked row and left
        # this one alone — two yardsticks, two shapes, one of them invisible.
        # That is the drift CLAUDE.md names ("when a second one arrives, find
        # what named the first"), caught by the owner the same day.
        #
        # BENCHMARKS ARE NOW A KIND (`BENCHMARK_PORTFOLIOS`): ranked every week
        # so they are seen, and never proposable so they cannot be handed over
        # as a switch. That second half is now STRUCTURAL rather than accidental
        # — `replay._best_challenger` skips the kind — which matters precisely
        # here: All Weather's largest sleeve is 40%, so the concentration cap
        # that keeps a 100% SPY book out would have let the benchmark be
        # proposed as a challenger.
        #
        # `ALL_WEATHER_BENCHMARK` stays the single definition of the weights;
        # this row scales it to the percent convention `portfolio.allocation`
        # uses. `ratios.ALL_WEATHER_ID` must keep matching this id: `vs_benchmark`
        # reads that series back for every other portfolio.
        "id": "all-weather-USD",
        "name": "All Weather (risk parity, trend-filtered)",
        "framework_id": "passive",
        "enabled": True,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {t: w * 100.0 for t, w in ALL_WEATHER_BENCHMARK.items()},
        "max_drawdown_rule": -25.0,
        "max_single_asset_pct": 60.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "The passive risk-parity alternative ADR-007's +3.80pp/yr was "
        "measured against. It had a NAV since M4 and no row until 2026-08-15, so "
        "the comparison the pivot was signed on was the one nobody could see in "
        "a weekly digest. Net of ADR-010's 23 bps like every other NAV, "
        "including its monthly drift-rebalance.",
    },
    {
        # THE SECOND BENCHMARK (owner, 2026-08-15), same kind, same treatment as
        # the row above — which is the whole point of there being a kind.
        #
        # It is the opponent the attribution names: over 1991-2026 static SPY
        # beats the stack by 0.68pp of CAGR and loses Sortino, Calmar and 13
        # points of drawdown, breaching the -25% rule by a wide margin — so it
        # wins the only comparison that ignores risk, and is inadmissible under
        # the owner's own cap. Both halves of that sentence are worth seeing
        # every week rather than being remembered from a document.
        #
        # NOT time-varying: constant weights, so `ratios.backfill_nav` prices it
        # like any static book, and it stays out of TIME_VARYING_PORTFOLIOS.
        #
        # NO `holds` EDGE, on purpose: it implements no strategy, so
        # `primary_strategy_id` resolves to NULL exactly as `ms-trend-baseline`'s
        # does. Its caps are the USER's own values rather than stricter ones,
        # which is the honest statement that this row adds no rule of its own.
        #
        # WHAT KEEPS IT OUT IS THE KIND, NOT THE CAP. A 100% book would also
        # fail `switch_gates`' concentration leg, but relying on that was luck:
        # All Weather's 40% largest sleeve passes the same cap, so the sibling
        # benchmark above would have been proposable. Both are refused by
        # `BENCHMARK_PORTFOLIOS` instead. Note it is NOT the
        # `excluded_from_candidacy` flag either — that keys on the DRAWDOWN rule
        # alone (`breaches_drawdown_rule`), so a benchmark row usually carries
        # no flag at all, which is worth knowing when reading a digest.
        "id": "spy-USD",
        "name": "SPY (the market, bought and held)",
        "framework_id": "passive",
        "enabled": True,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"SPY": 100},
        "max_drawdown_rule": -25.0,
        "max_single_asset_pct": 60.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "The passive alternative, seeded so every weekly ranking states "
        "what the whole apparatus is worth against simply owning the index. Net "
        "of ADR-010's 23 bps like every other NAV, which costs it nothing: a "
        "single sleeve never drifts from its target, so it never rebalances and "
        "never trades. SPY rather than VTI because it is the stack's own equity "
        "sleeve, so the comparison isolates the RULE and not the instrument.",
    },
    {
        # SPY UNDER THE STACK'S TREND FILTER (owner, 2026-12-13): the same rule
        # every static portfolio now runs (`TREND_FILTERED_PORTFOLIOS`), on the
        # market itself, beside `spy-USD` which stays raw as the market's yardstick.
        "id": "spy-filtered",
        "name": "SPY (trend-filtered)",
        "framework_id": "market-signal",
        "enabled": True,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"SPY": 100},
        "max_drawdown_rule": -25.0,
        "max_single_asset_pct": 60.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "SPY under the stack's trend filter: each month, half of the "
        "sleeve per 150/300-day average breached moves to IEF, or to cash when IEF "
        "is below both. Compared with spy-USD, it says what the filter alone is "
        "worth on the market.",
    },
    {
        # THE WORLD MARKET, RAW AND FILTERED (owner, 2026-12-13): MSCI ACWI, the
        # index the owner's retirement plan returns to, through IUSQ.DE — quoted
        # in euros on Xetra and valued here in dollars (`ratios.load_price_usd`),
        # so it is ranked on the same footing as every other row. Daily from
        # 2011-10, so its 36-month window fills from 2014 (raw) and 2015 (filtered).
        "id": "iusq-USD",
        "name": "MSCI ACWI (IUSQ.DE in USD, bought and held)",
        "framework_id": "passive",
        "enabled": True,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"IUSQ.DE": 100},
        "max_drawdown_rule": -25.0,
        "max_single_asset_pct": 60.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "The world market bought and held, beside spy-USD: the index of "
        "the owner's PER fund, valued in dollars.",
    },
    {
        "id": "iusq-filtered",
        "name": "MSCI ACWI (IUSQ.DE in USD, trend-filtered)",
        "framework_id": "market-signal",
        "enabled": True,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"IUSQ.DE": 100},
        "max_drawdown_rule": -25.0,
        "max_single_asset_pct": 60.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "The world market under the stack's trend filter — the same rule "
        "as spy-filtered, on the index of the owner's PER fund.",
    },
    {
        # THE THIRD BENCHMARK (owner, 2026-08-18) — a refinement of a published
        # rotation recipe (info.recipeinvesting.com/recipe/t.aaaf.html): monthly
        # 180-session momentum top-5 out of a 9-ETF universe, weighted by
        # minimum-variance on a 63-session covariance shrunk via Ledoit-Wolf,
        # bounded 10-40% per asset (`mechanical/momentum_minvar.py`).
        #
        # A BENCHMARK, NOT A CHALLENGER, and that distinction is deliberate
        # rather than the default. The owner's own adoption test — AAAF-R must
        # beat BOTH the MS-stack AND a plain top-5-equal-weight control — was
        # never run (that control arm and the published-recipe reconstruction
        # were explicitly scoped OUT of this build). `BENCHMARK_PORTFOLIOS`
        # membership is what makes that refusal structural rather than a
        # reminder: ranked every week so the comparison is visible, refused by
        # `replay._best_challenger`/`_designed_challenger` by KIND so nothing can
        # ever hand it to the owner as a switch before that test exists.
        #
        # TRADABLE-ONLY WINDOW (owner's choice): IWM/IYR carry no
        # `HISTORY_PROXIES` splice, so this book's live history starts wherever
        # the 9-ticker universe is jointly priced (~2000-06, IYR's inception),
        # roughly 26 years rather than the rest of the system's 35.
        #
        # `allocation` below is a SEED-TIME PLACEHOLDER ONLY (illustrative,
        # equal-weight across five diversified sleeves) — `persist_aaaf_r_nav`
        # overwrites it with the walk's actual last target on every run, the
        # same live-column discipline `dispose_market_signal` keeps for
        # `ms-stack.allocation` (CLAUDE.md "WHEN A SECOND ONE ARRIVES...": a
        # column that stops being kept current is worse than one that was never
        # written).
        "id": "aaaf-r-USD",
        "name": "AAAF-R (momentum + shrunk min-variance, refined)",
        "framework_id": "aaaf-r",
        "enabled": True,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"SPY": 20, "QQQ": 20, "TLT": 20, "GLD": 20, "EFA": 20},
        "max_drawdown_rule": -25.0,
        # The recipe's OWN bound (10-40% per asset), not the user's global cap —
        # already stricter, so "per-portfolio rules may only be STRICTER" holds
        # without needing a separate, tighter number.
        "max_single_asset_pct": 40.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "AAAF-R: a refinement of a published momentum rotation recipe, "
        "seeded as a permanent yardstick against the MS-stack — never a "
        "challenger, since its own adoption bar (beat the stack AND a "
        "top-5-equal-weight control) has not been tested. Net of ADR-010's 23 "
        "bps like every other NAV. Tradable-only window: no pre-2000 history, "
        "unlike the rest of the system.",
    },
    {
        # THE WORKER'S OWN BOOK (ADR-016, owner 2026-11-19): it sets the
        # allocation each cycle (`worker_result.my_book`), recorded and measured
        # by mechanical/worker_book.py like any time-varying book, and ranked with
        # the others. Born all cash: until its first allocation it holds nothing.
        # The user's own caps, not stricter ones: the Worker is told to stay
        # within them, and the ranking flags a breach as for any portfolio.
        "id": "worker-portfolio",
        "name": "Worker book (its own allocation)",
        "framework_id": "worker",
        "enabled": True,
        "currency": "USD",
        "benchmark": "all-weather-USD",
        "allocation": {"cash": 100},
        "max_drawdown_rule": -25.0,
        "max_single_asset_pct": 60.0,
        "phase": "accumulation",
        "fx_usd_exposure": 100.0,
        "trace": "ADR-016: the Worker's own allocation, measured like every book.",
    },
]

# Portfolios whose allocation VARIES over time, so their NAV cannot be built by
# `ratios.backfill_nav` (constant weights) and they are not comparable to a
# static book inside the replay's challenger search. Named once here; the seed
# and the replay both read this rather than hard-coding the id.
#
# `ms-trend-baseline` joined on 2026-08-13 and belongs here for the identical
# reason, which is worth stating because its allocation LOOKS static: the book
# is frozen but the overlay still rewrites it every month, so its NAV comes from
# `shadow_book_nav` too and `backfill_nav`'s constant weights would price a
# portfolio nobody holds. It also inherits ADR-011's gate 0 by being here — the
# Worker cannot retarget a mechanically-driven control arm, which is the whole
# point of a control.
#
# `aaaf-r-USD` joined 2026-08-18 for the same structural reason: its NAV comes
# from `momentum_minvar.shadow_book_nav`-style change points (a monthly
# momentum + min-variance re-solve), never a fixed target `backfill_nav` could
# price.
#
# `worker-portfolio` joined 2026-11-19 (ADR-016): the Worker sets its allocation each
# cycle, so its NAV is rebuilt from its journal by mechanical/worker_book.py.
TIME_VARYING_PORTFOLIOS: frozenset[str] = frozenset(
    {"ms-stack", "ms-trend-baseline", "aaaf-r-USD", "worker-portfolio"}
)

# THE SAME RULES FOR EVERY COMPETITOR (owner, 2026-12-13). These portfolios keep
# their seeded allocation as a BASE book and run the stack's trend filter on it
# (`mechanical/trend_filter.py`): measured on all six static portfolios over 33
# years, it raised every one's Sortino (docs/SAME_RULES_TREND_FILTER.md). Their
# NAV is built where a static one is (seed step 12, the weekly catch-up), by the
# filter instead of by constant weights. `spy-USD` and `iusq-USD` stay raw: the
# market, bought and held, is the yardstick the filter is measured against.
TREND_FILTERED_PORTFOLIOS: frozenset[str] = frozenset(
    {
        "all-weather-USD",
        "permanent-balanced",
        "barbell-defensive",
        "4s-balanced",
        "momentum-macro-rotation",
        "spy-filtered",
        "iusq-filtered",
    }
)

# THE YARDSTICKS. Ranked every week so the owner sees what the apparatus is
# worth against them. Read by two places: the NAV builders order them first
# (`vs_benchmark` reads All Weather's series back for every other portfolio),
# and the seed's cap invariant exempts them.
#
# THE EXEMPTION IS THE RULE WORKING. Measuring an alternative you would refuse
# to buy is the whole point of a benchmark: `spy-USD` is 100% one asset against
# a 60% cap. Named here rather than left as a test exception, so the next reader
# meeting a seeded row that breaches a cap can tell a deliberate yardstick from
# a seed bug.
#
# `aaaf-r-USD` joined 2026-08-18 because its own adoption test was never run: a
# yardstick nobody has cleared to buy. The market bought and held (`spy-USD`,
# `iusq-USD`) and the same market under the trend filter (`spy-filtered`,
# `iusq-filtered`, owner 2026-12-13) are yardsticks for the filter itself.
BENCHMARK_PORTFOLIOS: frozenset[str] = frozenset(
    {"all-weather-USD", "spy-USD", "iusq-USD", "spy-filtered", "iusq-filtered", "aaaf-r-USD"}
)


def benchmarks_first(portfolios: list[dict[str, object]]) -> list[dict[str, object]]:
    """`portfolios` with the benchmarks moved to the front, order otherwise kept.

    An ORDERING CONSTRAINT, not a preference: `ratios._vs_benchmark` reads All
    Weather's persisted NAV back to compute every other portfolio's delta, so a
    run that built the others first would write a column of nulls on a fresh
    database. Both NAV builders (`seed` step 12, `catchup`) walk the list
    through here, which is what lets All Weather be an ordinary seeded row
    instead of a special case each of them repeats."""
    return sorted(portfolios, key=lambda p: str(p["id"]) not in BENCHMARK_PORTFOLIOS)


HOLDS_EDGES: list[tuple[str, str, bool]] = [
    # ONLY THE DEFENDER IS PRIMARY (fixed 2026-08-18) — this held FOUR `True`
    # rows for one strategy until the owner caught it: `_primary_portfolio_id`
    # is `SELECT ... WHERE is_primary = 1 LIMIT 1`, no `ORDER BY`, so which of
    # the four fed FAVORS and `benchmark_valuation` depended on SQLite's
    # incidental row order, not a deliberate choice — exactly the
    # `market-signal-stack` pattern below, just without that row's comment
    # explaining why only one is marked. `4s-balanced` is the analogous
    # choice: the balanced book, same role `ms-stack` plays for its own strategy.
    ("4s-balanced", "four-seasons-rp", True),
    ("4s-stagflation-defensive", "four-seasons-rp", False),
    ("4s-rising-growth-equities", "four-seasons-rp", False),
    ("4s-falling-growth-defensive", "four-seasons-rp", False),
    ("permanent-balanced", "permanent-browne", True),
    ("barbell-defensive", "barbell-taleb", True),
    ("momentum-macro-rotation", "momentum-macro", True),
    # ADR-009 — the PRIMARY is the STACK, not a book. `_primary_portfolio_id`
    # feeds the strategy's `benchmark_valuation` series, and pointing it at
    # ms-growth-book valued the strategy by a static allocation it holds only
    # some of the time and never as written (the overlay rewrites it). The stack
    # row IS the strategy's realized NAV, so the benchmark now measures the
    # thing the strategy actually is.
    ("ms-stack", "market-signal-stack", True),
    ("ms-growth-book", "market-signal-stack", False),
    ("ms-wide-flat-book", "market-signal-stack", False),
    ("ms-inflation-book", "market-signal-stack", False),
    ("ms-slowdown-book", "market-signal-stack", False),
    # NOT primary, and deliberately attached to the same strategy: the control
    # arm is what that strategy must beat, so it belongs in its graph rather
    # than floating loose. `_primary_portfolio_id` still resolves to ms-stack.
    ("ms-trend-baseline", "market-signal-stack", False),
]

DESIGNED_FOR_EDGES: list[tuple[str, str, str]] = [
    (
        "4s-stagflation-defensive",
        "falling-growth-rising-inflation",
        "Designed for stagflation regime.",
    ),
    (
        "4s-rising-growth-equities",
        "rising-growth-rising-inflation",
        "Designed for rising-growth quadrants.",
    ),
    (
        "4s-rising-growth-equities",
        "rising-growth-falling-inflation",
        "Designed for rising-growth quadrants.",
    ),
    (
        "4s-falling-growth-defensive",
        "falling-growth-falling-inflation",
        "Designed for disinflation/recession.",
    ),
]
