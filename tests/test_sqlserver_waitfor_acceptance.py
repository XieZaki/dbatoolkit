"""Synthetic ODBC/DMV only. No server, Inventory or installed driver needed."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from typing import Any, cast
from unittest.mock import patch

import pytest

from dba.core import DatabaseInstance, DatabaseType
from dba.errors import ToolkitError
from dba.inventory import ValidationError
from dba.security import check_sql
from dba.sqlserver import Connection, Driver
from scripts.acceptance import verify_sqlserver_timeout as lab
from scripts.acceptance import verify_sqlserver_waitfor as control
from tests.test_sqlserver import FakeConnection, FakeCursor, FakeDriver, MemoryCredentialProvider
from tests.test_sqlserver_timeout_acceptance import BASE, HANDLE, IDLE, OBSERVER, START, TARGET

pytestmark = [pytest.mark.sqlserver, pytest.mark.regression]

DELAY = "WAITFOR DELAY '00:00:04'"
OWN = dict(TARGET, major_version=16, transaction_count=0, principal_hash="A" * 64)
OTHER = dict(OBSERVER, major_version=16, transaction_count=0, principal_hash="B" * 64)
ACTIVE = dict(BASE, session_status="running", request_id=0, request_database_id=5,
              sql_handle=HANDLE, start_time=START, last_request_start_time=START,
              statement_start_offset=0, statement_end_offset=-1,
              batch_sha256=hashlib.sha256(DELAY.encode("utf-16le")).hexdigest().upper())


class OdbcError(Exception):
    pass


class LabCursor(FakeCursor):
    def __init__(self, connection: LabTarget) -> None:
        super().__init__(connection)
        self.target = connection
        self.timeout_at_creation = connection.timeout
        self.delay = False

    def execute(self, text: str, *parameters: object) -> None:
        if text != DELAY:
            super().execute(text, *parameters)
            return
        assert not parameters and not self.delay
        self.delay = True
        self.target.executed.append(text)
        self.target.entered.set()
        assert self.target.release.wait(3)
        if self.target.state:
            code = self.target.state
            raise OdbcError(code, f"[{code}] synthetic PWD=HiddenValue (0) (SQLExecDirectW)")

    def fetchmany(self, size: int) -> list[tuple[Any, ...]]:
        assert not self.delay, "The control must never fetch a result."
        return super().fetchmany(size)

    def close(self) -> None:
        self.closed = True
        if self.delay:
            self.target.cleaning.set()
            assert self.target.release_cleanup.wait(3)
            if self.target.cursor_close_error:
                raise OdbcError("HY000", "cursor cleanup")


class LabTarget(FakeConnection):
    def __init__(self) -> None:
        super().__init__()
        self.state = "HYT00"
        self.entered = Event()
        self.release = Event()
        self.cleaning = Event()
        self.release_cleanup = Event()
        self.disposed = Event()
        self.release.set()
        self.release_cleanup.set()
        self.caps: list[int] = []
        self.close_count = 0

    def cursor(self) -> LabCursor:
        assert not self.closed
        cursor = LabCursor(self)
        self.cursors.append(cursor)
        self.caps.append(cursor.timeout_at_creation)
        return cursor

    def close(self) -> None:
        self.close_count += 1
        self.disposed.set()
        if self.close_error:
            raise OdbcError("08S01", "disconnect")
        self.closed = True


Pair = tuple[LabTarget, lab.Observer, FakeConnection]


@pytest.fixture
def pair() -> Iterator[Pair]:
    asset = DatabaseInstance("synthetic", "Synthetic", DatabaseType.SQLSERVER,
                             "127.0.0.1", 1433, "fake-monitor", database="lab", environment="test")
    with TemporaryDirectory(prefix="w9-") as directory:
        registry = control.stage_registry(Path(directory))
        raw = LabTarget()
        driver = FakeDriver()
        conn = driver.connection
        for db, row in [(raw, OWN), (conn, OTHER)]:
            db.scripts[registry.get("lab_identity").text] = "lab_identity"
            db.results["lab_identity"] = [row]
        conn.scripts[registry.get("timeout_observe").text] = "timeout_observe"
        conn.results["timeout_observe"] = [BASE]
        observer = lab.Observer(asset, MemoryCredentialProvider(), registry,
                                driver=cast(Driver, driver))
        with observer:
            yield raw, observer, conn


def run(pair: Pair, advance: Callable[[float], None] | None = None) -> control.Evidence:
    target, observer, _ = pair

    def finished(interval: float) -> None:
        assert interval >= 0.1 and target.disposed.wait(3)

    with patch.object(control, "sleep", advance or finished):
        return control.run_once(cast(Connection, target), observer, odbc_error=OdbcError)


@pytest.mark.parametrize("state,outcome", [
    ("HYT00", "DRIVER_REPORTED"), ("HYT01", "EXECUTE_ERROR"),
    ("HY008", "EXECUTE_ERROR"), ("08S01", "EXECUTE_ERROR"),
    ("42000", "EXECUTE_ERROR"), ("", "RETURNED_WITHOUT_TIMEOUT"),
])
def test_one_fixed_execute_never_proves_attention(pair: Pair, state: str, outcome: str) -> None:
    raw, observer, monitor = pair
    raw.state = state
    evidence = run(pair)
    summary = evidence.summary()
    assert raw.caps == [1, 2] and raw.executed == ["lab_identity", DELAY]
    assert raw.close_count == 1 and raw.closed and all(c.closed for c in raw.cursors)
    assert not monitor.closed and DELAY not in monitor.executed
    assert summary["outcome"] == outcome and summary["stage"] == "Execute"
    assert summary["execute_entered"] < summary["execute_returned"] <= summary["cleanup_started"]
    assert summary["closed_at"] >= summary["cleanup_started"]
    assert summary["observation"] == "NO_ACTIVE_SAMPLE"
    assert summary["attention"] == "NOT_VERIFIED" and summary["cancel_cause"] == "UNKNOWN"
    assert summary["end_observed"] is None and summary["active_after_return"] is None
    assert summary["product_acceptance"] == summary["network_fetch"] == "NOT_EXECUTED"
    assert "HiddenValue" not in json.dumps(summary) and "principal_hash" not in json.dumps(summary)
    if state:
        assert summary["error"]["sqlstate"] == state and summary["error"]["vendor_code"] == 0
    else:
        assert summary["error"] is None
    assert evidence.trace
    with pytest.raises(ValidationError):
        observer.registry.authorize(evidence.trace.control, DatabaseType.SQLSERVER)


def test_frozen_product_rejects_delay_and_lab_registry_excludes_it(pair: Pair) -> None:
    _, observer, _ = pair
    assert control._fixed_delay() == DELAY
    with pytest.raises(ValidationError):
        check_sql(DELAY, DatabaseType.SQLSERVER)
    assert not any(DELAY in script.text for script in observer.registry.validate())
    assert not (lab.ROOT / "sql/sqlserver/lab_identity.sql").exists()


@pytest.mark.parametrize("change", [
    {"principal_hash": OTHER["principal_hash"]}, {"transaction_count": 1}, {"major_version": 15},
    {"database_id": 99}, {"session_id": OBSERVER["session_id"]},
    {"connection_id": OBSERVER["connection_id"]}, {"principal_hash": None},
])
def test_target_identity_gate(pair: Pair, change: lab.Row) -> None:
    target, _, monitor = pair
    target.results["lab_identity"] = [OWN | change]
    result = run(pair)
    assert result.error and result.outcome == "NOT_EXECUTED"
    assert target.executed == ["lab_identity"] and target.closed
    assert "timeout_observe" not in monitor.executed


@pytest.mark.parametrize("case", [
    "autocommit", "production", "remote", "cap", "driver_cap", "delay", "digest",
])
def test_early_refusal(pair: Pair, case: str) -> None:
    target, observer, _ = pair
    if case == "autocommit":
        target.autocommit = False
    elif case == "production":
        observer.instance = replace(observer.instance, environment="production")
    elif case == "remote":
        observer.instance = replace(observer.instance, host="not-local.invalid")
    elif case == "cap":
        observer.settings = replace(observer.settings, query_timeout=1)
    elif case == "driver_cap":
        target.timeout = 1
    elif case == "digest":
        path = observer.registry.root / "sqlserver/lab_identity.sql"
        path.write_bytes(b"SELECT 1")
    with patch.object(control, "DELAY", DELAY + " " if case == "delay" else DELAY):
        result = run(pair)
    assert result.outcome == "NOT_EXECUTED" and result.error
    assert not target.executed and target.closed


def test_never_consume_monitor_connection(pair: Pair) -> None:
    _, observer, monitor = pair
    with pytest.raises(ToolkitError, match="monitor"):
        control.run_once(cast(Connection, monitor), observer, odbc_error=OdbcError)
    assert not monitor.closed and DELAY not in monitor.executed


@pytest.mark.parametrize("case", ["absent", "busy", "identity", "denied"])
def test_no_control_without_observer_readiness(pair: Pair, case: str) -> None:
    target, _, monitor = pair
    if case == "denied":
        monitor.failures["timeout_observe"] = OdbcError("42000", "denied (229)")
    else:
        monitor.results["timeout_observe"] = {
            "absent": [], "busy": [ACTIVE], "identity": [dict(BASE, login_time=START)],
        }[case]
    evidence = run(pair)
    assert evidence.trace and evidence.trace.sent is None
    assert target.closed and DELAY not in target.executed
    if case == "denied":
        assert evidence.summary()["observer_error"]["vendor_code"] == 229


def test_hyt00_before_execute_is_not_execute_timeout(pair: Pair) -> None:
    target, _, _ = pair
    target.failures["lab_identity"] = OdbcError("HYT00", "failed before control")
    result = run(pair)
    assert result.stage == "TargetIdentity" and result.outcome == "NOT_EXECUTED"
    assert result.error and result.error["sqlstate"] == "HYT00"
    assert target.closed and DELAY not in target.executed


def test_keep_first_error_when_both_closes_fail(pair: Pair) -> None:
    target, _, _ = pair
    target.cursor_close_error = target.close_error = True
    summary = run(pair).summary()
    assert summary["error"]["sqlstate"] == "HYT00"
    assert [item["sqlstate"] for item in summary["cleanup_errors"]] == ["HY000", "08S01"]
    assert summary["connection"] == "UNKNOWN" and target.close_count == 1
    assert target.executed.count(DELAY) == 1


@pytest.mark.parametrize("end", ["idle", "absent", "mismatch"])
def test_activity_after_driver_error_before_cleanup(pair: Pair, end: str) -> None:
    target, _, monitor = pair
    target.release.clear()
    target.release_cleanup.clear()
    polls = 0

    def advance(interval: float) -> None:
        nonlocal polls
        polls += 1
        assert interval >= 0.1 and target.entered.wait(3)
        if polls == 1:
            monitor.results["timeout_observe"] = [ACTIVE]
        elif polls == 2:
            target.release.set()
            assert target.cleaning.wait(3) and not target.closed
        else:
            target.release_cleanup.set()
            assert target.disposed.wait(3)
            monitor.results["timeout_observe"] = {
                "idle": [IDLE], "absent": [], "mismatch": [dict(ACTIVE, request_id=1)],
            }[end]
    evidence = run(pair, advance)
    trace = evidence.trace
    assert trace and trace.still_running and trace.returned and evidence.closed_at
    assert trace.returned < trace.samples[2].start < evidence.closed_at
    assert trace.reason == {"idle": "ENDED_CAUSE_UNKNOWN", "absent": "ABSENT_OR_INVISIBLE",
                            "mismatch": "REQUEST_MISMATCH"}[end]
    assert trace.ended == (end == "idle")
    assert evidence.summary()["cancel_cause"] == "UNKNOWN" and target.close_count == 1


def test_ready_but_window_too_short(pair: Pair) -> None:
    target, _, _ = pair
    with patch.object(control, "perf_counter", side_effect=[0, 0.1, 0.2, 2.2, 2.3]):
        result = run(pair)
    assert result.observation_limit == "INSUFFICIENT_WINDOW"
    assert DELAY not in target.executed and target.closed


def test_preparation_and_cleanup_errors_are_separate(pair: Pair) -> None:
    target, _, _ = pair
    target.failures["lab_identity"] = OdbcError("42000", "[42000] denied (229)")
    target.close_error = True
    report = run(pair).summary()
    assert target.close_count == 1 and DELAY not in target.executed
    assert report["outcome"] == "NOT_EXECUTED" and report["error"]["vendor_code"] == 229
    assert report["cleanup_errors"][0]["sqlstate"] == "08S01"
    assert report["connection"] == "UNKNOWN"


@pytest.mark.parametrize("elapsed,inside", [(0.05, False), (2.0, True), (4.0, False)])
def test_timing_alone_never_confirms_cancellation(pair: Pair, elapsed: float, inside: bool) -> None:
    # No real wait. Supply monotonic timestamps at the Execute boundary.
    ticks = [0, 0.1, 0.2, 0.3, 0.5, 0.5 + elapsed, 0.6 + elapsed, 0.7 + elapsed, 6, 6.1]
    with patch.object(control, "perf_counter", side_effect=ticks):
        summary = run(pair).summary()
    assert summary["within_timeout_to_delay_window"] is inside
    assert summary["elapsed_ms"] == elapsed * 1000
    assert summary["attention"] == "NOT_VERIFIED" and summary["cancel_cause"] == "UNKNOWN"
