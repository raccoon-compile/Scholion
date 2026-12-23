"""Immutable notebook authority contracts (independent of anchored ResearchNote)."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

from scholion.library.evidence import EvidenceAnchor

MAX_TITLE = 200
MAX_BODY = 16_000
MAX_REFERENCE_TEXT = 50_000
MAX_REFERENCES = 100
MAX_ID = 200
MAX_LIST = 200


def validate_identifier(value: str) -> None:
    if not value.strip() or len(value) > MAX_ID:
        raise ValueError(
            "Notebook identifier must be nonblank and at most 200 characters"
        )


def validate_revision(value: int) -> None:
    if type(value) is not int or value < 1 or value >= 2**63 - 1:
        raise ValueError("Notebook revision must be a positive supported integer")


def validate_content(title: str, body: str) -> None:
    if not title.strip() or len(title) > MAX_TITLE:
        raise ValueError("Notebook title must be nonblank and at most 200 characters")
    if len(body) > MAX_BODY:
        raise ValueError("Notebook body exceeds the 16000 character limit")


def validate_limit(limit: int) -> None:
    if type(limit) is not int or not 1 <= limit <= MAX_LIST:
        raise ValueError("Notebook list limit must be between 1 and 200")


@dataclass(frozen=True, slots=True)
class NotebookReference:
    reference_id: str
    anchor: EvidenceAnchor
    segment_text: str

    def __post_init__(self) -> None:
        validate_identifier(self.reference_id)
        if not isfinite(self.anchor.start_seconds) or not isfinite(
            self.anchor.end_seconds
        ):
            raise ValueError("Notebook evidence requires finite time coordinates")
        if not self.segment_text.strip() or len(self.segment_text) > MAX_REFERENCE_TEXT:
            raise ValueError("Notebook evidence segment text is empty or too large")


@dataclass(frozen=True, slots=True)
class NotebookRevision:
    notebook_id: str
    revision: int
    title: str
    body: str
    saved_at: str
    references: tuple[NotebookReference, ...] = ()

    def __post_init__(self) -> None:
        validate_identifier(self.notebook_id)
        validate_revision(self.revision)
        validate_content(self.title, self.body)
        if len(self.references) > MAX_REFERENCES:
            raise ValueError("Notebook reference limit exceeded")


@dataclass(frozen=True, slots=True)
class NotebookSummary:
    notebook_id: str
    revision: int
    title: str
    saved_at: str
