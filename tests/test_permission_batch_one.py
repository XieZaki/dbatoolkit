"""Four-engine preflight and status checks with in-memory driver connections."""

import json
from html import unescape

import pytest
from test_slow_database_errors import MemoryCredentialProvider, _command
from test_sql_timeout_recovery import ROUTES, make_driver
from test_sql_timeout_report import capture
from test_sqlserver import _database_connect, _guest_right
from test_timeout_classification import _error

from dba import cli
from dba.sql_timeout import SqlDeadlineExpired


def provider(engine):
    return MemoryCredentialProvider("MONITOR") if engine == "oracle" else MemoryCredentialProvider()


def run_command(tmp_path, capsys, engine, driver, command="status", *, human=False, expected=0):
    args = _command(tmp_path, engine)[:4] + [command, "fixture"]
    if not human:
        args.append("--json")
    code = cli.main(args, provider=provider(engine), driver=driver)
    output = capsys.readouterr().out
    assert "fixtureSecret" not in output
    assert code == expected, output[:700]
    return output if human else json.loads(output)


@pytest.mark.parametrize("engine", ROUTES)
@pytest.mark.parametrize("scenario", ["slow", "top-sql"])
def test_diagnostic_admission_parity(engine, scenario, tmp_path, capsys):
    driver = make_driver(engine)
    details, page, console = capture(tmp_path, capsys, engine, scenario, driver)
    evidence = details["account_security"]
    assert evidence["admission_status"] == "ALLOWED"
    assert evidence["classification"] == "NON_PRIVILEGED"
    assert evidence["scope"] in evidence["summary"]
    assert evidence["summary"] in page and evidence["summary"] in console
    assert "current_user" not in json.dumps(evidence)


@pytest.mark.parametrize("engine", ROUTES)
@pytest.mark.parametrize("command", ["check", "test-connection", "status"])
def test_connection_and_status_scope(engine, command, tmp_path, capsys):
    data = run_command(tmp_path, capsys, engine, make_driver(engine), command)
    console = run_command(tmp_path, capsys, engine, make_driver(engine), command, human=True)
    assert data["success"] and data["account_security"]["admission_status"] == "ALLOWED"
    assert data["account_security"]["summary"] in console
    if command == "status":
        assert data["status"] == "READY" and not data["warnings"]
        assert all(s["success"] for s in data["samples"])


def unsafe(engine):
    driver = make_driver(engine)
    conn = driver.connection
    if engine == "sqlserver":
        conn.results["monitor_capabilities"][0]["is_sysadmin"] = None
    elif engine == "mysql":
        conn.results["monitor_grants"] = [{"Grants": "GRANT UPDATE ON app.t TO monitor@localhost"}]
    elif engine == "postgresql":
        conn.results["preflight"][0]["unsafe_capability"] = "RELATION_RISK"
    else:
        conn.data["preflight_owned_objects"] = [dict(owned_objects=1)]
    return driver


@pytest.mark.parametrize("engine", ROUTES)
def test_denied_admission_evidence(engine, tmp_path, capsys):
    driver = unsafe(engine)
    args = _command(tmp_path, engine, json_mode=False)
    assert cli.main(args, provider=provider(engine), driver=driver) == 1
    output = capsys.readouterr().out
    doc = json.loads((tmp_path / "slow.json").read_bytes())
    page = unescape((tmp_path / "slow.html").read_text("utf8"))
    evidence = doc["account_security"]
    assert evidence["admission_status"] == "DENIED" and evidence["read_only_verified"] is False
    assert evidence["summary"] in page and evidence["summary"] in output
    assert evidence["classification"] != "NON_PRIVILEGED"
    assert driver.connection.closed
    if engine == "mysql":
        assert evidence["reason"] == "WRITE_CAPABILITY"
        assert evidence["write_capability_detected"]["name"] == "UPDATE"
    if engine == "sqlserver":
        assert evidence["classification"] == "UNKNOWN" and doc["trigger_reason"]["name"] == "sysadmin"
        assert "server_info" not in driver.connection.executed


@pytest.mark.parametrize("engine", ["sqlserver", "postgresql"])
def test_defaults_are_disclosed(engine, tmp_path, capsys):
    driver = make_driver(engine)
    if engine == "sqlserver":
        driver.connection.results["monitor_permissions"] = [_guest_right("CREATE SEQUENCE"), _database_connect()]
        marker = "持久序列"
    else:
        driver.connection.results["preflight"][0]["public_temp"] = True
        marker = "PUBLIC"
    details, page, console = capture(tmp_path, capsys, engine, "slow", driver)
    evidence = details["account_security"]
    assert evidence["admission_status"] == "ALLOWED"
    assert marker in evidence["summary"] and marker in page and marker in console


@pytest.mark.parametrize("engine", ROUTES)
@pytest.mark.parametrize("fault", ["denied", "timeout", "reconnect_denied"])
def test_status_continues_only_after_full_preflight(engine, fault, tmp_path, capsys, monkeypatch):
    driver = make_driver(engine)
    first = driver.connection
    fresh = (unsafe(engine) if fault == "reconnect_denied" else make_driver(engine)).connection
    pool = [first, fresh]
    calls = {first: [], fresh: []}
    _, denial, checkpoint, _ = ROUTES[engine]
    probe = first.cursor()
    cursor_type = type(probe)
    probe.close()
    execute = cursor_type.execute

    def connect(*args, **kwargs):
        conn = pool.pop(0)
        if conn is fresh:
            assert first.closed
        return conn

    def trace(cursor, sql, *args, **kwargs):
        conn = cursor.connection
        name = (conn.sql_names if engine == "oracle" else conn.scripts).get(sql)
        if name and name != "set_config":
            calls[conn].append(name)
        if name == "active_sessions":
            assert conn is first
            if fault == "timeout":
                raise SqlDeadlineExpired("Execute")
            raise _error(engine, denial, f"{denial} permission denied password=fixtureSecret")
        return execute(cursor, sql, *args, **kwargs)

    monkeypatch.setattr(driver, "connect", connect)
    monkeypatch.setattr(cursor_type, "execute", trace)
    result = run_command(tmp_path, capsys, engine, driver, expected=1)
    assert not pool and first.closed and fresh.closed
    assert calls[first][-1] == "active_sessions"
    assert result["status"] == "PARTIAL" and result["active_sessions"] is None
    samples = {s["collector"]: s for s in result["samples"]}
    assert samples["server-info"]["success"] and samples["database-status"]["success"]
    failed = samples["active-sessions"]
    assert not failed["success"] and failed["database_error"]
    if fault == "timeout":
        assert failed["collection_status"] == "TIMEOUT"
        assert failed["database_error"]["timeout"]["execution_phase"] == "Execute"
    if fault == "reconnect_denied":
        assert result["account_security"]["admission_status"] == "DENIED"
        assert not samples["reconnect"]["success"] and result["connection"] == "DISCONNECTED"
        assert result["collection_skips"]["long-running"]["status"] == "NOT_EXECUTED"
        assert result["long_running"] is None and "long_running" not in calls[fresh]
    else:
        assert calls[fresh].index(checkpoint) < len(calls[fresh]) - 1
        assert samples["long-running"]["success"] and result["connection"] == "READY"
        assert "collection_skips" not in result
        assert "active_sessions" not in calls[fresh]


@pytest.mark.parametrize("engine", ["mysql", "sqlserver"])
def test_failed_request_query_is_not_replayed(engine, tmp_path, capsys):
    driver = make_driver(engine)
    driver.connection.failures["active_requests"] = TimeoutError("timeout")
    result = run_command(tmp_path, capsys, engine, driver, expected=1)
    assert driver.connection.executed.count("active_requests") == 1
    assert result["active_requests"] is result["long_running"] is None
    assert result["collection_skips"]["long-running"]["status"] == "DEPENDENCY_FAILED"


@pytest.mark.parametrize("engine", ROUTES)
def test_slow_reconnect_denial_has_separate_scope(tmp_path, capsys, engine, monkeypatch):
    driver = make_driver(engine)
    old, new = driver.connection, unsafe(engine).connection
    errors = old.fail if engine == "oracle" else old.failures
    errors["transactions"] = SqlDeadlineExpired("Execute")
    connections = iter((old, new))
    monkeypatch.setattr(driver, "connect", lambda *args, **kwargs: next(connections))
    details, page, console = capture(tmp_path, capsys, engine, "slow", driver)
    security = details["account_security"]
    assert security["initial"]["admission_status"] == "ALLOWED"
    assert security["admission_status"] == "DENIED"
    assert security["summary"] in console and security["summary"] in page
    assert old.closed and new.closed


@pytest.mark.parametrize("command", ["status", "check", "test-connection"])
@pytest.mark.parametrize("engine", ROUTES)
def test_rejected_account_never_ready(command, engine, tmp_path, capsys):
    doc = run_command(tmp_path, capsys, engine, unsafe(engine), command, expected=1)
    human = run_command(tmp_path, capsys, engine, unsafe(engine), command, human=True, expected=1)
    assert not doc["success"] and doc.get("status") != "READY"
    security = doc["account_security"]
    assert security["admission_status"] == "DENIED"
    assert security["summary"] in human and "准入通过" not in human
    if engine == "mysql":
        assert "NON_PRIVILEGED" not in json.dumps(doc)
    if engine == "sqlserver":
        assert doc["privilege_classification"]["classification"] == "UNKNOWN"
