# The Worker competition

Owner, 2026-12-06: "keep a competition notebook between these two Workers, to
refine their respective relevance. The measurement will decide."

**Production:** `google/gemini-4-neon` (the `.env`'s `WORKER_MODEL`, owner
decision 2026-11-29). **Shadow:** `anthropic/claude-opus-5.5`.

## The protocol

1. **Same input.** After each weekly chain the shadow answers the context the
   production Worker read, word for word, on a copy of that day's backup — never
   on the live database (`~/data/investment/tools/shadow_worker.py`; raw answers
   in `docs/research/<date>-worker-opus-vs-gemini/`, ignored by git). About
   0.75 $ a week.
2. **The measurement decides, not opinion.** Each proposal is scored by what
   became of it. Each of the shadow's invariants that the engine can read is
   filed in the corpus and measured exactly like the production Worker's. An
   invariant it cannot read is scored as production would treat it: a
   reference note, never measured.
3. **The owner's criterion** (2026-11-29): relevance, diversity and innovation
   come first. Quantity does not count, and clarity counts less.
4. **Forecasts** are scored at their due date against the tape, Brier score
   (lower is better; saying 50% to everything scores 0.25). The production
   Worker's are scored by the engine, the shadow's in this notebook.
5. **Conflict of interest.** Claude keeps this notebook and is itself a Claude
   model, like the shadow. Its reading below is labelled as opinion and enters
   no tally. A blind judge from another vendor, over several weeks, is the
   check on it.

## Fates, and how they are scored

| Fate | Meaning | Counts as |
|---|---|---|
| **confirmed useful** | a defect confirmed and fixed, a rule revision adopted, an invariant integrated, a system idea applied that did what it promised | + |
| **refuted** | measured and lost: a rule revision refused by its replay, an invariant rejected | − |
| **pending** | filed and waiting for its measurement (an invariant gaining moments) | none yet |
| **unmeasurable as written** | names a series the engine cannot read, or too rare to ever be judged | − (the proposer's fault, not the idea's) |
| **already decided** | repeats something in FINDINGS or DECISIONS without new evidence | − |
| **not filed** | a remark with no proposal behind it | none |

## Tally

| | confirmed useful | refuted | pending | unmeasurable | already decided |
|---|---|---|---|---|---|
| Gemini 4 Neon | 2 | 2 | 2 | 0 | 0 |
| Opus 5.5 | 2 | 0 | 3 | 1 | 0 |

Opus's process idea of 2026-12-06 (flip prices on the coming order) was applied
by the owner on 2026-12-13 and counts as confirmed useful.

## Week of 2026-12-13

Same context (`PlannerContextEvent 01M9Q4ZY3MEXG5RYDNWXPK7GCN`). Opus: 330 s,
9 tool calls, 1.01 $. Gemini: 50 tool calls, its budget, on each of its two
runs; the first was cut at its 51st and lost (fixed in commit 32f0e37).

**Gemini 4 Neon (production)**
- *process*: the policy rate lags the FOMC's decisions → **confirmed useful**.
  Measured on a pre-registered protocol: a median 13 days late on 106 changes
  since 1991; the FOMC's target replaces it (docs/FED_POLICY_RATE_TIMING.md,
  commit 2472809).
- *data*: FRED "halted" DEXUSEU/DEXJPUS, replace them with Yahoo →
  **refuted**. Not halted: the H.10 release is weekly, 3 to 13 days after the
  rate. Checking it found a real defect, their 1-day dating lag (now 9), but
  that was not the proposal's claim.
- *new_invariant* `inv-01M9Q5S9RNHFPSG97C9RR8FYJB`: DFII5 > 1.5% and rising →
  bonds underperform → **pending**, 4/6 at birth. A looser version of its own
  invariant of 2026-12-06: little diversity.
- Its own book: unchanged, SHY 50 · cash 45 · TIP 5.

**Opus 5.5 (shadow)**
- *data*: the same policy-rate lag, with the exact remedy applied (the target
  range, `DFEDTARU`/`DFEDTARL`) → **confirmed useful**. Both models found it
  independently.
- *new_invariant* `inv-01M9Q9Q6Z5CZDKPZH8N4JPFW2W`: the Fed hiking into a
  slowdown on a flat curve (`fed_funds.speed > 0`, `growth.speed < 0`,
  `yield_slope < 0.5`) → equities lag → **pending**, 2/6 at birth, measured on
  the FOMC target series.
- *new_invariant* `inv-01M9Q9QCFMXB6QH9ABE19AXJ2E`: asset managers dumping yen
  longs fast (`asset_mgr_yen.speed < -15`) → equities lag, the carry unwind of
  August 2024 → **pending**, 1/3 at birth.
- Did not repeat the FX misdiagnosis. Its own book: a quarter from cash into
  IEF (SHY 50 · IEF 25 · TIP 5 · cash 20), on the high real yield.

**Forecasts due** — the two models disagree on IEF, a discriminating pair.

| Worker | Forecast | Probability | Due | Came true |
|---|---|---|---|---|
| Gemini | IEF below its 150-day line | 62% | 2027-01-17 | |
| Gemini | DGS10 still above 4.80% | 78% | 2027-01-24 | |
| Opus | SPY still below its 300-day line | 64% | 2027-01-03 | |
| Opus | IEF still above its 150-day line | 58% | 2027-01-03 | |

**Opinion (Claude, not counted):** the week's main finding was found by both.
Opus was more diverse (a policy-error claim, a positioning claim on a new
series) and more economical (9 calls against 50); Gemini made the week's one
wrong diagnosis and repeated its own invariant. Opus ahead this week, on
quality.

## Week of 2026-12-06

Same context (`PlannerContextEvent 01M954JY93X3H8Y8KXCXPDF15Q`). Opus: 195 s,
5 tool calls, 0.74 $.

**Gemini 4 Neon (production)**
- *process*: the daily FX series (DEXUSEU, DEXJPUS) frozen since 2026-11-24
  and missed by the freshness alert → **confirmed useful**. A real defect: no
  input of a composite was watched. Fixed in commit 8499959.
- *strategy_revision*: a clearance band or confirmation on IEF's trend test →
  **refuted**. Bands of 0.5% and 1% lower Sortino and Calmar over 1993-2026
  (research finding of 2026-12-06).
- *new_invariant* `inv-01M954Y036PQJKG8PFQ6ZY7MY3`: DFII5 > 2.0% and rising
  fast → bonds underperform → **pending**. 0 decided moments in the history.
- Its own book: exited IEF into cash and SHY.

**Opus 5.5 (shadow)**
- *new_invariant* `inv-01M95ADCHWR3T20QA4G90YSMVK`: DFII5 ≥ 2.5% → bonds
  outperform → **pending**. Filed 2026-12-06, 0 decided moments in the history.
  This is the opposite claim on the same series: one of the two will be refuted.
- *new_invariant*: a BAA10Y narrowing caused by a rising 10-year yield does
  not favour equities → **unmeasurable as written**. Its condition names
  `DGS10`, which is not a signal of the invariant language. Production would
  have demoted it to a reference note.
- *process*: print each sleeve's flip price beside the coming order →
  **confirmed useful**, applied 2026-12-13 as a move from the latest close (the
  stored levels are spliced histories, not broker quotes).
- Did not see the frozen FX series. Left its own book unchanged (fees against
  no visible edge).

**Forecasts due**

| Worker | Forecast | Probability | Due | Came true |
|---|---|---|---|---|
| Gemini | IEF still below its 150-day line | 78% | 2027-01-03 | |
| Gemini | DGS2 still above 4.75% | 83% | 2027-01-03 | |
| Gemini | ^VIX still above 18.5 | 66% | 2027-01-03 | |
| Opus | SPY still below its 150-day line | 70% | 2027-01-03 | |
| Opus | DFII5 still below 3.0% | 60% | 2027-01-17 | |

**Opinion (Claude, not counted):** Opus was broader and better at mechanisms,
with concrete flip prices for the January order. Gemini made the week's only
finding a measurement confirmed. Even, on one week.
