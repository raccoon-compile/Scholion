import hashlib
import json
import sqlite3
import stat
from contextlib import closing
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pytest
from typer.testing import CliRunner

from scholion.app.app_container import AppContainer
from scholion.cli import app
from scholion.core.config import AppConfig
from scholion.library.corpus_glossary import ReviewedGlossaryEntry
from scholion.library.evidence import EvidenceAnchor
from scholion.library.index import SearchQuery
from scholion.library.portable_project import (
    PortableProjectError,
    PortableProjectService,
)
from scholion.library.sqlite_glossary_state import SqliteGlossaryStateStore
from scholion.library.sqlite_research_anchor_state import SqliteResearchAnchorStateStore
from scholion.library.workspace_metadata import SavedSearchIntent
from scholion.workspace.portable_layout import project_paths

RUNNER = CliRunner()


def _container(root: Path) -> AppContainer:
    paths = project_paths(root)
    container = AppContainer()
    container.config.override(
        AppConfig(
            STATE_DIR=paths.state_dir,
            CACHE_DIR=paths.cache_dir,
            MODEL_DIR=paths.model_dir,
            OUTPUT_DIR=paths.output_dir,
        )
    )
    paths.output_dir.mkdir(parents=True, exist_ok=True)
    return container


def _canonical(path: Path, recording: Path, text: str) -> EvidenceAnchor:
    source = recording.read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    raw = json.dumps(
        {
            "schema_version": 1,
            "job_id": "job-a",
            "detected_language": "en",
            "source": {
                "sha256": digest,
                "size_bytes": len(source),
                "modified_ns": recording.stat().st_mtime_ns,
            },
            "segments": [
                {
                    "segment_id": "s1",
                    "start_seconds": 1.0,
                    "end_seconds": 2.0,
                    "text": text,
                    "speaker_ref": "speaker-1",
                }
            ],
        }
    ).encode()
    path.write_bytes(raw)
    return EvidenceAnchor(
        "job-a",
        digest,
        hashlib.sha256(raw).hexdigest(),
        str(path),
        str(recording),
        ("s1",),
        1.1,
        1.9,
    )


def _run(*args: str) -> dict:
    result = RUNNER.invoke(app, list(args))
    assert result.exit_code == 0, (result.output, result.exception)
    return json.loads(result.stdout)


def test_mixed_generation_roundtrip(tmp_path: Path) -> None:
    root = tmp_path / "original"
    container = _container(root)
    paths = container.workspace_paths()
    recording = tmp_path / "recording.wav"
    recording.write_bytes(b"source evidence")
    old_path = paths.output_dir / "previous.json"
    old = _canonical(old_path, recording, "Original testimony.")
    library = container.transcript_library()
    library.rebuild()
    state = container.research_state_store()
    note = state.create_note(
        old, "Observation", tags=("field",), collections=("study",)
    )
    labels = container.speaker_label_store()
    old_label = labels.set_label(
        library.documents()[0], speaker_ref="speaker-1", label="Witness"
    )
    notebooks = container.notebook_service()
    notebook = notebooks.create("Journal")
    cited = notebooks.insert_note_reference(
        notebook.notebook_id, 1, note.note_id, note.updated_at
    )
    history_path = tmp_path / "historical.json"
    old_path.rename(history_path)
    # The original anchor path must still resolve until reanchoring is complete.
    old_path.write_bytes(history_path.read_bytes())
    anchor_state = SqliteResearchAnchorStateStore(state.database_path)
    current_path = paths.output_dir / "current.json"
    current = _canonical(current_path, recording, "Reprocessed testimony.")
    anchor_state.reanchor_note(
        note.note_id, current, expected_updated_at=note.updated_at
    )
    saved_notebook = notebooks.save(notebook.notebook_id, 2, "Journal", "New thought")
    old_path.unlink()
    library.rebuild()
    search = container.workspace_metadata_store().create_saved_search(
        "Testimony", SavedSearchIntent(SearchQuery("testimony"), tags=("field",))
    )
    paths.cache_dir.mkdir(parents=True, exist_ok=True)
    (paths.cache_dir / "derived.bin").write_bytes(b"must be excluded")
    (paths.output_dir / "view.srt").write_text("derived")
    archive = tmp_path / "backup.zip"
    backup = _run(
        "--project",
        str(root),
        "project",
        "backup",
        str(archive),
        "--historical",
        str(history_path),
        "--media",
        str(recording),
    )
    verified = _run("--project", str(root), "project", "verify", str(archive))
    assert backup == verified
    assert verified["current_documents"] == verified["historical_generations"] == 1
    assert verified["included_sources"] == [old.source_sha256]
    assert verified["missing_sources"] == []
    with ZipFile(archive) as bundle:
        assert set(bundle.namelist()) == {
            "manifest.json",
            "research.sqlite3",
            "speaker-labels.json",
            f"canonical/{old.canonical_sha256}.json",
            f"canonical/{current.canonical_sha256}.json",
            f"media/{old.source_sha256}.wav",
        }
        assert (
            bundle.read(f"canonical/{old.canonical_sha256}.json")
            == history_path.read_bytes()
        )
    destination = tmp_path / "restored"
    service = PortableProjectService(container.file_manager())
    with pytest.raises(PortableProjectError, match="manifest"):
        service.restore(archive, destination, expected_manifest_sha256="f" * 64)
    assert not destination.exists()
    _run(
        "--project",
        str(root),
        "project",
        "restore",
        str(archive),
        str(destination),
        "--manifest-sha256",
        verified["manifest_sha256"],
    )
    with pytest.raises(PortableProjectError, match="already exists"):
        service.restore(
            archive, destination, expected_manifest_sha256=verified["manifest_sha256"]
        )
    # Relocation must not rely on the machine-local source or canonical paths.
    recording.unlink()
    history_path.unlink()
    current_path.unlink()
    restored = _container(destination)
    assert restored.transcript_library().rebuild().indexed_documents == 1
    document = restored.transcript_library().documents()[0]
    assert document.canonical_sha256 == current.canonical_sha256
    assert document.source_path is not None
    assert Path(document.source_path).read_bytes() == b"source evidence"
    restored_state = restored.research_state_store()
    updated = restored_state.note(note.note_id)
    assert updated is not None
    assert updated.body == note.body
    assert updated.tag_ids == note.tag_ids
    assert updated.collection_ids == note.collection_ids
    assert updated.anchor.canonical_path == document.canonical_path
    assert updated.anchor.source_path == document.source_path
    assert updated.anchor.canonical_sha256 == current.canonical_sha256
    historical = SqliteResearchAnchorStateStore(
        restored_state.database_path
    ).note_anchor_history(note.note_id)
    assert historical[0].anchor.canonical_sha256 == old.canonical_sha256
    assert Path(historical[0].anchor.canonical_path).is_file()
    restored_notebooks = restored.notebook_service()
    assert restored_notebooks.read(notebook.notebook_id, 1) == notebook
    assert restored_notebooks.read(notebook.notebook_id).body == saved_notebook.body
    ref = restored_notebooks.read(notebook.notebook_id, 2).references[0]
    assert ref.reference_id == cited.references[0].reference_id
    assert ref.anchor == historical[0].anchor
    assert (
        restored_notebooks.open_reference(
            notebook.notebook_id, ref.reference_id, revision=2
        ).status
        == "historical_verified"
    )
    assert (
        restored.workspace_metadata_store().saved_search(search.saved_search_id)
        == search
    )
    assert restored.speaker_label_store().all_labels() == (old_label,)
    assert not (restored.workspace_paths().cache_dir / "derived.bin").exists()
    # The restored workspace is itself a valid, portable backup source.
    second = service.backup(
        restored.transcript_library(),
        restored.workspace_paths(),
        tmp_path / "second.zip",
    )
    assert second["historical_generations"] == 1
    assert second["missing_sources"] == [old.source_sha256]


def test_missing_original_and_wrong_media(tmp_path: Path) -> None:
    container = _container(tmp_path / "original")
    recording = tmp_path / "source.wav"
    recording.write_bytes(b"evidence")
    anchor = _canonical(
        container.workspace_paths().output_dir / "new.json", recording, "Test"
    )
    container.transcript_library().rebuild()
    note = container.research_state_store().create_note(anchor, "Note")
    service = PortableProjectService(container.file_manager())
    archive = tmp_path / "backup.zip"
    recording.write_bytes(b"wrong")
    with pytest.raises(PortableProjectError, match="does not match"):
        service.backup(
            container.transcript_library(),
            container.workspace_paths(),
            archive,
            media=(recording,),
        )
    assert not archive.exists()
    result = service.backup(
        container.transcript_library(), container.workspace_paths(), archive
    )
    assert result["missing_sources"] == [anchor.source_sha256]
    destination = tmp_path / "restored"
    service.restore(
        archive, destination, expected_manifest_sha256=str(result["manifest_sha256"])
    )
    state = _container(destination).research_state_store()
    restored = state.note(note.note_id)
    assert restored is not None and restored.anchor.source_path is None


def test_missing_historical_evidence_rejected(tmp_path: Path) -> None:
    container = _container(tmp_path / "original")
    recording = tmp_path / "source.wav"
    recording.write_bytes(b"evidence")
    historical = _canonical(tmp_path / "old.json", recording, "Old")
    _canonical(container.workspace_paths().output_dir / "new.json", recording, "New")
    container.research_state_store().create_note(historical, "Note")
    Path(historical.canonical_path).unlink()
    archive = tmp_path / "backup.zip"
    with pytest.raises(PortableProjectError):
        PortableProjectService(container.file_manager()).backup(
            container.transcript_library(), container.workspace_paths(), archive
        )
    assert not archive.exists()


@pytest.mark.parametrize(
    "attack",
    [
        "traversal",
        "duplicate",
        "symlink",
        "compressed",
        "digest",
        "schema",
        "trigger",
        "truncated",
    ],
)
def test_invalid_archives_do_not_restore(tmp_path: Path, attack: str) -> None:
    container = _container(tmp_path / "original")
    service = PortableProjectService(container.file_manager())
    archive = tmp_path / "base.zip"
    result = service.backup(
        container.transcript_library(), container.workspace_paths(), archive
    )
    invalid = tmp_path / "invalid.zip"
    with ZipFile(archive) as source:
        files = {name: source.read(name) for name in source.namelist()}
    if attack == "truncated":
        invalid.write_bytes(archive.read_bytes()[:-10])
    else:
        manifest = json.loads(files["manifest.json"])
        if attack == "schema":
            manifest["schema_version"] = 2
        if attack == "trigger":
            database = tmp_path / "modified.sqlite3"
            database.write_bytes(files["research.sqlite3"])
            with sqlite3.connect(database) as connection:
                connection.execute(
                    "CREATE TRIGGER surprise AFTER INSERT ON notes BEGIN SELECT 1; END"
                )
            files["research.sqlite3"] = database.read_bytes()
            manifest["research"] = {
                "sha256": hashlib.sha256(files["research.sqlite3"]).hexdigest(),
                "size_bytes": len(files["research.sqlite3"]),
            }
        files["manifest.json"] = json.dumps(manifest).encode()
        if attack == "digest":
            files["speaker-labels.json"] = files["speaker-labels.json"].replace(
                b"1", b"2"
            )
        with ZipFile(invalid, "w") as target:
            for name, payload in files.items():
                if name == "speaker-labels.json" and attack == "symlink":
                    info = ZipInfo(name)
                    info.create_system = 3
                    info.external_attr = (stat.S_IFLNK | 0o777) << 16
                    target.writestr(info, payload)
                else:
                    target.writestr(
                        name,
                        payload,
                        compress_type=ZIP_DEFLATED if attack == "compressed" else None,
                    )
            if attack == "traversal":
                target.writestr("../escape", "bad")
            if attack == "duplicate":
                with pytest.warns(UserWarning, match="Duplicate name"):
                    target.writestr("manifest.json", files["manifest.json"])
    destination = tmp_path / "restored"
    with pytest.raises(PortableProjectError):
        service.verify(invalid)
    with pytest.raises(PortableProjectError):
        service.restore(
            invalid,
            destination,
            expected_manifest_sha256=str(result["manifest_sha256"]),
        )
    assert not destination.exists()
    assert not (tmp_path / "escape").exists()


def test_v1_core_only_snapshot_and_restore_migrates_extensions(tmp_path: Path) -> None:
    container = _container(tmp_path / "original")
    state = container.research_state_store()
    with sqlite3.connect(state.database_path) as connection:
        assert (
            connection.execute(
                "SELECT name FROM sqlite_schema WHERE name = 'notebook_metadata'"
            ).fetchone()
            is None
        )
    service = PortableProjectService(container.file_manager())
    archive = tmp_path / "core.zip"
    result = service.backup(
        container.transcript_library(), container.workspace_paths(), archive
    )
    destination = tmp_path / "restored"
    service.restore(
        archive, destination, expected_manifest_sha256=str(result["manifest_sha256"])
    )
    restored = _container(destination)
    assert restored.notebook_service().create("New notebook").revision == 1
    assert restored.workspace_metadata_store().saved_searches() == ()


def test_failed_publish_rolls_back_private_staging(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    container = _container(tmp_path / "original")
    service = PortableProjectService(container.file_manager())
    archive = tmp_path / "backup.zip"
    result = service.backup(
        container.transcript_library(), container.workspace_paths(), archive
    )
    destination = tmp_path / "restored"
    unrelated = tmp_path / "unrelated"
    unrelated.write_text("keep")
    rename = Path.rename

    def fail_publish(source: Path, target: Path) -> Path:
        if target == destination:
            raise OSError("simulated publish failure")
        return rename(source, target)

    monkeypatch.setattr(Path, "rename", fail_publish)
    with pytest.raises(PortableProjectError):
        service.restore(
            archive,
            destination,
            expected_manifest_sha256=str(result["manifest_sha256"]),
        )
    assert not destination.exists()
    assert not list(tmp_path.glob(".scholion-project-*"))
    assert unrelated.read_text() == "keep"


def test_manifest_rejects_identity_conflicts(tmp_path: Path) -> None:
    container = _container(tmp_path / "original")
    recording = tmp_path / "recording.wav"
    recording.write_bytes(b"evidence")
    current = _canonical(
        container.workspace_paths().output_dir / "current.json", recording, "Current"
    )
    old = _canonical(tmp_path / "old.json", recording, "Historical")
    service = PortableProjectService(container.file_manager())
    archive = tmp_path / "backup.zip"
    service.backup(
        container.transcript_library(),
        container.workspace_paths(),
        archive,
        history=(Path(old.canonical_path),),
    )
    with ZipFile(archive) as source:
        files = {name: source.read(name) for name in source.namelist()}
    manifest = json.loads(files["manifest.json"])
    assert {item["sha256"] for item in manifest["canonical"]} == {
        old.canonical_sha256,
        current.canonical_sha256,
    }
    for item in manifest["canonical"]:
        item["current"] = True
    files["manifest.json"] = json.dumps(manifest).encode()
    invalid = tmp_path / "conflict.zip"
    with ZipFile(invalid, "w") as target:
        for name, payload in files.items():
            target.writestr(name, payload)
    with pytest.raises(PortableProjectError):
        service.verify(invalid)


def _glossary_rows(database: Path) -> list[tuple[int, int, bytes]]:
    with closing(sqlite3.connect(database)) as connection:
        return connection.execute(
            "SELECT revision, schema_version, payload FROM glossary_revisions "
            "ORDER BY revision"
        ).fetchall()


def test_glossary_history_roundtrip_reproduces_scoped_analysis(tmp_path: Path) -> None:
    root = tmp_path / "original"
    container = _container(root)
    recording = tmp_path / "recording.wav"
    recording.write_bytes(b"synthetic source")
    canonical_path = container.workspace_paths().output_dir / "lecture.json"
    anchor = _canonical(canonical_path, recording, "🎙 R&D and N.L.P. were discussed.")
    container.transcript_library().rebuild()
    state = container.research_state_store()
    store = SqliteGlossaryStateStore(state.database_path)
    scoped = ReviewedGlossaryEntry(
        "rd",
        "R&D",
        "research and development",
        languages=("en",),
        document_ids=("job-a", "retired-job"),
    )
    alternate = ReviewedGlossaryEntry(
        "nlp", "NLP", "natural language processing", aliases=("N.L.P.",)
    )
    unrelated = ReviewedGlossaryEntry(
        "other", "R&D", "different meaning", document_ids=("retired-job",)
    )
    first = store.save(0, (scoped, alternate, unrelated))
    second = store.save(1, (alternate,))
    third = store.save(2, ())
    assert third.revision == 3 and third.glossary is None
    rows = _glossary_rows(state.database_path)

    def analyze(project: Path) -> dict:
        return _run(
            "--project",
            str(project),
            "library",
            "analyze",
            "--transcript",
            "job-a",
            "--method",
            "abbreviations",
            "--workspace-glossary-revision",
            "1",
        )

    before = analyze(root)
    assert first.glossary is not None
    assert before["reviewed_glossary"]["sha256"] == first.glossary.sha256
    assert before["glossary_total_mentions"] == 2
    assert {m["surface"] for m in before["glossary_mentions"]} == {"R&D", "N.L.P."}
    rd = next(m for m in before["glossary_mentions"] if m["surface"] == "R&D")
    assert rd["entry_ids"] == ["rd"]
    assert before["generations"] == [["job-a", anchor.canonical_sha256]]

    archive = tmp_path / "glossary.zip"
    service = PortableProjectService(container.file_manager())
    result = service.backup(
        container.transcript_library(), container.workspace_paths(), archive
    )
    assert service.verify(archive) == result
    destination = tmp_path / "restored"
    service.restore(
        archive, destination, expected_manifest_sha256=str(result["manifest_sha256"])
    )
    canonical_path.unlink()
    restored = _container(destination)
    restored.transcript_library().rebuild()
    restored_db = restored.research_state_store().database_path
    restored_store = SqliteGlossaryStateStore(restored_db)
    assert _glossary_rows(restored_db) == rows
    assert restored_store.read(1) == first
    assert restored_store.read(2) == second
    assert restored_store.read() == third
    assert restored_store.read(1).entries[0].document_ids == ("job-a", "retired-job")
    assert restored_store.read(1).entries[0].languages == ("en",)
    after = analyze(destination)
    for key in (
        "corpus_fingerprint",
        "generations",
        "reviewed_glossary",
        "glossary_references",
        "glossary_total_mentions",
        "glossary_revision",
    ):
        assert after[key] == before[key]
    restored_rd = next(m for m in after["glossary_mentions"] if m["surface"] == "R&D")
    assert restored_rd["entry_ids"] == ["rd"]
    assert restored_rd["example"]["surface"] == rd["example"]["surface"]
    assert restored_rd["example"]["start"] == rd["example"]["start"]
    assert restored_rd["example"]["end"] == rd["example"]["end"]
    assert Path(restored_rd["example"]["anchor"]["canonical_path"]).is_file()
    assert (
        restored_rd["example"]["anchor"]["canonical_sha256"] == anchor.canonical_sha256
    )

    # Further edits after restoration advance the same immutable history.
    assert restored_store.save(3, (scoped,)).revision == 4
    assert _glossary_rows(restored_db)[:3] == rows
    second_archive = tmp_path / "again.zip"
    second_result = service.backup(
        restored.transcript_library(), restored.workspace_paths(), second_archive
    )
    assert service.verify(second_archive) == second_result


def _damage_glossary_revision(damaged: Path, mutation: str) -> None:
    with closing(sqlite3.connect(damaged)) as connection:
        if mutation == "gap":
            connection.execute("DELETE FROM glossary_revisions WHERE revision = 1")
        elif mutation == "malformed":
            connection.execute(
                "UPDATE glossary_revisions SET payload = ? WHERE revision = 1",
                (b"invalid-json",),
            )
        elif mutation == "oversized":
            connection.execute(
                "UPDATE glossary_revisions SET payload = zeroblob(?) WHERE revision = 1",
                (96 * 1024 + 1,),
            )
        elif mutation == "text-storage":
            connection.execute(
                "UPDATE glossary_revisions SET payload = CAST(payload AS TEXT) WHERE revision = 1"
            )
        elif mutation in {"noncanonical", "wrong-id"}:
            original = connection.execute(
                "SELECT payload FROM glossary_revisions WHERE revision = 1"
            ).fetchone()[0]
            parsed = json.loads(original)
            if mutation == "wrong-id":
                parsed["glossary_id"] = "another-glossary"
            payload = json.dumps(
                parsed,
                sort_keys=True,
                separators=(",", ":") if mutation == "wrong-id" else None,
            ).encode()
            connection.execute(
                "UPDATE glossary_revisions SET payload = ? WHERE revision = 1",
                (payload,),
            )
        elif mutation == "partial-schema":
            connection.execute("DROP TABLE glossary_metadata")
        elif mutation == "schema-trigger":
            connection.execute(
                "CREATE TRIGGER surprise AFTER INSERT ON glossary_revisions BEGIN SELECT 1; END"
            )
        elif mutation == "wrong-version":
            connection.execute("PRAGMA ignore_check_constraints = ON")
            connection.execute(
                "UPDATE glossary_revisions SET schema_version = 2 WHERE revision = 1"
            )
        connection.commit()


@pytest.mark.parametrize(
    "mutation",
    [
        "gap",
        "malformed",
        "oversized",
        "text-storage",
        "wrong-id",
        "noncanonical",
        "partial-schema",
        "schema-trigger",
        "wrong-version",
    ],
)
def test_portability_rejects_corrupt_old_glossary_revision(
    tmp_path: Path, mutation: str
) -> None:
    container = _container(tmp_path / "original")
    database = container.research_state_store().database_path
    store = SqliteGlossaryStateStore(database)
    store.save(0, (ReviewedGlossaryEntry("old", "AI", "artificial intelligence"),))
    store.save(1, (ReviewedGlossaryEntry("new", "R&D", "research and development"),))
    service = PortableProjectService(container.file_manager())
    archive = tmp_path / "base.zip"
    service.backup(container.transcript_library(), container.workspace_paths(), archive)
    with ZipFile(archive) as source:
        files = {name: source.read(name) for name in source.namelist()}
    damaged = tmp_path / "damaged.sqlite3"
    damaged.write_bytes(files["research.sqlite3"])
    _damage_glossary_revision(damaged, mutation)

    # Recompute inventory receipts; a syntactically well-formed archive with
    # a correct digest still must not pass semantic/schema validation.
    files["research.sqlite3"] = damaged.read_bytes()
    manifest = json.loads(files["manifest.json"])
    manifest["research"] = {
        "sha256": hashlib.sha256(files["research.sqlite3"]).hexdigest(),
        "size_bytes": len(files["research.sqlite3"]),
    }
    files["manifest.json"] = json.dumps(manifest).encode()
    invalid = tmp_path / "invalid.zip"
    with ZipFile(invalid, "w") as target:
        for name, payload in files.items():
            target.writestr(name, payload)
    destination = tmp_path / "restored"
    with pytest.raises(PortableProjectError):
        service.verify(invalid)
    with pytest.raises(PortableProjectError):
        service.restore(
            invalid,
            destination,
            expected_manifest_sha256=hashlib.sha256(files["manifest.json"]).hexdigest(),
        )
    assert not destination.exists()
    # A corrupt source is rejected before any backup file is published.
    with (
        closing(sqlite3.connect(damaged)) as src,
        closing(sqlite3.connect(database)) as dst,
    ):
        src.backup(dst)
    rejected = tmp_path / "rejected.zip"
    with pytest.raises(PortableProjectError):
        service.backup(
            container.transcript_library(), container.workspace_paths(), rejected
        )
    assert not rejected.exists()
