"""Bounded ordered execution for independent, side-effect-free match partitions."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from itertools import islice
from threading import Event
from typing import TypeVar

from scholion.runner.coordinator import ResourceCoordinator, ResourceRequest

T = TypeVar("T")
R = TypeVar("R")
_MAX_PARTITIONS = 10_000

__all__ = ["MatchingCancelled", "OrderedMatchingExecutor"]


class MatchingCancelled(RuntimeError):
    """A cancelled batch has no publishable result."""


class OrderedMatchingExecutor:
    """Parallelize independent I/O or GIL-releasing work, not shared DB handles.

    Callers must supply bounded partitions and account for the full input/result
    memory in shared_memory_bytes. Match functions must not publish or mutate
    evidence, persistent research, or another worker's state. Thread execution
    does not promise CPU acceleration for pure Python algorithms.
    """

    def __init__(self, coordinator: ResourceCoordinator) -> None:
        self.coordinator = coordinator

    def run(
        self,
        partitions: Sequence[T],
        match: Callable[[T], R],
        *,
        request: ResourceRequest,
        cancel: Event | None = None,
    ) -> tuple[R, ...]:
        if len(partitions) > _MAX_PARTITIONS:
            raise ValueError("Too many matching partitions; split the request")
        self._check_cancel(cancel)
        # Copy only bounded references; workers must not mutate the payloads.
        tasks = tuple(islice(partitions, _MAX_PARTITIONS + 1))
        if not tasks:
            return ()
        if len(tasks) > _MAX_PARTITIONS:
            raise ValueError("Too many matching partitions; split the request")
        request = replace(request, max_workers=min(request.max_workers, len(tasks)))
        results: list[R] = []
        with (
            self.coordinator.reserve(request) as grant,
            ThreadPoolExecutor(max_workers=grant.workers) as pool,
        ):
            for offset in range(0, len(tasks), grant.workers):
                self._check_cancel(cancel)
                self.coordinator.check(grant)
                # Only one wave is in flight: the pool never owns the entire corpus.
                futures = [
                    pool.submit(match, item)
                    for item in tasks[offset : offset + grant.workers]
                ]
                results.extend(future.result() for future in futures)
            self._check_cancel(cancel)
            self.coordinator.check(grant)
        self._check_cancel(cancel)
        return tuple(results)

    @staticmethod
    def _check_cancel(cancel: Event | None) -> None:
        if cancel is not None and cancel.is_set():
            raise MatchingCancelled("Matching cancelled; no partial result published")
