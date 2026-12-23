"""Shared path-free notebook presentation contract for CLI and desktop adapters."""

from scholion.library.notebook_contracts import (
    NotebookReference,
    NotebookRevision,
    NotebookSummary,
)


def reference_dict(reference: NotebookReference) -> dict[str, object]:
    anchor = reference.anchor
    return {
        "reference_id": reference.reference_id,
        "document_id": anchor.document_id,
        "canonical_sha256": anchor.canonical_sha256,
        "source_sha256": anchor.source_sha256,
        "segment_ids": list(anchor.segment_ids),
        "start_seconds": anchor.start_seconds,
        "end_seconds": anchor.end_seconds,
        "segment_text": reference.segment_text,
    }


def summary_dict(summary: NotebookSummary) -> dict[str, object]:
    return {
        "notebook_id": summary.notebook_id,
        "revision": summary.revision,
        "title": summary.title,
        "saved_at": summary.saved_at,
    }


def notebook_dict(notebook: NotebookRevision) -> dict[str, object]:
    return {
        "notebook_id": notebook.notebook_id,
        "revision": notebook.revision,
        "title": notebook.title,
        "body": notebook.body,
        "saved_at": notebook.saved_at,
        "references": [reference_dict(ref) for ref in notebook.references],
    }
