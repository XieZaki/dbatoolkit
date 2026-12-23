import json
import selectors
import socket
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml
from test_sqlserver import PASSWORD, ROOT, MemoryCredentialProvider

from dba.cli import main
from dba.collectors import CollectorResult
from dba.core import DatabaseInstance, DatabaseType
from dba.errors import ToolkitError
from dba.incident import build_incident_summary, build_priority_candidates, manual_action_decisions
from dba.postgresql import PostgreSQLAdapter, _DeadlineWaitMixin
from dba.postgresql_collectors import ActiveSessionsCollector, LongRunningCollector
from dba.postgresql_slow import blocking_graph, build_slow_report, collect_slow_phase, diagnose_slow
from dba.postgresql_slow_reporter import render_console, render_markdown
from dba.presentation import render_emergency_triage, render_json
from dba.registry import SqlScriptRegistry
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.settings import PostgreSQLSettings
from dba.sql_timeout import SqlDeadline, SqlDeadlineExpired

INSTANCE = DatabaseInstance("pg", "PG", DatabaseType.POSTGRESQL, "test.invalid", 5432, "monitor",
                            "postgres", environment="development")
PREFLIGHT = {
    "server_version_num": 160004, "default_transaction_read_only": "on",
    "transaction_read_only": "on", "monitor_user": "monitor",
    "rolsuper": False, "rolcreatedb": False, "rolcreaterole": False,
    "rolreplication": False, "rolbypassrls": False,
    "unsafe_capability": "NONE", "public_temp": True, "broad_read_member": False,
    "read_all_stats": True, "read_all_settings": True,
    "activity_visible": True, "locks_visible": True, "database_stats_visible": True,
    "replication_visible": False, "slots_visible": False, "archiver_visible": True,
    "settings_visible": True,
}


class Column:
    def __init__(self, name: str) -> None:
        self.name = name


class FakeCursor:
    def __init__(self, connection: "FakeConnection") -> None:
        self.connection = connection
        self.description: list[Column] | None = None
        self.rows: list[dict[str, Any]] = []
        self.offset = 0
        self.closed = False

    def execute(self, sql: str, params: Any = None) -> None:
        name = self.connection.scripts[sql]
        self.connection.executed.append(name)
        self.connection.bound_parameters.append((name, params))
        if name in self.connection.failures:
            raise self.connection.failures[name]
        self.rows = list(self.connection.results.get(name, []))
        self.offset = 0
        self.description = [Column(key) for key in self.rows[0]] if self.rows else [Column("pid")]

    def fetchmany(self, size: int) -> list[tuple[Any, ...]]:
        rows = self.rows[self.offset:self.offset + size]
        self.offset += len(rows)
        return [tuple(row.values()) for row in rows]

    def close(self) -> None:
        self.closed = True


class FakeConnection:
    def __init__(self, scripts: dict[str, str]) -> None:
        self.scripts = {**scripts, "SELECT pg_catalog.set_config('statement_timeout', %s, false)": "set_config"}
        self.autocommit = True
        self.closed = False
        self.rollbacks = 0
        self.executed: list[str] = []
        self.bound_parameters: list[tuple[str, Any]] = []
        self.cursors: list[FakeCursor] = []
        self.results: dict[str, list[dict[str, Any]]] = {
            "preflight": [dict(PREFLIGHT)],
            "version_detect": [{"raw_version": "16.4", "server_version_num": 160004}],
        }
        self.failures: dict[str, BaseException] = {}

    def cursor(self) -> FakeCursor:
        cursor = FakeCursor(self)
        self.cursors.append(cursor)
        return cursor

    def execute(self, sql: str, params: Any = None) -> FakeCursor:
        cursor = self.cursor()
        cursor.execute(sql, params)
        return cursor

    def rollback(self) -> None:
        self.rollbacks += 1

    def close(self) -> None:
        self.closed = True


class FakeDriver:
    def __init__(self) -> None:
        scripts = {path.read_bytes().decode("utf-8"): path.stem
                   for path in (ROOT / "sql/postgresql").glob("*.sql")}
        self.connection = FakeConnection(scripts)
        self.options: dict[str, Any] = {}
        self.failure: Exception | None = None

    def connect(self, **kwargs: Any) -> FakeConnection:
        if self.failure:
            raise self.failure
        self.options = kwargs
        return self.connection


def adapter(driver: FakeDriver | None = None,
            settings: PostgreSQLSettings | None = None) -> tuple[PostgreSQLAdapter, FakeDriver]:
    fake = driver or FakeDriver()
    return PostgreSQLAdapter(INSTANCE, MemoryCredentialProvider(),
                             SqlScriptRegistry(ROOT / "sql"), settings, driver=fake), fake


def result(name: str, rows: list[dict[str, Any]], truncated: bool = False) -> CollectorResult:
    now = datetime.now(timezone.utc)
    if name == "blocking":
        rows = [{"edge_sampled_at": now,
                 "blocked_backend_start": "2026-01-01T00:00:00", "blocker_backend_start": "2026-01-01T00:00:00",
                 "blocked_datid": 25, "blocker_datid": 25, **row} for row in rows]
    return CollectorResult("pg", name, now, now, 1.0, tuple(rows), len(rows), truncated, True)


def session(pid: int, state: str = "active", **extra: Any) -> dict[str, Any]:
    return {"pid": pid, "state": state, "datid": 25, "datname": "postgres", "usename": "app",
            "application_name": "fixture", "client_addr": "127.0.0.1", "client_hostname": None,
            "backend_start": "2026-01-01T00:00:00",
            "client_port": 40000 + pid, "query": "SELECT 1", "query_start": "2026-01-01",
            "xact_start": "2026-01-01", "transaction_age_seconds": 120,
            "wait_event_type": None, "wait_event": None, "duration_ms": 120000, **extra}


def pg_sleep_session(pid: int, query: str, **overrides: Any) -> dict[str, Any]:
    row = session(pid, query=query, query_truncated=False, wait_event="PgSleep", wait_event_type="Timeout",
                  source_text_view="pg_stat_activity.query", source_text_setting="track_activity_query_size",
                  source_text_limit_bytes=1024, source_text_encoding="UTF8",
                  source_text_bytes=len(query.encode("utf-8")), source_same_database=True)
    return {**row, **overrides}


def test_adapter_preflight_credentials_timeout_and_close() -> None:
    target, driver = adapter(settings=PostgreSQLSettings(query_timeout=7, sslmode="disable"))
    with target:
        assert target.get_server_version() == "160004"
        assert target.health_check()
        assert driver.options["connect_timeout"] == 5
        assert driver.options["sslmode"] == "disable"
        assert driver.options["application_name"] == "dba-toolkit"
        assert "default_transaction_read_only=on" in driver.options["options"]
        assert "statement_timeout=4500" in driver.options["options"]
        assert driver.options["password"] == PASSWORD
        assert PASSWORD not in repr(target)
    assert driver.connection.closed and all(cursor.closed for cursor in driver.connection.cursors)


@pytest.mark.parametrize("settings,timeout_seconds,blocking_timeout", [
    (PostgreSQLSettings(sslmode="disable"), 5, 10),
    (PostgreSQLSettings(sslmode="disable", diagnostic_sql_timeout_seconds=3), 3, 3),
    (PostgreSQLSettings(sslmode="disable", diagnostic_sql_timeout_seconds=20, query_timeout=7), 5, 7),
])
def test_statement_timeout_uses_global_effective_timeout_and_audits_enforced_value(
    monkeypatch: pytest.MonkeyPatch, settings: PostgreSQLSettings, timeout_seconds: int, blocking_timeout: int,
) -> None:
    target, driver = adapter(settings=settings)
    audits: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.setattr(target, "_audit", lambda script, started, error, details=None:
                        audits.append((script, details or {})))
    statement_ms = timeout_seconds * 1000 - 500
    with target:
        assert f"statement_timeout={statement_ms}" in driver.options["options"]
        assert target.execute_readonly(target.registry.get("blocking", DatabaseType.POSTGRESQL)).success
    preflight = next(details for script, details in audits if script == "preflight")
    assert preflight["timeout_seconds"] == timeout_seconds
    assert preflight["server_statement_timeout_ms"] == statement_ms
    assert preflight["effective_timeout_seconds"] == settings.effective_sql_timeout(5)
    blocking = next(details for script, details in audits if script == "blocking")
    assert blocking["timeout_seconds"] == blocking["effective_timeout_seconds"] == blocking_timeout
    assert blocking["script_timeout_seconds"] == 10
    assert 0 < blocking["server_statement_timeout_ms"] <= blocking_timeout * 1000 - 500


@pytest.mark.parametrize(("before_setup", "setup_elapsed", "expected_ms", "error_type", "phase"), [
    (0.0, 0.0, 500, None, None),
    (0.0004, 0.120, 499, None, None),
    (0.4996, 0.0, None, "ServerTimeoutBudgetUnavailable", "SessionSetup"),
    (0.4986, 0.0, 1, None, None),
    (0.0, 0.250, 500, "ServerTimeoutBudgetUnavailable", "Execute"),
    (0.0, 1.001, 500, "SessionSetupTimeout", "SessionSetup"),
])
def test_statement_timeout_reserves_budget_inside_original_deadline(
    monkeypatch: pytest.MonkeyPatch, sql_deadline_clock: Any,
    before_setup: float, setup_elapsed: float, expected_ms: int | None,
    error_type: str | None, phase: str | None,
) -> None:
    target, driver = adapter(settings=PostgreSQLSettings(query_timeout=1))
    with target:
        connection = driver.connection
        connection.executed.clear()
        connection.bound_parameters.clear()
        observed: list[tuple[str, SqlDeadline]] = []
        original_start = SqlDeadline.start
        original_execute = FakeCursor.execute

        def start(seconds: int) -> SqlDeadline:
            deadline = original_start(seconds)
            sql_deadline_clock.advance(before_setup)
            return deadline

        def execute(cursor: FakeCursor, sql: str, params: Any = None) -> None:
            original_execute(cursor, sql, params)
            name = connection.executed[-1]
            observed.append((name, getattr(connection, "_dba_sql_deadline")))
            if name == "set_config":
                sql_deadline_clock.advance(setup_elapsed)

        # Force a fresh SET so both setup and its elapsed time are exercised.
        target._server_statement_timeout_ms = 1000
        monkeypatch.setattr(SqlDeadline, "start", staticmethod(start))
        monkeypatch.setattr(FakeCursor, "execute", execute)
        sample = target.execute_readonly(target.registry.get("server_info", DatabaseType.POSTGRESQL))

        assert connection.bound_parameters == (
            ([] if expected_ms is None else [("set_config", (f"{expected_ms}ms",))])
            + ([("server_info", None)] if error_type is None else [])
        )
        assert sample.error_type == error_type
        if error_type is None:
            assert sample.success and not connection.closed
            assert observed[0][1] is observed[1][1]
            assert observed[0][1].timeout_seconds == 1
        else:
            assert not sample.success and not sample.rows
            assert sample.database_error is not None
            timeout = sample.database_error["timeout"]
            assert timeout["execution_phase"] == phase
            assert timeout["connection_status"] == "DISCARDED"
            assert timeout["cancellation_status"] == (
                "CANCEL_STATUS_UNKNOWN" if error_type == "SessionSetupTimeout" else "NOT_APPLICABLE"
            )
            assert connection.closed and target._connection is None


@pytest.mark.parametrize("cursor_setup_ms", [0, 375])
def test_postgresql_preflight_does_not_depend_on_a_fast_timeout_set(
    monkeypatch: pytest.MonkeyPatch, sql_deadline_clock: Any, cursor_setup_ms: int,
) -> None:
    target, driver = adapter()
    connection = driver.connection
    execute = FakeCursor.execute
    open_cursor = connection.cursor
    connect = driver.connect
    attempts = []
    audit: dict[str, Any] = {}

    def tracked_connect(**options: Any) -> FakeConnection:
        attempts.append(options["connect_timeout"])
        return connect(**options)

    def prepare_cursor() -> FakeCursor:
        if not connection.cursors:
            sql_deadline_clock.advance(cursor_setup_ms / 1000)
        return open_cursor()

    def execute_with_slow_setting(cursor: FakeCursor, sql: str, params: Any = None) -> None:
        execute(cursor, sql, params)
        if connection.executed[-1] == "set_config":
            if cursor_setup_ms:
                sql_deadline_clock.advance(0.125)
            else:
                sql_deadline_clock.advance(0.375)

    def capture(script: str, started: float, error: Any, details: dict[str, Any] | None = None) -> None:
        if script == "preflight":
            audit.update(details or {})

    monkeypatch.setattr(driver, "connect", tracked_connect)
    monkeypatch.setattr(connection, "cursor", prepare_cursor)
    monkeypatch.setattr(FakeCursor, "execute", execute_with_slow_setting)
    monkeypatch.setattr(target, "_audit", capture)
    with target:
        assert target.get_server_version() == "160004"

    expect_timeout = 4125 if cursor_setup_ms else 4500
    assert attempts == [5]
    assert connection.bound_parameters == (
        ([("set_config", ("4125ms",))] if cursor_setup_ms else [])
        + [("preflight", ("SET", "UPDATE"))]
        + ([("set_config", ("4500ms",))] if cursor_setup_ms else [])
        + [("preflight_parameters", None)]
    )
    assert audit["timeout_seconds"] == 5
    assert audit["server_statement_timeout_ms"] == expect_timeout
    assert audit["postgresql_pre_execute_remaining_ms"] > expect_timeout + 250
    assert all(cursor.closed for cursor in connection.cursors)
    assert connection.closed


def test_postgresql_execute_wait_receives_current_absolute_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [100.0]
    observed: list[float | None] = []

    class Selector:
        def __enter__(self) -> Any:
            return self

        def __exit__(self, *args: Any) -> None:
            pass

        def register(self, sock: int, events: int) -> None:
            assert (sock, events) == (42, selectors.EVENT_READ)

        def select(self, timeout: float) -> list[tuple[None, int]]:
            observed.append(timeout)
            clock[0] += 2
            return [(None, selectors.EVENT_READ)]

    def operation() -> Any:
        for _ in range(2):
            assert (yield selectors.EVENT_READ) == selectors.EVENT_READ
        return "ready"

    class LegacyConnection:
        pgconn = SimpleNamespace(socket=42)

        def wait(self, gen: Any, interval: float) -> str:
            return "ready"

    monkeypatch.setattr(selectors, "DefaultSelector", Selector)
    deadline_connection_type = type("FakeDeadlineConnection", (_DeadlineWaitMixin, LegacyConnection), {})
    connection = deadline_connection_type()
    assert connection.wait(None) == "ready"
    deadline = SqlDeadline.start(5, clock=lambda: clock[0])
    connection._dba_sql_deadline = deadline

    assert connection.wait(operation()) == "ready"
    assert observed == [5, 3]


def test_postgresql_silent_socket_exits_at_deadline() -> None:
    def operation() -> Any:
        yield selectors.EVENT_READ
        pytest.fail("No response was sent to this socket")

    receiver, sender = socket.socketpair()
    with receiver, sender:
        connection = _DeadlineWaitMixin()
        connection.pgconn = SimpleNamespace(socket=receiver.fileno())  # type: ignore[attr-defined]
        deadline = SqlDeadline.start(1)
        connection._dba_sql_deadline = SqlDeadline(1, deadline.started_at - 0.98)
        with pytest.raises(SqlDeadlineExpired):
            connection.wait(operation())


def test_postgresql_execute_and_fetch_deadline_closes_connection(
    monkeypatch: pytest.MonkeyPatch, sql_deadline_clock: Any,
) -> None:
    target, driver = adapter(settings=PostgreSQLSettings(sslmode="disable", diagnostic_sql_timeout_seconds=3))
    driver.connection.results["active_sessions"] = [{"pid": 10}, {"pid": 11}]
    with target:
        execute = FakeCursor.execute
        fetchmany = FakeCursor.fetchmany

        def timed_execute(cursor: FakeCursor, sql: str, params: Any = None) -> None:
            execute(cursor, sql, params)
            if cursor.connection.executed[-1] == "active_sessions":
                sql_deadline_clock.advance(1)

        def timed_fetch(cursor: FakeCursor, size: int) -> list[tuple[Any, ...]]:
            if cursor.connection.executed[-1] == "active_sessions":
                sql_deadline_clock.advance(1.1)
            return fetchmany(cursor, size)

        monkeypatch.setattr(FakeCursor, "execute", timed_execute)
        monkeypatch.setattr(FakeCursor, "fetchmany", timed_fetch)
        result = target.execute_readonly(target.registry.get("active_sessions", DatabaseType.POSTGRESQL))

    assert not result.success and result.error_type == "FetchTimeout"
    assert driver.options["options"].endswith("statement_timeout=2500")
    assert result.database_error is not None
    timeout = result.database_error["timeout"]
    assert timeout["timeout_seconds"] == 3
    assert timeout["execution_phase"] == "Fetch"
    assert timeout["cancellation_status"] == "CANCEL_STATUS_UNKNOWN"
    assert timeout["connection_status"] == "DISCARDED"
    assert driver.connection.closed


@pytest.mark.parametrize("field,value,error", [
    ("unsafe_capability", None, "permission evidence"),
    ("public_temp", None, "permission evidence"),
    ("monitor_user", None, "monitoring identity"),
    ("monitor_user", "", "monitoring identity"),
    ("rolsuper", True, "non-privileged"),
    ("rolcreatedb", True, "non-privileged"),
    ("rolcreaterole", True, "non-privileged"),
    ("rolreplication", True, "non-privileged"),
    ("rolbypassrls", True, "non-privileged"),
    ("default_transaction_read_only", "off", "read-only"),
    ("transaction_read_only", "off", "read-only"),
    ("server_version_num", 110000, "PostgreSQL 14"),
    ("server_version_num", 120020, "PostgreSQL 14"),
    ("server_version_num", 130022, "PostgreSQL 14"),
    ("server_version_num", 190000, "PostgreSQL 14"),
])
def test_preflight_rejects_unsafe_or_unsupported_monitor(field: str, value: Any, error: str) -> None:
    target, driver = adapter()
    driver.connection.results["preflight"] = [{**PREFLIGHT, field: value}]
    with pytest.raises(ToolkitError, match=error):
        target.connect()
    assert driver.connection.closed


@pytest.mark.parametrize("risk", [
    "ROLE_RISK", "ROLE_DELEGATION", "DATABASE_RISK", "SCHEMA_RISK", "RELATION_RISK",
    "PARTIAL_WRITE_OR_DELEGATION",
])
def test_preflight_rejects_unsafe_postgresql_acl(risk: str) -> None:
    target, driver = adapter()
    driver.connection.results["preflight"] = [{**PREFLIGHT, "unsafe_capability": risk}]
    with pytest.raises(ToolkitError) as caught:
        target.connect()
    assert caught.value.error_type == "PrivilegedAccount"
    details = {"direct_member": "UNKNOWN", "inherited_now": "UNKNOWN", "can_switch": "UNKNOWN"}
    assert caught.value.trigger_reason == {
        "type": "postgresql_permission", "name": risk, **(details if risk == "ROLE_RISK" else {}),
    }
    assert driver.connection.closed


@pytest.mark.parametrize("rights", [("SET",), ("SET", "DELETE"), ("UPDATE", "SET")])
def test_preflight_permission_names_cannot_be_substituted(rights: tuple[str, ...]) -> None:
    target, driver = adapter()
    with target:
        before = list(driver.connection.executed)
        result = target._run(target.registry.get("preflight", DatabaseType.POSTGRESQL), rights)
        assert not result.success and result.error_type == "InvalidParameters"
        assert driver.connection.executed == before


@pytest.mark.parametrize("public_temp", [False, True])
def test_preflight_distinguishes_public_temp_from_schema_rights(public_temp: bool) -> None:
    target, driver = adapter()
    driver.connection.results["preflight"] = [{**PREFLIGHT, "public_temp": public_temp}]
    with target:
        assert target.privilege_classification["public_temp"] is public_temp


@pytest.mark.parametrize("major", [14, 15, 16, 17, 18])
def test_preflight_versioned_parameters_and_monitor_access(major: int) -> None:
    target, driver = adapter()
    driver.connection.results["preflight"] = [
        {**PREFLIGHT, "server_version_num": major * 10000, "broad_read_member": True}]
    driver.connection.results["preflight_parameters"] = [
        {"grant_source": "MEMBER", "privilege_type": "SET", "context": "user", "is_grantable": False}]
    with target:
        assert target.privilege_classification["broad_read_member"] is True
        assert driver.connection.executed == ["preflight"] + (["preflight_parameters"] if major >= 15 else [])
        assert driver.connection.bound_parameters[0] == ("preflight", ("SET", "UPDATE"))


@pytest.mark.parametrize("direct,usage,switch", [
    (True, True, True), (False, True, False), (False, False, True), (True, False, False),
])
def test_preflight_high_risk_membership_is_not_effective_usage(
    direct: bool, usage: bool, switch: bool,
) -> None:
    target, driver = adapter()
    driver.connection.results["preflight"] = [
        {**PREFLIGHT, "unsafe_capability": "ROLE_RISK", "direct_member": direct,
         "inherited_now": usage, "can_switch": switch}]
    with pytest.raises(ToolkitError) as caught:
        target.connect()
    assert caught.value.trigger_reason == {
        "type": "postgresql_permission", "name": "ROLE_RISK", "direct_member": str(direct),
        "inherited_now": str(usage), "can_switch": str(switch),
    }
    assert driver.connection.closed and "preflight_parameters" not in driver.connection.executed


@pytest.mark.parametrize("source", ["DIRECT", "MEMBER", "PUBLIC"])
@pytest.mark.parametrize("right,context,delegate,expected", [
    ("ALTER SYSTEM", "user", False, "ALTER_SYSTEM"),
    ("SET", "user", True, "PARAMETER_DELEGATION"),
    ("SET", "superuser", False, "RESTRICTED_SET"),
    ("SET", "superuser-backend", False, "RESTRICTED_SET"),
    ("SET", None, False, "RESTRICTED_SET"),
])
def test_preflight_parameter_risk(
    source: str, right: str, context: str | None, delegate: bool, expected: str,
) -> None:
    target, driver = adapter()
    driver.connection.results["preflight_parameters"] = [
        {"grant_source": source, "privilege_type": right, "context": context, "is_grantable": delegate}]
    with pytest.raises(ToolkitError) as caught:
        target.connect()
    assert caught.value.trigger_reason == {
        "type": "parameter_permission", "name": expected, "source": source,
    }
    assert driver.connection.closed


@pytest.mark.parametrize("problem", ["unknown", "truncated", "timeout"])
def test_preflight_parameter_incomplete_fails_closed(problem: str) -> None:
    target, driver = adapter()
    name = "preflight_parameters"
    if problem == "timeout":
        driver.connection.failures[name] = TimeoutError("parameter ACL timed out")
    elif problem == "truncated":
        count = target.registry.get(name, DatabaseType.POSTGRESQL).metadata.max_rows
        driver.connection.results[name] = [
            {"grant_source": "PUBLIC", "privilege_type": "SET", "context": "user", "is_grantable": False}
        ] * count
    else:
        driver.connection.results[name] = [{"privilege_type": "UNKNOWN"}]
    with pytest.raises(ToolkitError):
        target.connect()
    assert driver.connection.closed and all(c.closed for c in driver.connection.cursors)
    assert driver.connection.executed.count(name) == 1


def test_reviewed_collector_access_denial_keeps_vendor_message_and_guide_pointer() -> None:
    class DeniedError(Exception):
        sqlstate = "42501"

    target, driver = adapter()
    target.connect()
    driver.connection.failures["active_sessions"] = DeniedError(
        "permission denied for view pg_stat_activity"
    )
    result = ActiveSessionsCollector(target).collect(INSTANCE)
    assert not result.success and result.error_type == "QueryDenied"
    assert "permission denied for view pg_stat_activity" in (result.error_message or "")
    assert "docs/DATABASE_PERMISSIONS.md" in (result.error_message or "")
    assert result.database_error is not None
    assert result.database_error.get("classification") == "ACCESS_DENIED"
    target.disconnect()


def test_connection_query_failure_timeout_and_registry(capsys: pytest.CaptureFixture[str]) -> None:
    target, driver = adapter()
    driver.failure = RuntimeError(PASSWORD)
    with pytest.raises(ToolkitError, match="Connection failed"):
        target.connect()
    assert PASSWORD not in capsys.readouterr().err
    driver.failure = None
    target.connect()
    before = len(driver.connection.executed)
    rejected = target.execute_readonly("SELECT 1")  # type: ignore[arg-type]
    assert not rejected.success and rejected.error_type == "RegistryRejected"
    assert len(driver.connection.executed) == before

    second, driver2 = adapter()
    driver2.connection.failures["active_sessions"] = TimeoutError(PASSWORD)
    second.connect()
    returned = ActiveSessionsCollector(second).collect(INSTANCE)
    assert not returned.success and returned.error_type == "QueryTimeout"
    assert driver2.connection.closed
    assert PASSWORD not in capsys.readouterr().err


def test_collector_rows_limit_ranking_and_query_redaction() -> None:
    target, driver = adapter(settings=PostgreSQLSettings(long_running_seconds=60))
    driver.connection.results["active_sessions"] = [
        session(1, query="password=hidden"), session(2)]
    driver.connection.results["long_running"] = [
        session(1, duration_ms=90000), session(2, duration_ms=1000)]
    target.connect()
    active = ActiveSessionsCollector(target).collect(INSTANCE)
    assert active.row_count == 2 and "hidden" not in str(active.rows)
    long = LongRunningCollector(target).collect(INSTANCE)
    assert [row["pid"] for row in long.rows] == [1]
    script = target.registry.get("server_info", DatabaseType.POSTGRESQL)
    driver.connection.results["server_info"] = [{"version": "x"}, {"version": "y"}]
    limited = target.execute_readonly(script)
    assert limited.row_count == 2 and limited.truncated


@pytest.mark.parametrize(("duration_ms", "expected_count"), [(9999, 0), (10000, 1)])
def test_postgres_long_running_threshold_is_inclusive_at_configured_boundary(
    duration_ms: int, expected_count: int
) -> None:
    target, driver = adapter(settings=PostgreSQLSettings(long_running_seconds=10))
    driver.connection.results["long_running"] = [session(55, duration_ms=duration_ms)]
    target.connect()

    result = LongRunningCollector(target).collect(INSTANCE)

    assert result.success
    assert result.row_count == expected_count
    assert len(result.rows) == expected_count
    if expected_count:
        assert result.rows[0]["duration_ms"] == 10000
    target.disconnect()


def test_blocking_graph_multilevel_multiple_roots_cycle() -> None:
    graph = blocking_graph([
        {"blocked_pid": 2, "blocker_pid": 1}, {"blocked_pid": 3, "blocker_pid": 2},
        {"blocked_pid": 5, "blocker_pid": 4},
        {"blocked_pid": 7, "blocker_pid": 8}, {"blocked_pid": 8, "blocker_pid": 7},
    ])
    assert graph["roots"] == [1, 4]
    assert graph["children"]["1"] == [2] and graph["children"]["2"] == [3]
    assert graph["unresolved"] == [7, 8]


def test_idle_transaction_root_source_reference_and_report() -> None:
    rows = (result("active_sessions", [
        session(1, "idle in transaction", query="UPDATE fixture SET x=1"),
        session(2, wait_event_type="Lock", wait_event="transactionid"),
        session(3)]),
        result("long_running", [session(3, duration_ms=120000)]),
        result("transactions", [session(1, "idle in transaction")]),
        result("blocking", [{"blocked_pid": 2, "blocker_pid": 1}]))
    report = build_slow_report(INSTANCE, rows, PostgreSQLSettings(), "160004")
    titles = {item.title for item in report.findings}
    assert titles >= {"BLOCKING", "ROOT_BLOCKER", "IDLE_IN_TRANSACTION",
                      "LONG_RUNNING_SQL", "WAITING_SQL"}
    root = report.details["roots"][0]
    assert root["last_query"] and root["current_query"] is None
    assert root["blocked_pids"] == [2] and root["client_addr"] == "127.0.0.1"
    assert root["client_hostname_reason"]
    blocked_query = next(row for row in report.details["top_queries"] if row["pid"] == 2)
    assert blocked_query["blocking_pids"] == [1]
    assert blocked_query["query_summary"] == "SELECT 1"
    refs = next(item.reference_commands for item in report.findings if item.title == "ROOT_BLOCKER")
    assert [cmd.text for cmd in refs] == ["SELECT pg_terminate_backend(1);"]
    assert root["unfinished_transaction_confirmed"] is True
    assert root["manual_action"]["status"] == "AVAILABLE"
    assert all(not hasattr(cmd, "execute") for cmd in refs)
    markdown = render_markdown(report)
    for heading in ("Summary", "Concurrency", "Long Running Queries", "Blocking Tree",
                    "Root Blockers", "Idle in Transaction", "Session Source", "Findings",
                    "Recommendations", "Reference Commands"):
        assert f"## {heading}" in markdown
    assert "Toolkit did not execute" in markdown and "Toolkit did not execute" in render_console(report)


def test_postgres_manual_action_is_shared_and_profile_partial_does_not_suppress() -> None:
    rows = (result("active_sessions", [
        session(2977, "idle in transaction", query="UPDATE fixture SET x=1"),
        session(2978, wait_event_type="Lock", wait_event="transactionid"),
        session(2979, wait_event_type="Lock", wait_event="transactionid")]),
        CollectorResult("pg", "long_running", datetime.now(timezone.utc),
                        datetime.now(timezone.utc), 1.0, (), 0, False, False,
                        "QueryTimeout", "optional profile query timed out"),
        result("transactions", [session(2977, "idle in transaction")]),
        result("blocking", [{"blocked_pid": 2978, "blocker_pid": 2977},
                             {"blocked_pid": 2979, "blocker_pid": 2978}]))
    report = build_slow_report(INSTANCE, rows, PostgreSQLSettings(), "160015",
                               required_collectors=("active_sessions", "transactions", "blocking"))
    report.details.update({"emergency_evidence_complete": True,
                           "full_profile_evidence_status": "PARTIAL",
                           "incomplete": True})
    decisions = manual_action_decisions(report)
    summary = build_incident_summary(report)
    report.details["manual_action_decisions"] = decisions
    cli = render_emergency_triage(report, capture_started_at="captured")
    html = HtmlReportRenderer().render(build_report_model(report, summary))
    payload = render_json({"report": report, "incident_summary": summary,
                           "manual_action_decisions": decisions})
    expected = "SELECT pg_terminate_backend(2977);"
    assert report.details["blocking_graph"]["children"] == {"2977": [2978], "2978": [2979]}
    root = report.details["roots"][0]
    assert (root["pid"], root["direct_blocked_count"], root["indirect_blocked_count"],
            root["blocked_count"]) == (2977, 1, 1, 2)
    assert root["unfinished_transaction_confirmed"] is True
    assert root["identity_quality"] == "SAMPLED_IDENTITY_VERIFIED_RECHECK_REQUIRED"
    assert decisions[0]["commands"] == (expected,)
    assert [item.reference_command for item in summary.recovery_actions] == [expected]
    assert expected in cli and expected in html and expected in payload
    assert "pg_cancel_backend(2977)" not in cli + html + payload
    assert "Toolkit 未执行" in cli
    assert "2026-01-01" in html and "pg_stat_activity" in html
    assert "DMV" not in html and "open_transaction_count" not in html


@pytest.mark.parametrize(("state", "session_updates", "transaction_updates", "blocking_rows", "reason"), [
    ("idle in transaction", {"backend_start": None}, {}, None, "backend_start"),
    ("idle in transaction", {}, {"xact_start": "different"}, None, "xact_start do not match"),
    ("idle in transaction", {"xact_start": None}, {}, None, "session xact_start is unavailable"),
    ("idle in transaction", {}, None, None, "transaction evidence is missing or ambiguous"),
    ("active", {"query_start": None}, {}, None, "query_start"),
    ("active", {"query_truncated": True}, {}, None, "truncated"),
])
def test_postgres_action_suppresses_ambiguous_or_incomplete_identity(
    state: str, session_updates: dict[str, Any], transaction_updates: dict[str, Any] | None,
    blocking_rows: list[dict[str, Any]] | None, reason: str,
) -> None:
    sampled = session(50, state, **session_updates)
    tx_rows = [session(50, state, **(transaction_updates or {}))] if transaction_updates is not None else []
    results = (result("active_sessions", [sampled, session(51)]), result("long_running", []),
               result("transactions", tx_rows),
               result("blocking", blocking_rows or [{"blocked_pid": 51, "blocker_pid": 50}]))
    report = build_slow_report(INSTANCE, results, PostgreSQLSettings(), "160015",
                               required_collectors=("active_sessions", "transactions", "blocking"))
    if session_updates.get("backend_start", True) is None:
        assert not report.details["roots"]
        graph = report.details["shared_blocking_graph"]
        assert graph["completeness"] == "PARTIAL"
        assert graph["native_edges"][0]["status"] == "IDENTITY_INCOMPLETE"
        assert all(not item.reference_commands for item in report.findings)
    else:
        finding = next(item for item in report.findings if item.title == "ROOT_BLOCKER")
        assert finding.reference_commands == ()
        assert reason in finding.evidence["manual_action"]["reason"]


@pytest.mark.parametrize("results", [
    "duplicate_session", "unknown_root_state", "truncated_blocking", "failed_transactions",
    "missing_root_session", "graph_anomaly",
])
def test_postgres_action_suppressed_for_duplicate_or_incomplete_graph_evidence(results: str) -> None:
    sessions = [session(70, "idle in transaction"), session(71)]
    transactions = [session(70, "idle in transaction")]
    blocking = [{"blocked_pid": 71, "blocker_pid": 70}]
    samples = [result("active_sessions", sessions), result("long_running", []),
               result("transactions", transactions), result("blocking", blocking)]
    if results == "duplicate_session":
        sessions.append(session(70, "idle in transaction", usename="different"))
        samples[0] = result("active_sessions", sessions)
    elif results == "unknown_root_state":
        sessions[0] = session(70, "unknown")
        samples[0] = result("active_sessions", sessions)
    elif results == "truncated_blocking":
        samples[3] = result("blocking", blocking, truncated=True)
    elif results == "failed_transactions":
        now = datetime.now(timezone.utc)
        samples[2] = CollectorResult("pg", "transactions", now, now, 1.0, (), 0,
                                     False, False, "PermissionDenied", "unavailable")
    elif results == "missing_root_session":
        samples[0] = result("active_sessions", [session(71)])
    elif results == "graph_anomaly":
        samples[3] = result("blocking", [*blocking,
                                          {"blocked_pid": 72, "blocker_pid": 73},
                                          {"blocked_pid": 73, "blocker_pid": 72}])
    report = build_slow_report(INSTANCE, tuple(samples), PostgreSQLSettings(), "160015",
                               required_collectors=("active_sessions", "transactions", "blocking"))
    if results in {"duplicate_session", "missing_root_session"}:
        assert not report.details["roots"]
        assert "70" in report.details["shared_blocking_graph"]["unresolved_nodes"]
        assert all(not item.reference_commands for item in report.findings)
    else:
        finding = next(item for item in report.findings if item.title == "ROOT_BLOCKER")
        assert not finding.reference_commands


def test_active_postgres_root_uses_cancel_only() -> None:
    rows = (result("active_sessions", [session(90, "active", query="UPDATE fixture SET x=1"),
                                        session(91)]), result("long_running", []),
            result("transactions", [session(90, "active")]),
            result("blocking", [{"blocked_pid": 91, "blocker_pid": 90}]))
    report = build_slow_report(INSTANCE, rows, PostgreSQLSettings(), "160015",
                               required_collectors=("active_sessions", "transactions", "blocking"))
    finding = next(item for item in report.findings if item.title == "ROOT_BLOCKER")
    assert [item.text for item in finding.reference_commands] == ["SELECT pg_cancel_backend(90);"]
    assert "pg_terminate_backend" not in str(finding.reference_commands)


def test_suppressed_postgres_decision_is_identical_across_cli_html_and_json() -> None:
    rows = (result("active_sessions", [session(80, "idle in transaction", xact_start=None),
                                        session(81)]), result("long_running", []),
            result("transactions", [session(80, "idle in transaction")]),
            result("blocking", [{"blocked_pid": 81, "blocker_pid": 80}]))
    report = build_slow_report(INSTANCE, rows, PostgreSQLSettings(), "160015",
                               required_collectors=("active_sessions", "transactions", "blocking"))
    report.details["emergency_evidence_complete"] = True
    report.details["incomplete"] = False
    decisions = manual_action_decisions(report)
    report.details["manual_action_decisions"] = decisions
    summary = build_incident_summary(report)
    cli = render_emergency_triage(report, capture_started_at="captured")
    html = HtmlReportRenderer().render(build_report_model(report, summary))
    payload = render_json({"report": report, "incident_summary": summary,
                           "manual_action_decisions": decisions})
    reason = "session xact_start is unavailable"
    display_reason = "缺少事务开始时间或 PID 无效"
    assert decisions[0]["status"] == "SUPPRESSED"
    assert reason in cli and display_reason in html and reason in payload
    assert "pg_terminate_backend(80)" not in cli + html + payload
    assert "KILL <" not in cli + html + payload


@pytest.mark.parametrize("query", ["SELECT pg_sleep(120);", "SELECT pg_sleep($1)",
                                    "select pg_catalog.pg_sleep(1.5);"])
def test_pg_sleep_wait_is_separated_from_long_sql(query: str) -> None:
    rows = (result("active_sessions", [pg_sleep_session(65, query, duration_ms=65000)]),
            result("long_running", [session(65, query=query, duration_ms=65000)]),
            result("transactions", []), result("blocking", []))
    report = build_slow_report(INSTANCE, rows, PostgreSQLSettings(long_running_seconds=60), "160015")
    assert report.details["active_waits"][0]["pid"] == 65
    assert report.details["active_waits"][0]["request_kind"] == "ACTIVE_WAIT"
    assert report.details["long_running"] == []
    assert report.details["active_requests"] == []
    assert not any(item.title == "LONG_RUNNING_SQL" for item in report.findings)
    assert not any(item["session_id"] == 65 for item in build_priority_candidates(report))
    cli = render_emergency_triage(report, capture_started_at="captured")
    html = HtmlReportRenderer().render(build_report_model(report, build_incident_summary(report)))
    assert "PID 65" in cli and query in cli and "不代表数据库资源瓶颈" in cli
    assert "65" in html and query in html and "pg_sleep" in html


def test_pg_sleep_recognition_requires_timeout_event_simple_sql_and_no_blocker() -> None:
    for query, wait_type, wait_event, truncated, blocked in (
        ("SELECT 'pg_sleep(120)'", "Timeout", "PgSleep", False, False),
        ("SELECT pg_sleep(120); -- comment", "Timeout", "PgSleep", False, False),
        ("SELECT pg_sleep(120), 1", "Timeout", "PgSleep", False, False),
        ("SELECT pg_sleep(120)", "IO", "PgSleep", False, False),
        ("SELECT pg_sleep(120)", "Timeout", "PgSleep", True, False),
        ("SELECT pg_sleep(120)", "Timeout", "PgSleep", False, True),
    ):
        results = (result("active_sessions", [pg_sleep_session(65, query, wait_event_type=wait_type,
                                                               wait_event=wait_event,
                                                               query_truncated=truncated)]),
                   result("long_running", []), result("transactions", []),
                   result("blocking", [{"blocked_pid": 65, "blocker_pid": 66}] if blocked else []))
        report = build_slow_report(INSTANCE, results, PostgreSQLSettings(), "160015")
        assert report.details["active_waits"] == []


@pytest.mark.parametrize("same_database", [True, False], ids=["same-db", "cross-db"])
def test_pg_sleep_diagnosis_uses_native_same_database_flag(same_database: bool) -> None:
    target, driver = adapter()
    driver.connection.results["preflight"] = [{**PREFLIGHT, "server_version_num": 160015}]
    driver.connection.results["active_sessions"] = [
        pg_sleep_session(65, "SELECT pg_sleep(1)", source_same_database=same_database)
    ]
    target.connect()
    try:
        report = diagnose_slow(target)
    finally:
        target.disconnect()
    assert driver.connection.executed.count("active_sessions") == 1
    assert bool(report.details["active_waits"]) is same_database
    assert bool(report.details["active_requests"]) is not same_database


def test_incomplete_snapshot_suppresses_reference() -> None:
    report = build_slow_report(INSTANCE, (
        result("active_sessions", [session(1)], truncated=True),
        result("long_running", []), result("transactions", []),
        result("blocking", [{"blocked_pid": 2, "blocker_pid": 1}]),
    ), PostgreSQLSettings(), "160004")
    assert report.details["incomplete"]
    assert any(item.title == "INCOMPLETE_SNAPSHOT" for item in report.findings)
    assert not any(item.reference_commands for item in report.findings)


def test_optional_collector_failure_returns_incomplete_report() -> None:
    target, driver = adapter()
    driver.connection.results["active_sessions"] = [session(1)]
    driver.connection.failures["long_running"] = TimeoutError(PASSWORD)
    target.connect()
    report = diagnose_slow(target)
    assert report.details["version"] == "160004"
    assert report.details["incomplete"]
    assert report.details["samples"][1]["error_type"] == "QueryTimeout"
    assert driver.connection.closed


def test_supplemental_collection_reconnects_after_optional_failure() -> None:
    target, driver = adapter()
    target.connect()
    existing = (result("active_sessions", [session(1)]),)
    driver.connection.failures["long_running"] = TimeoutError(PASSWORD)
    collected = collect_slow_phase(target, ("long_running", "transactions"), existing)
    assert [item.collector_name for item in collected] == [
        "active_sessions", "long_running", "transactions"
    ]
    assert not collected[1].success
    assert collected[2].success


def test_interrupt_closes_connection() -> None:
    target, driver = adapter()
    driver.connection.failures["active_sessions"] = KeyboardInterrupt()
    target.connect()
    with pytest.raises(KeyboardInterrupt):
        ActiveSessionsCollector(target).collect(INSTANCE)
    assert driver.connection.closed


@pytest.mark.integration
def test_pg_cli_connection_collect_and_diagnose(tmp_path: Path,
                                                capsys: pytest.CaptureFixture[str],
                                                monkeypatch: pytest.MonkeyPatch) -> None:
    inventory = tmp_path / "inventory.yaml"
    inventory.write_text(yaml.safe_dump({"databases": [
        {"id": "pg", "name": "PG", "db_type": "postgresql", "host": "test.invalid",
         "port": 5432, "credential_alias": "monitor", "database": "postgres",
             "environment": "development", "version_family": "16"}]}), encoding="utf-8")
    settings = tmp_path / "runtime.yaml"
    settings.write_text(yaml.safe_dump({"postgresql": {"sslmode": "disable"}}), encoding="utf-8")
    common = ["--inventory", str(inventory), "--sql-root", str(ROOT / "sql"),
              "--settings", str(settings)]
    driver = FakeDriver()
    driver.connection.results["active_sessions"] = [session(1)]
    provider = MemoryCredentialProvider()
    assert main([*common, "test-connection", "pg", "--json"], provider=provider, driver=driver) == 0
    assert json.loads(capsys.readouterr().out)["success"]
    assert provider.aliases == ["monitor"]
    assert main([*common, "collect", "pg", "active-sessions", "--json"],
                provider=provider, driver=driver) == 0
    assert json.loads(capsys.readouterr().out)["rows"][0]["pid"] == 1
    report = tmp_path / "slow.html"
    assert main([*common, "diagnose", "pg", "slow", "--format", "json",
                 "--report", str(report)], provider=provider, driver=driver) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["success"] and report.exists()
    assert json.loads(report.with_suffix(".json").read_text(encoding="utf-8")) == payload
    import builtins

    first_stage: list[tuple[str, ...]] = []
    report_absent_at_triage: list[bool] = []
    original_print = builtins.print
    before = len(driver.connection.executed)

    def observe_print(*args: Any, **kwargs: Any) -> None:
        if args and isinstance(args[0], str) and args[0].startswith("数据库性能应急诊断"):
            first_stage.append(tuple(driver.connection.executed[before:]))
            report_absent_at_triage.append(not human_report.exists())
        original_print(*args, **kwargs)

    monkeypatch.setattr(builtins, "print", observe_print)
    human_report = tmp_path / "slow-human.html"
    assert main([*common, "diagnose", "pg", "slow", "--report", str(human_report)],
                provider=provider, driver=driver) == 0
    assert len(first_stage) == 2
    assert "long_running" not in first_stage[0]
    assert "long_running" in first_stage[1]
    assert report_absent_at_triage == [True, True]
    assert first_stage[0].count("active_sessions") == 1
    assert first_stage[0].count("transactions") == 1
    assert first_stage[0].count("blocking") == 1
    after_human = driver.connection.executed[before:]
    assert after_human.count("active_sessions") == 1
    assert after_human.count("transactions") == 1
    assert after_human.count("blocking") == 1
    assert after_human.count("long_running") == 1
    monkeypatch.setattr(builtins, "print", original_print)
    assert main([*common, "diagnose", "pg", "plan", "--session", "1", "--json"],
                provider=provider, driver=driver) == 1
    assert "尚未实现" in capsys.readouterr().out
