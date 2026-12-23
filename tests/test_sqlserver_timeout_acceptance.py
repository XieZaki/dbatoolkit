"""No Inventory, credentials or real ODBC connections. All DMV rows are synthetic."""
from __future__ import annotations

import hashlib
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast
from unittest.mock import patch

import pytest

from dba.collectors import CollectorResult
from dba.core import DatabaseInstance, DatabaseType
from dba.errors import ToolkitError
from dba.registry import SqlScript, SqlScriptRegistry
from dba.sqlserver import Driver, SQLServerAdapter
from scripts.acceptance import verify_sqlserver_timeout as lab
from tests.test_sqlserver import FakeCursor, FakeDriver, MemoryCredentialProvider

pytestmark = [pytest.mark.sqlserver, pytest.mark.regression]
TARGET = dict(session_id=71, connection_id="00000000-0000-0000-0000-000000000071",
              database_id=5, login_time="2026-12-17T10:00:00")
OBSERVER = dict(TARGET, session_id=72, connection_id="00000000-0000-0000-0000-000000000072")
BASE = dict(TARGET, observer_id=72, request_id=None, session_status="sleeping",
            last_request_start_time="2026-12-17T10:00:01")
START = "2026-12-17T10:00:02"
HANDLE = "AB" * 64
IDLE = dict(BASE, last_request_start_time=START, last_request_end_time="2026-12-17T10:00:04",
            recent_handle=HANDLE)


def sample(t: float, *rows: dict[str, Any]) -> lab.Sample:
    now = datetime.now(timezone.utc)
    result = CollectorResult("lab", "timeout_observe", now, now, 10, rows, len(rows), False, True)
    return lab.Sample(t, t + 0.01, result)


@pytest.fixture
def control() -> SqlScript:
    return lab.fixture(SqlScriptRegistry(lab.FIXTURES.parent), "timeout_control")


@pytest.fixture
def active(control: SqlScript) -> dict[str, Any]:
    return dict(BASE, session_status="running", request_id=0, request_database_id=5,
                sql_handle=HANDLE, start_time=START, last_request_start_time=START,
                statement_start_offset=0, statement_end_offset=-1,
                batch_sha256=hashlib.sha256(control.text.encode("utf-16le")).hexdigest().upper())


@pytest.fixture
def trace(control: SqlScript) -> lab.Trace:
    result = lab.Trace(lab.Identity.parse(TARGET), lab.Identity.parse(OBSERVER), control)
    assert result.record(sample(0, BASE)) and result.reason == "READY"
    result.sent, result.returned = 1, 3
    return result


def test_post_error_active_is_preserved_after_stable_end(trace: lab.Trace, active: lab.Row) -> None:
    assert trace.record(sample(1.3, active))
    assert trace.record(sample(3.2, active))
    assert trace.still_running and trace.reason == "ACTIVE_AFTER_RETURN"
    assert trace.record(sample(3.4, IDLE)) and not trace.ended
    assert not trace.record(sample(3.6, IDLE))
    assert trace.ended and trace.reason == "ENDED_CAUSE_UNKNOWN"
    assert trace.still_running and trace.last_active == 3.2
    assert trace.first_idle == pytest.approx(3.41, abs=1e-12)


@pytest.mark.parametrize("change", [
    {"session_id": 80}, {"login_time": START}, {"database_id": 7},
    {"connection_id": OBSERVER["connection_id"]}, {"observer_id": 71},
    {"request_id": 1}, {"request_database_id": 6}, {"sql_handle": "CD" * 64},
    {"start_time": "2026-12-17T10:00:03"}, {"statement_start_offset": 4},
    {"statement_end_offset": 8}, {"batch_sha256": "A" * 64}, {"batch_sha256": None},
    {"last_request_start_time": BASE["last_request_start_time"]},
])
def test_ambiguous_or_reused_identity_stops_observation(
    trace: lab.Trace, active: lab.Row, change: lab.Row,
) -> None:
    assert trace.record(sample(2, active))
    assert not trace.record(sample(4, active | change))
    assert trace.reason in {"REQUEST_MISMATCH", "IDENTITY_CHANGED"}
    assert not trace.still_running and not trace.ended


@pytest.mark.parametrize("rows, reason", [
    ([], "ABSENT_OR_INVISIBLE"), ([IDLE, IDLE], "INVALID_OBSERVATION"),
    ([dict(IDLE, recent_handle="CD" * 64)], "PREVIOUS_REQUEST_UNKNOWN"),
    ([dict(IDLE, last_request_end_time=TARGET["login_time"])], "PREVIOUS_REQUEST_UNKNOWN"),
])
def test_no_inference_from_missing_or_stale_rows(
    trace: lab.Trace, active: lab.Row, rows: list[lab.Row], reason: str,
) -> None:
    assert trace.record(sample(2, active))
    assert not trace.record(sample(4, *rows))
    assert trace.reason == reason and not trace.ended


@pytest.mark.parametrize("start", [1, 2.995, 3])
def test_boundary_sample_cannot_anchor_execution(
    trace: lab.Trace, active: lab.Row, start: float,
) -> None:
    trace.record(sample(start, active))
    assert not trace.record(sample(4, active))
    assert trace.reason == "MISSING_ACTIVE_BASELINE" and not trace.still_running


def test_crossing_sample_cannot_prove_lingering(trace: lab.Trace, active: lab.Row) -> None:
    assert trace.record(sample(2, active))
    assert trace.record(sample(2.999, active))
    assert not trace.still_running
    truncated = sample(4, IDLE)
    assert not trace.record(replace(truncated, result=replace(truncated.result, truncated=True)))
    assert trace.reason == "INVALID_OBSERVATION" and not trace.ended


@pytest.fixture
def registry() -> Iterator[SqlScriptRegistry]:
    with TemporaryDirectory(prefix="s9-") as directory:
        yield lab.stage_registry(Path(directory))


@pytest.mark.parametrize("ext", ["sql", "yaml"])
def test_pins_apply_even_before_first_load(registry: SqlScriptRegistry, ext: str) -> None:
    path = registry.root / ("sqlserver/timeout_control." + ext)
    path.write_text("SELECT 1" if ext == "sql" else path.read_text().replace(
        "timeout_seconds: 2", "timeout_seconds: 3"), encoding="utf-8")
    with pytest.raises(ToolkitError, match="changed"):
        lab.fixture(registry, "timeout_control")


def test_fixture_scope_and_limits(registry: SqlScriptRegistry) -> None:
    assert not list((lab.ROOT / "sql/sqlserver").glob("timeout_*"))
    for name, seconds, rows in [("timeout_identity", 1, 2), ("timeout_control", 2, 3),
                                ("timeout_observe", 1, 2)]:
        script = lab.fixture(registry, name)
        assert script.metadata.timeout_seconds == seconds
        assert script.metadata.max_rows == rows and script.metadata.max_result_bytes == 4096
        assert "WAITFOR" not in script.text.upper() and ";" not in script.text
    query = registry.get("timeout_observe").text
    assert query.count("?") == 2 and "s.session_id = ?" in query
    assert "c.connection_id = CONVERT(uniqueidentifier, ?)" in query
    assert "s.session_id <> @@SPID" in query
    assert query.count("txt.text") == 1 and "HASHBYTES('SHA2_256', txt.text)" in query


@pytest.fixture
def pair(registry: SqlScriptRegistry) -> tuple[SQLServerAdapter, lab.Observer, FakeDriver, FakeDriver]:
    asset = DatabaseInstance("lab", "Lab", DatabaseType.SQLSERVER, "test.invalid",
                             1433, "monitor-alias", database="lab", environment="test")
    first, second = FakeDriver(), FakeDriver()
    for driver, identity in [(first, TARGET), (second, OBSERVER)]:
        conn = driver.connection
        conn.scripts.update({registry.get(name).text: name for name in lab.PINS})
        conn.results.update(timeout_identity=[identity], timeout_observe=[BASE],
                            timeout_control=[{"toolkit_timeout_control": n} for n in (1, 2)])
    target = SQLServerAdapter(asset, MemoryCredentialProvider(), registry, driver=cast(Driver, first))
    observer = lab.Observer(asset, MemoryCredentialProvider(), registry, driver=cast(Driver, second))
    target.connect()
    observer.connect()
    return target, observer, first, second


@pytest.mark.parametrize("phase", ["Execute", "Fetch", "normal"])
def test_real_adapter_fake_driver_once(pair: Any, phase: str) -> None:
    target, observer, first, second = pair
    conn = first.connection
    failure = RuntimeError("HYT00", "[HYT00] Query timeout expired (0)")
    if phase == "Execute":
        conn.failures["timeout_control"] = failure
    original = FakeCursor.fetchmany
    consumed = []

    def fetch(cursor: FakeCursor, size: int) -> list[tuple[Any, ...]]:
        if cursor.connection is conn and conn.executed[-1] == "timeout_control":
            if phase == "Fetch" and cursor.offset == 1:
                raise failure
            consumed.append(cursor.offset)
        return original(cursor, size)

    with patch.object(FakeCursor, "fetchmany", fetch):
        report = lab.watch_control(target, observer)
    assert conn.executed.count("timeout_control") == 1 and conn.timeouts[-1] == 2
    assert not report.ended and not report.still_running and report.reason == "NO_ACTIVE_SAMPLE"
    assert report.result is not None
    assert second.connection.bound_parameters == [(71, TARGET["connection_id"])] * len(report.samples)
    assert second.connection.timeouts[-1] == 1 and not second.connection.closed
    if phase == "normal":
        assert report.result.success and not report.result.truncated
        assert report.result.rows == ({"toolkit_timeout_control": 1}, {"toolkit_timeout_control": 2})
        return
    assert not report.result.rows and not report.result.success and conn.closed
    assert consumed == ([0] if phase == "Fetch" else [])
    assert report.result.database_error is not None
    timeout = report.result.database_error["timeout"]
    assert timeout["execution_phase"] == phase and timeout["connection_status"] == "DISCARDED"
    assert timeout["cancellation_status"] == "DRIVER_REPORTED"


@pytest.mark.parametrize("case", ["missing", "denied", "busy", "observer_changed"])
def test_no_control_without_readiness(pair: Any, case: str) -> None:
    target, observer, first, second = pair
    conn = second.connection
    if case == "denied":
        conn.failures["timeout_observe"] = RuntimeError("42000", "[42000] SELECT denied (229)")
    else:
        conn.results["timeout_observe"] = {
            "missing": [], "busy": [dict(BASE, request_id=1)],
            "observer_changed": [dict(BASE, observer_id=81)],
        }[case]
    trace = lab.watch_control(target, observer)
    assert trace.result is None and trace.sent is None
    assert "timeout_control" not in first.connection.executed
    if case == "denied":
        error = trace.samples[0].result.database_error
        assert error and "229" in str(error) and conn.closed
        assert trace.reason == "OBSERVER_FAILED"


def test_reject_shared_session_and_missing_preflight(pair: Any) -> None:
    target, observer, first, second = pair
    second.connection.results["timeout_identity"] = [TARGET]
    with pytest.raises(ToolkitError, match="Independent"):
        lab.watch_control(target, observer)
    observer.disconnect()
    with pytest.raises(ToolkitError):
        observer.sample(lab.Identity.parse(TARGET))
    assert "timeout_control" not in first.connection.executed


def test_window_reserves_poll_timeout(pair: Any) -> None:
    target, observer, first, second = pair
    with patch.object(lab, "time") as clock:
        clock.perf_counter.side_effect = [0, 0, 8.1]
        trace = lab.watch_control(target, observer)
    assert trace.reason == "WINDOW_EXCEEDED" and len(trace.samples) == 1
    assert "timeout_control" not in first.connection.executed


@pytest.mark.parametrize("case", ["production", "wrong_host", "legacy"])
def test_wrong_asset_or_version_stops_before_identity(pair: Any, case: str) -> None:
    target, observer, first, second = pair
    if case == "production":
        target.instance = observer.instance = replace(target.instance, environment="production")
    elif case == "wrong_host":
        observer.instance = replace(observer.instance, host="other.invalid")
    else:
        target.capabilities = replace(target.capabilities, product_version="15.0.1000.6")
    with pytest.raises(ToolkitError, match="2022"):
        lab.watch_control(target, observer)
    assert all("timeout_identity" not in d.connection.executed for d in (first, second))


def test_equal_ticks_are_inconclusive(trace: lab.Trace, active: lab.Row) -> None:
    trace.returned = trace.sent
    assert not trace.record(sample(2, active))
    assert trace.reason == "INVALID_TIMING" and not trace.still_running and not trace.ended


def test_credible_idle_does_not_assign_cancel_cause(trace: lab.Trace, active: lab.Row) -> None:
    assert trace.record(sample(2, active))
    assert trace.record(sample(3.2, IDLE))
    assert not trace.record(sample(3.4, IDLE))
    assert trace.ended and not trace.still_running
    assert trace.reason == "ENDED_CAUSE_UNKNOWN"
