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


def _glossary_json(tmp_path: Path, entries: list[dict]) -> Path:
    path = tmp_path / "reviewed.json"
    path.write_text(
        json.dumps(
            {"schema_version": 1, "glossary_id": "research-terms", "entries": entries}
        ),
        encoding="utf-8",
    )
    return path


def _entry(entry_id: str = "nlp-computing", **overrides: object) -> dict:
    return {
        "entry_id": entry_id,
        "short": "NLP",
        "long": "natural language processing",
    } | overrides


def _load_glossary(path: Path):
    from scholion.library.corpus_glossary import load_reviewed_glossary

    return load_reviewed_glossary(path, _store())


def test_reviewed_glossary_distinguishes_mentions_from_observed_definitions(
    tmp_path: Path,
) -> None:
    a = _doc(
        tmp_path,
        "a",
        ("Natural language processing (NLP). NLP and nlp. SNLP", "en"),
        ("NLP", "fr"),
    )
    b = _doc(tmp_path, "b", ("NLP", "en"))
    path = _glossary_json(
        tmp_path,
        [
            _entry(aliases=["nlp"], languages=["en"]),
            _entry(
                "nlp-psychology",
                long="neuro-linguistic programming",
                document_ids=["a"],
                languages=["en"],
            ),
            _entry("unused", short="XYZ", long="unrelated private glossary entry"),
        ],
    )
    before = path.read_bytes()
    glossary = _load_glossary(path)
    request = CorpusAnalysisRequest(("b", "a"), CorpusMethod.ABBREVIATIONS)
    report = analyze_corpus((a, b), request, _store(), reviewed_glossary=glossary)
    assert report == analyze_corpus(
        (b, a), request, _store(), reviewed_glossary=glossary
    )
    assert report.total_matches == 1
    assert report.results[0].key == ("NLP", "natural language processing")
    assert report.glossary_total_mentions == 4
    assert report.glossary_eligible_results == 3
    summary = {
        (row.surface, row.entry_ids): (row.count, row.document_count, row.ambiguous)
        for row in report.glossary_mentions
    }
    assert summary == {
        ("NLP", ("nlp-computing", "nlp-psychology")): (2, 1, True),
        ("NLP", ("nlp-computing",)): (1, 1, False),
        ("nlp", ("nlp-computing",)): (1, 1, False),
    }
    assert report.reviewed_glossary is not None
    assert report.reviewed_glossary.sha256 == hashlib.sha256(before).hexdigest()
    assert report.reviewed_glossary.entry_count == 3
    assert [entry.entry_id for entry in report.glossary_references] == [
        "nlp-computing",
        "nlp-psychology",
    ]
    for mention in report.glossary_mentions:
        assert mention.example.surface == mention.surface
        mention.example.verify(EvidenceLocator(_store()))
    assert path.read_bytes() == before
    with pytest.raises(ValueError, match="only to abbreviation"):
        analyze_corpus(
            (a, b), CorpusAnalysisRequest(("a",)), _store(), reviewed_glossary=glossary
        )


def test_glossary_scope_never_guesses_lowercase_or_unknown_language(
    tmp_path: Path,
) -> None:
    a = _doc(tmp_path, "a", ("nlp NLP NLP's", "en"), ("NLP", "fr"))
    glossary = _load_glossary(_glossary_json(tmp_path, [_entry(languages=["en"])]))
    report = analyze_corpus(
        (a,),
        CorpusAnalysisRequest(("a",), CorpusMethod.ABBREVIATIONS),
        _store(),
        reviewed_glossary=glossary,
    )
    assert report.total_matches == 0
    assert report.glossary_total_mentions == 1
    assert report.glossary_mentions[0].surface == "NLP"


def test_glossary_result_limit_and_min_support_are_not_sampling(tmp_path: Path) -> None:
    a = _doc(tmp_path, "a", ("NLP NLP ABC XYZ", "en"))
    glossary = _load_glossary(
        _glossary_json(
            tmp_path,
            [
                _entry(),
                _entry("abc", short="ABC", long="another phrase"),
                _entry("xyz", short="XYZ", long="another term"),
            ],
        )
    )
    request = CorpusAnalysisRequest(
        ("a",), CorpusMethod.ABBREVIATIONS, limit=1, min_support=2
    )
    report = analyze_corpus((a,), request, _store(), reviewed_glossary=glossary)
    assert report.glossary_total_mentions == 4
    assert report.glossary_eligible_results == 1
    assert len(report.glossary_mentions) == 1
    assert report.glossary_mentions[0].count == 2
    assert [ref.entry_id for ref in report.glossary_references] == ["nlp-computing"]


@pytest.mark.parametrize(
    "entries",
    [
        [_entry(), _entry()],
        [_entry(), _entry("different-id")],
        [_entry(short=" ")],
        [_entry(entry_id="bad id")],
        [_entry(long=" ")],
        [_entry(long="bad\nline")],
        [_entry(aliases=["NLP"])],
        [_entry(aliases=["nlp", "nlp"])],
        [_entry(aliases=["N\nL P"])],
        [_entry(languages=["", "en"])],
        [_entry(document_ids=["a", "a"])],
        [_entry(extra="secret-field")],
        [_entry(f"e{i}", long=f"definition {i}") for i in range(17)],
        [],
    ],
)
def test_invalid_reviewed_glossary_refused(tmp_path: Path, entries: list[dict]) -> None:
    with pytest.raises(ValueError):
        _load_glossary(_glossary_json(tmp_path, entries))


@pytest.mark.parametrize(
    "payload",
    [
        b'{"schema_version":1,"schema_version":2,"glossary_id":"x","entries":[]}',
        b'{"schema_version":true,"glossary_id":"x","entries":[]}',
        b"invalid secret",
        b"",
        b" " * (256 * 1024 + 1),
    ],
)
def test_glossary_bounded_parse_and_privacy(tmp_path: Path, payload: bytes) -> None:
    path = tmp_path / "reviewed.json"
    path.write_bytes(payload)
    with pytest.raises(ValueError) as error:
        _load_glossary(path)
    assert "secret" not in str(error.value)


def test_glossary_work_and_candidate_limits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    a = _doc(tmp_path, "a", ("NLP ABC", "en"))
    glossary = _load_glossary(
        _glossary_json(
            tmp_path, [_entry(), _entry("abc", short="ABC", long="another phrase")]
        )
    )
    request = CorpusAnalysisRequest(("a",), CorpusMethod.ABBREVIATIONS)
    with monkeypatch.context() as mx:
        mx.setattr(corpus_analysis, "_MAX_WORK", 5)
        with pytest.raises(ValueError, match="work ceiling"):
            analyze_corpus((a,), request, _store(), reviewed_glossary=glossary)
    monkeypatch.setattr(corpus_analysis, "_MAX_VOCABULARY", 1)
    with pytest.raises(ValueError, match="candidate analysis"):
        analyze_corpus((a,), request, _store(), reviewed_glossary=glossary)


@pytest.mark.parametrize(
    ("text", "language", "short", "long"),
    [
        (
            "Natural language processing abbreviated as NLP",
            "en",
            "NLP",
            "Natural language processing",
        ),
        (
            "NLP is an acronym for natural language processing",
            "en-US",
            "NLP",
            "natural language processing",
        ),
        (
            "intelligence artificielle, ou IA",
            "fr-CA",
            "IA",
            "intelligence artificielle",
        ),
        (
            "IA signifie intelligence artificielle.",
            "fr",
            "IA",
            "intelligence artificielle",
        ),
        ("AI (artificial intelligence)", None, "AI", "artificial intelligence"),
        (
            "Before. Natural language processing (NLP).",
            "en",
            "NLP",
            "Natural language processing",
        ),
        (
            "Review. National Research Council (NRC).",
            "en",
            "NRC",
            "National Research Council",
        ),
    ],
)
def test_language_specific_cues_and_alignment(
    text: str, language: str | None, short: str, long: str
) -> None:
    (item,) = tuple(abbreviation_spans(text, language=language))
    assert (item.short, item.long) == (short, long)
    assert item.start >= 0
    assert item.end <= len(text)
    span = text[item.start : item.end]
    assert short in span and long in span


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("IA signifie intelligence artificielle", "en"),
        ("NLP stands for natural language processing", None),
        ("NLP stands for natural language processing", "fr"),
        ("NLP (natural language processing cake)", "en"),
        ("unnatural_language processing (NLP)", "en"),
        ("NLP (natural language processing; unrelated)", "en"),
    ],
)
def test_unlicensed_cues_and_false_alignment_rejected(
    text: str, language: str | None
) -> None:
    assert not tuple(abbreviation_spans(text, language=language))


def test_analysis_boundary_invariants(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = _doc(tmp_path, "a", ("p" * 100 + " rent " + "s" * 100, "en"))
    report = analyze_corpus(
        (doc,), CorpusAnalysisRequest(("a",), CorpusMethod.KWIC, query="rent"), _store()
    )
    span = report.results[0].example
    assert span.left == "p" * 79 + " "
    assert span.right == " " + "s" * 79
    assert span.start == 101 and span.end == 105
    assert report.results[0].count == report.results[0].document_count == 1
    for forged in (
        replace(span, left=""),
        replace(span, right=""),
        replace(span, start=span.end, surface=""),
        replace(span, start=-1),
    ):
        with pytest.raises(EvidenceNavigationError):
            forged.verify(EvidenceLocator(_store()))
    with pytest.raises(EvidenceNavigationError, match="ambiguous"):
        analyze_corpus((doc, doc), CorpusAnalysisRequest(("a",)), _store())
    monkeypatch.setattr(corpus_analysis, "_MAX_TOKEN_CHARS", 100)
    monkeypatch.setattr(corpus_analysis, "_MAX_TOKENS", 3)
    monkeypatch.setattr(
        corpus_analysis, "_MAX_FILE_BYTES", Path(doc.canonical_path).stat().st_size
    )
    monkeypatch.setattr(
        corpus_analysis, "_MAX_TOTAL_BYTES", Path(doc.canonical_path).stat().st_size
    )
    monkeypatch.setattr(corpus_analysis, "_MAX_WORK", 6)
    assert (
        analyze_corpus((doc,), CorpusAnalysisRequest(("a",)), _store()).token_count == 3
    )


def test_request_exact_upper_and_lower_bounds() -> None:
    assert (
        len(
            CorpusAnalysisRequest(
                tuple(str(i) for i in range(100)), ngram=3, limit=1000
            ).document_ids
        )
        == 100
    )
    assert CorpusAnalysisRequest(("a",)).limit == 100
    assert CorpusAnalysisRequest(
        ("a",), CorpusMethod.KWIC, query=("x " * 9 + "x").ljust(512)
    ).query
    for kwargs in (
        {"document_ids": tuple(str(i) for i in range(101))},
        {"ngram": 0},
        {"limit": 1001},
        {"method": CorpusMethod.KWIC, "query": "x" * 513},
        {"method": CorpusMethod.KWIC, "query": "x " * 11},
    ):
        with pytest.raises(ValueError):
            CorpusAnalysisRequest(**({"document_ids": ("a",)} | kwargs))


def test_dispersion_breaks_equal_count_ties(tmp_path: Path) -> None:
    a = _doc(tmp_path, "a", ("alpha alpha zeta", "en"))
    b = _doc(tmp_path, "b", ("zeta", "en"))
    report = analyze_corpus((a, b), CorpusAnalysisRequest(("a", "b")), _store())
    assert [(row.key, row.count, row.document_count) for row in report.results] == [
        (("zeta",), 2, 2),
        (("alpha",), 2, 1),
    ]


def test_glossary_cli_integration(tmp_path: Path) -> None:
    doc = _doc(tmp_path, "a", ("NLP", "en"))
    glossary_path = _glossary_json(tmp_path, [_entry()])
    container = Mock()
    container.file_manager.return_value = _store()
    container.transcript_library.return_value.documents.return_value = (doc,)
    app = typer.Typer()
    register_library_commands(app, lambda _: container)
    runner = CliRunner()
    args = [
        "library",
        "analyze",
        "--transcript",
        "a",
        "--reviewed-glossary",
        str(glossary_path),
    ]
    result = runner.invoke(app, [*args, "--method", "abbreviations"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["glossary_mentions"][0]["entry_ids"] == ["nlp-computing"]
    assert payload["total_matches"] == 0
    invalid = runner.invoke(app, args)
    assert invalid.exit_code == 2


@pytest.mark.parametrize(
    ("text", "language", "short", "long"),
    [
        (
            "ONU significa organización de las naciones unidas.",
            "es",
            "ONU",
            "organización de las naciones unidas",
        ),
        (
            "KI steht für künstliche Intelligenz.",
            "de-DE",
            "KI",
            "künstliche Intelligenz",
        ),
        ("Ευρωπαϊκή Ένωση (ΕΕ)", "el", "ΕΕ", "Ευρωπαϊκή Ένωση"),
        (
            "Организация Объединённых Наций (ООН)",
            "ru",
            "ООН",
            "Организация Объединённых Наций",
        ),
    ],
)
def test_additional_language_rules(text, language, short, long):
    (item,) = tuple(abbreviation_spans(text, language=language))
    assert (item.short, item.long) == (short, long)
    assert text[item.start : item.end].startswith(text[:2])


def test_reviewed_literal_unicode_punctuation_and_spacing(tmp_path: Path):
    text = "🎙 R&D N.L.P. N L P nlp एआई 中文 XNLP NLP's R&DX NLP"
    doc = _doc(tmp_path, "a", (text, "en"))
    glossary = _load_glossary(
        _glossary_json(
            tmp_path,
            [
                _entry("research", short="R&D", long="Research and development"),
                _entry("nlp", aliases=["N.L.P.", "N L P", "nlp"]),
                _entry("hindi", short="एआई", long="कृत्रिम बुद्धिमत्ता"),
                _entry("chinese", short="中文", long="Chinese language"),
            ],
        )
    )
    report = analyze_corpus(
        (doc,),
        CorpusAnalysisRequest(("a",), CorpusMethod.ABBREVIATIONS),
        _store(),
        reviewed_glossary=glossary,
    )
    assert report.glossary_total_mentions == 7
    assert {row.surface for row in report.glossary_mentions} == {
        "R&D",
        "N.L.P.",
        "N L P",
        "nlp",
        "एआई",
        "中文",
        "NLP",
    }
    for mention in report.glossary_mentions:
        example = mention.example
        assert text[example.start : example.end] == mention.surface
        example.verify(EvidenceLocator(_store()))
    assert (
        next(
            row.example.start
            for row in report.glossary_mentions
            if row.surface == "R&D"
        )
        == 2
    )


def test_workspace_glossary_snapshots_and_bridge(tmp_path: Path):
    from scholion.desktop.corpus_bridge import dispatch_corpus
    from scholion.library.errors import ResearchStateError
    from scholion.library.research import ResearchNavigationService
    from scholion.library.sqlite_glossary_state import SqliteGlossaryStateStore
    from scholion.library.sqlite_research_state import SqliteResearchStateStore

    db = SqliteResearchStateStore(tmp_path / "research.sqlite3", _store())
    store = SqliteGlossaryStateStore(db.database_path)
    assert store.read().revision == 0
    doc = _doc(tmp_path, "lecture", ("🎙 R&D is discussed.", "en"))
    container = Mock()
    container.research_state_store.return_value = db
    container.transcript_library.return_value.documents.return_value = (doc,)
    container.file_manager.return_value = _store()
    locator = EvidenceLocator(_store())
    container.evidence_locator.return_value = locator
    labels = Mock()
    labels.display_labels.return_value = {}
    container.research_navigation.return_value = ResearchNavigationService(
        container.transcript_library(), locator, labels
    )

    def dispatch(method, data):
        return dispatch_corpus("workspace.corpus." + method, data, container)

    assert dispatch("documents", {"query": "lecture"})["total"] == 1
    original = Path(doc.canonical_path).read_bytes()
    entry = {"entry_id": "rd", "short": "R&D", "long": "research and development"}
    saved = dispatch("glossary.save", {"expected_revision": 0, "entries": [entry]})
    assert saved["revision"] == 1
    assert store.read().glossary.sha256 == saved["sha256"]
    assert dispatch("glossary.read", {}) == saved
    with pytest.raises(ResearchStateError, match="changed"):
        dispatch("glossary.save", {"expected_revision": 0, "entries": []})
    updated = dispatch("glossary.save", {"expected_revision": 1, "entries": []})
    assert updated["revision"] == 2
    assert store.read(1).entries[0].long == "research and development"
    assert store.read().entries == ()
    with pytest.raises(ResearchStateError, match="does not exist"):
        store.read(99)
    report = dispatch(
        "analyze",
        {
            "document_ids": ["lecture"],
            "method": "abbreviations",
            "glossary_revision": 1,
        },
    )
    assert report["glossary_revision"] == 1
    assert report["glossary_total_mentions"] == 1
    span = report["glossary_mentions"][0]["example"]
    assert "canonical_path" not in span["anchor"]
    assert "source_path" not in span["anchor"]
    params = {key: span[key] for key in ("start", "end", "surface", "left", "right")}
    params.update(
        document_id="lecture", canonical_sha256=doc.canonical_sha256, segment_id="s0"
    )
    opened = dispatch("open", params)
    assert opened["exact_span"] == {
        "segment_id": "s0",
        "before": "🎙 ",
        "surface": "R&D",
        "after": " is discussed.",
    }
    with pytest.raises(EvidenceNavigationError):
        dispatch("open", {**params, "start": 1})
    with pytest.raises(EvidenceNavigationError):
        dispatch("open", {**params, "canonical_sha256": "0" * 64})
    assert Path(doc.canonical_path).read_bytes() == original

    # Workspace-revision CLI reproduces the same retained definition without JSON authoring.
    app = typer.Typer()
    register_library_commands(app, lambda _: container)
    cli = CliRunner().invoke(
        app,
        [
            "library",
            "analyze",
            "--transcript",
            "lecture",
            "--method",
            "abbreviations",
            "--workspace-glossary-revision",
            "1",
        ],
    )
    assert cli.exit_code == 0, cli.output
    output = json.loads(cli.stdout)
    assert output["reviewed_glossary"]["sha256"] == saved["sha256"]
    assert output["glossary_revision"] == 1


def test_glossary_extension_preserves_history_and_refuses_unknown_schema(
    tmp_path: Path,
):
    import sqlite3
    from contextlib import closing

    from scholion.library.corpus_glossary import ReviewedGlossaryEntry
    from scholion.library.errors import ResearchStateError
    from scholion.library.sqlite_glossary_state import SqliteGlossaryStateStore
    from scholion.library.sqlite_research_state import SqliteResearchStateStore

    primary = SqliteResearchStateStore(tmp_path / "research.sqlite3", _store())
    store = SqliteGlossaryStateStore(primary.database_path)
    entry = ReviewedGlossaryEntry("a", "R&D", "research and development")
    revision = store.save(0, (entry,))
    assert store.save(1, (entry,)) == revision
    with pytest.raises(ResearchStateError, match="duplicate"):
        store.save(1, (entry, entry))
    assert store.read() == revision

    # Core SQLite backup retains all authority, including the optional extension.
    backup = tmp_path / "research-copy.sqlite3"
    with (
        closing(sqlite3.connect(primary.database_path)) as src,
        closing(sqlite3.connect(backup)) as dst,
    ):
        src.backup(dst)
    assert SqliteGlossaryStateStore(backup).read(1) == revision
    with closing(sqlite3.connect(backup)) as connection:
        connection.execute("UPDATE glossary_metadata SET schema_version=2")
        connection.commit()
    with pytest.raises(ResearchStateError, match="Unsupported glossary schema"):
        SqliteGlossaryStateStore(backup).read()
    with closing(sqlite3.connect(backup)) as connection:
        connection.execute("DROP TABLE glossary_metadata")
        connection.commit()
    with pytest.raises(ResearchStateError, match="incomplete"):
        SqliteGlossaryStateStore(backup).read()


@pytest.mark.parametrize(
    "sql,parameters",
    [
        ("DELETE FROM glossary_revisions WHERE revision=1", ()),
        ("UPDATE glossary_revisions SET payload=? WHERE revision=1", (b"",)),
        ("UPDATE glossary_revisions SET payload=? WHERE revision=1", (b"\xff",)),
        ("UPDATE glossary_revisions SET payload=? WHERE revision=1", (b"{} ",)),
        (
            "UPDATE glossary_revisions SET payload=zeroblob(?) WHERE revision=1",
            (96 * 1024 + 1,),
        ),
        (
            "UPDATE glossary_revisions SET payload=CAST(payload AS TEXT) WHERE revision=1",
            (),
        ),
        ("UPDATE glossary_revisions SET schema_version=2 WHERE revision=1", ()),
    ],
)
def test_glossary_history_validates_every_retained_revision(
    tmp_path: Path, sql: str, parameters: tuple
) -> None:
    import sqlite3
    from contextlib import closing

    from scholion.library.corpus_glossary import ReviewedGlossaryEntry
    from scholion.library.errors import ResearchStateError
    from scholion.library.sqlite_glossary_state import (
        SqliteGlossaryStateStore,
        validate_glossary_history,
    )
    from scholion.library.sqlite_research_state import SqliteResearchStateStore

    primary = SqliteResearchStateStore(tmp_path / "research.sqlite3", _store())
    store = SqliteGlossaryStateStore(primary.database_path)
    store.read()
    with closing(sqlite3.connect(primary.database_path)) as connection:
        validate_glossary_history(connection)
    one = store.save(
        0, (ReviewedGlossaryEntry("a", "R&D", "research and development"),)
    )
    two = store.save(1, ())
    assert one.revision == 1
    assert two.revision == 2 and two.entries == () and two.glossary is None
    with closing(sqlite3.connect(primary.database_path)) as connection:
        validate_glossary_history(connection)
        connection.execute("PRAGMA ignore_check_constraints=ON")
        connection.execute(sql, parameters)
        connection.commit()
        with pytest.raises(ResearchStateError):
            validate_glossary_history(connection)
    with pytest.raises(ResearchStateError):
        store.read(1)
    assert store.read() == two


@pytest.mark.parametrize("mutation", ["other-id", "extra-space", "empty-other-id"])
def test_glossary_rejects_noncanonical_snapshots(tmp_path: Path, mutation: str) -> None:
    import sqlite3
    from contextlib import closing

    from scholion.library.corpus_glossary import ReviewedGlossaryEntry
    from scholion.library.errors import ResearchStateError
    from scholion.library.sqlite_glossary_state import SqliteGlossaryStateStore
    from scholion.library.sqlite_research_state import SqliteResearchStateStore

    db = SqliteResearchStateStore(tmp_path / "research.sqlite3", _store())
    store = SqliteGlossaryStateStore(db.database_path)
    store.save(0, (ReviewedGlossaryEntry("a", "AI", "artificial intelligence"),))
    with closing(sqlite3.connect(db.database_path)) as connection:
        original = connection.execute(
            "SELECT payload FROM glossary_revisions"
        ).fetchone()[0]
        if mutation == "extra-space":
            modified = original + b" "
        else:
            value = json.loads(original)
            value["glossary_id"] = "other"
            if mutation == "empty-other-id":
                value["entries"] = []
            modified = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
        connection.execute("UPDATE glossary_revisions SET payload=?", (modified,))
        connection.commit()
    with pytest.raises(ResearchStateError, match="Saved glossary is invalid"):
        store.read()


def test_glossary_save_has_bounded_payload_and_rejects_invalid_unicode(
    tmp_path: Path,
) -> None:
    from scholion.library.corpus_glossary import ReviewedGlossaryEntry
    from scholion.library.errors import ResearchStateError
    from scholion.library.sqlite_glossary_state import SqliteGlossaryStateStore, _encode
    from scholion.library.sqlite_research_state import SqliteResearchStateStore

    db = SqliteResearchStateStore(tmp_path / "research.sqlite3", _store())
    store = SqliteGlossaryStateStore(db.database_path)
    with pytest.raises(ResearchStateError, match="invalid Unicode"):
        store.save(0, (ReviewedGlossaryEntry("a", "AI", "valid \ud800"),))
    entries = tuple(
        ReviewedGlossaryEntry(f"id{i}", f"A{i}", "a" * 100) for i in range(400)
    )
    # Precisely fill the serialized byte allowance with valid, distinct entries.
    remaining = 96 * 1024 - len(_encode(entries))
    assert remaining >= 0
    adjusted = []
    for entry in entries:
        added = min(remaining, 60)
        adjusted.append(replace(entry, long=entry.long + "a" * added))
        remaining -= added
    exact = tuple(adjusted)
    assert remaining == 0 and len(_encode(exact)) == 96 * 1024
    saved = store.save(0, exact)
    assert store.read() == saved
    longer = (*exact[:-1], replace(exact[-1], long=exact[-1].long + "a"))
    with pytest.raises(ResearchStateError, match="96 KiB"):
        store.save(1, longer)
    assert store.read() == saved


def test_glossary_snapshot_format_is_exact_and_stable(tmp_path: Path) -> None:
    import sqlite3
    from contextlib import closing

    from scholion.library.corpus_glossary import ReviewedGlossaryEntry
    from scholion.library.sqlite_glossary_state import SqliteGlossaryStateStore
    from scholion.library.sqlite_research_state import SqliteResearchStateStore

    db = SqliteResearchStateStore(tmp_path / "research.sqlite3", _store())
    store = SqliteGlossaryStateStore(db.database_path)
    entry = ReviewedGlossaryEntry(
        "fr", "IA", "intelligence artificielle", ("I.A.",), ("fr",), ("doc-é",)
    )
    expected = (
        '{"entries":[{"aliases":["I.A."],"document_ids":["doc-é"],"entry_id":"fr",'
        '"languages":["fr"],"long":"intelligence artificielle","short":"IA"}],'
        '"glossary_id":"workspace-glossary","schema_version":1}'
    ).encode()
    saved = store.save(0, (entry,))
    assert saved.glossary is not None
    assert saved.glossary.sha256 == hashlib.sha256(expected).hexdigest()
    assert store.save(1, (entry,)) == saved
    empty = store.save(1, ())
    assert empty.revision == 2 and empty.glossary is None
    with closing(sqlite3.connect(db.database_path)) as connection:
        assert connection.execute(
            "SELECT revision, schema_version, payload FROM glossary_revisions ORDER BY revision"
        ).fetchall() == [
            (1, 1, expected),
            (
                2,
                1,
                b'{"entries":[],"glossary_id":"workspace-glossary","schema_version":1}',
            ),
        ]


@pytest.mark.parametrize("version", [None, 2])
def test_glossary_requires_supported_core_metadata(
    tmp_path: Path, version: int | None
) -> None:
    import sqlite3
    from contextlib import closing

    from scholion.library.errors import ResearchStateError
    from scholion.library.sqlite_glossary_state import SqliteGlossaryStateStore

    path = tmp_path / "invalid.sqlite3"
    with closing(sqlite3.connect(path)) as connection:
        connection.execute(
            "CREATE TABLE metadata (singleton INTEGER, schema_version INTEGER)"
        )
        if version is not None:
            connection.execute("INSERT INTO metadata VALUES (1, ?)", (version,))
        connection.commit()
    with pytest.raises(ResearchStateError, match="requires supported research state"):
        SqliteGlossaryStateStore(path).read()
    with closing(sqlite3.connect(path)) as connection:
        assert connection.execute(
            "SELECT name FROM sqlite_schema WHERE type='table'"
        ).fetchall() == [("metadata",)]
