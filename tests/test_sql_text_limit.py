import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

from dba.cli import _effective_settings
from dba.core import DatabaseInstance, DatabaseType
from dba.diagnostic_config import SQL_TEXT_LIMIT, flatten_diagnostics, resolve_diagnostics
from dba.incident import build_incident_summary
from dba.inventory import Inventory, ValidationError
from dba.mysql_collectors import redact_statement
from dba.presentation import render_json
from dba.registry import SqlScriptRegistry, bind_oracle_sql_text_limit, bind_sql_text_limit
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.security import check_sql
from dba.settings import (
    MySQLSettings,
    OracleSettings,
    PostgreSQLSettings,
    SQLServerSettings,
    validate_diagnostic_settings,
)
from dba.slow import SlowReport
from dba.sqlserver import SQLServerAdapter
from tests import test_mysql, test_oracle, test_postgresql, test_sqlserver

ROOT = Path(__file__).resolve().parents[1]

SOURCES = {
    DatabaseType.SQLSERVER: ("active_requests", "connections", "active_sql",
                             "plan_request", "plan_cached"),
    DatabaseType.POSTGRESQL: ("active_sessions", "long_running", "transactions", "disk_transactions"),
    DatabaseType.MYSQL: ("active_requests", "active_requests_basic", "active_requests_no_waits",
                         "active_requests_legacy", "active_sessions", "active_sessions_legacy",
                         "transactions", "disk_transactions", "recent_statements"),
    DatabaseType.ORACLE: ("active_requests", "long_running", "previous_sql"),
}
NATIVE_PARAMS = {
    "active_sql": (10, 10, 10),
    "plan_request": (1048576, 1048576, 57),
    "plan_cached": (1048576, 1048576, 57),
    "recent_statements": (59, 18, 59),
}


def asset(engine: DatabaseType) -> DatabaseInstance:
    return DatabaseInstance("demo", "Test", engine, "test.invalid", 1234, "example")


@pytest.mark.parametrize("engine", list(SOURCES))
def test_settings_global_only_and_opt_in(tmp_path: Path, engine: DatabaseType) -> None:
    default = _effective_settings(asset(engine), None)
    assert default.max_sql_text_chars is None
    config = tmp_path / "settings.yaml"
    config.write_text(f"diagnostics: {{{SQL_TEXT_LIMIT}: 73}}", encoding="utf-8")
    configured = _effective_settings(asset(engine), config)
    assert configured.max_sql_text_chars == 73
    _, evidence = resolve_diagnostics(configured, asset(engine), config)
    assert evidence[SQL_TEXT_LIMIT]["value"] == 73
    assert evidence[SQL_TEXT_LIMIT]["source"] == "SETTINGS_GLOBAL"

    config.write_text(f"{engine.value}: {{{SQL_TEXT_LIMIT}: 73}}", encoding="utf-8")
    with pytest.raises(ValidationError, match="global settings"):
        validate_diagnostic_settings(config)
    with pytest.raises(ValidationError, match="global settings"):
        _effective_settings(asset(engine), config)
    other = DatabaseType.MYSQL if engine == DatabaseType.SQLSERVER else DatabaseType.SQLSERVER
    with pytest.raises(ValidationError, match="global settings"):
        _effective_settings(asset(other), config)


@pytest.mark.parametrize("value", [True, False, "50", 5.0, 0, -1, 16385, None])
def test_invalid_global_text_limit(value: object) -> None:
    with pytest.raises(ValidationError, match="integer in 1..16384"):
        flatten_diagnostics({SQL_TEXT_LIMIT: value})


@pytest.mark.parametrize("placement", ["asset", "defaults", "top-level", "connection"])
def test_inventory_cannot_set_text_limit(tmp_path: Path, placement: str) -> None:
    entry = dict(id="demo", name="Test", db_type="sqlserver", host="test.invalid", port=1433,
                 credential_alias="example")
    inventory = {"databases": [entry]}
    if placement == "defaults":
        inventory["defaults"] = {"diagnostics": {SQL_TEXT_LIMIT: 10}}
    elif placement == "top-level":
        entry[SQL_TEXT_LIMIT] = 10
    else:
        entry["diagnostics" if placement == "asset" else "connection"] = {SQL_TEXT_LIMIT: 10}
    path = tmp_path / "inventory.yaml"
    path.write_text(yaml.safe_dump(inventory), encoding="utf-8")
    with pytest.raises(ValidationError):
        Inventory.load(path)


@pytest.mark.parametrize(("engine", "name"), [
    (engine, name) for engine, names in SOURCES.items() for name in names
])
def test_reviewed_sql_sources_bind_cap_without_reordering_native_parameters(
    engine: DatabaseType, name: str,
) -> None:
    registry = SqlScriptRegistry(ROOT / "sql")
    script = registry.get(name, engine)
    registry.authorize(script, engine)
    sql = script.text
    original = NATIVE_PARAMS.get(name)
    if engine == DatabaseType.ORACLE:
        assert bind_oracle_sql_text_limit(sql, None, None) == (sql, None)
        rendered, params = bind_oracle_sql_text_limit(sql, 2, None)
        assert "SUBSTR4" in rendered and set(params.values()) == {2}
        _, max_params = bind_oracle_sql_text_limit(sql, 16384, None)
        assert max(max_params.values()) == 16384  # The nonzero mode bind.
        assert max_params["dba_text_chars_1000"] == 1000
    else:
        marker = "?" if engine == DatabaseType.SQLSERVER else "%s"
        assert bind_sql_text_limit(sql, None, marker, original) == (sql, original)
        rendered, params = bind_sql_text_limit(sql, 2, marker, original)
        assert rendered.count(marker) == len(params)
        assert len(params) > len(original or ())
        if name in ("active_sql", "plan_request", "plan_cached", "recent_statements"):
            assert tuple(v for v in params if v not in (2, 4)) == original
        if name == "recent_statements":
            assert params == (2, 2, 59, 18, 59)
            _, higher = bind_sql_text_limit(sql, 16384, marker, original)
            assert higher == (1001, 1000, 59, 18, 59)
        if name == "active_sql":
            assert "LEFT(stmt.statement_sample, 2000)" in rendered
    check_sql(rendered, engine)


@pytest.mark.parametrize("engine", list(SOURCES))
def test_adapter_dispatches_database_side_text_limit(engine: DatabaseType) -> None:
    if engine == DatabaseType.SQLSERVER:
        driver = test_sqlserver.FakeDriver()
        adapter = SQLServerAdapter(asset(engine), test_sqlserver.MemoryCredentialProvider(),
                                   SqlScriptRegistry(ROOT / "sql"),
                                   SQLServerSettings(max_sql_text_chars=37), driver=driver)
    elif engine == DatabaseType.POSTGRESQL:
        adapter, driver = test_postgresql.adapter(settings=PostgreSQLSettings(max_sql_text_chars=37))
    elif engine == DatabaseType.MYSQL:
        adapter, driver = test_mysql.adapter(settings=MySQLSettings(max_sql_text_chars=37))
    else:
        adapter, driver = test_oracle.adapter_for_test(settings=OracleSettings(max_sql_text_chars=37))
    name = SOURCES[engine][0]
    script = adapter.registry.get(name, engine)
    with adapter:
        if engine == DatabaseType.ORACLE:
            rendered, parameters = bind_oracle_sql_text_limit(script.text, 37, None)
            driver.connection.sql_names[rendered] = name
        else:
            marker = "?" if engine == DatabaseType.SQLSERVER else "%s"
            rendered, parameters = bind_sql_text_limit(script.text, 37, marker, None)
            driver.connection.scripts[rendered] = name
        result = adapter.execute_readonly(script)
    assert result.success
    if engine == DatabaseType.MYSQL:
        assert driver.connection.executed_parameters[-1] == parameters
    elif engine == DatabaseType.SQLSERVER:
        assert driver.connection.bound_parameters[-1] == parameters
    else:
        assert driver.connection.bound_parameters[-1] == (name, parameters)


def test_mysql_redaction_stays_bounded_after_sql_cap() -> None:
    text, truncated, _ = redact_statement("SELECT 'not-a-visible-value' AS name", max_chars=5)
    assert text == "SELEC" and truncated
    text, _, _ = redact_statement("SELECT 'cut-before-closing", max_chars=20)
    assert text is None or "cut-before-closing" not in text
    assert redact_statement(None, max_chars=1) == (None, False, "SQL_TEXT_UNAVAILABLE")


def test_empty_bounded_statement_keeps_html_truncation_and_json_identity() -> None:
    request = {"session_id": 42, "request_id": 0, "statement_start_offset": 0,
               "statement_end_offset": -1, "statement_sql_text": "",
               "statement_sql_text_truncated": True, "sql_text": "batch-only"}
    report = SlowReport(asset(DatabaseType.SQLSERVER), datetime.now(timezone.utc), "slow", (), {
        "all_requests": [request],
    })
    before = asdict(report)
    page = HtmlReportRenderer().render(build_report_model(report, build_incident_summary(report)))
    card = page.split('id="current-request-001"', 1)[1].split("</section>", 1)[0]
    assert "会话 42 / 请求 0" in card
    assert "当前语句文本已截断。" in card
    assert "batch-only" not in card and "data-copy" not in card
    assert json.loads(render_json(report))["details"]["all_requests"] == [request]
    assert asdict(report) == before
