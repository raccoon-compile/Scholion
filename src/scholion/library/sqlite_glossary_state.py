"""Immutable reviewed glossary snapshots in the authoritative research database."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path

from scholion.library.corpus_glossary import ReviewedGlossary, ReviewedGlossaryEntry
from scholion.library.errors import ResearchStateError

_MAX_SNAPSHOT_BYTES = 96 * 1024


@dataclass(frozen=True, slots=True)
class GlossarySnapshot:
    revision: int
    entries: tuple[ReviewedGlossaryEntry, ...]
    glossary: ReviewedGlossary | None


def _encode(entries: tuple[ReviewedGlossaryEntry, ...]) -> bytes:
    return json.dumps(
        {
            "schema_version": 1,
            "glossary_id": "workspace-glossary",
            "entries": [asdict(entry) for entry in entries],
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _decode(revision: int, payload: bytes) -> GlossarySnapshot:
    # The same validation and exact digest are used for CLI-imported snapshots.
    from scholion.library.corpus_glossary import parse_reviewed_glossary

    if revision < 1 or not 1 <= len(payload) <= _MAX_SNAPSHOT_BYTES:
        raise ResearchStateError("Saved glossary revision or size is invalid")
    if payload == _encode(()):
        return GlossarySnapshot(revision, (), None)
    try:
        glossary = parse_reviewed_glossary(payload)
        if _encode(glossary.entries) != payload:
            raise ValueError("Workspace glossary snapshot encoding is not canonical")
    except ValueError as exc:
        raise ResearchStateError("Saved glossary is invalid") from exc
    return GlossarySnapshot(revision, glossary.entries, glossary)


def _decode_row(row: tuple[object, object, object]) -> GlossarySnapshot:
    revision, schema_version, payload = row
    if (
        not isinstance(revision, int)
        or schema_version != 1
        or not isinstance(payload, bytes)
    ):
        raise ResearchStateError("Unsupported glossary snapshot")
    return _decode(revision, payload)


def validate_glossary_history(connection: sqlite3.Connection) -> None:
    """Validate all retained revisions of an already schema-verified database.

    Stream bounded BLOBs instead of materializing untrusted historical payloads.
    Document and language scopes are literal identities, not relocatable paths.
    """
    rows = connection.execute(
        """SELECT revision, schema_version,
           CASE WHEN typeof(payload) = 'blob' AND length(payload) <= ?
           THEN payload END
           FROM glossary_revisions ORDER BY revision""",
        (_MAX_SNAPSHOT_BYTES,),
    )
    for expected, row in enumerate(rows, start=1):
        snapshot = _decode_row(row)
        if snapshot.revision != expected:
            raise ResearchStateError("Glossary history has a missing revision")


class SqliteGlossaryStateStore:
    """A workspace glossary with optimistic concurrency and retained revisions."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = None
        try:
            connection = sqlite3.connect(self.database_path, timeout=5.0)
            connection.execute("PRAGMA synchronous = FULL")
            connection.execute("BEGIN IMMEDIATE")
            core = connection.execute(
                "SELECT schema_version FROM metadata WHERE singleton = 1"
            ).fetchone()
            if core is None or core[0] != 1:
                raise ResearchStateError("Glossary requires supported research state")
            names = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' AND name IN "
                    "('glossary_metadata', 'glossary_revisions')"
                )
            }
            if not names:
                connection.execute(
                    """CREATE TABLE glossary_metadata (
                        singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                        schema_version INTEGER NOT NULL
                    )"""
                )
                connection.execute("INSERT INTO glossary_metadata VALUES (1, 1)")
                connection.execute(
                    """CREATE TABLE glossary_revisions (
                        revision INTEGER PRIMARY KEY CHECK (revision >= 1),
                        schema_version INTEGER NOT NULL CHECK (schema_version = 1),
                        payload BLOB NOT NULL
                    )"""
                )
            elif names != {"glossary_metadata", "glossary_revisions"}:
                raise ResearchStateError("Glossary schema is incomplete")
            elif connection.execute(
                "SELECT singleton, schema_version FROM glossary_metadata"
            ).fetchall() != [(1, 1)]:
                raise ResearchStateError("Unsupported glossary schema")
            yield connection
            connection.commit()
        except sqlite3.Error as exc:
            raise ResearchStateError("Glossary database operation failed") from exc
        finally:
            if connection is not None:
                connection.close()

    @staticmethod
    def _read(
        connection: sqlite3.Connection, revision: int | None = None
    ) -> GlossarySnapshot:
        row = connection.execute(
            """SELECT revision, schema_version,
               CASE WHEN typeof(payload) = 'blob' AND length(payload) <= ?
               THEN payload END
               FROM glossary_revisions
               WHERE (? IS NULL OR revision = ?) ORDER BY revision DESC LIMIT 1""",
            (_MAX_SNAPSHOT_BYTES, revision, revision),
        ).fetchone()
        if row is None:
            if revision is not None:
                raise ResearchStateError("Glossary revision does not exist")
            return GlossarySnapshot(0, (), None)
        return _decode_row(row)

    def read(self, revision: int | None = None) -> GlossarySnapshot:
        with self._connection() as connection:
            return self._read(connection, revision)

    def save(
        self, expected_revision: int, entries: tuple[ReviewedGlossaryEntry, ...]
    ) -> GlossarySnapshot:
        try:
            payload = _encode(entries)
        except UnicodeEncodeError as exc:
            raise ResearchStateError("Glossary contains invalid Unicode") from exc
        if len(payload) > _MAX_SNAPSHOT_BYTES:
            raise ResearchStateError(
                "Workspace glossary exceeds the 96 KiB editor limit"
            )
        # Validate before writing, including ambiguity, duplicate definitions and bounds.
        try:
            next_snapshot = _decode(expected_revision + 1, payload)
        except ResearchStateError as exc:
            raise ResearchStateError(
                "Check glossary entries for duplicate definitions or invalid values"
            ) from exc
        with self._connection() as connection:
            current = self._read(connection)
            if current.revision != expected_revision:
                raise ResearchStateError("Glossary changed; reload before saving")
            if current.entries == entries:
                return current
            connection.execute(
                "INSERT INTO glossary_revisions VALUES (?, 1, ?)",
                (next_snapshot.revision, payload),
            )
            return next_snapshot
