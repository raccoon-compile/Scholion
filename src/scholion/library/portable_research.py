"""Snapshot and validate the durable SQLite authority before relocating paths."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from time import monotonic
from typing import Literal

from pydantic import TypeAdapter

from scholion.core.file_manager_facade import FileManagerFacade
from scholion.library.evidence import EvidenceAnchor, EvidenceLocator
from scholion.library.portable_contracts import MAX_RESEARCH_BYTES
from scholion.library.sqlite_glossary_state import (
    SqliteGlossaryStateStore,
    validate_glossary_history,
)
from scholion.library.sqlite_notebook_state import SqliteNotebookStateStore
from scholion.library.sqlite_research_anchor_state import SqliteResearchAnchorStateStore
from scholion.library.sqlite_research_state import SqliteResearchStateStore
from scholion.library.workspace_metadata import SqliteWorkspaceMetadataStore

_ANCHOR = TypeAdapter(EvidenceAnchor)
_TABLES = {
    "metadata": {
        "metadata",
        "notes",
        "note_segments",
        "tags",
        "note_tags",
        "collections",
        "collection_notes",
        "changes",
    },
    "anchor_history_metadata": {
        "anchor_history_metadata",
        "note_anchor_history",
        "note_anchor_history_segments",
    },
    "notebook_metadata": {
        "notebook_metadata",
        "notebook_revisions",
        "notebook_references",
    },
    "workspace_metadata": {"workspace_metadata", "saved_searches"},
    "glossary_metadata": {"glossary_metadata", "glossary_revisions"},
}
AnchorTable = Literal["notes", "note_anchor_history", "notebook_references"]


@dataclass(frozen=True)
class StoredAnchor:
    table: AnchorTable
    rowid: int
    anchor: EvidenceAnchor
    quote: str | None = None


@contextmanager
def research_connection(
    path: Path, *, readonly: bool = True
) -> Iterator[sqlite3.Connection]:
    uri = path.resolve().as_uri() + ("?mode=ro" if readonly else "?mode=rw")
    with closing(sqlite3.connect(uri, uri=True, timeout=5)) as connection:
        connection.execute("PRAGMA trusted_schema = OFF")
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        yield connection


def initialize_research(path: Path, file_manager: FileManagerFacade) -> None:
    SqliteResearchStateStore(path, file_manager)
    SqliteResearchAnchorStateStore(path)
    SqliteNotebookStateStore(path)
    SqliteWorkspaceMetadataStore(path, file_manager)
    SqliteGlossaryStateStore(path).read()


def snapshot_research(
    source: Path, target: Path, file_manager: FileManagerFacade
) -> None:
    if source.is_symlink():
        raise ValueError("Research database cannot be a symbolic link")
    if source.exists():
        if not source.is_file() or source.stat().st_size > MAX_RESEARCH_BYTES:
            raise ValueError("Research database exceeds the portable backup limit")
        with (
            research_connection(source) as original,
            closing(sqlite3.connect(target)) as snapshot,
        ):
            # SQLite backup includes committed WAL pages and a single consistent image.
            deadline = monotonic() + 60
            page_size = original.execute("PRAGMA page_size").fetchone()[0]

            def check_progress(status: int, remaining: int, total: int) -> None:
                if total * page_size > MAX_RESEARCH_BYTES:
                    raise ValueError(
                        "Research snapshot exceeds the portable backup limit"
                    )
                if monotonic() > deadline:
                    raise ValueError(
                        "Research snapshot could not complete within its time limit"
                    )

            original.backup(snapshot, pages=256, progress=check_progress, sleep=0.1)
            snapshot.execute("PRAGMA journal_mode = DELETE")
            snapshot.commit()
    else:
        initialize_research(target, file_manager)
        with research_connection(target, readonly=False) as connection:
            connection.execute("PRAGMA journal_mode = DELETE")
    if target.stat().st_size > MAX_RESEARCH_BYTES:
        raise ValueError("Research snapshot exceeds the portable backup limit")


def _schema(connection: sqlite3.Connection) -> set[tuple[str, str, str, str | None]]:
    return set(
        connection.execute("SELECT type, name, tbl_name, sql FROM sqlite_schema")
    )


def verify_schema(
    path: Path, template: Path, file_manager: FileManagerFacade
) -> set[str]:
    """Reject unknown durable features or executable schema objects before querying rows."""
    initialize_research(template, file_manager)
    with (
        research_connection(template) as trusted,
        research_connection(path) as incoming,
    ):
        expected = _schema(trusted)
        actual = _schema(incoming)
        tables = {row[1] for row in actual if row[0] == "table"}
        permitted: set[tuple[str, str, str, str | None]] = set()
        for metadata, group in _TABLES.items():
            present = tables & group
            if not present and metadata != "metadata":
                continue
            if present != group:
                raise ValueError("Incomplete portable research schema")
            permitted.update(row for row in expected if row[2] in group)
        if actual != permitted:
            raise ValueError("Unsupported or unexpected portable research schema")
        for metadata in _TABLES:
            if metadata in tables:
                # Only names in the closed, local schema inventory above.
                rows = incoming.execute(
                    f"SELECT singleton, schema_version FROM {metadata}"  # noqa: S608
                ).fetchall()
                if rows != [(1, 1)]:
                    raise ValueError("Unsupported portable research schema version")
        _validate_research_content(incoming, tables)
        return tables


def _validate_research_content(
    connection: sqlite3.Connection, tables: set[str]
) -> None:
    if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Portable research database integrity check failed")
    if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("Portable research database has broken references")
    if "glossary_metadata" in tables:
        validate_glossary_history(connection)


def read_anchors(
    connection: sqlite3.Connection, tables: set[str]
) -> Iterator[StoredAnchor]:
    for row in connection.execute(
        "SELECT rowid, note_id, document_id, source_sha256, canonical_sha256, canonical_path,"
        " source_path, start_seconds, end_seconds FROM notes"
    ):
        ids = tuple(
            item[0]
            for item in connection.execute(
                "SELECT segment_id FROM note_segments WHERE note_id = ? ORDER BY ordinal",
                (row[1],),
            )
        )
        yield StoredAnchor(
            "notes",
            row[0],
            EvidenceAnchor(row[2], row[3], row[4], row[5], row[6], ids, row[7], row[8]),
        )
    if "note_anchor_history" in tables:
        for row in connection.execute(
            "SELECT rowid, note_id, revision, document_id, source_sha256, canonical_sha256,"
            " canonical_path, source_path, start_seconds, end_seconds FROM note_anchor_history"
        ):
            ids = tuple(
                item[0]
                for item in connection.execute(
                    "SELECT segment_id FROM note_anchor_history_segments WHERE note_id = ? AND revision = ? ORDER BY ordinal",
                    (row[1], row[2]),
                )
            )
            yield StoredAnchor(
                "note_anchor_history",
                row[0],
                EvidenceAnchor(
                    row[3], row[4], row[5], row[6], row[7], ids, row[8], row[9]
                ),
            )
    if "notebook_references" in tables:
        for rowid, anchor, quote in connection.execute(
            "SELECT rowid, anchor_json, segment_text FROM notebook_references"
        ):
            yield StoredAnchor(
                "notebook_references", rowid, _ANCHOR.validate_json(anchor), quote
            )


def validate_anchor(
    record: StoredAnchor, canonical: Path, locator: EvidenceLocator
) -> None:
    anchor = replace(record.anchor, canonical_path=str(canonical), source_path=None)
    found = locator.locate_anchor(anchor)
    if record.quote is not None:
        quote = "\n".join(
            item.text for item in found.context_segments if item.is_result_segment
        )
        if quote != record.quote:
            raise ValueError("Notebook quote does not match its canonical evidence")


def relocate_anchor(
    connection: sqlite3.Connection,
    record: StoredAnchor,
    canonical: Path,
    media: Path | None,
) -> None:
    anchor = replace(
        record.anchor,
        canonical_path=str(canonical),
        source_path=None if media is None else str(media),
    )
    if record.table == "notebook_references":
        connection.execute(
            "UPDATE notebook_references SET anchor_json = ? WHERE rowid = ?",
            (_ANCHOR.dump_json(anchor).decode(), record.rowid),
        )
    elif record.table == "notes":
        connection.execute(
            "UPDATE notes SET canonical_path = ?, source_path = ? WHERE rowid = ?",
            (anchor.canonical_path, anchor.source_path, record.rowid),
        )
    elif record.table == "note_anchor_history":
        connection.execute(
            "UPDATE note_anchor_history SET canonical_path = ?, source_path = ? WHERE rowid = ?",
            (anchor.canonical_path, anchor.source_path, record.rowid),
        )
