"""Offline batch A tests with real adapters and synthetic driver connections."""

import json

import pytest
from test_memory_grant_sqlserver import _grant_row
from test_pg_sync_ssl import waiter
from test_slow_database_errors import ROOT
from test_slow_database_errors import audit as audit
from test_sql_timeout_recovery import ROUTES, make_driver
from test_sql_timeout_report import capture, check_pair
from test_top_sql_error_presentation import _fake_driver, _render_three_outputs

from dba.core import DatabaseType
from dba.registry import SqlScriptRegistry
from dba.replication_collectors import REPLICATION_SQL_PROFILES
from dba.sql_timeout import SqlDeadlineExpired

ROUTING = {
    "postgresql": ("replication_members", "replication_receiver"),
    "mysql": ("replication_server_info", "replication_status"),
    "oracle": ("replication_metrics", "replication_processes_modern"),
    "sqlserver": ("memory_grant_waiting", "memory_grant_granted"),
}


@pytest.mark.parametrize("engine", ROUTING)
@pytest.mark.parametrize("denied", [False, True])
def test_fresh_preflight_or_terminal_gap(engine, denied, tmp_path, capsys, monkeypatch):
    first, second = ROUTING[engine]
    driver = make_driver(engine)
    old, new = driver.connection, make_driver(engine).connection
    if engine == "sqlserver":
        new.results[second] = [_grant_row(66, 2, granted=True)]
    if engine == "postgresql":
        old.results["replication_node"] = [{"in_recovery": False}]
    if engine == "oracle":
        registry = SqlScriptRegistry(ROOT / "sql")
        for name in REPLICATION_SQL_PROFILES["oracle_modern_replication"]:
            for conn in (old, new):
                conn.sql_names[registry.get(name, DatabaseType.ORACLE).text] = name
    failures = old.fail if engine == "oracle" else old.failures
    failures[first] = SqlDeadlineExpired("Execute")
    checkpoint = ROUTES[engine][2]
    if denied:
        fresh_failures = new.fail if engine == "oracle" else new.failures
        fresh_failures[checkpoint] = RuntimeError("preflight failed password=hidden007")
    connections = [old, new]
    calls = {old: [], new: []}
    cursor_type = type(old.cursor())
    execute = cursor_type.execute

    def trace(cursor, sql, *args, **kwargs):
        connection = cursor.connection
        assert not connection.closed
        names = connection.sql_names if engine == "oracle" else connection.scripts
        calls[connection].append(names.get(sql))
        return execute(cursor, sql, *args, **kwargs)

    def connect(*args, **kwargs):
        assert connections
        return connections.pop(0)

    monkeypatch.setattr(driver, "connect", connect)
    monkeypatch.setattr(cursor_type, "execute", trace)
    scenario = "memory-grant" if engine == "sqlserver" else "replication"
    details, page, console = capture(tmp_path, capsys, engine, scenario, driver)
    prefix = "sqlserver_" if engine == "sqlserver" else ""
    error = check_pair(details, page, console, prefix + first)
    assert error["timeout"]["connection_status"] == "DISCARDED"
    assert old.closed and new.closed and not connections
    assert calls[old][-1] == first and calls[old].count(first) == 1
    assert first not in calls[new] and checkpoint in calls[new]
    samples = {row["collector"]: row for row in details["samples"]}
    if engine == "postgresql":
        assert details["vendor_evidence"]["replication_node"] == [{"in_recovery": False}]
    if denied:
        assert calls[new][-1] == checkpoint and second not in calls[new]
        assert not samples["reconnect"]["success"] and prefix + second not in samples
        assert details["collection_skips"][prefix + second]["status"] == "NOT_EXECUTED"
        assert all("重连或预检失败" in text and second in text for text in (console, page))
    else:
        assert calls[new].index(checkpoint) < calls[new].index(second)
        assert calls[new].count(second) == 1 and samples[prefix + second]["success"]
        assert "reconnect" not in samples
        if engine == "sqlserver":
            assert samples[prefix + second]["row_count"] == 1


@pytest.mark.parametrize("sync", [False, True])
def test_truncated_core_still_collects_independent_sql(sync, tmp_path, capsys, monkeypatch):
    from dataclasses import replace

    from dba.postgresql import PostgreSQLAdapter

    driver = make_driver("postgresql")
    if sync:
        driver.connection.results["active_sessions"] = [waiter(1)]
    original = PostgreSQLAdapter.execute_readonly

    def capped(adapter, script):
        result = original(adapter, script)
        return replace(result, truncated=True) if result.collector_name == "active_sessions" else result

    monkeypatch.setattr(PostgreSQLAdapter, "execute_readonly", capped)
    details, _, _ = capture(tmp_path, capsys, "postgresql", "slow", driver)
    assert details["incomplete"] and not details["emergency_evidence_complete"]
    assert not details["full_profile_evidence_complete"]
    calls = driver.connection.executed
    assert calls.count("active_sessions") == calls.count("long_running") == 1
    assert calls.count("sync_rep") == int(sync)


@pytest.mark.parametrize("engine", ["mysql", "postgresql"])
@pytest.mark.parametrize("fail", [None, "top_sql_source", "top_sql", "top_sql_info"])
def test_top_sql_exact_step_evidence(engine, fail, tmp_path, capsys):
    driver, faults, _ = _fake_driver(engine)
    if fail:
        faults[fail] = SqlDeadlineExpired("Execute")
    _, doc, cli, html = _render_three_outputs(engine, tmp_path, capsys, driver)
    details = doc["report"]["details"]
    expected = ["top_sql_source", "top_sql", "top_sql_info"]
    if fail:
        expected = expected[:expected.index(fail) + 1]
    assert [s["collector"] for s in details["samples"]] == expected
    assert all("rows" not in s for s in details["samples"])
    for step in expected:
        assert step in cli and step in html
    if fail:
        failed = details["samples"][-1]
        assert failed["collection_status"] == "TIMEOUT" and not failed["success"]
        assert doc["top_sql"]["database_error"]["top_sql_category"] == "TIMEOUT"
        assert failed["database_error"]["timeout"] == doc["top_sql"]["database_error"]["timeout"]
        path = failed["database_error"]["timeout"]["script_path"]
        assert cli.count(path) == 1 and path in html
        assert "采集超时" in cli and "CANCEL_STATUS_UNKNOWN" in cli
        assert "采集超时" in html and "CANCEL_STATUS_UNKNOWN" in html
        if fail == "top_sql_info":
            assert doc["top_sql"]["items"] and doc["top_sql"]["completeness"] == "PARTIAL"
    else:
        assert all(s["success"] for s in details["samples"])
        assert "采集超时" not in cli


@pytest.mark.usefixtures("audit")
@pytest.mark.parametrize("engine", ROUTES)
@pytest.mark.parametrize("bad_close", ["none", "cursor", "both"])
def test_secondary_cleanup_never_overwrites_primary(engine, bad_close, tmp_path, capsys, monkeypatch):
    audit_path = tmp_path / "dba.jsonl"
    driver = make_driver(engine)
    connection = driver.connection
    failures = connection.fail if engine == "oracle" else connection.failures
    failures["transactions"] = SqlDeadlineExpired("Execute")
    cursor_type = type(connection.cursor())
    execute, close = cursor_type.execute, cursor_type.close

    def mark(cursor, sql, *args, **kwargs):
        names = connection.sql_names if engine == "oracle" else connection.scripts
        cursor.probe = names.get(sql) == "transactions"
        return execute(cursor, sql, *args, **kwargs)

    def cleanup(cursor):
        close(cursor)
        if bad_close != "none" and getattr(cursor, "probe", False):
            raise RuntimeError("password=hidden007")

    if bad_close == "both":
        def broken_close():
            raise RuntimeError("password=hidden007")

        connections = [connection, make_driver(engine).connection]
        monkeypatch.setattr(driver, "connect", lambda *args, **kwargs: connections.pop(0))
        monkeypatch.setattr(connection, "close", broken_close)
    monkeypatch.setattr(cursor_type, "execute", mark)
    monkeypatch.setattr(cursor_type, "close", cleanup)
    details, page, console = capture(tmp_path, capsys, engine, "slow", driver)
    error = check_pair(details, page, console, "transactions")
    assert error["timeout"]["connection_status"] == ("UNKNOWN" if bad_close == "both" else "DISCARDED")
    events = [json.loads(line) for line in audit_path.read_text("utf8").splitlines()]
    event, = [e for e in events if e["sql_script"] == "transactions"]
    good, = [e for e in events if e["sql_script"] == "active_sessions"]
    for entry in (good, event):
        assert entry["script_timeout_seconds"] == entry["effective_timeout_seconds"] == 10
    assert "hidden007" not in audit_path.read_text("utf8")
    if bad_close != "none":
        expected = "FAILED" if bad_close == "both" else "SUCCESS"
        assert error["cursor_cleanup_status"] == event["cursor_cleanup_status"] == "FAILED"
        assert error["connection_cleanup_status"] == event["connection_cleanup_status"] == expected
        assert all("游标清理 FAILED" in text and f"连接清理 {expected}" in text for text in (console, page))
    else:
        assert "cursor_cleanup_status" not in error and "游标清理 FAILED" not in console


def test_lock_wait_does_not_claim_innodb_setting(tmp_path, capsys):
    driver = make_driver("mysql")
    driver.connection.failures["transactions"] = RuntimeError(1205, "Lock wait timeout exceeded")
    error = check_pair(*capture(tmp_path, capsys, "mysql", "slow", driver), "transactions")
    assert error["timeout"]["cancellation_reason"] == "lock_wait_timeout"


@pytest.mark.parametrize("engine", ["sqlserver", "oracle", "mysql"])
def test_capped_active_sessions_keep_independent_modules_only(engine, tmp_path, capsys, monkeypatch):
    from dba.registry import fetch_bounded_rows

    driver = make_driver(engine)
    old = driver.connection
    if engine == "mysql":
        fresh = make_driver(engine).connection
        connections = [old, fresh]
        monkeypatch.setattr(driver, "connect", lambda *args, **kwargs: connections.pop(0))

    def cap(cursor, max_rows, *args, **kwargs):
        conn = cursor.connection
        name = conn.calls[-1][0] if engine == "oracle" else conn.executed[-1]
        return fetch_bounded_rows(cursor, 1 if name == "active_sessions" else max_rows, *args, **kwargs)

    monkeypatch.setattr(f"dba.{engine}.fetch_bounded_rows", cap)
    details, _, _ = capture(tmp_path, capsys, engine, "slow", driver)
    samples = {s["collector"]: s for s in details["samples"]}
    assert samples["active_sessions"]["truncated"] and samples["active_sessions"]["success"]
    assert details["incomplete"] and not details["full_profile_evidence_complete"]
    assert samples[ROUTES[engine][-1]]["success"]
    if engine == "mysql":
        assert old.closed and not connections and "active_sessions" not in fresh.executed
        assert "recent_statements" not in fresh.executed
        assert details["recent_statements"][0]["evidence_status"] == "NOT_COLLECTED_CORE_INCOMPLETE"
