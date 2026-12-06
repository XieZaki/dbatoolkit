from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml
from test_mysql import FakeDriver as MySQLDriver
from test_oracle import fixture as oracle_fixture
from test_postgresql import FakeDriver as PostgreSQLDriver
from test_sqlserver import PASSWORD, ROOT, MemoryCredentialProvider
from test_sqlserver import FakeDriver as SQLServerDriver
from test_top_sql_mysql import _info as mysql_info
from test_top_sql_mysql import _row as mysql_row
from test_top_sql_mysql import _source as mysql_source
from test_top_sql_postgresql import _row as pg_row
from test_top_sql_postgresql import _source as pg_source

from dba.cli import main
from dba.reporting import HtmlReportRenderer

_CONFIG = {
    "mysql": (3306, "8.4"),
    "postgresql": (5432, "16"),
    "oracle": (1521, "19c"),
    "sqlserver": (1433, "2022"),
}
_SECRETS = (
    PASSWORD, "fixture_pass_value", "fixture_dsn_value", "fixture_connection_value",
    "fixture_uri_user", "example_uri_password", "fixture_token_value",
)


def _native_exception(engine: str, code: int | str | None, state: str | None, cause: str) -> Exception:
    message = (
        f"{cause}; <probe>; {PASSWORD}; pwd=fixture_pass_value;"
        "DSN={fixture_dsn_value}; connection_string='fixture_connection_value';"
        " token=fixture_token_value; mysql://fixture_uri_user:example_uri_password@sample.invalid/db"
    )
    if engine == "mysql":
        return RuntimeError(code, message)
    if engine == "postgresql":
        error = RuntimeError(message)
        setattr(error, "sqlstate", state)
        return error
    if engine == "oracle":
        return RuntimeError(SimpleNamespace(full_code=code, message=message))
    return RuntimeError(state, f"{message} ({code}) (SQLExecDirectW)" if code else message)


def _fake_driver(engine: str) -> tuple[Any, dict[str, Exception], str]:
    if engine == "mysql":
        driver = MySQLDriver()
        results = driver.connection.results
        results["preflight"] = [{**results["preflight"][0], "server_version": "8.4.11"}]
        results["version_detect"] = [{"raw_version": "8.4.11"}]
        results["top_sql_source"] = [mysql_source()]
        results["top_sql_info"] = [mysql_info()]
        results["top_sql"] = [mysql_row(1000000000)]
    elif engine == "postgresql":
        driver = PostgreSQLDriver()
        driver.connection.results["top_sql_source"] = [pg_source()]
        driver.connection.results["top_sql_info"] = [{"stats_reset": "2026-10-01T00:00:00+00:00", "dealloc": 0}]
        driver.connection.results["top_sql"] = [pg_row(100)]
    elif engine == "oracle":
        *_, driver = oracle_fixture()
        return driver, driver.connection.fail, "top_sql_modern"
    else:
        driver = SQLServerDriver()
    return driver, driver.connection.failures, "top_sql"


def _render_three_outputs(
    engine: str, tmp_path: Path, capsys: pytest.CaptureFixture[str], driver: Any,
    *, expect_html: bool = True,
) -> tuple[int, dict[str, Any], str, str]:
    port, family = _CONFIG[engine]
    asset = {
        "id": "top-sql-lab", "name": "Top SQL test", "db_type": engine, "host": "test.invalid",
        "port": port, "version_family": family, "credential_alias": "fixture-alias",
    }
    if engine == "oracle":
        asset["service_name"] = "FREEPDB1"
    inventory = tmp_path / "inventory.yaml"
    inventory.write_text(yaml.safe_dump({"databases": [asset]}), encoding="utf-8")
    report = tmp_path / "top-sql.html"
    json_report = tmp_path / "top-sql.json"
    exit_code = main([
        "--inventory", str(inventory), "--sql-root", str(ROOT / "sql"),
        "diagnose", "top-sql-lab", "top-sql", "--report", str(report),
    ], provider=MemoryCredentialProvider(), driver=driver)
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert json_report.is_file() and report.is_file() is expect_html, output
    return (exit_code, json.loads(json_report.read_bytes().decode("utf-8")), output,
            report.read_text(encoding="utf-8") if expect_html else "")


@pytest.mark.parametrize(("engine", "code", "state", "cause", "category"), [
    pytest.param("mysql", 1142, None, "SELECT command denied on digest table", "PERMISSION_DENIED",
                 id="mysql-permission"),
    pytest.param("mysql", 3024, None, "maximum statement execution time exceeded", "TIMEOUT",
                 id="mysql-timeout"),
    pytest.param("mysql", 1064, None, "invalid statement syntax", "COLLECTION_FAILED", id="mysql-failure"),
    pytest.param("postgresql", None, "42501", "permission denied for view pg_stat_statements",
                 "PERMISSION_DENIED", id="postgresql-permission"),
    pytest.param("postgresql", None, "57014", "canceling statement due to statement timeout", "TIMEOUT",
                 id="postgresql-timeout"),
    pytest.param("postgresql", None, "42601", "syntax error at input", "COLLECTION_FAILED",
                 id="postgresql-failure"),
    pytest.param("oracle", "ORA-01031", None, "insufficient privileges", "PERMISSION_DENIED",
                 id="oracle-permission"),
    pytest.param("oracle", "DPY-4024", None, "call timeout of 1000 ms exceeded", "TIMEOUT",
                 id="oracle-timeout"),
    pytest.param("oracle", "ORA-00936", None, "missing expression", "COLLECTION_FAILED", id="oracle-failure"),
    pytest.param("sqlserver", 229, "42000", "SELECT permission denied", "PERMISSION_DENIED",
                 id="sqlserver-permission"),
    pytest.param("sqlserver", None, "HYT00", "Query timeout expired", "TIMEOUT", id="sqlserver-timeout"),
    pytest.param("sqlserver", 102, "42000", "Incorrect syntax near input", "COLLECTION_FAILED",
                 id="sqlserver-failure"),
    pytest.param("mysql", 1205, None, "Lock wait timeout exceeded", "COLLECTION_FAILED", id="mysql-lock-wait"),
    pytest.param("mysql", 2013, None, "Lost connection during query", "COLLECTION_FAILED", id="mysql-network"),
    pytest.param("postgresql", None, "57014", "canceling statement due to user request", "COLLECTION_FAILED",
                 id="postgresql-user-cancel"),
    pytest.param("postgresql", None, "55P03", "canceling statement due to lock timeout", "COLLECTION_FAILED",
                 id="postgresql-lock-wait"),
    pytest.param("oracle", "ORA-01013", None, "user requested cancel of current operation", "COLLECTION_FAILED",
                 id="oracle-user-cancel"),
    pytest.param("oracle", "ORA-12170", None, "Connect timeout occurred", "COLLECTION_FAILED",
                 id="oracle-network-timeout"),
    pytest.param("sqlserver", 1222, "42000", "Lock request time out period exceeded", "COLLECTION_FAILED",
                 id="sqlserver-lock-wait"),
    pytest.param("sqlserver", None, "HY008", "Operation canceled", "COLLECTION_FAILED", id="sqlserver-cancel"),
    pytest.param("sqlserver", None, "08S01", "Communication link failure", "COLLECTION_FAILED",
                 id="sqlserver-network"),
])
def test_top_sql_driver_failure_is_consistent_in_three_outputs(
    engine: str, code: int | str | None, state: str | None, cause: str, category: str,
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    driver, failures, script = _fake_driver(engine)
    failures[script] = _native_exception(engine, code, state, cause)
    exit_code, data, cli, html = _render_three_outputs(engine, tmp_path, capsys, driver)

    assert exit_code == 1 and data["success"] is False
    top = data["top_sql"]
    assert top == data["report"]["details"]["top_sql"]
    assert data["report"]["instance"]["credential_alias"] == "[REDACTED]"
    assert top["collection_status"] == ("PERMISSION_DENIED" if category == "PERMISSION_DENIED" else "FAILED")
    assert top["completeness"] == "UNKNOWN" and top["data_visibility"] == "UNAVAILABLE"
    assert top["items"] == []
    limitation = "COLLECTOR_TIMEOUT" if category == "TIMEOUT" else category
    assert {limitation} == set(top["limitations"]) & {"COLLECTOR_TIMEOUT", "COLLECTION_FAILED", "PERMISSION_DENIED"}
    error = top["database_error"]
    assert error["top_sql_category"] == category
    assert error["collector"] == script
    assert error["vendor_code"] == code and error["sqlstate"] == state
    assert cause in error["message"]
    for output in (cli, html):
        assert "错误分类" in output and f"({category})" in output
        assert cause in output and "主采集" in output
    assert "<probe>" not in html and "&lt;probe&gt;" in html
    for output in (json.dumps(data), cli, html):
        assert not any(secret in output for secret in _SECRETS)


@pytest.mark.parametrize(("engine", "code", "state"), [("mysql", 1142, None), ("postgresql", None, "42501")])
def test_top_sql_optional_permission_failure_keeps_ranked_rows(
    engine: str, code: int | None, state: str | None, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    driver, failures, _ = _fake_driver(engine)
    cause = "SELECT denied for statistics metadata"
    failures["top_sql_info"] = _native_exception(engine, code, state, cause)
    exit_code, data, cli, html = _render_three_outputs(engine, tmp_path, capsys, driver)
    top = data["top_sql"]
    assert exit_code == 0 and top["collection_status"] == "COLLECTED"
    assert top["completeness"] == "PARTIAL" and len(top["items"]) == 1
    assert top["database_error"]["collector"] == "top_sql_info"
    assert top["database_error"]["top_sql_category"] == "PERMISSION_DENIED"
    assert "PERMISSION_DENIED" in top["limitations"]
    for output in (cli, html):
        assert "补充统计元数据" in output and cause in output


@pytest.mark.parametrize("collection_succeeds", [False, True])
def test_top_sql_html_template_error_preserves_diagnostic_outputs(
    collection_succeeds: bool, tmp_path: Path, capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing_template(_renderer: HtmlReportRenderer, _name: str) -> str:
        raise FileNotFoundError("fixture_private_template_path")

    driver, failures, script = _fake_driver("mysql")
    if not collection_succeeds:
        failures[script] = _native_exception("mysql", 1142, None, "SELECT command denied on digest table")
    monkeypatch.setattr(HtmlReportRenderer, "_template", missing_template)
    exit_code, data, cli, _ = _render_three_outputs("mysql", tmp_path, capsys, driver, expect_html=False)

    assert exit_code == 1 and data["success"] is collection_succeeds
    assert "report_path" not in data
    assert data["html_report_error"]["error_type"] == "FileNotFoundError"
    top = data["top_sql"]
    if collection_succeeds:
        assert top["collection_status"] == "COLLECTED" and len(top["items"]) == 1
    else:
        assert top["database_error"]["top_sql_category"] == "PERMISSION_DENIED"
        assert "(PERMISSION_DENIED)" in cli
    assert data["html_report_error"]["message"] in cli
    assert "fixture_private_template_path" not in cli + json.dumps(data)
