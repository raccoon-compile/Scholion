"""Typed desktop scope selection, glossary review and corpus analysis."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from scholion.app.app_container import AppContainer
from scholion.desktop.research_serialization import serialize_context_segment
from scholion.library.corpus_analysis import (
    CorpusAnalysisRequest,
    CorpusMethod,
    CorpusSpan,
    analyze_corpus,
)
from scholion.library.corpus_glossary import ReviewedGlossaryEntry
from scholion.library.errors import EvidenceNavigationError, ResearchStateError
from scholion.library.sqlite_glossary_state import (
    GlossarySnapshot,
    SqliteGlossaryStateStore,
)


class _Params(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Page(_Params):
    offset: int = Field(default=0, ge=0)
    query: str = Field(default="", max_length=200)


class _Entry(_Params):
    entry_id: str = Field(min_length=1, max_length=64)
    short: str = Field(min_length=1, max_length=64)
    long: str = Field(min_length=1, max_length=160)
    aliases: tuple[str, ...] = Field(default=(), max_length=8)
    languages: tuple[str, ...] = Field(default=(), max_length=16)
    document_ids: tuple[str, ...] = Field(default=(), max_length=100)


class _Save(_Params):
    expected_revision: int = Field(ge=0)
    entries: tuple[_Entry, ...] = Field(max_length=512)


class _Analyze(_Params):
    document_ids: tuple[str, ...] = Field(min_length=1, max_length=100)
    method: CorpusMethod
    languages: tuple[str, ...] = Field(default=(), max_length=16)
    query: str = Field(default="", max_length=512)
    ngram: int = Field(default=1, ge=1, le=3)
    limit: int = Field(default=100, ge=1, le=100)
    min_support: int = Field(default=1, ge=1, le=250_000)
    glossary_revision: int | None = Field(default=None, ge=1)
    reference_document_ids: tuple[str, ...] = Field(default=(), max_length=100)


class _Open(_Params):
    document_id: str = Field(min_length=1, max_length=1024)
    canonical_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    segment_id: str = Field(min_length=1, max_length=1024)
    start: int = Field(ge=0, lt=32_768)
    end: int = Field(gt=0, le=32_768)
    surface: str = Field(min_length=1, max_length=32_768)
    left: str = Field(max_length=80)
    right: str = Field(max_length=80)


def _snapshot(snapshot: GlossarySnapshot) -> dict[str, object]:
    return {
        "revision": snapshot.revision,
        "entries": [asdict(entry) for entry in snapshot.entries],
        "sha256": snapshot.glossary.sha256 if snapshot.glossary else None,
    }


def _store(container: AppContainer) -> SqliteGlossaryStateStore:
    return SqliteGlossaryStateStore(container.research_state_store().database_path)


def _open(params: _Open, container: AppContainer) -> dict[str, object]:
    documents = [
        doc
        for doc in container.transcript_library().documents()
        if doc.document_id == params.document_id
        and doc.canonical_sha256 == params.canonical_sha256
    ]
    if len(documents) != 1:
        raise EvidenceNavigationError(
            "Transcript version changed; run the analysis again"
        )
    doc = documents[0]
    locator = container.evidence_locator()
    anchor = locator.resolve_anchor(doc, (params.segment_id,))
    span = CorpusSpan(
        anchor, params.start, params.end, params.surface, params.left, params.right
    )
    span.verify(locator)
    located = container.research_navigation().locate_anchor(anchor, context_segments=1)
    evidence = located.evidence
    segment = next(
        item
        for item in evidence.context_segments
        if item.segment_id == params.segment_id
    )
    # Split original Python code points server-side: JS indexes UTF-16 units.
    return {
        "evidence": {
            "document_id": evidence.document_id,
            "source_sha256": evidence.source_sha256,
            "canonical_sha256": evidence.canonical_sha256,
            "segment_ids": list(evidence.result_segment_ids),
            "text": segment.text,
            "start_seconds": evidence.start_seconds,
            "end_seconds": evidence.end_seconds,
            "seek_seconds": evidence.seek_seconds,
            "languages": [doc.detected_language] if doc.detected_language else [],
            "speakers": [asdict(speaker) for speaker in located.speakers],
            "matched_words": [],
            "context_segments": [
                serialize_context_segment(item) for item in evidence.context_segments
            ],
            "note_count": 0,
            "tags": [],
            "collections": [],
        },
        "exact_span": {
            "segment_id": segment.segment_id,
            "before": segment.text[: params.start],
            "surface": params.surface,
            "after": segment.text[params.end :],
        },
    }


def _analyze(analyze: _Analyze, container: AppContainer) -> dict[str, object]:
    try:
        request = CorpusAnalysisRequest(
            analyze.document_ids,
            analyze.method,
            analyze.languages,
            analyze.query,
            analyze.ngram,
            analyze.limit,
            analyze.min_support,
            analyze.reference_document_ids,
        )
        if (
            analyze.glossary_revision is not None
            and analyze.method != CorpusMethod.ABBREVIATIONS
        ):
            raise ValueError("Glossary applies only to abbreviations")
        glossary = (
            None
            if analyze.glossary_revision is None
            else _store(container).read(analyze.glossary_revision).glossary
        )
        report = analyze_corpus(
            container.transcript_library().documents(),
            request,
            container.file_manager(),
            reviewed_glossary=glossary,
        )
    except ValueError as exc:
        raise ResearchStateError(
            "Check analysis scope, settings or size limits"
        ) from exc
    result = asdict(report)
    # The renderer never receives canonical paths, only index-resolved identities.
    for channel in ("results", "glossary_mentions"):
        for row in result[channel]:
            for span in (row["example"], row.get("reference_example")):
                if span is not None:
                    span["anchor"].pop("canonical_path")
                    span["anchor"].pop("source_path")
    result["glossary_revision"] = analyze.glossary_revision
    return result


def dispatch_corpus(
    method: str, data: dict[str, object], container: AppContainer
) -> object:
    if method == "workspace.corpus.documents":
        params = _Page.model_validate(data)
        docs = sorted(
            container.transcript_library().documents(), key=lambda d: d.document_id
        )
        rows = [
            {
                "document_id": doc.document_id,
                "name": Path(doc.source_path or doc.canonical_path).name,
                "language": doc.detected_language,
            }
            for doc in docs
            if doc.canonical_sha256 is not None
            and params.query.casefold()
            in (
                doc.document_id + " " + Path(doc.source_path or doc.canonical_path).name
            ).casefold()
        ]
        return {
            "documents": rows[params.offset : params.offset + 100],
            "total": len(rows),
        }
    if method == "workspace.corpus.glossary.read":
        _Params.model_validate(data)
        return _snapshot(_store(container).read())
    if method == "workspace.corpus.glossary.save":
        save = _Save.model_validate(data)
        try:
            entries = tuple(
                ReviewedGlossaryEntry(**entry.model_dump()) for entry in save.entries
            )
        except ValueError as exc:
            raise ResearchStateError(str(exc)) from exc
        return _snapshot(_store(container).save(save.expected_revision, entries))
    if method == "workspace.corpus.analyze":
        return _analyze(_Analyze.model_validate(data), container)
    if method == "workspace.corpus.open":
        return _open(_Open.model_validate(data), container)
    raise ValueError("Unsupported corpus operation")
