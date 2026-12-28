from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from threading import Barrier, Event
from types import SimpleNamespace

import psutil
import pytest

from scholion.runner.coordinator import (
    ResourceBudgetUnavailable,
    ResourceCoordinationError,
    ResourceCoordinator,
    ResourceGrant,
    ResourceRequest,
)
from scholion.runner.parallel_matching import (
    MatchingCancelled,
    OrderedMatchingExecutor,
)
from scholion.runner.policy import RunnerPolicyPlanner
from scholion.runner.tests.test_policy import resources


class Directories:
    def ensure_directory_exists(self, directory_path, *, private=False):
        assert private
        Path(directory_path).mkdir(parents=True, exist_ok=True)


def coordinator(path, *, cpu=4, memory=1000, planner=None):
    inspector = SimpleNamespace(inspect=lambda: resources(cpus=cpu, memory=memory))
    return ResourceCoordinator(
        path,
        inspector=inspector,
        planner=planner or RunnerPolicyPlanner(memory_budget_fraction=1),
        directories=Directories(),
    )


def request(workers=4, cpu=1, memory=100, shared=100):
    return ResourceRequest(workers, cpu, memory, shared)


def rows(path):
    with closing(sqlite3.connect(path)) as conn:
        return conn.execute(
            "SELECT reservation_id, pid, started_at, workers, cpu_threads, memory_bytes FROM reservations"
        ).fetchall()


@pytest.mark.parametrize(
    "args",
    [
        (0, 1, 1, 1),
        (65, 1, 1, 1),
        (True, 1, 1, 1),
        (1.5, 1, 1, 1),
        (1, 0, 1, 1),
        (1, 1, 0, 1),
        (1, 1, 1, 0),
        (1, 2**63, 1, 1),
        (1, 1, 2**63 - 1, 1),
    ],
)
def test_invalid_resource_contracts(args):
    with pytest.raises(ValueError):
        ResourceRequest(*args)


def test_immutable_slotted_request_and_grant(tmp_path):
    demand = request(2)
    assert not hasattr(demand, "__dict__")
    with pytest.raises(FrozenInstanceError):
        demand.max_workers = 3
    c = coordinator(tmp_path / "coord.db")
    with c.reserve(demand) as grant:
        assert not hasattr(grant, "__dict__")
        with pytest.raises(FrozenInstanceError):
            grant.workers = 3
        assert (grant.workers, grant.cpu_threads, grant.memory_bytes) == (2, 2, 300)
        assert rows(c.database_path) == [
            (
                grant.reservation_id,
                os.getpid(),
                psutil.Process().create_time(),
                2,
                2,
                300,
            )
        ]
    assert rows(c.database_path) == []


@pytest.mark.parametrize(
    "grant",
    [
        ("", 1, 1, 1),
        ("id", 0, 1, 1),
        ("id", 65, 1, 1),
        ("id", 1, 0, 1),
        ("id", 1, 1, 0),
    ],
)
def test_invalid_grants(grant):
    with pytest.raises(ValueError):
        ResourceGrant(*grant)


@pytest.mark.parametrize(
    ("cpus", "mem", "demand", "expected"),
    [
        (8, 1000, request(2), (2, 2, 300)),
        (4, 1000, request(8, cpu=2), (2, 4, 300)),
        (8, 450, request(8), (3, 3, 400)),
        (8, 200, request(8), (1, 1, 200)),
        (1, 1000, request(8), (1, 1, 200)),
        (8, 199, request(8), None),
        (1, 1000, request(8, cpu=2), None),
        (8, 0, request(8), None),
    ],
)
def test_exact_admission_boundaries(tmp_path, cpus, mem, demand, expected):
    c = coordinator(tmp_path / "coord.db", cpu=cpus, memory=mem)
    if expected is None:
        with pytest.raises(ResourceBudgetUnavailable), c.reserve(demand):
            pytest.fail("infeasible request admitted")
    else:
        with c.reserve(demand) as grant:
            assert (grant.workers, grant.cpu_threads, grant.memory_bytes) == expected
    assert rows(c.database_path) == []


def test_two_coordinators_share_aggregate_caps_and_release(tmp_path):
    p = tmp_path / "coord.db"
    plan = RunnerPolicyPlanner(
        memory_budget_fraction=0.5, max_cpu_threads=4, max_memory_bytes=500
    )
    a, b = (coordinator(p, cpu=8, memory=1200, planner=plan) for _ in range(2))
    with a.reserve(request(2)) as first:
        assert first.workers == 2
        with b.reserve(request(4)) as second:
            assert (second.workers, second.cpu_threads, second.memory_bytes) == (
                1,
                1,
                200,
            )
            with pytest.raises(ResourceBudgetUnavailable), a.reserve(request(1)):
                pytest.fail("aggregate limit exceeded")
        with b.reserve(request(1)) as third:
            assert third.reservation_id != second.reservation_id
    assert rows(p) == []


def test_atomic_contenders_cannot_both_claim_last_capacity(tmp_path):
    p = tmp_path / "coord.db"
    started, outcome = Barrier(2), Barrier(2)

    def contender():
        c = coordinator(p, cpu=1)
        started.wait(timeout=5)
        try:
            with c.reserve(request(1)):
                outcome.wait(timeout=5)
                return "admitted"
        except ResourceBudgetUnavailable:
            outcome.wait(timeout=5)
            return "denied"

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(contender) for _ in range(2)]
        assert sorted(f.result(timeout=10) for f in futures) == ["admitted", "denied"]
    assert rows(p) == []


def test_process_shared_lease_and_crash_recovery(tmp_path):
    p = tmp_path / "coord.db"
    c = coordinator(p, cpu=1)
    # A real separately launched process holds a reservation, then exits without
    # releasing it. Use the same ledger and same process-visible budget.
    script = """
import sys
from pathlib import Path
from scholion.runner.tests.test_coordinator import coordinator, request
c = coordinator(Path(sys.argv[1]), cpu=1)
with c.reserve(request(1)):
    print("held", flush=True)
    sys.stdin.readline()
    import os
    os._exit(0)
"""
    with (
        subprocess.Popen(
            [sys.executable, "-c", script, str(p)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[3])},
        ) as process,
        ThreadPoolExecutor(max_workers=1) as reader,
    ):
        try:
            assert (
                reader.submit(process.stdout.readline).result(timeout=10).strip()
                == "held"
            )
            with pytest.raises(ResourceBudgetUnavailable), c.reserve(request(1)):
                pytest.fail("other process owns remaining capacity")
            token, _, _, workers, cpu, memory = rows(p)[0]
            with pytest.raises(ResourceCoordinationError, match="invalid"):
                c.check(ResourceGrant(token, workers, cpu, memory))
            process.stdin.write("exit\n")
            process.stdin.flush()
            assert process.wait(timeout=5) == 0
        finally:
            if process.poll() is None:
                process.kill()
    assert len(rows(p)) == 1
    with c.reserve(request(1)) as grant:
        assert rows(p)[0][0] == grant.reservation_id
        assert len(rows(p)) == 1
    assert rows(p) == []


def test_stale_pid_and_unknown_owner_are_distinguished(tmp_path, monkeypatch):
    p = tmp_path / "coord.db"
    c = coordinator(p, cpu=1)
    now = psutil.Process().create_time()
    with closing(sqlite3.connect(p)) as conn, conn:
        conn.execute(
            "INSERT INTO reservations VALUES (?, ?, ?, ?, ?, ?)",
            ("reused", os.getpid(), now - 1, 1, 1, 200),
        )
    with c.reserve(request(1)):
        assert len(rows(p)) == 1
    # AccessDenied is ambiguous and must not free an active reservation.
    with closing(sqlite3.connect(p)) as conn, conn:
        conn.execute(
            "INSERT INTO reservations VALUES (?, ?, ?, ?, ?, ?)",
            ("unknown", 999999, now, 1, 1, 200),
        )
    real_process = psutil.Process

    def get_process(pid):
        if pid == 999999:
            raise psutil.AccessDenied(pid)
        return real_process(pid)

    monkeypatch.setattr(psutil, "Process", get_process)
    with pytest.raises(ResourceBudgetUnavailable), c.reserve(request(1)):
        pytest.fail("unknown owner must retain its lease")
    assert rows(p)[0][0] == "unknown"


def test_check_revalidates_identity_and_current_budget(tmp_path):
    c = coordinator(tmp_path / "coord.db")
    with c.reserve(request(2)) as grant:
        c.check(grant)
        for forged in (
            replace(grant, reservation_id="different"),
            replace(grant, workers=1),
            replace(grant, cpu_threads=1),
            replace(grant, memory_bytes=1),
        ):
            with pytest.raises(ResourceCoordinationError, match="invalid"):
                c.check(forged)
        c.inspector.inspect = lambda: resources(cpus=1, memory=1000)
        with pytest.raises(ResourceBudgetUnavailable, match="decreased"):
            c.check(grant)
        c.inspector.inspect = lambda: resources(cpus=4, memory=299)
        with pytest.raises(ResourceBudgetUnavailable, match="decreased"):
            c.check(grant)
    assert rows(c.database_path) == []


def test_release_on_exception_and_missing_lease_fail_closed(tmp_path):
    c = coordinator(tmp_path / "coord.db")
    with pytest.raises(RuntimeError, match="worker failure"), c.reserve(request(1)):
        raise RuntimeError("worker failure")
    assert rows(c.database_path) == []
    with (
        pytest.raises(ResourceCoordinationError, match="missing"),
        c.reserve(request(1)),
        closing(sqlite3.connect(c.database_path)) as conn,
        conn,
    ):
        conn.execute("DELETE FROM reservations")
    assert rows(c.database_path) == []


def test_schema_version_and_corrupt_ledger_are_not_reset(tmp_path):
    p = tmp_path / "coord.db"
    existing = coordinator(p)
    with closing(sqlite3.connect(p)) as conn, conn:
        conn.execute("PRAGMA user_version = 2")
    with (
        pytest.raises(ResourceCoordinationError, match="Unsupported"),
        existing.reserve(request()),
    ):
        pytest.fail("stale coordinator must refuse unsupported schema")
    with pytest.raises(ResourceCoordinationError, match="Unsupported"):
        coordinator(p)
    with closing(sqlite3.connect(p)) as conn:
        assert conn.execute("PRAGMA user_version").fetchone() == (2,)
    broken = tmp_path / "broken.db"
    broken.write_bytes(b"not sqlite")
    with pytest.raises(ResourceCoordinationError, match="unavailable"):
        coordinator(broken)
    assert broken.read_bytes() == b"not sqlite"


def test_matching_overlap_stable_order_and_worker_ceiling(tmp_path):
    c = coordinator(tmp_path / "coord.db", cpu=2)
    executor = OrderedMatchingExecutor(c)
    pair = Barrier(2)
    second_complete = Event()

    def match(item):
        index, text = item
        if index < 2:
            pair.wait(timeout=5)
            if index == 0:
                assert second_complete.wait(timeout=5)
            else:
                second_complete.set()
        return index, "term" in text

    items = [(0, "term"), (1, "none"), (2, "term"), (3, "term")]
    assert executor.run(items, match, request=request(4)) == (
        (0, True),
        (1, False),
        (2, True),
        (3, True),
    )
    assert rows(c.database_path) == []
    single = coordinator(c.database_path, cpu=1)
    assert OrderedMatchingExecutor(single).run(
        items, lambda item: (item[0], "term" in item[1]), request=request(4)
    ) == ((0, True), (1, False), (2, True), (3, True))


def test_match_failure_waits_for_other_workers_and_releases(tmp_path):
    c = coordinator(tmp_path / "coord.db", cpu=2)
    executor = OrderedMatchingExecutor(c)
    pair = Barrier(2)
    observed = Event()

    def match(item):
        pair.wait(timeout=5)
        if item == 0:
            raise ValueError("matching failed")
        assert len(rows(c.database_path)) == 1
        observed.set()
        return item

    with pytest.raises(ValueError, match="matching failed"):
        executor.run([0, 1, 2], match, request=request(2))
    assert observed.is_set()
    assert rows(c.database_path) == []


def test_cancel_preflight_and_mid_batch_no_partial_result(tmp_path):
    c = coordinator(tmp_path / "coord.db", cpu=1)
    executor = OrderedMatchingExecutor(c)
    cancel = Event()
    cancel.set()
    with pytest.raises(MatchingCancelled):
        executor.run([], lambda item: item, request=request(), cancel=cancel)
    cancel.clear()
    seen = []

    def match(item):
        seen.append(item)
        cancel.set()
        return item

    with pytest.raises(MatchingCancelled):
        executor.run([1, 2, 3], match, request=request(), cancel=cancel)
    assert seen == [1]
    assert rows(c.database_path) == []


def test_pressure_stops_matching_without_partial_result(tmp_path):
    c = coordinator(tmp_path / "coord.db", cpu=1)
    executor = OrderedMatchingExecutor(c)
    seen = []

    def match(item):
        seen.append(item)
        c.inspector.inspect = lambda: resources(cpus=1, memory=199)
        return item

    with pytest.raises(ResourceBudgetUnavailable):
        executor.run([1, 2, 3], match, request=request(1))
    assert seen == [1]
    assert rows(c.database_path) == []


def test_empty_and_partition_boundaries(tmp_path):
    c = coordinator(tmp_path / "coord.db", cpu=1)
    executor = OrderedMatchingExecutor(c)
    assert executor.run([], lambda item: item, request=request()) == ()
    with pytest.raises(ValueError, match="Too many"):
        executor.run(range(10_001), lambda item: item, request=request())
    assert rows(c.database_path) == []


def test_three_leases_sum_cpu_not_only_last_row(tmp_path):
    path = tmp_path / "coord.db"
    a, b, c = (coordinator(path, cpu=2, memory=10_000) for _ in range(3))
    with (
        a.reserve(request(1)),
        b.reserve(request(1)),
        pytest.raises(ResourceBudgetUnavailable),
        c.reserve(request(1)),
    ):
        pytest.fail("both existing CPU reservations must consume capacity")


def test_nested_private_directory_and_exact_contract_upper_bounds(tmp_path):
    path = tmp_path / "private" / "coord.db"
    c = coordinator(path)
    assert path.exists()
    assert c.database_path == path
    maximum = 2**63 - 1
    assert ResourceRequest(64, maximum, maximum - 1, 1).max_workers == 64
    assert ResourceGrant("id", 64, maximum, maximum).memory_bytes == maximum


def test_other_owner_cannot_release_existing_lease(tmp_path):
    from scholion.runner.coordinator import _Owner

    c = coordinator(tmp_path / "coord.db")
    with c.reserve(request(1)) as grant:
        with pytest.raises(ResourceCoordinationError, match="another owner"):
            c._release(grant, _Owner(os.getpid() + 1, psutil.Process().create_time()))
        assert len(rows(c.database_path)) == 1
        c.check(grant)
    assert rows(c.database_path) == []


def test_last_wave_cancellation_and_pressure_never_return_success(tmp_path):
    c = coordinator(tmp_path / "coord.db", cpu=1)
    executor = OrderedMatchingExecutor(c)
    cancel = Event()

    def cancelled(item):
        cancel.set()
        return item

    with pytest.raises(MatchingCancelled):
        executor.run([1], cancelled, request=request(1), cancel=cancel)

    def pressured(item):
        c.inspector.inspect = lambda: resources(cpus=1, memory=199)
        return item

    with pytest.raises(ResourceBudgetUnavailable):
        executor.run([1], pressured, request=request(1))
    assert rows(c.database_path) == []


def test_cancel_during_release_is_observed_before_return(tmp_path, monkeypatch):
    c = coordinator(tmp_path / "coord.db", cpu=1)
    executor = OrderedMatchingExecutor(c)
    cancel = Event()
    release = c._release

    def release_then_cancel(*args):
        release(*args)
        cancel.set()

    monkeypatch.setattr(c, "_release", release_then_cancel)
    with pytest.raises(MatchingCancelled):
        executor.run([1], lambda item: item, request=request(1), cancel=cancel)
    assert rows(c.database_path) == []


def test_matching_partition_limit_accepts_exact_bound_and_refuses_misreported_sequence(
    tmp_path, monkeypatch
):
    from scholion.runner import parallel_matching

    assert parallel_matching._MAX_PARTITIONS == 10_000
    monkeypatch.setattr(parallel_matching, "_MAX_PARTITIONS", 3)
    c = coordinator(tmp_path / "coord.db", cpu=2)
    executor = OrderedMatchingExecutor(c)
    assert executor.run([1, 2, 3], lambda item: item, request=request()) == (1, 2, 3)

    class Misreported:
        iterations = 0

        def __len__(self):
            return 2

        def __iter__(self):
            for item in range(10):
                self.iterations += 1
                yield item

    data = Misreported()
    with pytest.raises(ValueError, match="Too many matching partitions"):
        executor.run(data, lambda item: item, request=request())
    assert data.iterations == 4
    assert rows(c.database_path) == []


def test_locked_ledger_uses_bounded_busy_timeout_and_never_runs_unadmitted_work(
    tmp_path, monkeypatch
):
    c = coordinator(tmp_path / "coord.db", cpu=1)
    executor = OrderedMatchingExecutor(c)
    seen = []
    connect = sqlite3.connect

    def connect_without_wait(*args, **kwargs):
        conn = connect(*args, **kwargs)
        assert conn.execute("PRAGMA busy_timeout").fetchone() == (2000,)
        # Exercise real SQLite contention without waiting for the full timeout
        # on every mutation trial. The configured timeout was checked above.
        conn.execute("PRAGMA busy_timeout = 0")
        return conn

    def match(item):
        seen.append(item)
        return item

    with closing(connect(c.database_path)) as blocker, blocker:
        blocker.execute("BEGIN IMMEDIATE")
        with monkeypatch.context() as patch:
            patch.setattr(sqlite3, "connect", connect_without_wait)
            with pytest.raises(
                ResourceCoordinationError, match="no uncoordinated fallback"
            ):
                executor.run([1], match, request=request(1))
    assert seen == []
    assert rows(c.database_path) == []
    assert executor.run([1], match, request=request(1)) == (1,)
    assert seen == [1]
    assert rows(c.database_path) == []


def test_pressure_recheck_counts_other_leases_and_recovers_on_release(tmp_path):
    path = tmp_path / "coord.db"
    a, b = (coordinator(path, cpu=2, memory=400) for _ in range(2))
    with a.reserve(request(1)) as first:
        with b.reserve(request(1)):
            a.check(first)
            a.inspector.inspect = lambda: resources(cpus=1, memory=400)
            with pytest.raises(ResourceBudgetUnavailable, match="decreased"):
                a.check(first)
            a.inspector.inspect = lambda: resources(cpus=2, memory=399)
            with pytest.raises(ResourceBudgetUnavailable, match="decreased"):
                a.check(first)
        # A surviving, genuine reservation can continue once the competing
        # reservation is released and the aggregate estimates fit again.
        a.check(first)
    assert rows(path) == []


def test_cancelled_final_wave_does_not_start_another_resource_probe(tmp_path):
    c = coordinator(tmp_path / "coord.db", cpu=1)
    executor = OrderedMatchingExecutor(c)
    cancel = Event()

    def unexpected_probe():
        pytest.fail("cancelled work must not start another resource probe")

    def match(item):
        c.inspector.inspect = unexpected_probe
        cancel.set()
        return item

    with pytest.raises(MatchingCancelled):
        executor.run([1], match, request=request(1), cancel=cancel)
    assert rows(c.database_path) == []
