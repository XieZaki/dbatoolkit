"""Offline timeout evidence through the public CLI and its paired reports."""

import json
from collections import defaultdict
from html import unescape
from pathlib import Path
from typing import Any

import pytest
from test_slow_database_errors import (
    ROOT,
    FakeDriver,
    MemoryCredentialProvider,
    MySQLDriver,
    PostgreSQLDriver,
    _command,
    oracle_fixture,
)
from test_sqlserver import FakeCursor

from dba import cli
from dba.core import DatabaseType
from dba.registry import SqlScriptRegistry
from dba.reporting.normalizers import execution_status, execution_summary
from dba.sql_timeout import SqlDeadlineExpired


def capture(tmp_path: Path, capsys: pytest.CaptureFixture[str], engine: str, scenario: str,
            driver: Any) -> tuple[dict[str, Any], str, str]:
    args = _command(tmp_path, engine, json_mode=False)
    args[args.index("slow")] = scenario
    if scenario == "plan":
        args.extend(["--sql-id", "0123456789abc", "--child-number", "3"])
    provider = MemoryCredentialProvider("MONITOR") if engine == "oracle" else MemoryCredentialProvider()
    exit_code = cli.main(args, provider=provider, driver=driver)
    console = capsys.readouterr().out
    document = json.loads((tmp_path / "slow.json").read_text(encoding="utf-8"))
    page = (tmp_path / "slow.html").read_text(encoding="utf-8")
    assert exit_code == (0 if document["success"] else 1)
    assert "<probe>" not in page
    assert "hidden007" not in page + console + json.dumps(document)
    assert document["report"]["instance"]["credential_alias"] == "[REDACTED]"
    return document["report"]["details"], unescape(page), console


def check_pair(details: dict[str, Any], page: str, console: str, module: str) -> dict[str, Any]:
    sample = next(row for row in details["samples"] if row.get("collector", row.get("source")) == module)
    assert not sample["success"]
    error = sample.get("database_error") or sample["vendor_error"]
    timeout = error["timeout"]
    version = details.get("version") or details["version_profile"]["detected_raw_version"]
    configured = details["diagnostic_configuration"]["diagnostic_sql_timeout_seconds"]["value"]
    for text in (page, console):
        assert "采集超时" in text
        for label, value in (("数据库", error["database_type"]), ("版本", version), ("模块", module),
                             ("全局配置 s", configured), ("阶段", timeout["execution_phase"]),
                             ("耗时 ms", timeout["elapsed_ms"]), ("SQL", timeout["script_path"]),
                             ("脚本上限 s", timeout["script_timeout_seconds"]), ("应用上限 s", timeout["timeout_seconds"]),
                             ("有效超时 s", timeout["effective_timeout_seconds"]),
                             ("取消状态", timeout["cancellation_status"]), ("连接状态", timeout["connection_status"]),
                             ("取消机制", timeout["mechanism"]), ("取消原因", timeout["cancellation_reason"]),
                             ("错误信息", error["message"]), ("数据库错误码", error["vendor_code"]),
                             ("SQLSTATE", error["sqlstate"])):
            if value is not None:
                assert f"{label} {value}" in text
    assert console.count(timeout["script_path"]) == 1
    return error


@pytest.mark.parametrize(("engine", "module"), [
    ("mysql", "active_requests"), ("postgresql", "transactions"),
    ("oracle", "active_requests"), ("sqlserver", "active_sessions"),
])
def test_client_deadline_is_not_server_confirmation(engine, module, tmp_path, capsys):
    driver = {"mysql": MySQLDriver, "postgresql": PostgreSQLDriver,
              "oracle": lambda: oracle_fixture()[3], "sqlserver": FakeDriver}[engine]()
    if engine == "sqlserver":
        driver.connection.results.update(transactions=[], connections=[])
    failures = driver.connection.fail if engine == "oracle" else driver.connection.failures
    failures[module] = SqlDeadlineExpired("Execute")
    details, page, console = capture(tmp_path, capsys, engine, "slow", driver)
    error = check_pair(details, page, console, module)
    assert error["timeout"]["cancellation_status"] == "CANCEL_STATUS_UNKNOWN"
    assert error["timeout"]["connection_status"] == "DISCARDED"
    assert "CANCELLED_CONFIRMED" not in page + console
    assert all("数据库端停止未确认" in text for text in (page, console))


@pytest.mark.parametrize(("scenario", "script", "module"), [
    ("active-sql", "active_sql", "sqlserver_active_sql"),
    ("memory-grant", "memory_grant_granted", "sqlserver_memory_grant_granted"),
    ("replication", "replication_ag", "replication_ag"),
    ("disk-growth", "disk_transactions", "disk_transactions"),
    ("slow", "transactions", "transactions"),
])
def test_native_timeout_preserved_after_other_failures(scenario, script, module, tmp_path, capsys):
    driver = FakeDriver()
    conn = driver.connection
    conn.results = defaultdict(list, conn.results)
    if scenario == "disk-growth":
        for key in ("disk_files", "disk_log", "disk_tempdb", "disk_temp_usage"):
            conn.failures[key] = Exception("42000", "[42000] SELECT permission denied (229)")
    if scenario == "slow":
        conn.failures["active_sessions"] = Exception("42000", "[42000] SELECT permission denied (229)")
    conn.failures[script] = Exception("HYT00", "[HYT00] <probe> password=hidden007 (0) (SQLExecDirectW)")
    details, page, console = capture(tmp_path, capsys, "sqlserver", scenario, driver)
    error = check_pair(details, page, console, module)
    assert error["vendor_code"] == 0 and error["sqlstate"] == "HYT00"
    assert error["timeout"]["cancellation_status"] == "DRIVER_REPORTED"
    assert "<probe>" in console
    if scenario in {"slow", "disk-growth"}:
        assert details["samples"][0]["database_error"]["error_category"] == "PERMISSION_DENIED"
    if scenario == "disk-growth":
        assert sum(not row["success"] for row in details["samples"][:5]) == 5


def test_mysql_cancel_confirmed(tmp_path, capsys):
    driver = MySQLDriver()
    driver.connection.failures["active_requests"] = OSError(3024, "Maximum statement execution time exceeded")
    error = check_pair(*capture(tmp_path, capsys, "mysql", "slow", driver), "active_requests")
    assert error["timeout"]["cancellation_status"] == "CANCELLED_CONFIRMED"


def test_fetch_zero_different_limits_and_unknown_disposition():
    sample = {"collector": "requests", "error_type": "FetchTimeout", "database_error": {"timeout": {
        "execution_phase": "Fetch", "script_timeout_seconds": 15, "timeout_seconds": 4,
        "effective_timeout_seconds": 8, "elapsed_ms": 0}}}
    details = {"diagnostic_configuration": {"diagnostic_sql_timeout_seconds": {"value": 12}}}
    text = execution_summary(sample, "postgresql", details)
    assert execution_status(sample) == "采集超时"
    assert all(token in text for token in ("版本 未核验", "阶段 Fetch", "耗时 ms 0", "脚本上限 s 15",
                                           "全局配置 s 12", "应用上限 s 4", "有效超时 s 8",
                                           "取消状态 未确认", "连接状态 未知"))
    assert "None" not in text


@pytest.mark.parametrize("kind", ["QueryDenied", "QueryFailed", "FeatureUnsupported", "NotCollected"])
def test_deadline_metadata_alone_does_not_mean_timeout(kind):
    assert not execution_status({"error_type": kind, "database_error": {
        "timeout": {"effective_timeout_seconds": 10, "cancellation_status": "NOT_APPLICABLE"}}})


def test_oracle_supplemental_resource_once(tmp_path, capsys):
    driver = oracle_fixture()[3]
    driver.connection.fail["session_capacity"] = SqlDeadlineExpired("Execute")
    check_pair(*capture(tmp_path, capsys, "oracle", "slow", driver), "session_capacity")


def test_fetch_phase_in_all_three_outputs(tmp_path, capsys, monkeypatch):
    original_fetch = FakeCursor.fetchmany

    def fail_during_result(cursor, size):
        if cursor.connection.executed[-1] == "active_sql":
            raise SqlDeadlineExpired("Fetch")
        return original_fetch(cursor, size)

    monkeypatch.setattr(FakeCursor, "fetchmany", fail_during_result)
    driver = FakeDriver()
    driver.connection.results["active_sql"] = []
    error = check_pair(*capture(tmp_path, capsys, "sqlserver", "active-sql", driver), "sqlserver_active_sql")
    assert error["timeout"]["execution_phase"] == "Fetch"


def test_postgresql_statement_timeout_confirmed(tmp_path, capsys):
    driver = PostgreSQLDriver()
    failure = RuntimeError("canceling statement due to statement timeout")
    setattr(failure, "sqlstate", "57014")
    driver.connection.failures["transactions"] = failure
    error = check_pair(*capture(tmp_path, capsys, "postgresql", "slow", driver), "transactions")
    assert error["timeout"]["cancellation_status"] == "CANCELLED_CONFIRMED"
    assert error["sqlstate"] == "57014"


def test_top_sql_uses_native_timeout_fields(tmp_path, capsys):
    from test_top_sql_error_presentation import (
        _fake_driver,
        _native_exception,
        _render_three_outputs,
    )

    driver, failures, script = _fake_driver("sqlserver")
    failures[script] = _native_exception("sqlserver", None, "HYT00", "Query timeout expired")
    exit_code, document, console, page = _render_three_outputs("sqlserver", tmp_path, capsys, driver)
    assert exit_code == 1
    timeout = document["top_sql"]["database_error"]["timeout"]
    for output in (page, console):
        assert all(field in output for field in ("脚本上限（秒）", "应用上限（秒）", "生效超时（秒）",
                                                   timeout["cancellation_reason"], timeout["script_path"], "HYT00"))


def test_oracle_context_error_in_collector_results(tmp_path, capsys):
    driver = oracle_fixture()[3]
    name = "oracle_plan_context_modern"
    driver.connection.sql_names[SqlScriptRegistry(ROOT / "sql").get(name, DatabaseType.ORACLE).text] = name
    driver.connection.fail[name] = SqlDeadlineExpired("Execute")
    details, page, console = capture(tmp_path, capsys, "oracle", "plan", driver)
    result, = details["collector_results"]
    assert result["collector_name"] == name and not result["success"]
    timeout = result["database_error"]["timeout"]
    for text in (page, console):
        assert timeout["script_path"] in text and timeout["cancellation_reason"] in text
        assert f"模块 {name}" in text and "采集超时" in text


def test_version_detection_timeout_without_verified_version(tmp_path, capsys):
    driver = FakeDriver()
    driver.connection.failures["version_detect"] = SqlDeadlineExpired("Execute")
    args = _command(tmp_path, "sqlserver", json_mode=False)
    assert cli.main(args, provider=MemoryCredentialProvider(), driver=driver) == 1
    console = capsys.readouterr().out
    data = json.loads((tmp_path / "slow.json").read_text(encoding="utf-8"))
    page = (tmp_path / "slow.html").read_text(encoding="utf-8")
    assert not data["success"] and "active_sessions" not in driver.connection.executed
    assert data["collector_name"] == "version_detect"
    timeout = data["error"]["timeout"]
    for text in (page, console):
        assert "未核验" in text and "脚本上限 s" in text and "全局配置 s" in text
        assert timeout["script_path"] in text and timeout["cancellation_reason"] in text


def test_json_mode_keeps_all_timeouts_machine_readable(tmp_path, capsys):
    driver = FakeDriver()
    driver.connection.results["connections"] = []
    for script in ("active_sessions", "transactions"):
        driver.connection.failures[script] = SqlDeadlineExpired("Execute")
    args = _command(tmp_path, "sqlserver")
    assert cli.main(args, provider=MemoryCredentialProvider(), driver=driver) == 1
    document = json.loads(capsys.readouterr().out)
    assert document == json.loads((tmp_path / "slow.json").read_text(encoding="utf-8"))
    failed = [row for row in document["report"]["details"]["samples"] if not row["success"]]
    assert [row["collector"] for row in failed] == ["active_sessions", "transactions"]
    page = (tmp_path / "slow.html").read_text(encoding="utf-8")
    for row in failed:
        assert row["database_error"]["timeout"]["script_path"] in page
