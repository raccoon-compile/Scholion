"""Explicitly supplied, user-reviewed glossary snapshots for candidate lookup.

A reviewed entry is supplied knowledge, never a transcript quotation or a
confirmation that every mention of its short form has that meaning.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from scholion.core.file_manager_facade import FileManagerFacade
from scholion.library.text import lexical_token_spans

_MAX_BYTES = 256 * 1024
_MAX_ENTRIES = 512
_MAX_PER_SURFACE = 16
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_MAX_SURFACE_CHARS = 64


def _valid_surface(value: str) -> bool:
    """Accept explicitly reviewed Unicode spellings, not automatic guesses."""
    return (
        1 <= len(value) <= _MAX_SURFACE_CHARS
        and value == value.strip()
        and any(char.isalnum() for char in value)
        and all(
            char == " " or unicodedata.category(char)[0] not in {"C", "Z"}
            for char in value
        )
    )


def _word_character(char: str) -> bool:
    return char == "_" or char.isalnum() or unicodedata.category(char).startswith("M")


@dataclass(frozen=True, slots=True)
class LiteralMention:
    surface: str
    start: int
    end: int
    entry_ids: tuple[str, ...]


class _TrieNode:
    def __init__(self) -> None:
        self.children: dict[str, _TrieNode] = {}
        self.surface: str | None = None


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
        if not _ID.fullmatch(self.entry_id) or not _valid_surface(self.short):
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
            or any(not _valid_surface(alias) for alias in self.aliases)
        ):
            raise ValueError(
                "Glossary aliases must be distinct literal expressions of up to 64 characters"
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
        self._root = _TrieNode()
        for surface in self._index:
            node = self._root
            for char in surface:
                node = node.children.setdefault(char, _TrieNode())
            node.surface = surface

    def candidates(
        self, surface: str, document_id: str, language: str | None
    ) -> tuple[tuple[str, ...], int]:
        entries = self._index.get(surface, ())
        return tuple(
            entry.entry_id for entry in entries if entry.applies(document_id, language)
        ), len(entries)

    def scan(
        self, text: str, document_id: str, language: str | None, budget: int
    ) -> tuple[tuple[LiteralMention, ...], int]:
        """Bounded, exact code-point lookup, retaining distinct literal spans."""
        work = 0
        matches: list[LiteralMention] = []

        def charge(amount: int = 1) -> None:
            nonlocal work
            work += amount
            if work > budget:
                raise ValueError("Scope exceeds the bounded analysis work ceiling")

        for start, char in enumerate(text):
            charge()
            if (
                start
                and _word_character(char)
                and (
                    _word_character(text[start - 1])
                    or (
                        start >= 2
                        and text[start - 1] in "'’"
                        and _word_character(text[start - 2])
                    )
                )
            ):
                continue
            node = self._root
            for end in range(start, min(len(text), start + _MAX_SURFACE_CHARS)):
                charge()
                child = node.children.get(text[end])
                if child is None:
                    break
                node = child
                if node.surface is None:
                    continue
                stop = end + 1
                if (
                    stop < len(text)
                    and _word_character(text[end])
                    and (
                        _word_character(text[stop])
                        or (
                            stop + 1 < len(text)
                            and text[stop] in "'’"
                            and _word_character(text[stop + 1])
                        )
                    )
                ):
                    continue
                entries, comparisons = self.candidates(
                    node.surface, document_id, language
                )
                charge(comparisons)
                if entries:
                    matches.append(LiteralMention(node.surface, start, stop, entries))
        return tuple(matches), work


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate glossary JSON key")
        result[key] = value
    return result


def parse_reviewed_glossary(payload: bytes) -> ReviewedGlossary:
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
    return parse_reviewed_glossary(file_manager.read_file_bounded(path, _MAX_BYTES))
