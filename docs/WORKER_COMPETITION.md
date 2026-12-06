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
| Gemini 4 Neon | 1 | 1 | 1 | 0 | 0 |
| Opus 5.5 | 0 | 0 | 1 | 1 | 0 |

Opus's process idea (flip prices on the coming order) is still awaiting the
owner's decision and is not counted yet.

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
- *process*: print each sleeve's flip price beside the coming order → awaiting
  the owner's decision.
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
