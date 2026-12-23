"""Append-only notebook revisions in the existing authoritative research database."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from pydantic import TypeAdapter, ValidationError

from scholion.library.errors import ResearchStateError
from scholion.library.evidence import EvidenceAnchor
from scholion.library.notebook_contracts import (
    MAX_REFERENCES,
    NotebookReference,
    NotebookRevision,
    NotebookSummary,
    validate_content,
    validate_identifier,
    validate_limit,
    validate_revision,
)

_SCHEMA_VERSION = 1
_ANCHOR = TypeAdapter(EvidenceAnchor)
_SCHEMA = (
    """CREATE TABLE notebook_metadata (
        singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
        schema_version INTEGER NOT NULL
    )""",
    """CREATE TABLE notebook_revisions (
        notebook_id TEXT NOT NULL,
        revision INTEGER NOT NULL CHECK (revision >= 1),
        title TEXT NOT NULL,
        body TEXT NOT NULL,
        saved_at TEXT NOT NULL,
        PRIMARY KEY (notebook_id, revision)
    )""",
    """CREATE TABLE notebook_references (
        notebook_id TEXT NOT NULL,
        reference_id TEXT NOT NULL,
        introduced_revision INTEGER NOT NULL,
        anchor_json TEXT NOT NULL,
        segment_text TEXT NOT NULL,
        PRIMARY KEY (notebook_id, reference_id),
        FOREIGN KEY (notebook_id, introduced_revision)
            REFERENCES notebook_revisions(notebook_id, revision)
    )""",
    """CREATE INDEX notebook_reference_revision_idx
        ON notebook_references(notebook_id, introduced_revision)""",
)


class SqliteNotebookStateStore:
    """Versioned extension; references are append-only in this first slice."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path.expanduser().resolve(strict=False)
        self._initialize()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection: sqlite3.Connection | None = None
        try:
            connection = sqlite3.connect(self.database_path, timeout=5.0)
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA synchronous = FULL")
            connection.execute("PRAGMA busy_timeout = 5000")
            yield connection
        except (sqlite3.Error, ValidationError) as exc:
            raise ResearchStateError(
                "Notebook database operation failed", cause=exc
            ) from exc
        finally:
            if connection is not None:
                # Closing an uncommitted transaction rolls it back, including DDL.
                connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            core = connection.execute(
                "SELECT schema_version FROM metadata WHERE singleton = 1"
            ).fetchone()
            if core is None or core[0] != 1:
                raise ResearchStateError("Notebook requires supported research state")
            names = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' AND name IN "
                    "('notebook_metadata','notebook_revisions','notebook_references')"
                )
            }
            if not names:
                for statement in _SCHEMA:
                    connection.execute(statement)
                connection.execute(
                    "INSERT INTO notebook_metadata VALUES (1, ?)", (_SCHEMA_VERSION,)
                )
            else:
                self._check_schema(connection, names)
            connection.commit()

    @staticmethod
    def _check_schema(connection: sqlite3.Connection, names: set[str]) -> None:
        if names != {"notebook_metadata", "notebook_revisions", "notebook_references"}:
            raise ResearchStateError("Notebook schema is incomplete")
        row = connection.execute(
            "SELECT schema_version FROM notebook_metadata WHERE singleton = 1"
        ).fetchone()
        if row is None or row[0] != _SCHEMA_VERSION:
            raise ResearchStateError(
                "Notebook schema is unsupported by this Scholion build"
            )

    @staticmethod
    def _insert_revision(
        connection: sqlite3.Connection,
        notebook_id: str,
        revision: int,
        title: str,
        body: str,
    ) -> None:
        validate_revision(revision)
        connection.execute(
            "INSERT INTO notebook_revisions VALUES (?, ?, ?, ?, ?)",
            (notebook_id, revision, title, body, datetime.now(UTC).isoformat()),
        )

    def create(self, title: str, body: str = "") -> NotebookRevision:
        validate_content(title, body)
        identifier = f"notebook-{uuid4().hex}"
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._insert_revision(connection, identifier, 1, title, body)
            result = self._read(connection, identifier, 1)
            connection.commit()
        return result

    def read(self, notebook_id: str, revision: int | None = None) -> NotebookRevision:
        validate_identifier(notebook_id)
        if revision is not None:
            validate_revision(revision)
        with self._connection() as connection:
            connection.execute("BEGIN")
            return self._read(connection, notebook_id, revision)

    @staticmethod
    def _read(
        connection: sqlite3.Connection,
        notebook_id: str,
        revision: int | None,
    ) -> NotebookRevision:
        row = connection.execute(
            """SELECT revision, title, body, saved_at FROM notebook_revisions
                WHERE notebook_id = ? AND (? IS NULL OR revision = ?)
                ORDER BY revision DESC LIMIT 1""",
            (notebook_id, revision, revision),
        ).fetchone()
        if row is None:
            raise ResearchStateError("Notebook or revision does not exist")
        references = connection.execute(
            """SELECT reference_id, anchor_json, segment_text FROM notebook_references
                WHERE notebook_id = ? AND introduced_revision <= ?
                ORDER BY introduced_revision, reference_id""",
            (notebook_id, row[0]),
        ).fetchall()
        return NotebookRevision(
            notebook_id,
            row[0],
            row[1],
            row[2],
            row[3],
            tuple(
                NotebookReference(ref[0], _ANCHOR.validate_json(ref[1]), ref[2])
                for ref in references
            ),
        )

    @staticmethod
    def _check_head(current: NotebookRevision, expected_revision: int) -> None:
        if current.revision != expected_revision:
            raise ResearchStateError(
                "Notebook changed since opening; refresh before saving"
            )

    def save(
        self, notebook_id: str, expected_revision: int, title: str, body: str
    ) -> NotebookRevision:
        validate_identifier(notebook_id)
        validate_revision(expected_revision)
        validate_content(title, body)
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = self._read(connection, notebook_id, None)
            self._check_head(current, expected_revision)
            revision = current.revision + 1
            self._insert_revision(connection, notebook_id, revision, title, body)
            result = self._read(connection, notebook_id, revision)
            connection.commit()
        return result

    def append_reference(
        self,
        notebook_id: str,
        expected_revision: int,
        reference: NotebookReference,
    ) -> NotebookRevision:
        validate_identifier(notebook_id)
        validate_revision(expected_revision)
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = self._read(connection, notebook_id, None)
            self._check_head(current, expected_revision)
            if len(current.references) >= MAX_REFERENCES:
                raise ResearchStateError("Notebook reference limit reached")
            revision = current.revision + 1
            self._insert_revision(
                connection, notebook_id, revision, current.title, current.body
            )
            connection.execute(
                "INSERT INTO notebook_references VALUES (?, ?, ?, ?, ?)",
                (
                    notebook_id,
                    reference.reference_id,
                    revision,
                    _ANCHOR.dump_json(reference.anchor).decode("utf-8"),
                    reference.segment_text,
                ),
            )
            result = self._read(connection, notebook_id, revision)
            connection.commit()
        return result

    def list(self, *, limit: int = 50) -> tuple[NotebookSummary, ...]:
        validate_limit(limit)
        with self._connection() as connection:
            rows = connection.execute(
                """SELECT r.notebook_id, r.revision, r.title, r.saved_at
                    FROM notebook_revisions r JOIN (
                        SELECT notebook_id, MAX(revision) AS head FROM notebook_revisions
                        GROUP BY notebook_id
                    ) h ON r.notebook_id = h.notebook_id AND r.revision = h.head
                    ORDER BY r.saved_at DESC, r.notebook_id LIMIT ?""",
                (limit,),
            ).fetchall()
            return tuple(NotebookSummary(*row) for row in rows)

    def history(
        self, notebook_id: str, *, limit: int = 50
    ) -> tuple[NotebookSummary, ...]:
        validate_identifier(notebook_id)
        validate_limit(limit)
        with self._connection() as connection:
            rows = connection.execute(
                """SELECT notebook_id, revision, title, saved_at FROM notebook_revisions
                    WHERE notebook_id = ? ORDER BY revision DESC LIMIT ?""",
                (notebook_id, limit),
            ).fetchall()
            if not rows:
                raise ResearchStateError("Notebook does not exist")
            return tuple(NotebookSummary(*row) for row in rows)
