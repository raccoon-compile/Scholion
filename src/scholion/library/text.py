"""Shared deterministic text semantics for transcript retrieval and navigation."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

_TOKEN_PATTERN = re.compile(r"\w+(?:['’]\w+)*", re.UNICODE)


@dataclass(frozen=True, slots=True)
class LexicalToken:
    """Original surface and half-open character offsets in the unchanged input."""

    surface: str
    normalized: str
    start: int
    end: int


def lexical_token_spans(text: str) -> Iterator[LexicalToken]:
    """Use the existing lexical boundaries without losing original spelling."""
    for match in _TOKEN_PATTERN.finditer(text):
        surface = match.group(0)
        yield LexicalToken(surface, surface.casefold(), match.start(), match.end())


def lexical_tokens(text: str) -> tuple[str, ...]:
    """Return the Unicode-aware tokens used by lexical ranking and highlighting."""
    return tuple(match.group(0).casefold() for match in _TOKEN_PATTERN.finditer(text))
