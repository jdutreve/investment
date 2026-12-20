"""UC4 knowledge writeback — scored candidates in, persisted knowledge out.

The mechanical half of the curator loop: NO LLM, no judgment. The curator
PROPOSES (worker/curator.py); this module DISPOSES — the same propose/dispose
split UC8 uses, for the same reason: what reaches the database must be
decided by code the owner can read, not by a model's self-assessment.

WHY THIS MODULE EXISTS AT ALL (the defect it fixes): `curate_document` read
EVERY passage of a document on every call, and the curator has three callers
(inbox watcher, Monday 08:10 sweep, ad-hoc). Without a checkpoint, each call
would re-spend a full corpus run AND mint a fresh set of near-identical
invariants. Persistence without idempotence would have turned a wasteful
re-run into permanent duplication.

Three properties, in the order they matter:

1. IDEMPOTENT — a passage already curated under the same fingerprint is
   skipped. A weekly sweep over a stable corpus makes zero LLM calls.
2. RESUMABLE — written per batch as it returns, inside one transaction. A
   crash at 95% costs the batch in flight, not the run.
3. DEDUPLICATED — a candidate that restates one already in the DB attaches
   its evidence (SUPPORTS) instead of becoming a second invariant. Measured
   need, not a precaution: the 2026-07-21 full-corpus run produced SIX
   variants of "real_rate < 0 -> gold outperforms" among its top 15, because
   each batch is an independent call with no memory of the others.
"""

import asyncio
import json
import logging
import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from investment.corpus.embedding import InProcessEmbedder, invariant_embedding_input, to_blob
from investment.db.sqlite import InvestmentDB
from investment.mechanical.invariants import REFERENCE_STATUS
from investment.worker.curator import ReferenceNote, ScoredCandidate

logger = logging.getLogger(__name__)

# A MERGE IS DECIDED BY STRUCTURE ALONE (owner, 2026-10-04) — the same
# predicates and the same effect, see `find_duplicate`. Prose similarity used to
# propose one (cosine >= 0.75) and a structural test dispose, but that test asked
# whether the two conditions COULD CO-OCCUR, which is the contradiction
# detector's question and not this one's: "inflation > 3" and "inflation > 5"
# overlap, read alike, and are two definitions with two 35y records. What the
# embedding measured is kept on record because it is why prose was never allowed
# to decide alone (MiniLM, L2-normalised, 2026-07-21):
#   0.857  "negative real rates cause gold to outperform"
#       vs "when real rates turn negative, gold outperforms"     -> same claim
#   0.907  "WIDE credit spreads precede equity UNDERperformance"
#       vs "TIGHT credit spreads precede equity OUTperformance"  -> OPPOSITE
#   0.668  two phrasings that compiled to the SAME predicate     -> same claim
# Sentence embeddings encode vocabulary, not negation. A false merge is strictly
# worse than a duplicate — a duplicate is visible and cleanable, a merge
# destroys a definition silently.

# document.author -> invariant author tier (the STARTING band: dalio 0.80-0.90,
# marks 0.75-0.85, null 0.40-0.70, system 0.15-0.25 — CLAUDE.md "Invariant
# weight model"; the floor is 0.05 for all four). Substring
# match, lowercased, because `document.author` is a human name ("Ray Dalio")
# while the tier is a corpus identity. Anything unmatched is the 'other' tier
# (author=NULL, band 0.40-0.70) — the conservative default, per DATA_MODELS.md:
# "Invariants extracted from UC3 events or user notes carry author=null".
AUTHOR_TIERS: dict[str, str] = {"dalio": "dalio", "marks": "marks"}

# The fields that make two effects the same effect.
_EFFECT_FIELDS = ("handle", "metric", "method", "direction")


def author_tier(document_author: str | None) -> str | None:
    if not document_author:
        return None
    lowered = document_author.lower()
    for needle, tier in AUTHOR_TIERS.items():
        if needle in lowered:
            return tier
    return None


@dataclass(frozen=True)
class AuthorBand:
    """What an author TIER is allowed to be born with (CLAUDE.md "Invariant
    weight model": `low`-`high` is the notoriety band — dalio 0.80-0.90 / marks
    0.75-0.85 / other 0.40-0.70 / system 0.15-0.25 — and `floor` is the one
    visibility floor every tier shares, 0.05).

    Carries `bind` rather than exposing three floats for the callers to compare,
    because the clamp is the rule, not an implementation detail: an invariant's
    weight is set by WHO claims it, and both birth paths must apply that
    identically. It was the Worker path skipping this that let LLM-supplied
    weights — defaulting to 0.0 — reach the vertex."""

    floor: float
    low: float
    high: float

    def bind(self, proposed: float) -> float:
        """The model PROPOSES weight_initial; the tier band binds it. A proposal
        outside the bounds is corrected, not rejected — the claim is the
        contribution, the number is a guess.

        NaN is sent to `low` rather than clamped, because clamping cannot touch
        it: every comparison against NaN is False, so `min(max(nan, low), high)`
        returns nan and the "bound" number reaches sqlite as NULL, tripping
        `weight_initial`'s NOT NULL. The I/O boundary rejects it first
        (`ImprovementProposal`, `allow_inf_nan=False`); this is the second line,
        here because it is the clamp's own blind spot and a caller that builds
        an `AuthorBand` without going through that model would inherit it."""
        if not math.isfinite(proposed):
            return self.low
        return min(max(proposed, self.low), self.high)


async def author_band(db: InvestmentDB, author: str | None) -> AuthorBand:
    """The tier's band — the seeded rows are authoritative, so a re-tune is a
    seed change, not a code change.

    Module-level, and shared with UC8's innovation commit, for the same reason
    `find_duplicate` is: the tier is a property of the claim's author, not of
    the path the claim arrived through. A curator-extracted and a
    Worker-proposed invariant with the same author must be born identically."""
    tier = author or "other"
    rows = await db.query(
        "SELECT floor_weight, initial_weight_min, initial_weight_max "
        "FROM invariant_author_config WHERE author = :a",
        a=tier,
    )
    if not rows:
        raise ValueError(f"no author band seeded for tier {tier!r}")
    row = rows[0]
    return AuthorBand(
        floor=float(row["floor_weight"]),
        low=float(row["initial_weight_min"]),
        high=float(row["initial_weight_max"]),
    )


@dataclass(frozen=True)
class WritebackReport:
    """What one persisted batch actually changed — the numbers the digest and
    the M7 STOP inspection read."""

    created: int = 0
    merged: int = 0
    notes_created: int = 0
    notes_replaced: int = 0
    passages_marked: int = 0
    demoted: int = 0

    def __add__(self, other: "WritebackReport") -> "WritebackReport":
        return WritebackReport(
            created=self.created + other.created,
            merged=self.merged + other.merged,
            notes_created=self.notes_created + other.notes_created,
            notes_replaced=self.notes_replaced + other.notes_replaced,
            passages_marked=self.passages_marked + other.passages_marked,
            demoted=self.demoted + other.demoted,
        )


class KnowledgeWriteback:
    """Persists curator output and maintains the curation checkpoint."""

    def __init__(
        self,
        db: InvestmentDB,
        embedder: InProcessEmbedder,
    ) -> None:
        self._db = db
        self._embedder = embedder
        # Serialises persistence across the CONCURRENT batches of
        # `curate_document`. Two reasons, one lock:
        #
        # 1. Correctness of the write itself. ADR-004 gives the agent ONE
        #    SQLite connection, so two overlapping `transaction()` blocks issue
        #    two BEGINs on it: "cannot start a transaction within a
        #    transaction". Measured 2026-07-21 with two concurrent batches —
        #    one committed, the other raised and lost its candidates. At
        #    MAX_CONCURRENT_CALLS=4 most of a corpus run would vanish into the
        #    curator's batch-level `except`, as warnings rather than failures.
        # 2. Correctness of the dedup. The comparison corpus is read INSIDE
        #    the lock (below), so a batch always sees what earlier batches
        #    committed. Reading it outside would let two batches both observe
        #    an empty corpus and both create the same invariant — the exact
        #    duplication the gate exists to prevent.
        self._lock = asyncio.Lock()

    # -- checkpoint --------------------------------------------------------

    async def uncurated_passages(self, document_id: str, generation: str) -> list[dict[str, Any]]:
        """The passages this prompt GENERATION has NOT yet seen, in reading
        order — whichever model read them (`curator.curation_generation`). The
        stored fingerprint is `<generation>/<model>/<effort>`, so a generation
        owns every fingerprint it prefixes.

        An empty result means there is nothing to spend a token on — the
        caller skips the LLM entirely rather than calling it and discarding
        the answer."""
        return await self._db.query(
            "SELECT p.id, p.page, p.content FROM passage p "
            "WHERE p.document_id = :d AND NOT EXISTS ("
            "  SELECT 1 FROM curated_passage c "
            "  WHERE c.passage_id = p.id AND c.fingerprint LIKE :g || '/%'"
            ") ORDER BY p.position",
            d=document_id,
            g=generation,
        )

    # -- persistence -------------------------------------------------------

    async def persist_batch(
        self,
        *,
        document_id: str,
        fingerprint: str,
        passage_ids: list[str],
        scored: list[ScoredCandidate],
        notes: list[ReferenceNote],
    ) -> WritebackReport:
        """Persist ONE batch's output and mark its passages curated, atomically.

        Atomicity is what makes the checkpoint trustworthy: a passage is never
        marked curated unless the knowledge it produced is committed in the
        same transaction. The alternative — mark first, write after — loses
        candidates permanently on a crash while claiming the work is done.

        Serialised by `self._lock`: safe to call from concurrent batches, and
        the only correct way to call it from them (see __init__).
        """
        admissible = sorted(
            (s for s in scored if s.admissible), key=lambda s: s.interest_score, reverse=True
        )
        demoted = len(scored) - len(admissible)
        report = WritebackReport(demoted=demoted)

        async with self._lock:
            report += await self._persist_locked(
                document_id, fingerprint, passage_ids, admissible, notes, len(scored)
            )

        logger.info(
            "writeback: %s +%d invariants, %d merged, %d notes (%d replaced), %d passages marked",
            document_id,
            report.created,
            report.merged,
            report.notes_created,
            report.notes_replaced,
            report.passages_marked,
        )
        return report

    async def _persist_locked(
        self,
        document_id: str,
        fingerprint: str,
        passage_ids: list[str],
        admissible: list[ScoredCandidate],
        notes: list[ReferenceNote],
        candidate_count: int,
    ) -> WritebackReport:
        """The critical section. Everything that reads state the previous
        batch may have written lives here, inside the lock."""
        author = author_tier(await self._document_author(document_id))
        band = await self._author_band(author)
        corpus = await load_invariant_corpus(self._db)
        superseded = await self._superseded_notes(passage_ids)

        report = WritebackReport()
        async with self._db.transaction() as tx:
            # EventLog FIRST, same transaction (CLAUDE.md "EventLog"): the
            # audit spine must record the intent before the rows it explains.
            await tx.append_event(
                type="KnowledgeEvent",
                source_uc="UC4",
                source_id=document_id,
                payload={
                    "fingerprint": fingerprint,
                    "passages": len(passage_ids),
                    "candidates": candidate_count,
                    "admissible": len(admissible),
                    "demoted": candidate_count - len(admissible),
                    "reference_notes": len(notes),
                    "notes_replaced": len(superseded),
                    "author_tier": author,
                },
            )

            # BEFORE the new notes are written, so the ones just created can
            # never be mistaken for the reading they replace.
            for note_id in superseded:
                await tx.command("DELETE FROM supports WHERE invariant_id = :i", i=note_id)
                await tx.command("DELETE FROM invariant WHERE id = :i", i=note_id)
            report += WritebackReport(notes_replaced=len(superseded))

            for item in admissible:
                # Descending score IS the "keep the best" rule: the strongest
                # of a paraphrase family is written first, so its weaker twins
                # find it in the corpus and merge INTO it. No tie-break needed.
                vector = self._encode(item.candidate.claim, item.candidate.description)
                match = self._duplicate_of(item, corpus)
                if match is not None:
                    # Never overwrite the incumbent, whatever it scores: a
                    # persisted invariant may already carry confrontation
                    # history (market_score, counts), and a higher triage
                    # score is a PRIOR — it does not outrank measurement.
                    # The duplicate's evidence is not lost, it accrues.
                    await self._attach_evidence(tx, match, item, passage_ids)
                    report += WritebackReport(merged=1)
                    continue
                invariant_id = await self._create_invariant(tx, item, author, band, vector)
                await self._attach_evidence(tx, invariant_id, item, passage_ids)
                corpus.add(
                    invariant_id,
                    [p.model_dump() for p in item.candidate.condition],
                    item.candidate.effect.model_dump(),
                )
                report += WritebackReport(created=1)

            for note in notes:
                await self._create_reference_note(tx, note, document_id, author, passage_ids)
                report += WritebackReport(notes_created=1)

            for passage_id in passage_ids:
                await tx.command(
                    "INSERT OR REPLACE INTO curated_passage "
                    "(passage_id, fingerprint, curated_at, candidate_count) "
                    "VALUES (:p, :f, datetime('now'), :n)",
                    p=passage_id,
                    f=fingerprint,
                    n=len(admissible),
                )
            report += WritebackReport(passages_marked=len(passage_ids))

        return report

    # -- internals ---------------------------------------------------------

    def _encode(self, title: str, description: str) -> np.ndarray:
        text = invariant_embedding_input(title, description)
        vector: np.ndarray = self._embedder.encode([text])[0]
        return vector

    def _duplicate_of(self, item: ScoredCandidate, corpus: "InvariantCorpus") -> str | None:
        """Delegates to the shared `find_duplicate` (below) — the same gate
        UC8's innovation commit uses, so a Worker-proposed invariant and a
        curator-extracted one dedup against the corpus identically."""
        return find_duplicate(
            [p.model_dump() for p in item.candidate.condition],
            item.candidate.effect.model_dump(),
            corpus,
        )

    async def _document_author(self, document_id: str) -> str | None:
        rows = await self._db.query("SELECT author FROM document WHERE id = :d", d=document_id)
        return str(rows[0]["author"]) if rows and rows[0]["author"] else None

    async def _author_band(self, author: str | None) -> AuthorBand:
        return await author_band(self._db, author)

    async def _create_invariant(
        self,
        tx: InvestmentDB,
        item: ScoredCandidate,
        author: str | None,
        band: AuthorBand,
        vector: np.ndarray,
    ) -> str:
        candidate = item.candidate
        return await tx.create_vertex(
            "invariant",
            {
                "title": candidate.claim,
                "description": candidate.description,
                "example": candidate.example,
                "source": "curator",
                "author": author,
                # ADR-006: a candidate enters PROPOSED and earns its verdict
                # from the 35y sweep. Nothing here grants integration.
                "status": "proposed",
                "tags": candidate.tags,
                "embedding": to_blob(vector),
                "condition": [p.model_dump() for p in candidate.condition],
                "effect": candidate.effect.model_dump(),
                "weight_initial": band.bind(candidate.weight_initial),
                "floor_weight": band.floor,
                "trace": f"UC4 curator (score {item.interest_score:.1f})",
            },
        )

    async def _superseded_notes(self, passage_ids: list[str]) -> list[str]:
        """The curator's reference notes that an EARLIER reading left on these
        passages — every one of their cited passages lies inside this batch.

        A RE-CURATION REPLACES ITS OWN PRIOR NOTES, the way a re-maturation
        replaces its own prior confrontations (`_persist_maturation`). A note
        is never a merge target — it has no structure to compare, and the dedup
        gate rightly distrusts wording alone — so nothing stopped a second
        reading of a passage from writing its notes beside the first's. Every
        fingerprint change (a new prompt version, and since `.env` names the
        model, a MODEL SWAP) re-read the whole corpus and stacked a generation:
        on 2026-10-04, 647 of 1,467 curator notes were an older reading of
        passages read again since, and Dalio's book carried three.

        By PROVENANCE, not by similarity, because similarity was measured and
        cannot do it: the same fact restated by two models sat anywhere from
        cosine 0.60 to 0.93, and distinct facts from one passage reached 0.70.

        Lossless for the same reason it is needed: a reference note carries no
        measurement, so replacing it discards nothing history earned. A note
        citing a passage OUTSIDE the batch is left alone — this batch does not
        speak for that passage. Only `source = 'curator'` notes: an invariant
        demoted to reference by validation is not this reading's to remove."""
        if not passage_ids:
            return []
        placeholders = ",".join(f":p{n}" for n in range(len(passage_ids)))
        params = {f"p{n}": pid for n, pid in enumerate(passage_ids)}
        rows = await self._db.query(
            "SELECT n.id FROM invariant n "
            "WHERE n.status = :reference AND n.source = 'curator' "
            "AND EXISTS (SELECT 1 FROM supports s WHERE s.invariant_id = n.id AND s.cited = 1) "
            "AND NOT EXISTS (SELECT 1 FROM supports s WHERE s.invariant_id = n.id "
            f" AND s.cited = 1 AND s.passage_id NOT IN ({placeholders})) "
            "ORDER BY n.id",
            reference=REFERENCE_STATUS,
            **params,
        )
        return [str(r["id"]) for r in rows]

    async def _create_reference_note(
        self,
        tx: InvestmentDB,
        note: ReferenceNote,
        document_id: str,
        author: str | None,
        passage_ids: list[str],
    ) -> str:
        """Reference knowledge: an Invariant with EMPTY condition and NO effect.

        Not a new entity — DATA_MODELS.md is explicit that "a ponctual fact is
        NOT a new entity", and that an invariant with empty condition/no effect
        IS reference knowledge: never confronted, market_score stays 1.0, and
        no weight at all — `weight_initial` is stored because the column
        demands one, and nothing reads it for a note. It informs Worker reasoning without
        backing a strategy.

        STATUS RESOLVED: `REFERENCE_STATUS`, not 'proposed'. They can never
        reach 'integrated' by measurement — there is no condition to confront —
        so ADR-006's "nothing stays proposed forever" has no mechanism here and
        filing them as 'proposed' made that promise false for 209 of the live
        corpus's 238 proposed rows. A terminal status says what is true: this
        is knowledge that informs, not a claim awaiting a verdict."""
        band = await self._author_band(author)
        description = f"{note.description}\n\nNot reducible: {note.why_not_reducible}"
        note_id = await tx.create_vertex(
            "invariant",
            {
                "title": note.claim,
                "description": description,
                "source": "curator",
                "author": author,
                "status": REFERENCE_STATUS,
                "tags": ["reference-knowledge"],
                # Embedded like any other invariant, and for the reason the
                # spec gives it a home at all: reference knowledge "informs
                # Worker reasoning". Unembedded, it would be unreachable by
                # the Planner's semantic search — persisted but inert, which
                # is barely better than the run that lost it.
                "embedding": to_blob(self._encode(note.claim, description)),
                "condition": [],
                "effect": None,
                "weight_initial": band.low,
                "floor_weight": band.floor,
                "trace": f"UC4 curator reference note from {document_id}",
            },
        )
        for passage_id in _cited(note.supporting_passages, passage_ids):
            await _mark_cited(tx, passage_id, note_id)
        return note_id

    async def _attach_evidence(
        self,
        tx: InvestmentDB,
        invariant_id: str,
        item: ScoredCandidate,
        passage_ids: list[str],
    ) -> None:
        """SUPPORTS edges from the passages that justify the claim.

        Idempotent by composite PK, so a merge into an invariant that already
        cites the passage is a no-op rather than a duplicate."""
        for passage_id in _cited(item.candidate.supporting_passages, passage_ids):
            await _mark_cited(tx, passage_id, invariant_id)


@dataclass(frozen=True)
class _Existing:
    """An invariant already in the corpus, reduced to what the dedup gate
    needs: its identity and its machine-readable structure."""

    id: str
    condition: list[dict[str, Any]]
    effect: dict[str, Any] | None


def _predicate_key(predicate: dict[str, Any]) -> tuple[str, str, str, float]:
    return (
        str(predicate.get("signal")),
        str(predicate.get("feature")),
        str(predicate.get("op")),
        float(predicate.get("value", 0.0)),
    )


def _identical_structure(
    condition: list[dict[str, Any]], effect: dict[str, Any], existing: _Existing
) -> bool:
    """Same predicates and same effect — order-insensitive, since a condition
    is an AND and `[A, B]` is `[B, A]`.

    Both effects are checked for SHAPE, not for absence. This runs BEFORE
    `validate_invariant` (writeback `_commit_invariant_innovation`), so it is
    the first code to touch an effect a model just wrote, and on 2008-09-02 of
    the on-stack M8b run one arrived as prose. The EXISTING side needs the
    check as much as the incoming one: `validate_invariant` demotes a malformed
    effect rather than discarding it, so the row persists with the shape it was
    born with, and one such row would break the dedup of every invariant
    proposed after it."""
    known = existing.effect
    if not isinstance(effect, dict) or not isinstance(known, dict):
        return False
    if {k: effect.get(k) for k in _EFFECT_FIELDS} != {k: known.get(k) for k in _EFFECT_FIELDS}:
        return False
    return sorted(map(_predicate_key, condition)) == sorted(map(_predicate_key, existing.condition))


@dataclass
class InvariantCorpus:
    """What the dedup gate compares against: every measurable invariant reduced
    to its identity + machine-readable structure."""

    entries: list["_Existing"]

    def add(
        self, invariant_id: str, condition: list[dict[str, Any]], effect: dict[str, Any] | None
    ) -> None:
        """Add a JUST-CREATED invariant, so the rest of the batch can dedup
        against it. Both batch writers need this and for the same reason: the
        corpus is read once, before the loop, so without it every member of a
        batch compares against a snapshot that predates its siblings and
        identical claims in ONE batch all pass."""
        self.entries.append(_Existing(id=invariant_id, condition=condition, effect=effect))


async def load_invariant_corpus(db: InvestmentDB) -> InvariantCorpus:
    """The corpus as of now. Shared by the curator's writeback and UC8's
    innovation commit, so both dedup against the same claims. Reference
    knowledge (no effect) is left out: it has no structure to be identical to."""
    # Oldest first: `find_variant` returns the first record of an idea.
    rows = await db.query(
        "SELECT id, condition, effect FROM invariant WHERE effect IS NOT NULL "
        "ORDER BY created_at, id"
    )
    return InvariantCorpus(
        entries=[
            _Existing(
                id=str(row["id"]),
                condition=json.loads(row["condition"] or "[]"),
                effect=json.loads(row["effect"]),
            )
            for row in rows
        ]
    )


def find_duplicate(
    condition: list[dict[str, Any]],
    effect: dict[str, Any] | None,
    corpus: InvariantCorpus,
) -> str | None:
    """The id of an existing invariant this one RESTATES, or None — the shared
    dedup gate (docs/TASKS.md Phase 6 "DEDUP GATE").

    EQUIVALENT DEFINITIONS, NOTHING LOOSER (owner, 2026-10-04). Same predicates
    + same effect produce byte-identical 35y confrontations — they ARE one
    invariant whatever the prose says (measured 2026-07-21: two phrasings of
    `equity_trend.level < 0` sat at cosine 0.668 and were persisted twice).

    A second pass used to merge on prose similarity plus conditions that merely
    CAN CO-OCCUR. That deleted definitions: "inflation > 3" and "inflation > 5"
    with one effect overlap and read alike, and each has its own 35y record.
    Grouping related ideas is a different job from deleting one of them, and it
    belongs to whoever defines hypothesis families
    (docs/INVARIANT_IMPROVEMENT_PLAN.md 3.3), not to this gate.

    `effect is None` (a reference note) is never a duplicate — it carries no
    structure to compare, and merging on wording alone is exactly what this
    gate distrusts."""
    if effect is None:
        return None
    for existing in corpus.entries:
        if _identical_structure(condition, effect, existing):
            logger.info("dedup: merged into %s (identical structure)", existing.id)
            return existing.id
    return None


def find_variant(
    condition: list[dict[str, Any]],
    effect: dict[str, Any] | None,
    corpus: InvariantCorpus,
) -> str | None:
    """The id of the OLDEST invariant this one is a threshold variant of, or
    None: the same effect, and the same predicates up to their values (`>` and
    `>=` read as one side, `<` and `<=` as the other).

    ONE IDEA, ONE RECORD (owner, 2026-12-20). Read on the Worker's path only
    (writeback `_commit_invariant_innovation`). Its context invited a broader
    condition for a claim too rare to judge, and it obliged: three DFII5 claims
    in three weeks, each looser, on largely the same dates. Re-filing an idea at
    new thresholds until one passes is drawing again on one hypothesis, and the
    verdict's 5% holds per record, not per idea. The variant is not born; the
    first record stands.

    Not `find_duplicate`'s rule, and it deletes nothing: the curator keeps
    every definition a book states (owner, 2026-10-04), and so does the corpus."""
    if effect is None or not condition:
        return None
    key = sorted(map(_variant_key, condition))
    for existing in corpus.entries:
        known = existing.effect
        if not isinstance(known, dict):
            continue
        same_effect = {k: effect.get(k) for k in _EFFECT_FIELDS} == {
            k: known.get(k) for k in _EFFECT_FIELDS
        }
        if same_effect and sorted(map(_variant_key, existing.condition)) == key:
            logger.info("variant: merged into %s (same idea, other thresholds)", existing.id)
            return existing.id
    return None


def _variant_key(predicate: dict[str, Any]) -> tuple[str, str, str]:
    side = {">": "above", ">=": "above", "<": "below", "<=": "below"}
    op = str(predicate.get("op"))
    return (str(predicate.get("signal")), str(predicate.get("feature")), side.get(op, op))


async def _mark_cited(tx: InvestmentDB, passage_id: str, invariant_id: str) -> None:
    """Declare that the curator read this claim from this passage, WITHOUT
    disturbing the cosine scoring that may already be on the same row.

    Not `create_edge`: that is INSERT OR REPLACE, so it rewrites the whole row
    — and since ingestion runs before curation, a cited pair usually already
    carries a cosine `strength` and `excerpt` that the citation would erase.
    That is the mirror image of the defect `cited` was added to end (found in
    the same review, 2026-09-20): one row, two relations, and whichever wrote
    last silently destroyed the other.

    `strength` and `excerpt` are deliberately left to the cosine relation.
    They used to be written here too — `excerpt` as NULL and `strength` as the
    interest score — which put two different scales in one column, cosine
    similarity on one row and a 0-100 triage score divided by 100 on the next,
    with nothing to say which was which. The citation's own weight already
    lives on the invariant (`weight_initial`, clamped to the author band)."""
    await tx.command(
        "INSERT INTO supports (passage_id, invariant_id, cited) VALUES (:p, :i, 1) "
        "ON CONFLICT(passage_id, invariant_id) DO UPDATE SET cited = 1",
        p=passage_id,
        i=invariant_id,
    )


def _cited(claimed: list[str], batch: list[str]) -> list[str]:
    """The passages the model cited, restricted to the ones actually in this
    batch — a model that invents or misremembers a passage id must not create
    a dangling SUPPORTS edge. Falls back to the whole batch when it cited
    nothing usable, which is honest: the claim came from these passages."""
    valid = [p for p in claimed if p in set(batch)]
    if not valid:
        # What the model wrote instead, because nothing recorded it: the
        # fallback fired for 100% / 39% / 15% of claims under three successive
        # models (measured 2026-10-04) and no log says what an unusable
        # citation looks like, so the fix cannot yet be chosen.
        logger.warning(
            "curator: no usable citation, whole batch of %d marked cited (claimed: %r)",
            len(batch),
            claimed[:5],
        )
    return valid or batch
