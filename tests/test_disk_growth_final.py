"""Focused regressions for common Disk-Growth output and input validation."""

import sqlite3
from pathlib import Path
from typing import Any

import pytest
from test_disk_growth import ROOT, instance, result

from dba.cli import main
from dba.core import DatabaseType
from dba.disk_growth import build_disk_report
from dba.incident import build_incident_summary
from dba.reporting import HtmlReportRenderer
from dba.reporting.disk_sections import disk_table_for_display, format_disk_duration
from dba.reporting.formatting import format_percent
from dba.reporting.model import (
    HumanReportPolicy,
    ReportCodeBlock,
    ReportModel,
    ReportSection,
    ReportTable,
)
from dba.reporting.presenters import render_bounded


@pytest.mark.parametrize(("engine", "profile", "script", "row", "field"), [
    (DatabaseType.MYSQL, "mysql_disk_84", "disk_schemas", {"data_bytes": 0, "index_bytes": None}, "index_bytes"),
    (DatabaseType.POSTGRESQL, "postgresql_disk_14_16", "disk_database", {"size_bytes": None}, "size_bytes"),
    (DatabaseType.ORACLE, "oracle_disk_modern", "disk_temp_instance", {"size_bytes": 25, "free_bytes": None}, "free_bytes"),
    (DatabaseType.SQLSERVER, "sqlserver_disk_2022", "disk_log",
     {"log_size_bytes": 10, "log_used_bytes": None, "log_used_percent": 0, "log_reuse_wait_desc": "NOTHING"},
     "log_used_bytes"),
])
def test_success_without_key_metric_never_certifies_health(
    engine: DatabaseType, profile: str, script: str, row: dict[str, Any], field: str,
) -> None:
    report = build_disk_report(instance(engine), (result(script, row),), "16",
                               required_collectors=(script,), optional_collectors=(), profile_id=profile)
    assert report.details["metric_gaps"] == {script: [field]}
    assert report.details["samples"][0]["success"] is True
    assert build_incident_summary(report).status == "UNKNOWN"
    assert report.details["required_evidence_complete"] is False


def test_empty_column_is_hidden_and_zero_is_retained() -> None:
    table = disk_table_for_display(ReportTable(("对象", "空列", "页数", "复核建议"),
                                  (("a", "—", "0", "检查范围"), ("b", "未知", "1", "检查范围")),
                                  cell_links=((0, 0, "#a"), (0, 2, "#quota"))))
    assert table.headers == ("对象", "页数", "复核建议")
    assert table.rows == (("a", "0", "检查范围"), ("b", "1", "—"))
    assert table.cell_links == ((0, 0, "#a"), (0, 1, "#quota"))


def test_disk_percent_precision_preserves_nonzero_and_unknown() -> None:
    assert [format_percent(value) for value in (0, "0.082870779282", 7.8231e-5, 95.126, None)] == [
        "0.00%", "0.08%", "<0.01%", "95.13%", "—",
    ]


@pytest.mark.parametrize(("content", "expected"), [
    (None, "文件不存在"), ("databases: wrong_type", "databases must be a list"),
    ("databases: [\n  passKey: VAULT_TEST_ONLY", "YAML 格式错误"),
])
def test_inventory_error_has_safe_cause_path_and_guidance(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], content: str | None, expected: str,
) -> None:
    path = tmp_path / "inventory.yaml"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    assert main(["--inventory", str(path), "list"]) == 1
    console = capsys.readouterr().out
    assert expected in console and str(path) in console and "dba validate" in console
    assert "VAULT_TEST_ONLY" not in console


def test_settings_validation_reports_settings_path(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    inventory = tmp_path / "inventory.yaml"
    inventory.write_text("databases: []\n", encoding="utf-8")
    settings = tmp_path / "settings.yaml"
    settings.write_text("diagnostics:\n  diagnostic_sql_timeout_seconds: 999\n", encoding="utf-8")
    assert main(["--inventory", str(inventory), "--settings", str(settings), "--sql-root", str(ROOT / "sql"),
                 "validate"]) == 1
    console = capsys.readouterr().out
    assert str(settings) in console and "diagnostic_sql_timeout_seconds" in console and "1..60" in console


def test_unknown_cli_parameter_does_not_echo_arbitrary_value(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["list", "--unknown-option", "SYNTHETIC_UNPROTECTED_VALUE"])
    assert exc.value.code == 2
    console = capsys.readouterr().err
    assert "参数错误" in console and "--help" in console
    assert "SYNTHETIC_UNPROTECTED_VALUE" not in console


def test_tempdb_rank_keeps_head_of_each_population() -> None:
    source = (ROOT / "sql/sqlserver/disk_temp_sessions.sql").read_text(encoding="utf-8")
    query = source.replace("tempdb.sys.", "").replace("sys.", "").replace("@@SPID", "-1").replace("COUNT_BIG", "COUNT")
    with sqlite3.connect(":memory:") as connection:
        connection.row_factory = sqlite3.Row
        counters = ("session_id, user_objects_alloc_page_count, user_objects_dealloc_page_count,"
                    "internal_objects_alloc_page_count, internal_objects_dealloc_page_count")
        connection.execute(f"CREATE TABLE dm_db_task_space_usage ({counters})")
        connection.execute(f"CREATE TABLE dm_db_session_space_usage ({counters})")
        connection.execute("CREATE TABLE dm_exec_sessions(session_id, login_time, login_name, host_name, program_name,"
                           "is_user_process)")
        connection.executemany("INSERT INTO dm_exec_sessions VALUES (?, NULL, NULL, NULL, NULL, 1)",
                               ((i,) for i in range(1, 202)))
        connection.executemany("INSERT INTO dm_db_session_space_usage VALUES (?, ?, 0, 0, 0)",
                               ((i, 900 - i if i <= 100 else 0) for i in range(1, 202)))
        connection.executemany("INSERT INTO dm_db_task_space_usage VALUES (?, ?, 0, 0, 1)",
                               ((i, i) for i in range(101, 202)))
        rows = list(connection.execute(query))
    selected = {row["session_id"]: row for row in rows}
    assert len(selected) == 100
    assert selected[1]["completed_rank"] == 1 and selected[201]["active_rank"] == 1
    assert selected[201]["active_internal_bytes"] == -8192
    assert selected[1]["eligible_session_count"] == 201

def test_capacity_warning_uses_shared_threshold() -> None:
    inputs = (result("disk_log", {"log_size_bytes": 1000, "log_used_bytes": 900, "log_used_percent": 90,
                                 "log_reuse_wait_desc": "NOTHING"}),)
    common = {"required_collectors": ("disk_log",), "optional_collectors": (), "profile_id": "sqlserver_disk_2022"}
    default = build_disk_report(instance(DatabaseType.SQLSERVER), inputs, "16", **common)
    configured = build_disk_report(instance(DatabaseType.SQLSERVER), inputs, "16", usage_warning_percent=95, **common)
    assert default.findings[0].title == "SQLSERVER_LOG_HIGH_USAGE"
    assert not configured.findings
    assert configured.details["other"]["usage_warning_percent"] == 95
    assert configured.details["log"]["remaining_log_bytes"] == 100

def test_disk_render_budget_keeps_overview_quality_and_archive_errors() -> None:
    report = build_disk_report(instance(DatabaseType.ORACLE), (), "19", required_collectors=(),
                               optional_collectors=(), profile_id="oracle_disk_modern")
    sections = (
        ReportSection("oracle-disk-overview", "概览"),
        ReportSection("oracle-archive", "归档异常", tables=(ReportTable(("目标",), (("DEST31",),)),)),
        ReportSection("detail", "明细", tables=(ReportTable(("行",), tuple((str(i) + "x" * 1000,)
                                                                        for i in range(25))),)),
        ReportSection("collection-quality", "采集明细"),
    )
    model = ReportModel("Oracle Disk Growth", (), build_incident_summary(report), sections, "disk-growth")

    def render(item: ReportModel) -> str:
        return "\n".join(section.title + section.summary + "\n".join(
            "|".join(row) for table in section.tables for row in table.rows) for section in item.sections)

    policy = HumanReportPolicy(soft_report_bytes=4096, hard_report_bytes=8192)
    assert "24" + "x" * 1000 in render_bounded(model, render)
    bounded = render_bounded(model, render, policy=policy)
    assert "DEST31" in bounded and "采集明细" in bounded and "概览" in bounded
    assert "完整采集证据见同名 JSON" in bounded and len(bounded.encode("utf-8")) <= 8192

@pytest.mark.parametrize(("native_row", "expected"), [
    ({"File_size": 0}, 0), ({"FILE_SIZE": "0"}, 0), ({"File_size": 8}, 8),
    ({"File_size": None}, None), ({"Log_name": "binlog.1"}, None),
])
def test_mysql_binlog_metric_uses_analyzer_column_names(native_row: dict[str, Any], expected: int | None) -> None:
    report = build_disk_report(instance(DatabaseType.MYSQL), (result("disk_binlogs", native_row),), "8.4.11",
                               required_collectors=(), optional_collectors=("disk_binlogs",), profile_id="mysql_disk_84")
    assert report.details["log"].get("binlog_total_bytes") == expected
    assert report.details["optional_evidence_status"] == ("PARTIAL" if expected is None else "COMPLETE")
    assert report.details["metric_gaps"] == ({"disk_binlogs": ["file_size"]} if expected is None else {})
    assert report.details["log"]["listing_status"] == ("PARTIAL" if expected is None else "AVAILABLE")


def test_disk_duration_and_badge_free_collapsible() -> None:
    report = build_disk_report(instance(DatabaseType.ORACLE), (), "19", required_collectors=(),
                               optional_collectors=(), profile_id="oracle_disk_modern")
    sections = (
        ReportSection("disk-open", "普通章节",
                      tables=(ReportTable(("对象", "容量"), (("FRA", "0 B"),)),)),
        ReportSection("disk-folded", "折叠章节", collapsed=True, severity="WARNING",
                      code_blocks=(ReportCodeBlock("SQL 证据", "SELECT 1", "sql", True, copy_content="SELECT 1"),)),
    )
    model = ReportModel("Disk Growth", (("Database Type", "oracle"),), build_incident_summary(report), sections, "disk-growth")
    rendered = HtmlReportRenderer().render(model)
    assert '<nav class="disk-nav" aria-label="报告目录">' in rendered
    assert '<a class="skip-link" href="#disk-content">' in rendered
    assert 'tabindex="0" role="region" aria-label="对象、容量"' in rendered
    assert '<td class="numeric-cell">0 B</td>' in rendered
    assert 'class="badge INFO"' not in rendered
    assert "<h2>普通章节</h2>" in rendered and "<h2>折叠章节" not in rendered
    assert "<h3>SQL 证据" not in rendered and 'data-copy="SELECT 1"' in rendered
    assert 'class="badge WARNING"' in rendered
    assert 'id="copy-status" role="status" aria-live="polite"' in rendered
    assert [format_disk_duration(n) for n in (0, 0.125, 3600, 90061.25)] == [
        "0 秒", "0.125 秒", "1 小时", "1 天 1 小时 1 分钟 1.25 秒"]
