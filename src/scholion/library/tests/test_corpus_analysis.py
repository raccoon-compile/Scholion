import hashlib
import json
from dataclasses import replace
from pathlib import Path
from typing import cast
from unittest.mock import Mock

import pytest
import typer
from typer.testing import CliRunner

from scholion.cli_library import register_library_commands
from scholion.core.file_manager_facade import FileManagerFacade
from scholion.interfaces.local_file_manager import LocalFileManager
from scholion.library import corpus_analysis
from scholion.library.corpus_acronyms import abbreviation_spans
from scholion.library.corpus_analysis import (
    CorpusAnalysisRequest,
    CorpusMethod,
    analyze_corpus,
)
from scholion.library.errors import EvidenceNavigationError, TranscriptProjectionError
from scholion.library.evidence import EvidenceLocator
from scholion.library.index import IndexedDocument
from scholion.library.text import lexical_token_spans, lexical_tokens


def _store() -> FileManagerFacade:
    return cast(FileManagerFacade, LocalFileManager())


def _doc(tmp_path: Path, name: str, *segments: tuple[str, str]) -> IndexedDocument:
    path = tmp_path / (name + ".json")
    source = hashlib.sha256(name.encode()).hexdigest()
    data = {
        "schema_version": 1,
        "job_id": name,
        "source": {"sha256": source, "size_bytes": 42, "modified_ns": 7},
        "segments": [
            {
                "segment_id": f"s{index}",
                "start_seconds": float(index),
                "end_seconds": float(index + 1),
                "text": text,
                "language": language,
            }
            for index, (text, language) in enumerate(segments)
        ],
    }
    payload = json.dumps(data, ensure_ascii=False).encode()
    path.write_bytes(payload)
    return IndexedDocument(
        name,
        source,
        None,
        str(path),
        None,
        len(segments),
        hashlib.sha256(payload).hexdigest(),
    )


def test_token_spans_preserve_unicode_and_original_offsets() -> None:
    text = "Straße, L’été 你好 NLP!"
    tokens = tuple(lexical_token_spans(text))
    assert (
        tuple(t.normalized for t in tokens)
        == lexical_tokens(text)
        == ("strasse", "l’été", "你好", "nlp")
    )
    assert [text[t.start : t.end] for t in tokens] == ["Straße", "L’été", "你好", "NLP"]


def test_counts_dispersion_scope_and_reproducibility(tmp_path: Path) -> None:
    a = _doc(tmp_path, "a", ("Rent rent rent", "en"), ("loyer rent", "fr"))
    b = _doc(tmp_path, "b", ("RENT housing", "en"))
    c = _doc(tmp_path, "c", ("rent ignored", "fr"))
    request = CorpusAnalysisRequest(("b", "a", "c"), languages=("en",))
    report = analyze_corpus((c, b, a), request, _store())
    assert report == analyze_corpus((a, c, b), request, _store())
    assert report.generations == tuple(
        (d.document_id, d.canonical_sha256) for d in (a, b, c)
    )
    assert report.eligible_documents == 2
    assert report.eligible_segments == report.excluded_segments == 2
    assert report.token_count == report.opportunities == 5
    assert report.total_matches == 5
    rent = report.results[0]
    assert (rent.key, rent.count, rent.document_count, rent.normalized_per_1000) == (
        ("rent",),
        4,
        2,
        800,
    )
    assert rent.example.surface == "Rent"
    rent.example.verify(EvidenceLocator(_store()))
    assert report.results[1].count == 1


def test_ngrams_and_kwic_never_cross_segment_boundary(tmp_path: Path) -> None:
    a = _doc(
        tmp_path,
        "a",
        ("Rent increase rent increase", "en"),
        ("rent", "en"),
        ("increase now", "en"),
    )
    terms = analyze_corpus(
        (a,), CorpusAnalysisRequest(("a",), ngram=2, min_support=2, limit=1), _store()
    )
    assert terms.opportunities == 4
    assert terms.results[0].key == ("rent", "increase")
    assert terms.results[0].count == 2
    assert terms.results[0].normalized_per_1000 == 500
    report = analyze_corpus(
        (a,),
        CorpusAnalysisRequest(
            ("a",), CorpusMethod.KWIC, query="RENT increase", limit=1
        ),
        _store(),
    )
    assert report.total_matches == 2
    assert report.eligible_results == 2
    assert len(report.results) == 1
    span = report.results[0].example
    assert (span.start, span.end, span.surface, span.left, span.right) == (
        0,
        13,
        "Rent increase",
        "",
        " rent increase",
    )
    span.verify(EvidenceLocator(_store()))
    with pytest.raises(EvidenceNavigationError):
        replace(span, surface="forged").verify(EvidenceLocator(_store()))
    with pytest.raises(EvidenceNavigationError):
        replace(span, end=999).verify(EvidenceLocator(_store()))
    assert (
        analyze_corpus(
            (a,),
            CorpusAnalysisRequest(("a",), CorpusMethod.KWIC, query="absent"),
            _store(),
        ).results
        == ()
    )


@pytest.mark.parametrize(
    ("text", "short", "long", "rule"),
    [
        (
            "Natural language processing (NLP) matters",
            "NLP",
            "Natural language processing",
            "long-parenthetical-short",
        ),
        (
            "NLP (natural language processing)",
            "NLP",
            "natural language processing",
            "short-parenthetical-long",
        ),
        (
            "natural language processing, or NLP",
            "NLP",
            "natural language processing",
            "long-or-short",
        ),
        (
            "NLP stands for natural language processing.",
            "NLP",
            "natural language processing",
            "short-stands-for-long",
        ),
        (
            "National Research Council, also known as NRC",
            "NRC",
            "National Research Council",
            "long-or-short",
        ),
    ],
)
def test_explicit_abbreviation_variants(
    text: str, short: str, long: str, rule: str
) -> None:
    (item,) = tuple(abbreviation_spans(text))
    assert (item.short, item.long, item.rule) == (short, long, rule)
    assert short in text[item.start : item.end]
    assert long in text[item.start : item.end]


@pytest.mark.parametrize(
    "text",
    [
        "NLP changes everything",
        "Unrelated words (XYZ)",
        "natural language. processing (NLP)",
        "natural language processing, or nlp",
        "NLP stands for.",
        "x (NLP)",
    ],
)
def test_abbreviation_no_guessing(text: str) -> None:
    assert not tuple(abbreviation_spans(text))


def test_ambiguous_expansions_remain_separate(tmp_path: Path) -> None:
    a = _doc(
        tmp_path,
        "a",
        ("Natural language processing (NLP)", "en"),
        ("NLP stands for neuro linguistic programming.", "en"),
    )
    b = _doc(tmp_path, "b", ("natural language processing, or NLP", "en"))
    report = analyze_corpus(
        (a, b), CorpusAnalysisRequest(("a", "b"), CorpusMethod.ABBREVIATIONS), _store()
    )
    assert {r.key: (r.count, r.document_count) for r in report.results} == {
        ("NLP", "natural language processing"): (2, 2),
        ("NLP", "neuro linguistic programming"): (1, 1),
    }
    assert all(r.normalized_per_1000 is None for r in report.results)
    for r in report.results:
        r.example.verify(EvidenceLocator(_store()))


def test_stale_missing_and_duplicate_evidence_refused(tmp_path: Path) -> None:
    doc = _doc(tmp_path, "a", ("Housing", "en"))
    report = analyze_corpus((doc,), CorpusAnalysisRequest(("a",)), _store())
    path = Path(doc.canonical_path)
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(EvidenceNavigationError, match="generation"):
        analyze_corpus((doc,), CorpusAnalysisRequest(("a",)), _store())
    with pytest.raises(EvidenceNavigationError):
        report.results[0].example.verify(EvidenceLocator(_store()))
    with pytest.raises(EvidenceNavigationError, match="missing or ambiguous"):
        analyze_corpus((doc,), CorpusAnalysisRequest(("b",)), _store())
    with pytest.raises(EvidenceNavigationError, match="identical source"):
        analyze_corpus(
            (doc, replace(doc, document_id="b")),
            CorpusAnalysisRequest(("a", "b")),
            _store(),
        )
    with pytest.raises(EvidenceNavigationError, match="unhashed"):
        analyze_corpus(
            (replace(doc, canonical_sha256=None),),
            CorpusAnalysisRequest(("a",)),
            _store(),
        )
    path.unlink()
    with pytest.raises(EvidenceNavigationError, match="unavailable"):
        analyze_corpus((doc,), CorpusAnalysisRequest(("a",)), _store())


@pytest.mark.parametrize(
    "kwargs",
    [
        {"document_ids": ()},
        {"document_ids": ("a", "a")},
        {"languages": ("",)},
        {"method": "unsupported"},
        {"ngram": 4},
        {"limit": 0},
        {"min_support": 0},
        {"method": CorpusMethod.KWIC},
        {"method": CorpusMethod.KWIC, "query": "a", "min_support": 2},
        {"method": CorpusMethod.KWIC, "query": "a", "ngram": 2},
        {"query": "a"},
    ],
)
def test_invalid_request_rejected(kwargs: dict) -> None:
    with pytest.raises(ValueError):
        CorpusAnalysisRequest(**({"document_ids": ("a",)} | kwargs))


@pytest.mark.parametrize(
    ("name", "value", "message"),
    [
        ("_MAX_FILE_BYTES", 1, "16 MiB"),
        ("_MAX_TOTAL_BYTES", 1, "64 MiB"),
        ("_MAX_TOKENS", 1, "250,000"),
        ("_MAX_VOCABULARY", 1, "50,000"),
        ("_MAX_WORK", 1, "work ceiling"),
        ("_MAX_TOKEN_CHARS", 1, "128-character"),
    ],
)
def test_bounds_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, value: int, message: str
) -> None:
    doc = _doc(tmp_path, "a", ("rent housing", "en"))
    monkeypatch.setattr(corpus_analysis, name, value)
    with pytest.raises(ValueError, match=message):
        analyze_corpus((doc,), CorpusAnalysisRequest(("a",)), _store())


def test_oversize_segment_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = _doc(tmp_path, "a", ("rent housing", "en"))
    monkeypatch.setattr(corpus_analysis, "_MAX_SEGMENT_CHARS", 1)
    with pytest.raises(TranscriptProjectionError, match="bounds"):
        analyze_corpus((doc,), CorpusAnalysisRequest(("a",)), _store())


def test_no_eligible_language(tmp_path: Path) -> None:
    doc = _doc(tmp_path, "a", ("logement", "fr"))
    report = analyze_corpus(
        (doc,), CorpusAnalysisRequest(("a",), languages=("en",)), _store()
    )
    assert report.results == ()
    assert (
        report.token_count == report.eligible_documents == report.eligible_segments == 0
    )
    assert report.excluded_segments == 1


def test_cli_report_and_public_error(tmp_path: Path) -> None:
    doc = _doc(tmp_path, "a", ("Rent increase", "en"))
    container = Mock()
    container.file_manager.return_value = _store()
    container.transcript_library.return_value.documents.return_value = (doc,)
    app = typer.Typer()
    register_library_commands(app, lambda _: container)
    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "library",
            "analyze",
            "--transcript",
            "a",
            "--method",
            "kwic",
            "--query",
            "rent",
        ],
    )
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["results"][0]["example"]["surface"] == "Rent"
    result = runner.invoke(app, ["library", "analyze", "--transcript", "missing"])
    assert result.exit_code == 2
    assert "/private/" not in result.output


def test_candidate_anchor_cannot_narrow_or_expand_segment(tmp_path: Path) -> None:
    doc = _doc(tmp_path, "a", ("Rent", "en"), ("Rent again", "en"))
    report = analyze_corpus((doc,), CorpusAnalysisRequest(("a",)), _store())
    span = report.results[0].example
    for anchor in (
        replace(span.anchor, segment_ids=("s0", "s1"), end_seconds=2),
        replace(span.anchor, start_seconds=0.5),
    ):
        with pytest.raises(EvidenceNavigationError, match="Candidate"):
            replace(span, anchor=anchor).verify(EvidenceLocator(_store()))


def test_bounded_file_read_does_not_load_remaining_bytes(tmp_path: Path) -> None:
    path = tmp_path / "data.txt"
    path.write_bytes(b"123456789")
    store = LocalFileManager()
    assert store.read_file_bounded(path, 3) == b"1234"
    with pytest.raises(ValueError, match="positive"):
        store.read_file_bounded(path, 0)
    assert store.read_file_bounded(path, 9) == b"123456789"


def test_no_punctuated_parenthetical_expansion() -> None:
    assert not tuple(abbreviation_spans("NLP (natural language processing; unrelated)"))
