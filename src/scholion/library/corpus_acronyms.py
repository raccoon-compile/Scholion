"""Conservative, segment-local abbreviation candidates; no inferred expansions."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass

from scholion.library.text import lexical_token_spans

_SHORT = r"[^\W\d_][^\W_]{1,9}"
_PAREN_SHORT = re.compile(rf"\(\s*(?P<short>{_SHORT})\s*\)")
_PAREN_LONG = re.compile(rf"\b(?P<short>{_SHORT})\s*\((?P<long>[^()\r\n]{{2,160}})\)")
_EN_SHORT = re.compile(
    rf",?\s+(?:or|also (?:called|known as)|abbreviated as|hereafter)\s+(?P<short>{_SHORT})\b",
    re.IGNORECASE,
)
_EN_LONG = re.compile(
    rf"\b(?P<short>{_SHORT})\s+(?:stands for|is (?:an? acronym|short|an abbreviation) for)\s+(?P<long>[^.!?;:\r\n]{{2,160}})",
    re.IGNORECASE,
)
_FR_SHORT = re.compile(
    rf",?\s+(?:ou|aussi appel(?:é|ée)|abrégé en|en abrégé)\s+(?P<short>{_SHORT})\b",
    re.IGNORECASE,
)
_FR_LONG = re.compile(
    rf"\b(?P<short>{_SHORT})\s+(?:signifie|est (?:le sigle|l['’]abréviation) de)\s+(?P<long>[^.!?;:\r\n]{{2,160}})",
    re.IGNORECASE,
)
_ES_SHORT = re.compile(
    rf",?\s+(?:o|también (?:llamad[oa]|conocid[oa]) como|abreviad[oa] como)\s+(?P<short>{_SHORT})\b",
    re.IGNORECASE,
)
_ES_LONG = re.compile(
    rf"\b(?P<short>{_SHORT})\s+(?:significa|son las siglas de|es la abreviatura de)\s+(?P<long>[^.!?;:\r\n]{{2,160}})",
    re.IGNORECASE,
)
_DE_SHORT = re.compile(
    rf",?\s+(?:oder|abgekürzt)\s+(?P<short>{_SHORT})\b", re.IGNORECASE
)
_DE_LONG = re.compile(
    rf"\b(?P<short>{_SHORT})\s+(?:steht für|ist die Abkürzung für)\s+(?P<long>[^.!?;:\r\n]{{2,160}})",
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


def _alignment_character(char: str) -> str:
    # For candidate generation only: allow accented initials while retaining
    # original canonical code points and exact quoted spans.
    return "".join(
        part
        for part in unicodedata.normalize("NFD", char.casefold())
        if not unicodedata.category(part).startswith("M")
    )


def _aligned_suffix(text: str, short: str) -> int | None:
    """Align right-to-left, requiring the first initial to start a word."""
    tokens = tuple(lexical_token_spans(text))
    if not tokens:
        return None
    # Schwartz–Hearst bounds for a local candidate, not an exact implementation.
    maximum = min(len(short) + 5, len(short) * 2)
    start = tokens[max(0, len(tokens) - maximum)].start
    cursor = tokens[-1].end - 1
    word_starts = {token.start for token in tokens}
    for index in range(len(short) - 1, -1, -1):
        character = _alignment_character(short[index])
        while cursor >= start:
            if _alignment_character(text[cursor]) == character and (
                index != 0 or cursor in word_starts
            ):
                break
            cursor -= 1
        if cursor < start or (index == len(short) - 1 and cursor < tokens[-1].start):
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
    if not short[0].isalpha() or not short.isupper():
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
    if not short[0].isalpha() or not short.isupper():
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


def abbreviation_spans(
    text: str, *, language: str | None = "en"
) -> Iterator[AbbreviationSpan]:
    """Detect explicitly signalled short/long forms; unknown languages use parentheses only."""
    language_base = (language or "").casefold().split("-", 1)[0]
    preceding = [(_PAREN_SHORT, "long-parenthetical-short")]
    following = [(_PAREN_LONG, "short-parenthetical-long")]
    cues = {
        "en": ((_EN_SHORT, "long-or-short"), (_EN_LONG, "short-stands-for-long")),
        "fr": ((_FR_SHORT, "long-or-short-fr"), (_FR_LONG, "short-stands-for-long-fr")),
        "es": ((_ES_SHORT, "long-or-short-es"), (_ES_LONG, "short-stands-for-long-es")),
        "de": ((_DE_SHORT, "long-or-short-de"), (_DE_LONG, "short-stands-for-long-de")),
    }
    if pair := cues.get(language_base):
        preceding.append(pair[0])
        following.append(pair[1])
    for pattern, rule in preceding:
        for match in pattern.finditer(text):
            if candidate := _preceding(text, match, rule):
                yield candidate
    for pattern, rule in following:
        for match in pattern.finditer(text):
            if candidate := _following(text, match, rule):
                yield candidate
