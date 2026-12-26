"""Explicitly supplied, user-reviewed glossary snapshots for candidate lookup.

A reviewed entry is supplied knowledge, never a transcript quotation or a
confirmation that every mention of its short form has that meaning.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from scholion.core.file_manager_facade import FileManagerFacade
from scholion.library.text import lexical_token_spans

_MAX_BYTES = 256 * 1024
_MAX_ENTRIES = 512
_MAX_PER_SURFACE = 16
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_SHORT = re.compile(r"[A-Z][A-Z0-9]{1,9}")
_ALIAS = re.compile(r"[A-Za-z][A-Za-z0-9]{1,9}")


class _EntryInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    entry_id: str
    short: str
    long: str = Field(min_length=1, max_length=160)
    aliases: list[str] = Field(default_factory=list, max_length=8)
    languages: list[str] = Field(default_factory=list, max_length=16)
    document_ids: list[str] = Field(default_factory=list, max_length=100)


class _GlossaryInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: int
    glossary_id: str
    entries: list[_EntryInput] = Field(min_length=1, max_length=_MAX_ENTRIES)


@dataclass(frozen=True, slots=True)
class ReviewedGlossaryEntry:
    entry_id: str
    short: str
    long: str
    aliases: tuple[str, ...] = ()
    languages: tuple[str, ...] = ()
    document_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not _ID.fullmatch(self.entry_id) or not _SHORT.fullmatch(self.short):
            raise ValueError("Glossary entry ID or short form is invalid")
        if (
            not 1 <= len(self.long) <= 160
            or self.long != self.long.strip()
            or not tuple(lexical_token_spans(self.long))
            or any(ord(c) < 32 for c in self.long)
        ):
            raise ValueError(
                "Glossary expansion must be a nonempty single-line expression"
            )
        if (
            len(self.aliases) > 8
            or self.short in self.aliases
            or any(not _ALIAS.fullmatch(alias) for alias in self.aliases)
        ):
            raise ValueError(
                "Glossary aliases must be explicit distinct single-token forms"
            )
        for values, limit in (
            (self.aliases, 8),
            (self.languages, 16),
            (self.document_ids, 100),
        ):
            if (
                len(values) > limit
                or len(values) != len(set(values))
                or any(
                    not value.strip()
                    or len(value) > 192
                    or any(ord(c) < 32 for c in value)
                    for value in values
                )
            ):
                raise ValueError("Glossary entry scope or alias is invalid")

    def applies(self, document_id: str, language: str | None) -> bool:
        return (not self.document_ids or document_id in self.document_ids) and (
            not self.languages or language in self.languages
        )


@dataclass(frozen=True, slots=True)
class ReviewedGlossary:
    """Exact snapshot identity plus supplied entries; no inferred authority."""

    glossary_id: str
    sha256: str
    entries: tuple[ReviewedGlossaryEntry, ...]
    schema_version: int = 1

    def __post_init__(self) -> None:
        if self.schema_version != 1 or not _ID.fullmatch(self.glossary_id):
            raise ValueError("Unsupported glossary version or identity")
        if not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            raise ValueError("Glossary snapshot requires a SHA-256 digest")
        if not 1 <= len(self.entries) <= _MAX_ENTRIES:
            raise ValueError("Glossary entry count is outside supported bounds")
        if len({entry.entry_id for entry in self.entries}) != len(self.entries):
            raise ValueError("Glossary entry IDs must be unique")
        if len(
            {
                (
                    entry.short,
                    entry.long.casefold(),
                    tuple(sorted(entry.languages)),
                    tuple(sorted(entry.document_ids)),
                )
                for entry in self.entries
            }
        ) != len(self.entries):
            raise ValueError("Duplicate glossary definitions in the same scope")
        GlossaryLookup(self)


class GlossaryLookup:
    """Exact surface lookup; bounded ambiguity and no guessed case conversions."""

    def __init__(self, glossary: ReviewedGlossary) -> None:
        index: dict[str, list[ReviewedGlossaryEntry]] = {}
        for entry in sorted(glossary.entries, key=lambda item: item.entry_id):
            for surface in (entry.short, *entry.aliases):
                bucket = index.setdefault(surface, [])
                if len(bucket) >= _MAX_PER_SURFACE:
                    raise ValueError(
                        "Glossary surface exceeds the 16-entry ambiguity ceiling"
                    )
                bucket.append(entry)
        self._index = {surface: tuple(entries) for surface, entries in index.items()}

    def candidates(
        self, surface: str, document_id: str, language: str | None
    ) -> tuple[tuple[str, ...], int]:
        entries = self._index.get(surface, ())
        return tuple(
            entry.entry_id for entry in entries if entry.applies(document_id, language)
        ), len(entries)


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate glossary JSON key")
        result[key] = value
    return result


def _parse_glossary(payload: bytes) -> ReviewedGlossary:
    if not 1 <= len(payload) <= _MAX_BYTES:
        raise ValueError("Glossary exceeds the 256 KiB input ceiling or is empty")
    try:
        data = _GlossaryInput.model_validate(
            json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_object)
        )
    except (UnicodeDecodeError, ValueError, ValidationError, RecursionError) as exc:
        # Do not leak the document contents through validation diagnostics.
        raise ValueError("Reviewed glossary is not valid versioned JSON") from exc
    entries = tuple(
        ReviewedGlossaryEntry(
            entry.entry_id,
            entry.short,
            entry.long,
            tuple(entry.aliases),
            tuple(entry.languages),
            tuple(entry.document_ids),
        )
        for entry in data.entries
    )
    return ReviewedGlossary(
        data.glossary_id,
        hashlib.sha256(payload).hexdigest(),
        entries,
        data.schema_version,
    )


def load_reviewed_glossary(
    path: Path, file_manager: FileManagerFacade
) -> ReviewedGlossary:
    """Read one explicitly selected local file and retain its exact byte digest."""
    if not path.is_file():
        raise ValueError("Reviewed glossary must be a local regular file")
    return _parse_glossary(file_manager.read_file_bounded(path, _MAX_BYTES))
