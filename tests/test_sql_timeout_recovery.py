"""SQL-TIMEOUT-TESTS-008: real adapters with two distinct in-memory driver connections."""

import json

import pytest
from test_slow_database_errors import FakeDriver, MySQLDriver, PostgreSQLDriver, oracle_fixture
from test_slow_database_errors import audit as audit
from test_sql_timeout_report import capture, check_pair
from test_timeout_classification import _error

# Native transport loss, native denial, preflight fault site, independent collector.
ROUTES = {
    "sqlserver": ("08S01", "42000", "monitor_permissions", "connections"),
    "postgresql": ("08006", "42501", "preflight", "long_running"),
    "mysql": (2013, 1142, "monitor_grants", "blocking"),
    "oracle": ("DPY-4011", "ORA-01031", "preflight_owned_objects", "session_metrics"),
}


def make_driver(engine):
    if engine == "oracle":
        return oracle_fixture()[3]
    driver = {"mysql": MySQLDriver, "postgresql": PostgreSQLDriver, "sqlserver": FakeDriver}[engine]()
    if engine == "mysql":
        driver.connection.results["active_sessions"] = [{"processlist_id": 23, "user_name": "observed"}]
    elif engine == "postgresql":
        driver.connection.results["active_sessions"] = [{"pid": 23, "usename": "observed", "state": "active"}]
    else:
        driver.connection.results["connections"] = []
    return driver


@pytest.mark.usefixtures("audit")
@pytest.mark.parametrize("engine", ROUTES)
@pytest.mark.parametrize("fault", ["execute_close_failure", "fetch_preflight_denied", "transport_loss"])
def test_timeout_across_physical_connections(engine, fault, tmp_path, capsys, monkeypatch, sql_deadline_clock):
    """Do not replay the failed slot or lose the first snapshot on a second failure."""
    loss, denial, checkpoint, independent = ROUTES[engine]
    driver = make_driver(engine)
    original, fresh = driver.connection, make_driver(engine).connection
    connections = [original, fresh]
    executed = {original: [], fresh: []}
    close_original = original.close
    closes = []
    attempts = []
    applied = {}
    fetches = []
    rows = original.data if engine == "oracle" else original.results
    rows["transactions"] = [{"probe": "partial-row-008"}] * 3

    def connect(*args, **kwargs):
        attempts.append(len(closes))
        assert connections, "unexpected third connection"
        return connections.pop(0)

    def close():
        closes.append(original)
        if fault == "execute_close_failure":
            raise RuntimeError("synthetic cleanup failure")
        close_original()

    probe = original.cursor()
    cursor_type = type(probe)
    probe.close()
    execute, fetch = cursor_type.execute, cursor_type.fetchmany

    def trace_execute(cursor, sql, *args, **kwargs):
        connection = cursor.connection
        assert connection not in closes
        names = connection.sql_names if engine == "oracle" else connection.scripts
        name = names.get(sql)
        if name is None or name == "set_config":
            return execute(cursor, sql, *args, **kwargs)
        executed[connection].append(name)
        if connection is original and name in {"active_sessions", "transactions"}:
            if engine == "sqlserver":
                applied[name] = connection.timeout
            elif engine == "oracle":
                applied[name] = connection.call_timeout / 1000
        if connection is fresh and fault == "fetch_preflight_denied" and name == checkpoint:
            # ODBC 42000 alone is ambiguous. The native permission code follows the message.
            suffix = " (229) (SQLExecDirectW)" if engine == "sqlserver" else ""
            raise _error(engine, denial, f"{denial} SELECT permission denied password=hidden008{suffix}")
        if name == "transactions":
            assert connection is original
            if fault == "transport_loss":
                raise _error(engine, loss, f"{loss} connection lost password=hidden008")
            cursor.fetch_probe = True
            sql_deadline_clock.advance(10.25 if fault == "execute_close_failure" else 2)
        return execute(cursor, sql, *args, **kwargs)

    def trace_fetch(cursor, size):
        if getattr(cursor, "fetch_probe", False):
            fetches.append(size)
            sql_deadline_clock.advance(4.125)
        return fetch(cursor, size)

    monkeypatch.setattr(driver, "connect", connect)
    monkeypatch.setattr(original, "close", close)
    monkeypatch.setattr(cursor_type, "execute", trace_execute)
    monkeypatch.setattr(cursor_type, "fetchmany", trace_fetch)
    details, page, console = capture(tmp_path, capsys, engine, "slow", driver)
    document = json.loads((tmp_path / "slow.json").read_bytes())
    audit_text = (tmp_path / "dba.jsonl").read_text(encoding="utf-8")
    combined = page + console + json.dumps(document) + audit_text
    assert "hidden008" not in combined and "partial-row-008" not in combined
    assert attempts == [0, 1] and not connections
    assert closes == [original] and fresh.closed
    assert original.closed == (fault != "execute_close_failure")
    assert executed[original][-1] == "transactions" and executed[original].count("transactions") == 1
    assert not {"active_sessions", "transactions"}.intersection(executed[fresh])
    preflight = executed[original][:executed[original].index("version_detect")]
    assert checkpoint in preflight
    assert document["incident_summary"]["data_completeness"] != "COMPLETE"
    samples = {row["collector"]: row for row in details["samples"]}
    assert samples["active_sessions"]["success"] and samples["active_sessions"]["row_count"] == 1
    failure = samples["transactions"]
    assert not failure["success"] and failure["row_count"] == 0
    error = failure["database_error"]
    evidence = error["timeout"]
    assert evidence["cancellation_status"] == "CANCEL_STATUS_UNKNOWN"
    assert evidence["connection_status"] == ("UNKNOWN" if fault == "execute_close_failure" else "DISCARDED")
    assert fetches == ([1, 1] if fault == "fetch_preflight_denied" else [])
    if fault == "transport_loss":
        assert error["error_category"] == "CONNECTION_LOST"
        assert loss in (error["vendor_code"], error["sqlstate"])
        for output in (page, console):
            assert str(loss) in output and "数据库端停止未确认" in output
            assert evidence["script_path"] in output and "CANCELLED_CONFIRMED" not in output
    else:
        phase = "Fetch" if fault == "fetch_preflight_denied" else "Execute"
        assert failure["error_type"] == phase + "Timeout"
        assert evidence["execution_phase"] == phase
        assert evidence["elapsed_ms"] == 10250
        assert evidence["effective_timeout_seconds"] == 10
        check_pair(details, page, console, "transactions")

    events = [json.loads(line) for line in audit_text.splitlines()]
    for script in ("active_sessions", "transactions"):
        event, = [item for item in events if item["sql_script"] == script]
        assert event["timeout_seconds"] == 10
        if engine in {"oracle", "sqlserver"}:
            assert event["timeout_seconds"] == applied[script]
        if script == "transactions":
            assert event["result"] == "failed"
            for field in ("execution_phase", "cancellation_status", "connection_status", "script_path"):
                assert event[field] == evidence[field]
        else:
            assert event["result"] == "ok" and event["row_count"] == 1

    if fault == "fetch_preflight_denied":
        assert executed[fresh] == preflight[:preflight.index(checkpoint) + 1]
        assert independent not in executed[fresh]
        assert details["collection_skips"][independent]["status"] == "NOT_EXECUTED"
        second = samples["reconnect"]["database_error"]
        assert second["error_category"] == "PERMISSION_DENIED"
        assert denial in (second["sqlstate"], second["vendor_code"])
        assert "重连或预检失败" in page and "重连或预检失败" in console
        assert str(denial) in page
        if engine == "sqlserver":
            assert second["vendor_code"] == 229 and "229" in page
    else:
        assert executed[fresh][:len(preflight)] == preflight
        assert executed[fresh].index(independent) >= len(preflight)
        assert samples[independent]["success"] and "reconnect" not in samples
