"""Process-shared budget admission for bounded, in-process research work.

The lease ledger is disposable execution state, never research or evidence authority.
Only participating workers are coordinated; a reservation is not OS enforcement.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import uuid4

import psutil

from scholion.runner.models import ExecutionPolicy, ProcessingProfile, RunnerResources
from scholion.runner.policy import RunnerPolicyPlanner

_MAX_WORKERS = 64
_MAX_INTEGER = (1 << 63) - 1
_SCHEMA_VERSION = 1

__all__ = [
    "ResourceBudgetUnavailable",
    "ResourceCoordinationError",
    "ResourceCoordinator",
    "ResourceGrant",
    "ResourceRequest",
]


class ResourceCoordinationError(RuntimeError):
    """The shared ledger or a reservation cannot be used safely."""


class ResourceBudgetUnavailable(ResourceCoordinationError):
    """The current shared budget cannot admit or continue the requested work."""


class ResourceInspector(Protocol):
    def inspect(self) -> RunnerResources: ...


class PrivateDirectoryProvisioner(Protocol):
    def ensure_directory_exists(
        self, directory_path: str | Path, *, private: bool = False
    ) -> None: ...


def _positive_int(value: int, field: str, maximum: int = _MAX_INTEGER) -> None:
    if type(value) is not int or not 1 <= value <= maximum:
        raise ValueError(f"{field} must be a positive bounded integer")


@dataclass(frozen=True, slots=True)
class ResourceRequest:
    """Conservative caller-supplied peak budget, including retained input/output.

    Workers are in-process; the caller must bound their native thread use and memory.
    A request can be admitted with fewer workers, never a different algorithm.
    """

    max_workers: int
    cpu_threads_per_worker: int
    memory_bytes_per_worker: int
    shared_memory_bytes: int

    def __post_init__(self) -> None:
        _positive_int(self.max_workers, "max_workers", _MAX_WORKERS)
        _positive_int(self.cpu_threads_per_worker, "cpu_threads_per_worker")
        _positive_int(self.memory_bytes_per_worker, "memory_bytes_per_worker")
        _positive_int(self.shared_memory_bytes, "shared_memory_bytes")
        if self.shared_memory_bytes + self.memory_bytes_per_worker > _MAX_INTEGER:
            raise ValueError("one worker and shared memory exceed the ledger range")


@dataclass(frozen=True, slots=True)
class ResourceGrant:
    """Immutable receipt for the admitted worker count and budget."""

    reservation_id: str
    workers: int
    cpu_threads: int
    memory_bytes: int

    def __post_init__(self) -> None:
        if not self.reservation_id:
            raise ValueError("reservation identifier cannot be empty")
        _positive_int(self.workers, "workers", _MAX_WORKERS)
        _positive_int(self.cpu_threads, "cpu_threads")
        _positive_int(self.memory_bytes, "memory_bytes")


@dataclass(frozen=True, slots=True)
class _Owner:
    pid: int
    started_at: float

    @classmethod
    def current(cls) -> _Owner:
        pid = os.getpid()
        return cls(pid, psutil.Process(pid).create_time())

    def is_active(self) -> bool:
        try:
            return psutil.Process(self.pid).create_time() == self.started_at
        except psutil.NoSuchProcess:
            return False
        except psutil.AccessDenied:
            # Uncertain ownership must continue consuming the reservation.
            return True


@dataclass(frozen=True, slots=True)
class _Usage:
    cpu_threads: int
    memory_bytes: int


class ResourceCoordinator:
    """Atomic admission among participants sharing one private, local ledger.

    Ledger participants must run in the same user/host/PID namespace. Leases are
    reclaimed only after the in-process owner dies or its PID has been reused.
    Do not use for work that can outlive its owner (e.g. external worker processes).
    """

    def __init__(
        self,
        database_path: Path,
        *,
        inspector: ResourceInspector,
        planner: RunnerPolicyPlanner,
        directories: PrivateDirectoryProvisioner,
    ) -> None:
        self.database_path = database_path.expanduser().resolve()
        self.inspector = inspector
        self.planner = planner
        directories.ensure_directory_exists(self.database_path.parent, private=True)
        self._initialize()

    @contextmanager
    def _transaction(
        self, *, initializing: bool = False
    ) -> Iterator[sqlite3.Connection]:
        try:
            with (
                closing(sqlite3.connect(self.database_path, timeout=2.0)) as conn,
                conn,
            ):
                conn.execute("BEGIN IMMEDIATE")
                if (
                    not initializing
                    and conn.execute("PRAGMA user_version").fetchone()[0]
                    != _SCHEMA_VERSION
                ):
                    raise ResourceCoordinationError(
                        "Unsupported resource ledger schema"
                    )
                yield conn
        except sqlite3.Error as exc:
            raise ResourceCoordinationError(
                "Shared resource ledger unavailable; no uncoordinated fallback"
            ) from exc

    def _initialize(self) -> None:
        with self._transaction(initializing=True) as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version == _SCHEMA_VERSION:
                return
            if version != 0:
                raise ResourceCoordinationError("Unsupported resource ledger schema")
            conn.execute(
                """CREATE TABLE reservations (
                    reservation_id TEXT PRIMARY KEY,
                    pid INTEGER NOT NULL CHECK (pid > 0),
                    started_at REAL NOT NULL CHECK (started_at > 0),
                    workers INTEGER NOT NULL CHECK (workers BETWEEN 1 AND 64),
                    cpu_threads INTEGER NOT NULL CHECK (cpu_threads > 0),
                    memory_bytes INTEGER NOT NULL CHECK (memory_bytes > 0)
                ) STRICT"""
            )
            conn.execute("PRAGMA user_version = 1")

    @staticmethod
    def _usage(conn: sqlite3.Connection) -> _Usage:
        cpu_threads = memory_bytes = 0
        rows = conn.execute(
            "SELECT reservation_id, pid, started_at, cpu_threads, memory_bytes FROM reservations"
        ).fetchall()
        for token, pid, started_at, cpu, memory in rows:
            if _Owner(pid, started_at).is_active():
                cpu_threads += cpu
                memory_bytes += memory
            else:
                conn.execute(
                    "DELETE FROM reservations WHERE reservation_id = ?", (token,)
                )
        return _Usage(cpu_threads, memory_bytes)

    def _budget(self) -> ExecutionPolicy:
        # This profile selects no model or strategy; the existing planner's
        # CPU/RAM ceilings are independent of analysis method.
        return self.planner.plan(self.inspector.inspect(), ProcessingProfile.BALANCED)

    @staticmethod
    def _grant(
        request: ResourceRequest, budget: ExecutionPolicy, used: _Usage
    ) -> ResourceGrant:
        cpu = min(budget.cpu_threads, _MAX_INTEGER) - used.cpu_threads
        memory = min(budget.memory_budget_bytes, _MAX_INTEGER) - used.memory_bytes
        workers = min(
            request.max_workers,
            cpu // request.cpu_threads_per_worker,
            (memory - request.shared_memory_bytes) // request.memory_bytes_per_worker,
        )
        if workers < 1:
            raise ResourceBudgetUnavailable("No worker fits the current shared budget")
        return ResourceGrant(
            reservation_id=uuid4().hex,
            workers=workers,
            cpu_threads=workers * request.cpu_threads_per_worker,
            memory_bytes=request.shared_memory_bytes
            + workers * request.memory_bytes_per_worker,
        )

    @contextmanager
    def reserve(self, request: ResourceRequest) -> Iterator[ResourceGrant]:
        """Admit atomically; release on success or failure, without unbounded waits."""
        owner = _Owner.current()
        with self._transaction() as conn:
            used = self._usage(conn)
            grant = self._grant(request, self._budget(), used)
            conn.execute(
                "INSERT INTO reservations VALUES (?, ?, ?, ?, ?, ?)",
                (
                    grant.reservation_id,
                    owner.pid,
                    owner.started_at,
                    grant.workers,
                    grant.cpu_threads,
                    grant.memory_bytes,
                ),
            )
        try:
            yield grant
        finally:
            self._release(grant, owner)

    def _release(self, grant: ResourceGrant, owner: _Owner) -> None:
        if _Owner.current() != owner:
            raise ResourceCoordinationError("Cannot release another owner's budget")
        with self._transaction() as conn:
            updated = conn.execute(
                "DELETE FROM reservations WHERE reservation_id = ? AND pid = ? AND started_at = ?",
                (grant.reservation_id, owner.pid, owner.started_at),
            )
            if updated.rowcount != 1:
                raise ResourceCoordinationError("Resource reservation is missing")

    def check(self, grant: ResourceGrant) -> None:
        """Fail closed at a partition boundary if pressure has changed.

        This is conservative: currently available memory can already include
        allocations covered by the active reservations. It is not an RSS monitor.
        """
        owner = _Owner.current()
        with self._transaction() as conn:
            used = self._usage(conn)
            row = conn.execute(
                "SELECT pid, started_at, workers, cpu_threads, memory_bytes FROM reservations WHERE reservation_id = ?",
                (grant.reservation_id,),
            ).fetchone()
            if row != (
                owner.pid,
                owner.started_at,
                grant.workers,
                grant.cpu_threads,
                grant.memory_bytes,
            ):
                raise ResourceCoordinationError("Resource reservation is invalid")
            budget = self._budget()
            if (
                used.cpu_threads > budget.cpu_threads
                or used.memory_bytes > budget.memory_budget_bytes
            ):
                raise ResourceBudgetUnavailable("Shared resource budget decreased")
