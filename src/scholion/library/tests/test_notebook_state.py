import hashlib
import json
import sqlite3
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from unittest.mock import Mock

import pytest

from scholion.core.errors import StorageNotFoundError
from scholion.interfaces.local_file_manager import LocalFileManager
from scholion.library.errors import ResearchStateError
from scholion.library.evidence import EvidenceAnchor, EvidenceLocator
from scholion.library.index import IndexedDocument
from scholion.library.notebook_contracts import NotebookReference, validate_revision
from scholion.library.notebook_presentation import notebook_dict
from scholion.library.notebook_service import NotebookService
from scholion.library.sqlite_notebook_state import SqliteNotebookStateStore
from scholion.library.sqlite_research_anchor_state import SqliteResearchAnchorStateStore
from scholion.library.sqlite_research_state import SqliteResearchStateStore


def _anchor(
    tmp_path: Path, name: str = "original", text: str = "Original testimony."
) -> EvidenceAnchor:
    path = tmp_path / f"{name}.json"
    payload = json.dumps(
        {
            "schema_version": 1,
            "job_id": "job-1",
            "source": {"sha256": "a" * 64},
            "segments": [
                {
                    "segment_id": "s1",
                    "start_seconds": 1.0,
                    "end_seconds": 2.0,
                    "text": text,
                }
            ],
        }
    ).encode()
    path.write_bytes(payload)
    return EvidenceAnchor(
        "job-1",
        "a" * 64,
        hashlib.sha256(payload).hexdigest(),
        str(path),
        str(tmp_path / "private.wav"),
        ("s1",),
        1.1,
        1.9,
    )


def _core(tmp_path: Path) -> SqliteResearchStateStore:
    return SqliteResearchStateStore(tmp_path / "research.sqlite3", LocalFileManager())  # type: ignore[arg-type]


def _service(state: SqliteResearchStateStore, anchor: EvidenceAnchor):
    library = Mock()
    library.documents.return_value = (
        IndexedDocument(
            document_id=anchor.document_id,
            source_sha256=anchor.source_sha256,
            canonical_sha256=anchor.canonical_sha256,
            detected_language="en",
            canonical_path=anchor.canonical_path,
            source_path=anchor.source_path,
            segment_count=1,
        ),
    )
    store = SqliteNotebookStateStore(state.database_path)
    service = NotebookService(
        store, state, EvidenceLocator(LocalFileManager()), library
    )  # type: ignore[arg-type]
    return service, store, library


def test_migrate_existing_database_and_reopen_immutable_revisions(
    tmp_path: Path,
) -> None:
    core = _core(tmp_path)
    anchor = _anchor(tmp_path)
    old_note = core.create_note(
        anchor, "Existing note", tags=("field",), collections=("study",)
    )
    sequence = core.current_sequence()
    service, store, _ = _service(core, anchor)
    first = service.create("Journal")
    second = service.save(first.notebook_id, 1, "Journal 2", "Fieldwork — नमस्ते")
    third = service.insert_note_reference(
        second.notebook_id, 2, old_note.note_id, old_note.updated_at
    )
    reopened = SqliteNotebookStateStore(core.database_path)
    assert reopened.read(first.notebook_id) == third
    assert reopened.read(first.notebook_id, 1) == first
    assert reopened.read(first.notebook_id, 2) == second
    assert [item.revision for item in service.history(first.notebook_id)] == [3, 2, 1]
    assert service.history(first.notebook_id, limit=1)[0].revision == 3
    assert store.list()[0].title == "Journal 2"
    assert third.references[0].segment_text == "Original testimony."
    assert core.note(old_note.note_id) == old_note
    assert core.current_sequence() == sequence
    with pytest.raises(FrozenInstanceError):
        third.title = "mutated"  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        third.references[0].segment_text = "mutated"  # type: ignore[misc]


def test_stored_reference_survives_reanchor_and_revision_save(tmp_path: Path) -> None:
    core = _core(tmp_path)
    old = _anchor(tmp_path)
    new = _anchor(tmp_path, "new", "Reprocessed testimony.")
    note = core.create_note(old, "Observation")
    service, _, library = _service(core, old)
    created = service.create("Journal")
    cited = service.insert_note_reference(
        created.notebook_id, 1, note.note_id, note.updated_at
    )
    ref = cited.references[0]
    assert (
        service.open_reference(cited.notebook_id, ref.reference_id).status
        == "current_verified"
    )
    SqliteResearchAnchorStateStore(core.database_path).reanchor_note(
        note.note_id, new, expected_updated_at=note.updated_at
    )
    library.documents.return_value = (
        replace(
            library.documents.return_value[0], canonical_sha256=new.canonical_sha256
        ),
    )
    final = service.save(cited.notebook_id, 2, "Journal", "Revised thought")
    assert final.references == cited.references
    assert (
        service.open_reference(final.notebook_id, ref.reference_id).status
        == "historical_verified"
    )
    exported = service.export_text(final.notebook_id)
    assert (
        "Original testimony." in exported and "Reprocessed testimony." not in exported
    )
    assert old.canonical_sha256 in exported and new.canonical_sha256 not in exported
    assert str(tmp_path) not in exported and str(tmp_path) not in json.dumps(
        notebook_dict(final)
    )
    with pytest.raises(ResearchStateError, match="this revision"):
        service.open_reference(final.notebook_id, ref.reference_id, revision=1)
    Path(old.canonical_path).write_text("tampered")
    assert (
        service.open_reference(final.notebook_id, ref.reference_id).status
        == "unavailable_or_invalid"
    )
    assert "unavailable_or_invalid" in service.export_text(final.notebook_id)
    Path(old.canonical_path).unlink()
    assert (
        service.open_reference(final.notebook_id, ref.reference_id).status
        == "unavailable_or_invalid"
    )
    assert service.read(final.notebook_id) == final


def test_stale_write_missing_note_and_invalid_anchor_have_no_side_effect(
    tmp_path: Path,
) -> None:
    state = _core(tmp_path)
    anchor = _anchor(tmp_path)
    note = state.create_note(anchor, "Note")
    service, store, _ = _service(state, anchor)
    first = store.create("Journal")
    updated = store.save(first.notebook_id, 1, "Updated", "Text")
    with pytest.raises(ResearchStateError, match="changed"):
        store.save(first.notebook_id, 1, "Lost update", "")
    with pytest.raises(ResearchStateError, match="changed"):
        service.insert_note_reference(
            first.notebook_id, 1, note.note_id, note.updated_at
        )
    with pytest.raises(ResearchStateError, match="note changed"):
        service.insert_note_reference(first.notebook_id, 2, note.note_id, "stale")
    with pytest.raises(ResearchStateError, match="note does not exist"):
        service.insert_note_reference(first.notebook_id, 2, "missing", note.updated_at)
    Path(anchor.canonical_path).unlink()
    with pytest.raises(StorageNotFoundError):
        service.insert_note_reference(
            first.notebook_id, 2, note.note_id, note.updated_at
        )
    assert store.read(first.notebook_id) == updated
    assert len(store.history(first.notebook_id)) == 2


def test_duplicate_reference_rolls_back_revision_and_other_notebook_is_separate(
    tmp_path: Path,
) -> None:
    state = _core(tmp_path)
    anchor = _anchor(tmp_path)
    _, store, _ = _service(state, anchor)
    one = store.create("one")
    two = store.create("two")
    ref = NotebookReference("ref", anchor, "Original testimony.")
    version = store.append_reference(one.notebook_id, 1, ref)
    with pytest.raises(ResearchStateError, match="database operation failed"):
        store.append_reference(one.notebook_id, 2, ref)
    assert store.read(one.notebook_id) == version
    assert store.read(two.notebook_id) == two
    assert len(store.history(one.notebook_id)) == 2
    with pytest.raises(ResearchStateError, match="does not exist"):
        store.history("nonexistent")
    with pytest.raises(ResearchStateError, match="does not exist"):
        store.read(one.notebook_id, 3)


@pytest.mark.parametrize("table", ["notebook_metadata", "notebook_references"])
def test_incomplete_extension_not_recreated(tmp_path: Path, table: str) -> None:
    state = _core(tmp_path)
    store = SqliteNotebookStateStore(state.database_path)
    notebook = store.create("Journal")
    with sqlite3.connect(state.database_path) as db:
        # Test-only destructive SQL on the synthetic fixture.
        db.execute(
            "DROP TABLE notebook_metadata"
            if table == "notebook_metadata"
            else "DROP TABLE notebook_references"
        )
    with pytest.raises(ResearchStateError, match="incomplete"):
        SqliteNotebookStateStore(state.database_path)
    with sqlite3.connect(state.database_path) as db:
        assert db.execute(
            "SELECT title FROM notebook_revisions WHERE notebook_id = ?",
            (notebook.notebook_id,),
        ).fetchone() == ("Journal",)


def test_future_schema_refused_without_mutating_existing_state(tmp_path: Path) -> None:
    state = _core(tmp_path)
    store = SqliteNotebookStateStore(state.database_path)
    created = store.create("Journal")
    with sqlite3.connect(state.database_path) as db:
        db.execute("UPDATE notebook_metadata SET schema_version = 2")
    with pytest.raises(ResearchStateError, match="unsupported"):
        SqliteNotebookStateStore(state.database_path)
    with sqlite3.connect(state.database_path) as db:
        assert db.execute(
            "SELECT schema_version FROM notebook_metadata"
        ).fetchone() == (2,)
        assert db.execute(
            "SELECT title FROM notebook_revisions WHERE notebook_id = ?",
            (created.notebook_id,),
        ).fetchone() == ("Journal",)


@pytest.mark.parametrize("value", [0, -1, True, 2**63 - 1, 1.5])
def test_revision_validation(value) -> None:
    with pytest.raises(ValueError, match="positive"):
        validate_revision(value)


def test_boundary_validation_and_snapshot_tampering(tmp_path: Path) -> None:
    state = _core(tmp_path)
    anchor = _anchor(tmp_path)
    service, store, _ = _service(state, anchor)
    with pytest.raises(ValueError):
        store.create(" ")
    with pytest.raises(ValueError):
        store.create("A" * 201)
    with pytest.raises(ValueError):
        store.create("ok", "A" * 16_001)
    with pytest.raises(ValueError):
        store.list(limit=201)
    with pytest.raises(ValueError):
        store.read(" ")
    with pytest.raises(ValueError):
        NotebookReference("ref", replace(anchor, start_seconds=float("nan")), "quote")
    with pytest.raises(ValueError):
        NotebookReference("ref", anchor, " ")
    first = store.create("A" * 200, "A" * 16_000)
    ref = NotebookReference("ref", anchor, "Fabricated stored text")
    saved = store.append_reference(first.notebook_id, 1, ref)
    assert (
        service.open_reference(saved.notebook_id, "ref").status
        == "unavailable_or_invalid"
    )


def test_two_writers_cannot_overwrite_same_revision(tmp_path: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    state = _core(tmp_path)
    store = SqliteNotebookStateStore(state.database_path)
    initial = store.create("Journal")
    barrier = Barrier(2)

    def write(text: str) -> str:
        alternative = SqliteNotebookStateStore(state.database_path)
        barrier.wait(timeout=5)
        try:
            return alternative.save(initial.notebook_id, 1, "Journal", text).body
        except ResearchStateError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(write, ("one", "two")))
    assert results.count("conflict") == 1
    assert store.read(initial.notebook_id).body in {"one", "two"}
    assert len(store.history(initial.notebook_id)) == 2


def test_adapter_round_trip_and_strict_protocol(tmp_path: Path) -> None:
    from pydantic import ValidationError

    from scholion.desktop.bridge import DesktopServices, handle_request
    from scholion.desktop.notebook_bridge import dispatch_notebook

    core = _core(tmp_path)
    anchor = _anchor(tmp_path)
    note = core.create_note(anchor, "Research note")
    service, _, _ = _service(core, anchor)
    services = DesktopServices(Mock(), Mock(), Mock(), Mock(), lambda: service)

    def request(method: str, params: dict) -> dict:
        response = handle_request(
            {
                "protocol_version": 1,
                "request_id": "notebook",
                "method": f"workspace.research.notebook.{method}",
                "params": params,
            },
            services,
        )
        assert response["ok"], response
        return response["result"]

    catalog = request("templates", {})
    assert len(catalog) == 6
    assert catalog[0]["template_id"] == "field-diary"
    assert "# Observations" in catalog[0]["body"]
    assert request("list", {}) == []
    with pytest.raises(ValidationError):
        dispatch_notebook(
            "workspace.research.notebook.templates", {"path": "/private"}, service
        )
    created = request("create", {"title": "Journal", "body": "Observation"})
    identifier = created["notebook_id"]
    identity = {"notebook_id": identifier}
    assert request("list", {})[0]["revision"] == 1
    assert request("read", identity) == created
    saved = request(
        "save",
        {**identity, "expected_revision": 1, "title": "Journal", "body": "Revised"},
    )
    assert saved["revision"] == 2
    cited = request(
        "cite",
        {
            **identity,
            "expected_revision": 2,
            "note_id": note.note_id,
            "expected_note_updated_at": note.updated_at,
        },
    )
    ref = cited["references"][0]
    assert ref["segment_text"] == "Original testimony."
    assert (
        request("verify", {**identity, "reference_id": ref["reference_id"]})["status"]
        == "current_verified"
    )
    assert "Original testimony." in request("export", identity)["text"]
    assert [item["revision"] for item in request("history", identity)] == [3, 2, 1]
    assert request("read", {**identity, "revision": 1}) == created
    assert str(tmp_path) not in json.dumps(cited)
    for params in (
        {**identity, "revision": True},
        {**identity, "revision": "1"},
        {**identity, "source_path": "/private"},
        {**identity, "revision": 0},
    ):
        with pytest.raises(ValidationError):
            dispatch_notebook("workspace.research.notebook.read", params, service)
    with pytest.raises(ValueError, match="Unsupported"):
        dispatch_notebook("workspace.research.notebook.delete", identity, service)


def test_cli_round_trip(tmp_path: Path) -> None:
    import typer
    from typer.testing import CliRunner

    from scholion.cli_library import register_library_commands

    state = _core(tmp_path)
    anchor = _anchor(tmp_path)
    note = state.create_note(anchor, "Note")
    service, _, _ = _service(state, anchor)
    container = Mock()
    container.notebook_service.return_value = service
    app = typer.Typer()
    register_library_commands(app, lambda context: container)
    runner = CliRunner()

    def run(*args: str) -> str:
        result = runner.invoke(app, ["library", "notebooks", *args])
        assert result.exit_code == 0, (result.output, result.exception)
        return result.stdout

    catalog = json.loads(run("templates"))
    assert len(catalog) == 6
    assert json.loads(run("list")) == []
    for args in (
        ("create", "Invalid", "--template", "../field-diary"),
        ("create", "Invalid", "--template", "field-diary", "--body", "my text"),
    ):
        invalid = runner.invoke(app, ["library", "notebooks", *args])
        assert invalid.exit_code != 0
    assert json.loads(run("list")) == []
    created = json.loads(run("create", "Journal", "--template", "field-diary"))
    assert created["body"] == catalog[0]["body"]
    assert created["references"] == []
    assert "template_id" not in created
    identifier = created["notebook_id"]
    assert json.loads(run("list"))[0]["notebook_id"] == identifier
    assert json.loads(run("read", identifier)) == created
    assert json.loads(run("history", identifier))[0]["revision"] == 1
    revised = json.loads(
        run(
            "save",
            identifier,
            "--expected-revision",
            "1",
            "--title",
            "Revised",
            "--body",
            "New",
        )
    )
    assert revised["revision"] == 2
    assert json.loads(run("read", identifier, "--revision", "1")) == created
    cited = json.loads(
        run(
            "cite-note",
            identifier,
            note.note_id,
            "--expected-revision",
            "2",
            "--expected-note-updated-at",
            note.updated_at,
        )
    )
    assert cited["revision"] == 3
    reference = cited["references"][0]
    assert (
        json.loads(run("verify-reference", identifier, reference["reference_id"]))[
            "status"
        ]
        == "current_verified"
    )
    assert "Original testimony." in run("export-text", identifier)
    assert (
        runner.invoke(app, ["library", "notebooks", "read", "missing"]).exit_code == 2
    )
    assert runner.invoke(app, ["library", "notebooks", "create", " "]).exit_code != 0


@pytest.mark.parametrize("core_state", ["missing", "future"])
def test_core_schema_must_exist_and_be_supported(
    tmp_path: Path, core_state: str
) -> None:
    state = _core(tmp_path)
    with sqlite3.connect(state.database_path) as db:
        db.execute(
            "DELETE FROM metadata"
            if core_state == "missing"
            else "UPDATE metadata SET schema_version = 2"
        )
    with pytest.raises(ResearchStateError, match="supported research state"):
        SqliteNotebookStateStore(state.database_path)
    with sqlite3.connect(state.database_path) as db:
        assert not db.execute(
            "SELECT name FROM sqlite_master WHERE name LIKE 'notebook_%'"
        ).fetchall()


def test_exact_contract_bounds_and_frozen_summary(tmp_path: Path) -> None:
    from scholion.library.notebook_contracts import (
        NotebookRevision,
        NotebookSummary,
        validate_identifier,
        validate_limit,
    )

    anchor = _anchor(tmp_path)
    validate_identifier("x" * 200)
    validate_limit(200)
    validate_limit(1)
    validate_revision(2**63 - 2)
    for value in ("", "x" * 201):
        with pytest.raises(ValueError):
            NotebookReference(value, anchor, "text")
    for value in (0, -1, True, 201):
        with pytest.raises(ValueError):
            validate_limit(value)
    with pytest.raises(ValueError):
        NotebookReference("ref", anchor, "x" * 50_001)
    ref = NotebookReference("ref", anchor, "x" * 50_000)
    for identifier, revision, title in (("", 1, "t"), ("id", 0, "t"), ("id", 1, "")):
        with pytest.raises(ValueError):
            NotebookRevision(identifier, revision, title, "", "now")
    assert (
        len(NotebookRevision("id", 1, "t", "", "now", (ref,) * 100).references) == 100
    )
    with pytest.raises(ValueError):
        NotebookRevision("id", 1, "t", "", "now", (ref,) * 101)
    summary = NotebookSummary("id", 1, "t", "now")
    with pytest.raises(FrozenInstanceError):
        summary.title = "changed"  # type: ignore[misc]
    assert not hasattr(summary, "__dict__")
    assert not hasattr(ref, "__dict__")


def test_store_reference_limit_and_connection_durability(
    tmp_path: Path, monkeypatch
) -> None:
    from scholion.library import sqlite_notebook_state

    state = _core(tmp_path)
    _, store, _ = _service(state, _anchor(tmp_path))
    with store._connection() as db:
        assert db.execute("PRAGMA foreign_keys").fetchone() == (1,)
        assert db.execute("PRAGMA synchronous").fetchone() == (2,)
        assert db.execute("PRAGMA busy_timeout").fetchone() == (5000,)
    first = store.create("Journal")
    monkeypatch.setattr(sqlite_notebook_state, "MAX_REFERENCES", 1)
    anchor = _anchor(tmp_path)
    cited = store.append_reference(
        first.notebook_id, 1, NotebookReference("one", anchor, "text")
    )
    with pytest.raises(ResearchStateError, match="reference limit"):
        store.append_reference(
            first.notebook_id, 2, NotebookReference("two", anchor, "text")
        )
    assert store.read(first.notebook_id) == cited
    assert len(store.history(first.notebook_id)) == 2
    for operation in (
        lambda: store.save("", 2, "title", ""),
        lambda: store.save(first.notebook_id, True, "title", ""),
        lambda: store.save(first.notebook_id, 2, "", ""),
        lambda: store.history("", limit=1),
        lambda: store.history(first.notebook_id, limit=0),
        lambda: store.read(first.notebook_id, True),
        lambda: store.append_reference("", 2, NotebookReference("two", anchor, "text")),
        lambda: store.append_reference(
            first.notebook_id, True, NotebookReference("two", anchor, "text")
        ),
    ):
        with pytest.raises(ValueError):
            operation()
    assert store.read(first.notebook_id) == cited


def test_desktop_response_wire_shape_and_params(tmp_path: Path) -> None:
    from pydantic import ValidationError

    from scholion.desktop.notebook_bridge import (
        _Cite,
        _Create,
        _History,
        _List,
        _Read,
        _Save,
        _Verify,
    )
    from scholion.library.notebook_presentation import reference_dict

    identity = "x" * 200
    maximum = 2**53 - 1
    for model, good, bad in (
        (_List, {"limit": 1}, {"limit": 0}),
        (_List, {"limit": 200}, {"limit": 201}),
        (_Create, {"title": "t"}, {"title": ""}),
        (
            _Create,
            {"title": "x" * 200, "body": "x" * 16_000},
            {"title": "t", "body": "x" * 16_001},
        ),
        (
            _Read,
            {"notebook_id": identity, "revision": maximum},
            {"notebook_id": identity, "revision": maximum + 1},
        ),
        (_History, {"notebook_id": "x"}, {"notebook_id": ""}),
        (
            _Save,
            {"notebook_id": "x", "expected_revision": maximum, "title": "t"},
            {"notebook_id": "x", "expected_revision": maximum + 1, "title": "t"},
        ),
        (
            _Cite,
            {
                "notebook_id": "x",
                "expected_revision": 1,
                "note_id": "n",
                "expected_note_updated_at": "t",
            },
            {
                "notebook_id": "x",
                "expected_revision": 0,
                "note_id": "n",
                "expected_note_updated_at": "t",
            },
        ),
        (
            _Verify,
            {"notebook_id": "x", "reference_id": "r"},
            {"notebook_id": "x", "reference_id": ""},
        ),
    ):
        model.model_validate(good)
        with pytest.raises(ValidationError):
            model.model_validate(bad)
    anchor = _anchor(tmp_path)
    result = reference_dict(NotebookReference("ref", anchor, "text"))
    assert result == {
        "reference_id": "ref",
        "document_id": anchor.document_id,
        "canonical_sha256": anchor.canonical_sha256,
        "source_sha256": anchor.source_sha256,
        "segment_ids": ["s1"],
        "start_seconds": 1.1,
        "end_seconds": 1.9,
        "segment_text": "text",
    }
    assert type(result["segment_ids"]) is list


def test_builtin_templates_are_plain_text_and_independent_copies() -> None:
    from scholion.library.notebook_contracts import MAX_BODY
    from scholion.library.notebook_templates import template_body, template_catalog

    catalog = template_catalog()
    assert {item["template_id"] for item in catalog} == {
        "field-diary",
        "reflexive-journal",
        "method-memo",
        "lecture-notes",
        "literature-notes",
        "essay-outline",
    }
    for item in catalog:
        assert item["description"] and item["title"]
        assert 0 < len(item["body"]) <= MAX_BODY
        assert template_body(item["template_id"]) == item["body"]
    catalog[0]["body"] = "changed client copy"
    assert template_catalog()[0]["body"] != catalog[0]["body"]
    with pytest.raises(ValueError, match="Unknown notebook template"):
        template_body("")
