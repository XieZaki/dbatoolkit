"""A04/A05. No DB connections: synthetic drivers and private socket pairs."""

import json
import socket
import threading
import time
from types import SimpleNamespace

import pytest
from test_mysql import FakeCursor as MyCursor
from test_mysql import adapter as mysql_adapter
from test_slow_database_errors import audit as audit
from test_sql_timeout_recovery import make_driver
from test_sql_timeout_report import capture, check_pair
from test_sqlserver import FakeCursor

from dba.core import DatabaseType
from dba.errors import ToolkitError
from dba.mysql import _DeadlineSocket
from dba.sql_timeout import DeadlineInterrupt, InterruptOutcome, SqlDeadline


def short_budget(monkeypatch, engine, connection):
    """Use the real monotonic clock, with only the last fraction of the SQL budget remaining."""
    original = SqlDeadline.start
    deadlines = []

    def start(cls, seconds):
        deadline = original(seconds)
        if engine == "mysql" and connection.executed[-1:] == ["replication_server_info"]:
            deadline = SqlDeadline(seconds, time.monotonic() - seconds + 0.25)
        deadlines.append(deadline)
        return deadline

    monkeypatch.setattr(SqlDeadline, "start", classmethod(start))
    return deadlines


@pytest.mark.usefixtures("audit")
@pytest.mark.parametrize("case", ["blocked", "cancel_failure", "late_success", "normal"])
def test_odbc_fetch_only_bound_statement(case, tmp_path, capsys, monkeypatch):
    driver = make_driver("sqlserver")
    connection = driver.connection
    connection.results["active_sql"] = []
    deadlines = short_budget(monkeypatch, "sqlserver", connection)
    execute, fetch, close = FakeCursor.execute, FakeCursor.fetchmany, FakeCursor.close
    attempted = threading.Event()
    events = []
    owner = threading.current_thread()

    def run(cursor, text, *parameters):
        execute(cursor, text, *parameters)
        if connection.executed[-1] == "active_sql":
            cursor.owned = True
            deadline = deadlines[-1]
            object.__setattr__(deadline, "started_at", time.monotonic() - deadline.timeout_seconds + 0.25)

    def read(cursor, size):
        if not getattr(cursor, "owned", False):
            return fetch(cursor, size)
        events.append(("fetch", cursor))
        if case == "normal":
            return []
        if not attempted.wait(2):
            pytest.fail("No interrupt during a blocked Fetch within its remaining budget")
        if case == "late_success":
            return []
        raise RuntimeError("HY008", "[HY008] Operation canceled")

    def cancel(cursor):
        events.append(("cancel", cursor, threading.current_thread() is not owner, cursor.closed))
        attempted.set()
        if case == "cancel_failure":
            raise RuntimeError("HY000", "[HY000] password=hidden007 (8123) (SQLCancel)")

    def release(cursor):
        if getattr(cursor, "owned", False):
            events.append(("close", cursor))
        close(cursor)

    monkeypatch.setattr(FakeCursor, "execute", run)
    monkeypatch.setattr(FakeCursor, "fetchmany", read)
    monkeypatch.setattr(FakeCursor, "cancel", cancel, raising=False)
    monkeypatch.setattr(FakeCursor, "close", release)
    details, page, cli = capture(tmp_path, capsys, "sqlserver", "active-sql", driver)
    cursor = events[0][1]
    assert connection.closed and connection.executed.count("active_sql") == 1
    assert not any(t.name == "dba-sql-deadline" for t in threading.enumerate())
    if case == "normal":
        assert events == [("fetch", cursor), ("close", cursor)]
        assert details["samples"][0]["success"]
        return
    assert events == [("fetch", cursor), ("cancel", cursor, True, False), ("close", cursor)]
    error = check_pair(details, page, cli, "sqlserver_active_sql")
    evidence = error["timeout"]
    assert evidence["execution_phase"] == "Fetch" and evidence["mechanism"] == "ODBC_CURSOR_CANCEL"
    assert evidence["connection_status"] == "DISCARDED" and error["error_category"] == "TIMEOUT"
    if case != "late_success":
        assert error["sqlstate"] == "HY008"
    if case == "cancel_failure":
        assert evidence["cancellation_status"] == "CANCEL_FAILED"
        assert "HY000" in evidence["cancellation_reason"] and "8123" in evidence["cancellation_reason"]
    else:
        assert evidence["cancellation_status"] == "CANCEL_STATUS_UNKNOWN"
    audit_text = (tmp_path / "dba.jsonl").read_text("utf8")
    assert "hidden007" not in audit_text
    event, = [json.loads(line) for line in audit_text.splitlines() if json.loads(line)["sql_script"] == "active_sql"]
    assert event["cancellation_reason"] == evidence["cancellation_reason"]


@pytest.fixture
def transport():
    local, peer = socket.socketpair()
    with local, peer, local.makefile("rb") as reader:
        peer.settimeout(2)
        yield local, reader, peer


def install(conn, transport):
    conn._sock, conn._rfile, _ = transport
    conn.thread_id = lambda: 9


@pytest.mark.parametrize("phase", ["Execute", "Fetch", "normal"])
def test_show_interrupts_private_transport_only(phase, transport, tmp_path, capsys, monkeypatch):
    driver = make_driver("mysql")
    conn = driver.connection
    install(conn, transport)
    short_budget(monkeypatch, "mysql", conn)
    execute, fetch = MyCursor.execute, MyCursor.fetchmany
    events = []

    def blocked():
        # The simulated driver is blocked until the toolkit shuts down the other end.
        events.append(transport[2].recv(1))
        raise RuntimeError(2013, "Lost connection during query")

    def run(cursor, sql, parameters=None):
        execute(cursor, sql, parameters)
        if cursor.script_name == "replication_status" and phase == "Execute":
            blocked()

    def read(cursor, size):
        if cursor.script_name == "replication_status" and phase == "Fetch":
            blocked()
        return fetch(cursor, size)

    monkeypatch.setattr(MyCursor, "execute", run)
    monkeypatch.setattr(MyCursor, "fetchmany", read)
    details, page, cli = capture(tmp_path, capsys, "mysql", "replication", driver)
    assert driver.connect_count == 1 and conn.closed
    assert conn.executed[-2:] == ["replication_server_info", "replication_status"]
    if phase == "normal":
        assert details["samples"][-1]["success"] and not events
        transport[0].sendall(b"x")
        assert transport[2].recv(1) == b"x"
        return
    assert events == [b""]
    error = check_pair(details, page, cli, "replication_status")
    assert error["vendor_code"] == 2013
    evidence = error["timeout"]
    assert evidence["execution_phase"] == phase and evidence["mechanism"] == "MYSQL_SHOW_SOCKET_SHUTDOWN"
    assert evidence["connection_status"] == "DISCARDED"
    assert evidence["cancellation_status"] == "CANCEL_STATUS_UNKNOWN"
    assert all("数据库端停止未确认" in text and "CANCELLED_CONFIRMED" not in text for text in (page, cli))


@pytest.mark.parametrize("script", ["disk_binlogs", "monitor_grants", "replication_status", "replication_status_legacy"])
def test_all_show_routes_bound_to_preflight(script, transport, monkeypatch, sql_deadline_clock):
    target, driver = mysql_adapter()
    conn = driver.connection
    install(conn, transport)
    execute = MyCursor.execute

    def delayed(cursor, sql, parameters=None):
        execute(cursor, sql, parameters)
        if cursor.script_name == script:
            sql_deadline_clock.advance(90)

    monkeypatch.setattr(MyCursor, "execute", delayed)
    if script == "monitor_grants":
        with pytest.raises(ToolkitError) as caught:
            target.connect()
        error = caught.value.database_error_payload()
    else:
        target.connect()
        result = target.execute_readonly(target.registry.get(script, DatabaseType.MYSQL))
        error = result.database_error
    assert error["timeout"]["cancellation_reason"] == "show_transport_interrupted_server_stop_unconfirmed"
    assert transport[2].recv(1) == b""
    assert driver.connect_count == 1 and conn.executed.count(script) == 1
    assert target._connection is None and not target._ready


@pytest.mark.parametrize("case", ["replaced", "invalid", "missing", "foreign_cursor", "socket", "deadline",
                                  "thread_id", "closed", "shutdown_error", "select"])
def test_no_interrupt_of_unverified_target(case, transport, monkeypatch, sql_deadline_clock):
    target, driver = mysql_adapter()
    conn = driver.connection
    install(conn, transport)
    target.connect()
    script = "active_sessions" if case == "select" else "disk_binlogs"
    execute = MyCursor.execute

    def delayed(cursor, sql, parameters=None):
        execute(cursor, sql, parameters)
        if cursor.script_name == script:
            if case == "replaced":
                target._session_identity = (conn, 9)
            elif case == "foreign_cursor":
                cursor.connection = SimpleNamespace(lifecycle=[])
            elif case == "socket":
                conn._sock = object()
            elif case == "deadline":
                target._deadline_socket.set_deadline(None)
            elif case == "closed":
                target._deadline_socket.close()
            sql_deadline_clock.advance(90)

    if case == "missing":
        target._session_identity = None
    elif case == "invalid":
        target._session_identity = (conn, True)
    elif case == "thread_id":
        conn.thread_id = lambda: 10
    elif case == "shutdown_error":
        def reject(_):
            raise OSError(10038, "password=hidden007")

        monkeypatch.setattr(_DeadlineSocket, "interrupt_show", reject)
    monkeypatch.setattr(MyCursor, "execute", delayed)
    result = target.execute_readonly(target.registry.get(script, DatabaseType.MYSQL))
    assert not result.success and conn.closed and driver.connect_count == 1
    evidence = result.database_error["timeout"]
    assert "hidden007" not in str(evidence)
    if case != "closed":
        transport[0].sendall(b"x")
        assert transport[2].recv(1) == b"x"
    if case == "shutdown_error":
        assert evidence["cancellation_status"] == "CANCEL_FAILED" and "10038" in evidence["cancellation_reason"]
    else:
        assert evidence["cancellation_status"] == "CANCEL_STATUS_UNKNOWN"
    if case == "select":
        assert evidence["mechanism"] != "MYSQL_SHOW_SOCKET_SHUTDOWN"


def test_fast_completion_disarms_callback_before_next_operation():
    calls = []
    guard = DeadlineInterrupt(SqlDeadline.start(1), lambda: calls.append(1) or InterruptOutcome("unexpected"))
    with guard:
        pass
    assert not guard._worker.is_alive() and guard.outcome is None and not calls


@pytest.mark.parametrize("case", ["cursor_changed", "unavailable", "execute_timeout"])
def test_no_foreign_odbc_cancel(case, tmp_path, capsys, monkeypatch, sql_deadline_clock):
    driver = make_driver("sqlserver")
    conn = driver.connection
    conn.results["active_sql"] = []
    execute, fetch = FakeCursor.execute, FakeCursor.fetchmany
    called = []

    def run(cursor, sql, *args):
        execute(cursor, sql, *args)
        if conn.executed[-1] == "active_sql" and case == "execute_timeout":
            sql_deadline_clock.advance(90)

    def read(cursor, size):
        rows = fetch(cursor, size)
        if conn.executed[-1] == "active_sql":
            if case == "cursor_changed":
                cursor.connection = object()
            sql_deadline_clock.advance(90)
        return rows

    if case != "unavailable":
        monkeypatch.setattr(FakeCursor, "cancel", lambda self: called.append(self), raising=False)
    monkeypatch.setattr(FakeCursor, "execute", run)
    monkeypatch.setattr(FakeCursor, "fetchmany", read)
    error = check_pair(*capture(tmp_path, capsys, "sqlserver", "active-sql", driver), "sqlserver_active_sql")
    assert not called and conn.closed
    assert error["timeout"]["mechanism"] == "CLIENT_WAIT_TIMEOUT"
    assert error["timeout"]["execution_phase"] == ("Execute" if case == "execute_timeout" else "Fetch")


@pytest.mark.parametrize("first", ["reader", "watchdog", "silent_peer"])
def test_pymysql_packet_shutdown_and_driver_close_race(first, transport, monkeypatch):
    from pymysql.connections import Connection

    from dba.mysql import _DeadlineReader, _install_mysql_deadline_socket

    target, _ = mysql_adapter()
    connection = Connection(defer_connect=True)
    connection._sock, connection._rfile, peer = transport
    connection.server_thread_id = (9,)
    connection.server_status = 2
    target._connection = connection
    target._deadline_socket = _install_mysql_deadline_socket(connection)
    target._session_identity = (connection, 9)
    target._ready = True
    script = target.registry.get("replication_status", DatabaseType.MYSQL)
    # Force each ordering without changing the target or replacing PyMySQL packet handling.
    def start(cls, seconds):
        return SqlDeadline(seconds, time.monotonic() - seconds + 0.2)

    monkeypatch.setattr(SqlDeadline, "start", classmethod(start))
    packets = []
    if first == "reader":
        monkeypatch.setattr(DeadlineInterrupt, "_watch", lambda self: self._done.wait(2))
    elif first == "watchdog":
        read = _DeadlineReader.read

        def after_shutdown(reader, size):
            packets.append(peer.recv(1024))
            packets.append(peer.recv(1))
            return read(reader, size)

        monkeypatch.setattr(_DeadlineReader, "read", after_shutdown)
    started = time.monotonic()
    result = target.execute_readonly(script)
    assert time.monotonic() - started < 1.5
    assert not result.success and result.error_type == "ExecuteTimeout"
    timeout = result.database_error["timeout"]
    assert timeout["connection_status"] == "DISCARDED" and not connection.open
    assert timeout["cancellation_status"] == "CANCEL_STATUS_UNKNOWN"
    assert target._connection is None and not target._ready
    if first == "watchdog":
        assert timeout["mechanism"] == "MYSQL_SHOW_SOCKET_SHUTDOWN"
        assert len(packets) == 2 and packets[-1] == b""
        assert b"SHOW REPLICA STATUS" in packets[0]
        # The local deadline fires before the next packet read. No native reply exists.
        assert result.database_error["vendor_code"] is None
    else:
        assert b"SHOW REPLICA STATUS" in peer.recv(1024)
        if first == "reader":
            assert timeout["cancellation_reason"] == "show_driver_already_closed"
