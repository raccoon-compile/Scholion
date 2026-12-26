"""Conservative, segment-local abbreviation candidates; no inferred expansions."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

from scholion.library.text import lexical_token_spans

_SHORT = r"[A-Z][A-Z0-9]{1,9}"
_PAREN_SHORT = re.compile(rf"\(\s*(?P<short>{_SHORT})\s*\)")
_PAREN_LONG = re.compile(rf"\b(?P<short>{_SHORT})\s*\((?P<long>[^()\r\n]{{2,160}})\)")
_SPOKEN_SHORT = re.compile(
    rf",\s*(?:or|also (?:called|known as))\s+(?P<short>{_SHORT})\b", re.IGNORECASE
)
_SPOKEN_LONG = re.compile(
    rf"\b(?P<short>{_SHORT})\s+(?:stands for|is short for)\s+(?P<long>[^.!?;:\r\n]{{2,160}})",
    re.IGNORECASE,
)
_BOUNDARY = re.compile(r"[.!?;:\n()]")


@dataclass(frozen=True, slots=True)
class AbbreviationSpan:
    short: str
    long: str
    start: int
    end: int
    rule: str


def _aligned_suffix(text: str, short: str) -> int | None:
    """Align right-to-left, requiring the first initial to start a word."""
    tokens = tuple(lexical_token_spans(text))
    if not tokens:
        return None
    # Schwartz–Hearst bounds for a local candidate, not an exact implementation.
    maximum = min(len(short) + 5, len(short) * 2)
    start = tokens[max(0, len(tokens) - maximum)].start
    cursor = tokens[-1].end - 1
    for index in range(len(short) - 1, -1, -1):
        character = short[index].casefold()
        while cursor >= start:
            if text[cursor].casefold() == character and (
                index != 0 or cursor == start or not text[cursor - 1].isalnum()
            ):
                break
            cursor -= 1
        if cursor < start:
            return None
        if index == 0:
            # Single-token expansions are intentionally out of scope.
            return (
                cursor if len(tuple(lexical_token_spans(text[cursor:]))) >= 2 else None
            )
        cursor -= 1
    return None


def _preceding(text: str, match: re.Match[str], rule: str) -> AbbreviationSpan | None:
    short = match["short"]
    if not short.isupper():
        return None
    boundary = max(0, match.start() - 160)
    while (
        boundary > 0
        and boundary < match.start()
        and text[boundary - 1].isalnum()
        and text[boundary].isalnum()
    ):
        boundary += 1
    region = text[boundary : match.start()]
    # Do not align across sentence or parenthetical boundaries.
    if separators := tuple(_BOUNDARY.finditer(region)):
        boundary += separators[-1].end()
    candidate = text[boundary : match.start()].rstrip(" ,")
    start = _aligned_suffix(candidate, short)
    if start is None:
        return None
    return AbbreviationSpan(
        short, candidate[start:], boundary + start, match.end(), rule
    )


def _following(text: str, match: re.Match[str], rule: str) -> AbbreviationSpan | None:
    short = match["short"]
    if not short.isupper():
        return None
    long = match["long"]
    tokens = tuple(lexical_token_spans(long))
    if not tokens:
        return None
    if rule == "short-parenthetical-long":
        if _BOUNDARY.search(long) or _aligned_suffix(long, short) != tokens[0].start:
            return None
        return AbbreviationSpan(short, long.strip(), match.start(), match.end(), rule)
    for token in tokens[: min(len(short) * 2, len(short) + 5)]:
        candidate = long[: token.end]
        if _aligned_suffix(candidate, short) == tokens[0].start:
            return AbbreviationSpan(
                short,
                candidate.strip(),
                match.start(),
                match.start("long") + token.end,
                rule,
            )
    return None


def abbreviation_spans(text: str) -> Iterator[AbbreviationSpan]:
    """Detect explicitly signalled uppercase short/long forms in one segment."""
    for pattern, rule in (
        (_PAREN_SHORT, "long-parenthetical-short"),
        (_SPOKEN_SHORT, "long-or-short"),
    ):
        for match in pattern.finditer(text):
            if candidate := _preceding(text, match, rule):
                yield candidate
    for pattern, rule in (
        (_PAREN_LONG, "short-parenthetical-long"),
        (_SPOKEN_LONG, "short-stands-for-long"),
    ):
        for match in pattern.finditer(text):
            if candidate := _following(text, match, rule):
                yield candidate
