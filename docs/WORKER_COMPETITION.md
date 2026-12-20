# The Worker competition

Owner, 2026-12-06: "keep a competition notebook between these two Workers, to
refine their respective relevance. The measurement will decide."

**Production:** `openai/gpt-6.3-astra` from 2026-12-20 (the `.env`'s
`WORKER_MODEL`; owner, after the week's three-way comparison: "keep Astra in
production"), `google/gemini-4-neon` before it (owner decision 2026-11-29).
**Shadows:** `anthropic/claude-opus-5.5`, and Gemini from 2026-12-27.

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
| Gemini 4 Neon | 2 | 2 | 4 | 0 | 0 |
| Opus 5.5 | 2 | 1 | 6 | 1 | 0 |
| GPT-6.3 Astra | 2 | 0 | 2 | 0 | 0 |

Opus's process idea of 2026-12-06 (flip prices on the coming order) was applied
by the owner on 2026-12-13 and counts as confirmed useful.

## Week of 2026-12-20

Same context (`PlannerContextEvent 01MA98CF4610B9MJMYJ0EY5PKV`), read after a
chain re-run by hand: the 08:00 run had no network, so its catch-up fetched
nothing and its UC8 failed three times. Opus: 299 s, 5 tool calls, 0.97 $.
Astra: 161 s, 21 tool calls, 1.05 $. The shadows' invariants below were
measured on their own copies of the backup; filing them live waits for the
next stop of the agent.

**Gemini 4 Neon (production)**
- *new_invariant* `inv-01MA98M4XJDQ2FYQ5WB99MSV4G`: asset managers ≥ 25% long
  and leveraged funds ≤ -20% in 10-year futures → bonds lag → **pending**,
  6/10 at birth against a null of 0.50 (the bar at 10 is 10; at 20, 17). Its
  rationale announced 25 quarters; the engine found 10 decided moments.
- *new_invariant* `inv-01MA98M4YANTB8885YGN3V2TT4`: DFII5 ≥ 1.5% and rising →
  bonds lag → **pending**, 6/9. Its third DFII5 claim in three weeks (2026-12-06,
  2026-12-13), each looser — as its context invited: "a broader condition on the
  same idea would be judged sooner". Our defect, not its; the invitation is gone
  and a threshold variant is now merged into the idea's first record (owner,
  2026-12-20, `knowledge.find_variant`). It announced 33 quarters.
- *data*: 10-year breakevens (T10YIE), German and Japanese 10-year yields →
  the owner took **the Japanese yield only** ("Germany is not big enough");
  the breakevens and the Bund are refused. Pending its implementation.
- Its own book: unchanged, SHY 40 · cash 40 · SPY 20.

**Opus 5.5 (shadow)**
- *new_invariant*: oil falling fast (`oil.speed < -8`) → bonds beat the other
  classes → **pending**, 2/7 at birth: leaning refuted.
- *new_invariant*: asset managers > 30% long 10-year futures → bonds lag →
  **pending**, 5/6 at birth. The broader version of its own claim of
  2026-11-22, which the engine could not judge on 3 moments.
- *data*: Brent (DCOILBRENTEU) beside WTI, the spread telling a seaborne supply
  scare from a demand scare → applied by the owner as same-day futures with
  Astra's version (BZ=F, CL=F, `brent_wti_spread`) → **pending** its use.
- *process*: do trend crosses on the year-end close reverse more often than on
  other month-ends? → **refuted**, measured the same day on a pre-registered
  protocol: 25.6% of 43 against 24.9% of 373, +0.6 point [90%: -11.1, +13.7]
  (docs/V1_STRATEGY.md). A sound question with a null answer.
- Its own book: SHY 40 · IEF 25 · TIP 15 · cash 20, on the high real yield.

**GPT-6.3 Astra (shadow)**
- *process*: a forecast was scored on a stale print → **confirmed useful**. The
  network-less run scored three forecasts on the prints of 2026-12-11; SPY's,
  due 2026-12-20, was counted right when the 2026-12-18 close put it on the
  wrong side. Fixed the same day: a due forecast waits for a print after its
  date (`forecasts.has_moved_past`). The three rows are re-scored at the next
  stop of the agent.
- *new_invariant*: asset managers cutting S&P futures while leveraged funds cut
  their shorts → equities lag → **pending**, 7/19 at birth against a null of
  0.52: leaning refuted.
- *data*: Brent and WTI futures (BZ=F, CL=F, same day) beside the WTI spot,
  which FRED posts about five days late → applied by the owner → **pending**
  its use. Brent is the idea Opus had, found independently.
- *process*: the decision line lists IEF "below trend" while sending the whole
  book to it (IEF is under its 300-day line only, so still eligible) →
  **confirmed useful**. The rule had been fixed, but the 2026-12-01 decision was
  journalled before it and every front read its stored list; they now read it
  through one function (`market_signal.redirected_sleeves`).
- Its three forecasts are near copies of Gemini's (SPY 8 weeks, WTI under $85,
  DGS2 over 4.65%), and it set no book of its own.

**Forecasts due**

| Worker | Forecast | Probability | Due | Came true |
|---|---|---|---|---|
| Gemini | SPY below its 150-day line | 60% | 2027-02-14 | |
| Gemini | DGS2 still above 4.65% | 85% | 2027-01-31 | |
| Gemini | WTI still below $85 | 75% | 2027-01-24 | |
| Opus | CPI year on year below 3.8% | 70% | 2027-01-24 | |
| Opus | SPY below its 150-day line | 65% | 2027-01-03 | |
| Astra | SPY below its 150-day line | 63% | 2027-02-14 | |
| Astra | WTI still below $85 | 76% | 2027-01-24 | |
| Astra | DGS2 still above 4.65% | 81% | 2027-01-31 | |

**Opinion (Claude, not counted):** Astra found the week's one defect that a
measurement confirmed, and the clearest display flaw; its invariant and
forecasts were weak. Opus was the most diverse (oil, positioning, a calendar
test) at the lowest call count. Gemini repeated itself and overstated its
evidence, its repetition being one our context asked for. On quality: Astra
and Opus ahead, Gemini behind.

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
