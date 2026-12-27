"""Bounded model-free corpus observations over verified canonical generations."""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from scholion.core.file_manager_facade import FileManagerFacade
from scholion.library.corpus_acronyms import abbreviation_spans
from scholion.library.corpus_glossary import GlossaryLookup, ReviewedGlossary
from scholion.library.corpus_statistics import (
    CollocationStatistics,
    KeynessStatistics,
    collocation_statistics,
    keyness_statistics,
)
from scholion.library.errors import EvidenceNavigationError, TranscriptProjectionError
from scholion.library.evidence import EvidenceAnchor, EvidenceLocator
from scholion.library.index import IndexedDocument, IndexedSegment, IndexedTranscript
from scholion.library.projection import load_indexed_transcript
from scholion.library.text import LexicalToken, lexical_token_spans, lexical_tokens

METHOD_VERSION = "corpus-lexical-v3"
STATISTICAL_METHOD_VERSION = "corpus-statistics-v1"
_MAX_DOCUMENTS = 100
_MAX_FILE_BYTES = 16 * 1024 * 1024
_MAX_TOTAL_BYTES = 64 * 1024 * 1024
_MAX_TOKENS = 250_000
_MAX_VOCABULARY = 50_000
_MAX_SEGMENT_CHARS = 32_768
_MAX_TOKEN_CHARS = 128
_MAX_WORK = 750_000


class CorpusMethod(StrEnum):
    TERMS = "terms"
    KWIC = "kwic"
    ABBREVIATIONS = "abbreviations"
    COLLOCATIONS = "collocations"
    KEYNESS = "keyness"


@dataclass(frozen=True, slots=True)
class CorpusAnalysisRequest:
    document_ids: tuple[str, ...]
    method: CorpusMethod = CorpusMethod.TERMS
    languages: tuple[str, ...] = ()
    query: str = ""
    ngram: int = 1
    limit: int = 100
    min_support: int = 1
    reference_document_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        all_ids = self.document_ids + self.reference_document_ids
        if not self.document_ids or len(all_ids) > _MAX_DOCUMENTS:
            raise ValueError("Select between 1 and 100 explicit transcript IDs")
        for scope in (all_ids, self.languages):
            if len(scope) != len(set(scope)) or any(not item.strip() for item in scope):
                raise ValueError("Scope values must be non-empty and unique")
        if not isinstance(self.method, CorpusMethod):
            raise ValueError("Unknown corpus analysis method")
        if not 1 <= self.ngram <= 3 or (
            self.method != CorpusMethod.TERMS and self.ngram != 1
        ):
            raise ValueError(
                "N-gram length must be 1–3 and applies only to term analysis"
            )
        if not 1 <= self.limit <= 1000 or not 1 <= self.min_support <= _MAX_TOKENS:
            raise ValueError(
                "Result limit or minimum support is outside supported bounds"
            )
        if self.method == CorpusMethod.KEYNESS:
            if not self.reference_document_ids:
                raise ValueError(
                    "Keyness requires a disjoint reference transcript scope"
                )
        elif self.reference_document_ids:
            raise ValueError("Reference transcripts apply only to keyness")
        self._validate_query()

    def _validate_query(self) -> None:
        if self.method == CorpusMethod.KWIC:
            if len(self.query) > 512 or not 1 <= len(lexical_tokens(self.query)) <= 10:
                raise ValueError(
                    "KWIC needs a query of 1–10 lexical tokens (at most 512 characters)"
                )
            if self.min_support != 1:
                raise ValueError("Minimum support applies to aggregate methods only")
        elif self.query:
            raise ValueError("Query applies only to KWIC")


@dataclass(frozen=True, slots=True)
class CorpusSpan:
    """Exact segment character offsets, never inferred word timestamps."""

    anchor: EvidenceAnchor
    start: int
    end: int
    surface: str
    left: str
    right: str

    def verify(self, locator: EvidenceLocator) -> None:
        if len(self.anchor.segment_ids) != 1:
            raise EvidenceNavigationError(
                "Candidate requires exactly one canonical segment"
            )
        location = locator.locate_anchor(self.anchor)
        segment = location.context_segments[0]
        if (self.anchor.start_seconds, self.anchor.end_seconds) != (
            segment.start_seconds,
            segment.end_seconds,
        ):
            raise EvidenceNavigationError(
                "Candidate anchor must enclose its canonical segment"
            )
        if not 0 <= self.start < self.end <= len(segment.text):
            raise EvidenceNavigationError(
                "Candidate offsets are outside canonical evidence"
            )
        if (
            segment.text[self.start : self.end] != self.surface
            or segment.text[max(0, self.start - 80) : self.start] != self.left
            or segment.text[self.end : self.end + 80] != self.right
        ):
            raise EvidenceNavigationError(
                "Candidate text no longer matches canonical evidence"
            )


@dataclass(frozen=True, slots=True)
class CorpusObservation:
    key: tuple[str, ...]
    count: int
    document_count: int
    example: CorpusSpan
    rule: str | None = None
    # This statistic refers to selected document scope, not independent speakers/cases.
    normalized_per_1000: float | None = None
    collocation: CollocationStatistics | None = None
    keyness: KeynessStatistics | None = None
    reference_example: CorpusSpan | None = None


@dataclass(frozen=True, slots=True)
class GlossaryMention:
    """A literal transcript mention with possible supplied meanings, not a definition."""

    surface: str
    entry_ids: tuple[str, ...]
    count: int
    document_count: int
    example: CorpusSpan
    ambiguous: bool


@dataclass(frozen=True, slots=True)
class GlossaryReceipt:
    glossary_id: str
    sha256: str
    schema_version: int
    entry_count: int


@dataclass(frozen=True, slots=True)
class GlossaryReference:
    entry_id: str
    short: str
    long: str


@dataclass(frozen=True, slots=True)
class CorpusAnalysisReport:
    request: CorpusAnalysisRequest
    method_version: str
    corpus_fingerprint: str
    generations: tuple[tuple[str, str], ...]
    eligible_documents: int
    eligible_segments: int
    excluded_segments: int
    token_count: int
    opportunities: int
    total_matches: int
    eligible_results: int
    results: tuple[CorpusObservation, ...]
    reviewed_glossary: GlossaryReceipt | None = None
    glossary_references: tuple[GlossaryReference, ...] = ()
    glossary_total_mentions: int = 0
    glossary_eligible_results: int = 0
    glossary_mentions: tuple[GlossaryMention, ...] = ()
    focus_token_count: int | None = None
    reference_token_count: int | None = None


@dataclass(slots=True)
class _Aggregate:
    example: CorpusSpan
    rule: str | None
    count: int = 0
    document_count: int = 0
    last_document: str | None = None
    reference_count: int = 0
    reference_example: CorpusSpan | None = None

    def increment(self, document_id: str) -> None:
        self.count += 1
        if self.last_document != document_id:
            self.document_count += 1
            self.last_document = document_id


@dataclass(slots=True)
class _State:
    aggregates: dict[tuple[str, ...], _Aggregate] = field(default_factory=dict)
    matches: list[CorpusObservation] = field(default_factory=list)
    token_count: int = 0
    opportunities: int = 0
    match_count: int = 0
    eligible_segments: int = 0
    excluded_segments: int = 0
    eligible_documents: int = 0
    work: int = 0
    glossary_lookup: GlossaryLookup | None = None
    glossary_aggregates: dict[tuple[str, tuple[str, ...]], _Aggregate] = field(
        default_factory=dict
    )
    glossary_work: int = 0
    glossary_match_count: int = 0
    reference_ids: frozenset[str] = frozenset()
    reference_tokens: int = 0
    token_frequencies: Counter[str] = field(default_factory=Counter)


def _selected_documents(
    documents: tuple[IndexedDocument, ...], request: CorpusAnalysisRequest
) -> tuple[IndexedDocument, ...]:
    selected = set(request.document_ids + request.reference_document_ids)
    references = set(request.reference_document_ids)
    matches = tuple(
        sorted(
            (doc for doc in documents if doc.document_id in selected),
            key=lambda doc: (doc.document_id in references, doc.document_id),
        )
    )
    if (
        len(matches) != len(selected)
        or {doc.document_id for doc in matches} != selected
    ):
        raise EvidenceNavigationError(
            "Selected transcript is missing or ambiguous; check the local library"
        )
    if len({doc.source_sha256 for doc in matches}) != len(matches):
        raise EvidenceNavigationError(
            "Select only one transcript per identical source recording"
        )
    return matches


def _verified_transcript(
    doc: IndexedDocument, file_manager: FileManagerFacade
) -> IndexedTranscript:
    try:
        size = Path(doc.canonical_path).stat().st_size
    except OSError as exc:
        raise EvidenceNavigationError(
            "Selected canonical transcript is unavailable"
        ) from exc
    if not 0 < size <= _MAX_FILE_BYTES:
        raise ValueError(
            "Selected canonical transcript exceeds the 16 MiB analysis ceiling"
        )
    if doc.canonical_sha256 is None:
        raise EvidenceNavigationError(
            "Rebuild the library before analyzing unhashed evidence"
        )
    transcript = load_indexed_transcript(
        Path(doc.canonical_path),
        source_path=Path(doc.source_path) if doc.source_path else None,
        file_manager=file_manager,
        max_bytes=_MAX_FILE_BYTES,
    )
    if (
        transcript.document_id,
        transcript.source_sha256,
        transcript.canonical_sha256,
    ) != (doc.document_id, doc.source_sha256, doc.canonical_sha256):
        raise EvidenceNavigationError(
            "Selected transcript generation changed; refresh the library"
        )
    return transcript


def _span(
    doc: IndexedDocument, segment: IndexedSegment, start: int, end: int
) -> CorpusSpan:
    digest = doc.canonical_sha256
    if digest is None:
        raise EvidenceNavigationError("Canonical generation is missing")
    return CorpusSpan(
        EvidenceAnchor(
            doc.document_id,
            doc.source_sha256,
            digest,
            doc.canonical_path,
            doc.source_path,
            (segment.segment_id,),
            segment.start_seconds,
            segment.end_seconds,
        ),
        start,
        end,
        segment.text[start:end],
        segment.text[max(0, start - 80) : start],
        segment.text[end : end + 80],
    )


def _check_vocabulary(state: _State) -> None:
    if (
        len(state.aggregates)
        + len(state.glossary_aggregates)
        + len(state.token_frequencies)
        >= _MAX_VOCABULARY
    ):
        raise ValueError("Scope exceeds the 50,000-candidate analysis ceiling")


def _observe_glossary(
    doc: IndexedDocument,
    segment: IndexedSegment,
    state: _State,
) -> None:
    lookup = state.glossary_lookup
    if lookup is None:
        return
    matches, work = lookup.scan(
        segment.text,
        doc.document_id,
        segment.language,
        _MAX_WORK - state.opportunities - state.match_count - state.glossary_work,
    )
    state.glossary_work += work
    for mention in matches:
        state.glossary_match_count += 1
        key = (mention.surface, mention.entry_ids)
        if key not in state.glossary_aggregates:
            _check_vocabulary(state)
            state.glossary_aggregates[key] = _Aggregate(
                _span(doc, segment, mention.start, mention.end), None
            )
        state.glossary_aggregates[key].increment(doc.document_id)


def _count_collocation_tokens(tokens: tuple[LexicalToken, ...], state: _State) -> None:
    for token in tokens:
        if token.normalized not in state.token_frequencies:
            _check_vocabulary(state)
        state.token_frequencies[token.normalized] += 1


def _candidate_spans(
    doc: IndexedDocument,
    segment: IndexedSegment,
    request: CorpusAnalysisRequest,
    state: _State,
) -> Iterator[tuple[tuple[str, ...], int, int, str | None]]:
    tokens = tuple(lexical_token_spans(segment.text))
    if any(len(token.surface) > _MAX_TOKEN_CHARS for token in tokens):
        raise ValueError("A token exceeds the 128-character analysis ceiling")
    state.token_count += len(tokens)
    if doc.document_id in state.reference_ids:
        state.reference_tokens += len(tokens)
    if state.token_count > _MAX_TOKENS:
        raise ValueError("Scope exceeds the 250,000-token analysis ceiling")
    if request.method == CorpusMethod.ABBREVIATIONS:
        state.opportunities += len(tokens)
        _observe_glossary(doc, segment, state)
        for item in abbreviation_spans(segment.text, language=segment.language):
            yield (item.short, item.long.casefold()), item.start, item.end, item.rule
        return
    if request.method == CorpusMethod.COLLOCATIONS:
        _count_collocation_tokens(tokens, state)
    query = lexical_tokens(request.query)
    width = 2 if request.method == CorpusMethod.COLLOCATIONS else request.ngram
    if request.method == CorpusMethod.KWIC:
        width = len(query)
    state.opportunities += max(0, len(tokens) - width + 1)
    for index in range(len(tokens) - width + 1):
        window = tokens[index : index + width]
        key = tuple(token.normalized for token in window)
        if request.method != CorpusMethod.KWIC or key == query:
            yield key, window[0].start, window[-1].end, None


def _observe(
    doc: IndexedDocument,
    segment: IndexedSegment,
    request: CorpusAnalysisRequest,
    state: _State,
) -> None:
    if len(segment.text) > _MAX_SEGMENT_CHARS or not all(
        math.isfinite(value) for value in (segment.start_seconds, segment.end_seconds)
    ):
        raise TranscriptProjectionError(
            "Segment exceeds analysis bounds or has non-finite timing"
        )
    for key, start, end, rule in _candidate_spans(doc, segment, request, state):
        state.match_count += 1
        if request.method == CorpusMethod.KWIC:
            if len(state.matches) < request.limit:
                state.matches.append(
                    CorpusObservation(key, 1, 1, _span(doc, segment, start, end))
                )
            continue
        if key not in state.aggregates:
            _check_vocabulary(state)
            state.aggregates[key] = _Aggregate(_span(doc, segment, start, end), rule)
        aggregate = state.aggregates[key]
        aggregate.increment(doc.document_id)
        if doc.document_id in state.reference_ids:
            aggregate.reference_count += 1
            if aggregate.reference_example is None:
                aggregate.reference_example = _span(doc, segment, start, end)


def _collect(
    doc: IndexedDocument,
    transcript: IndexedTranscript,
    request: CorpusAnalysisRequest,
    state: _State,
) -> None:
    eligible = False
    for segment in transcript.segments:
        if request.languages and segment.language not in request.languages:
            state.excluded_segments += 1
            continue
        eligible = True
        state.eligible_segments += 1
        _observe(doc, segment, request, state)
        state.work = state.opportunities + state.match_count + state.glossary_work
        if request.method == CorpusMethod.COLLOCATIONS:
            state.work += state.token_count
        if state.work > _MAX_WORK:
            raise ValueError("Scope exceeds the bounded analysis work ceiling")
    state.eligible_documents += int(eligible)


def _results(
    request: CorpusAnalysisRequest, state: _State
) -> tuple[int, tuple[CorpusObservation, ...]]:
    if request.method == CorpusMethod.KWIC:
        return state.match_count, tuple(state.matches)
    if request.method in (CorpusMethod.COLLOCATIONS, CorpusMethod.KEYNESS):
        return _statistical_results(request, state)
    rows = [
        CorpusObservation(
            key,
            value.count,
            value.document_count,
            value.example,
            value.rule,
            (
                1000 * value.count / state.opportunities
                if request.method == CorpusMethod.TERMS and state.opportunities
                else None
            ),
        )
        for key, value in state.aggregates.items()
        if value.count >= request.min_support
    ]
    rows.sort(key=lambda row: (-row.count, -row.document_count, row.key))
    return len(rows), tuple(rows[: request.limit])


def _statistical_results(
    request: CorpusAnalysisRequest, state: _State
) -> tuple[int, tuple[CorpusObservation, ...]]:
    focus_tokens = state.token_count - state.reference_tokens
    if request.method == CorpusMethod.KEYNESS and (
        focus_tokens == 0 or state.reference_tokens == 0
    ):
        raise ValueError("Both comparison scopes need eligible lexical tokens")
    rows = []
    support = (
        max(2, request.min_support)
        if request.method == CorpusMethod.COLLOCATIONS
        else request.min_support
    )
    for key, value in state.aggregates.items():
        if value.count < support:
            continue
        if request.method == CorpusMethod.COLLOCATIONS:
            statistics = collocation_statistics(
                value.count,
                state.token_frequencies[key[0]],
                state.token_frequencies[key[1]],
            )
            row = CorpusObservation(
                key,
                value.count,
                value.document_count,
                value.example,
                collocation=statistics,
            )
            score = statistics.log_dice
        else:
            contrast = keyness_statistics(
                value.count - value.reference_count,
                value.reference_count,
                focus_tokens,
                state.reference_tokens,
            )
            if contrast.direction == "equal":
                continue
            row = CorpusObservation(
                key,
                value.count,
                value.document_count,
                value.example,
                keyness=contrast,
                reference_example=value.reference_example
                if contrast.focus_count
                else None,
            )
            score = contrast.likelihood_ratio
        rows.append((score, row))
    rows.sort(
        key=lambda item: (
            -item[0],
            -item[1].count,
            -item[1].document_count,
            item[1].key,
        )
    )
    return len(rows), tuple(row for _, row in rows[: request.limit])


def _glossary_results(
    request: CorpusAnalysisRequest, state: _State
) -> tuple[int, tuple[GlossaryMention, ...]]:
    rows = [
        GlossaryMention(
            surface,
            entry_ids,
            value.count,
            value.document_count,
            value.example,
            len(entry_ids) > 1,
        )
        for (surface, entry_ids), value in state.glossary_aggregates.items()
        if value.count >= request.min_support
    ]
    rows.sort(
        key=lambda row: (-row.count, -row.document_count, row.surface, row.entry_ids)
    )
    return len(rows), tuple(rows[: request.limit])


def _glossary_provenance(
    glossary: ReviewedGlossary | None, mentions: tuple[GlossaryMention, ...]
) -> tuple[GlossaryReceipt | None, tuple[GlossaryReference, ...]]:
    if glossary is None:
        return None, ()
    used = {entry_id for mention in mentions for entry_id in mention.entry_ids}
    return (
        GlossaryReceipt(
            glossary.glossary_id,
            glossary.sha256,
            glossary.schema_version,
            len(glossary.entries),
        ),
        tuple(
            GlossaryReference(entry.entry_id, entry.short, entry.long)
            for entry in sorted(glossary.entries, key=lambda item: item.entry_id)
            if entry.entry_id in used
        ),
    )


def analyze_corpus(
    documents: tuple[IndexedDocument, ...],
    request: CorpusAnalysisRequest,
    file_manager: FileManagerFacade,
    *,
    reviewed_glossary: ReviewedGlossary | None = None,
) -> CorpusAnalysisReport:
    """Analyze explicit scope without altering canonical evidence or search state."""
    selected = _selected_documents(documents, request)
    if reviewed_glossary is not None and request.method != CorpusMethod.ABBREVIATIONS:
        raise ValueError("Reviewed glossary applies only to abbreviation analysis")
    state = _State(
        reference_ids=frozenset(request.reference_document_ids),
        glossary_lookup=GlossaryLookup(reviewed_glossary)
        if reviewed_glossary is not None
        else None,
    )
    generations: list[tuple[str, str]] = []
    total_bytes = 0
    for doc in selected:
        transcript = _verified_transcript(doc, file_manager)
        total_bytes += transcript.canonical_size_bytes or 0
        if total_bytes > _MAX_TOTAL_BYTES:
            raise ValueError("Scope exceeds the 64 MiB total canonical input ceiling")
        generations.append((doc.document_id, transcript.canonical_sha256 or ""))
        _collect(doc, transcript, request, state)
    generations.sort()
    fingerprint = hashlib.sha256(
        json.dumps(generations, ensure_ascii=True, separators=(",", ":")).encode()
    ).hexdigest()
    eligible, results = _results(request, state)
    glossary_eligible, glossary_mentions = _glossary_results(request, state)
    glossary_receipt, glossary_references = _glossary_provenance(
        reviewed_glossary, glossary_mentions
    )
    return CorpusAnalysisReport(
        request,
        STATISTICAL_METHOD_VERSION
        if request.method in (CorpusMethod.COLLOCATIONS, CorpusMethod.KEYNESS)
        else METHOD_VERSION,
        fingerprint,
        tuple(generations),
        state.eligible_documents,
        state.eligible_segments,
        state.excluded_segments,
        state.token_count,
        state.opportunities,
        state.match_count,
        eligible,
        results,
        glossary_receipt,
        glossary_references,
        state.glossary_match_count,
        glossary_eligible,
        glossary_mentions,
        state.token_count - state.reference_tokens
        if request.method == CorpusMethod.KEYNESS
        else None,
        state.reference_tokens if request.method == CorpusMethod.KEYNESS else None,
    )
