"""Authoritative notebook operations and exact-generation evidence capture."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol
from uuid import uuid4

from scholion.core.errors import StorageError
from scholion.library.errors import EvidenceNavigationError, ResearchStateError
from scholion.library.evidence import EvidenceLocation, EvidenceLocator
from scholion.library.notebook_contracts import (
    NotebookReference,
    NotebookRevision,
    NotebookSummary,
)
from scholion.library.research_state import ResearchStateStore
from scholion.library.service import TranscriptLibraryService


class NotebookStateStore(Protocol):
    def create(self, title: str, body: str = "") -> NotebookRevision: ...
    def read(
        self, notebook_id: str, revision: int | None = None
    ) -> NotebookRevision: ...
    def save(
        self, notebook_id: str, expected_revision: int, title: str, body: str
    ) -> NotebookRevision: ...
    def append_reference(
        self, notebook_id: str, expected_revision: int, reference: NotebookReference
    ) -> NotebookRevision: ...
    def list(self, *, limit: int = 50) -> tuple[NotebookSummary, ...]: ...
    def history(
        self, notebook_id: str, *, limit: int = 50
    ) -> tuple[NotebookSummary, ...]: ...


@dataclass(frozen=True, slots=True)
class NotebookReferenceView:
    reference: NotebookReference
    status: Literal["current_verified", "historical_verified", "unavailable_or_invalid"]


def _segment_text(location: EvidenceLocation) -> str:
    return "\n".join(
        item.text for item in location.context_segments if item.is_result_segment
    )


class NotebookService:
    def __init__(
        self,
        store: NotebookStateStore,
        notes: ResearchStateStore,
        locator: EvidenceLocator,
        library: TranscriptLibraryService,
    ) -> None:
        self.store = store
        self.notes = notes
        self.locator = locator
        self.library = library

    def create(self, title: str, body: str = "") -> NotebookRevision:
        return self.store.create(title, body)

    def read(self, notebook_id: str, revision: int | None = None) -> NotebookRevision:
        return self.store.read(notebook_id, revision)

    def list(self, *, limit: int = 50) -> tuple[NotebookSummary, ...]:
        return self.store.list(limit=limit)

    def history(
        self, notebook_id: str, *, limit: int = 50
    ) -> tuple[NotebookSummary, ...]:
        return self.store.history(notebook_id, limit=limit)

    def save(
        self, notebook_id: str, expected_revision: int, title: str, body: str
    ) -> NotebookRevision:
        return self.store.save(notebook_id, expected_revision, title, body)

    def insert_note_reference(
        self,
        notebook_id: str,
        expected_revision: int,
        note_id: str,
        expected_note_updated_at: str,
    ) -> NotebookRevision:
        """Resolve an existing note's exact anchor; never accept browser quote or path authority."""
        note = self.notes.note(note_id)
        if note is None:
            raise ResearchStateError("Research note does not exist")
        if note.updated_at != expected_note_updated_at:
            raise ResearchStateError(
                "Research note changed; refresh before inserting evidence"
            )
        location = self.locator.locate_anchor(note.anchor)
        reference = NotebookReference(
            f"reference-{uuid4().hex}", note.anchor, _segment_text(location)
        )
        return self.store.append_reference(notebook_id, expected_revision, reference)

    def open_reference(
        self, notebook_id: str, reference_id: str, revision: int | None = None
    ) -> NotebookReferenceView:
        notebook = self.store.read(notebook_id, revision)
        reference = next(
            (item for item in notebook.references if item.reference_id == reference_id),
            None,
        )
        if reference is None:
            raise ResearchStateError(
                "Notebook reference does not exist in this revision"
            )
        return self._verify(reference)

    def _verify(self, reference: NotebookReference) -> NotebookReferenceView:
        try:
            located = self.locator.locate_anchor(reference.anchor)
        except (EvidenceNavigationError, StorageError):
            return NotebookReferenceView(reference, "unavailable_or_invalid")
        if _segment_text(located) != reference.segment_text:
            return NotebookReferenceView(reference, "unavailable_or_invalid")
        current = any(
            item.document_id == reference.anchor.document_id
            and item.canonical_sha256 == reference.anchor.canonical_sha256
            and item.source_sha256 == reference.anchor.source_sha256
            for item in self.library.documents()
        )
        return NotebookReferenceView(
            reference, "current_verified" if current else "historical_verified"
        )

    def export_text(self, notebook_id: str, revision: int | None = None) -> str:
        """A readable publication, not portable authority or automatic redaction."""
        notebook = self.store.read(notebook_id, revision)
        lines = [
            notebook.title,
            f"Notebook {notebook.notebook_id} / revision {notebook.revision}",
            "",
            notebook.body,
            "",
            "Evidence references (saved whole-segment text; the anchor may be narrower):",
        ]
        for ref in notebook.references:
            anchor = ref.anchor
            lines.extend(
                (
                    "",
                    f"Reference: {ref.reference_id}",
                    f"Verification: {self._verify(ref).status}",
                    f"Document: {anchor.document_id}",
                    f"Canonical SHA-256: {anchor.canonical_sha256}",
                    f"Source SHA-256: {anchor.source_sha256}",
                    f"Segments: {', '.join(anchor.segment_ids)}",
                    f"Source-relative seconds: {anchor.start_seconds}–{anchor.end_seconds}",
                    "Saved transcript segment text:",
                    ref.segment_text,
                )
            )
        return "\n".join(lines)
