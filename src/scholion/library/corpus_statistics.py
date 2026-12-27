"""Deterministic exploratory association and contrast scores for lexical counts."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class CollocationStatistics:
    left_frequency: int
    right_frequency: int
    log_dice: float


@dataclass(frozen=True, slots=True)
class KeynessStatistics:
    focus_count: int
    reference_count: int
    focus_per_1000: float
    reference_per_1000: float
    likelihood_ratio: float
    log_ratio: float
    direction: Literal["focus", "reference", "equal"]


def collocation_statistics(
    pair_count: int, left_frequency: int, right_frequency: int
) -> CollocationStatistics:
    """Rychlý's logDice for observed ordered adjacent lexical pairs."""
    if not 0 < pair_count <= min(left_frequency, right_frequency):
        raise ValueError("Invalid collocation counts")
    return CollocationStatistics(
        left_frequency,
        right_frequency,
        14 + math.log2(2 * pair_count / (left_frequency + right_frequency)),
    )


def keyness_statistics(
    focus_count: int, reference_count: int, focus_tokens: int, reference_tokens: int
) -> KeynessStatistics:
    """Full 2×2 G²; finite effect size with 0.5 added to each cell."""
    if (
        focus_tokens <= 0
        or reference_tokens <= 0
        or not 0 <= focus_count <= focus_tokens
        or not 0 <= reference_count <= reference_tokens
    ):
        raise ValueError("Invalid comparison counts")
    difference = focus_count * reference_tokens - reference_count * focus_tokens
    direction: Literal["focus", "reference", "equal"] = (
        "focus" if difference > 0 else "reference" if difference < 0 else "equal"
    )
    # Use both token and non-token cells, omitting zero observed cells
    # (limiting value 0 log(0/E) = 0). No p-value or independence claim.
    total_tokens = focus_tokens + reference_tokens
    term_total = focus_count + reference_count
    cells = (
        (focus_count, focus_tokens, term_total),
        (reference_count, reference_tokens, term_total),
        (focus_tokens - focus_count, focus_tokens, total_tokens - term_total),
        (
            reference_tokens - reference_count,
            reference_tokens,
            total_tokens - term_total,
        ),
    )
    score = (
        max(
            0.0,
            2
            * math.fsum(
                observed * math.log(observed * total_tokens / (row * column))
                for observed, row, column in cells
                if observed
            ),
        )
        if difference
        else 0.0
    )
    return KeynessStatistics(
        focus_count,
        reference_count,
        1000 * focus_count / focus_tokens,
        1000 * reference_count / reference_tokens,
        score,
        math.log2(
            ((focus_count + 0.5) / (focus_tokens + 1))
            / ((reference_count + 0.5) / (reference_tokens + 1))
        ),
        direction,
    )
