from __future__ import annotations

import json
import re
from dataclasses import asdict, replace
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from dba.cli import _diagnostic_report_path
from dba.core import DatabaseInstance, DatabaseType, Finding, ReferenceCommand, Severity
from dba.incident import build_incident_summary
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.reporting.presenters import _local_time
from dba.slow import SlowReport
from dba.sql_text_evidence import PLAN_REFERENCE_SKIP_REASON
from dba.top_sql_report import TopSQLDiagnosticReport


@pytest.mark.parametrize(("engine", "row", "expected", "scope", "runtime", "event", "timing_label"), [
    (DatabaseType.MYSQL, {"processlist_id": 42, "duration_ms": 1250, "rows_examined": 40, "rows_affected": 0,
                         "rows_sent": 99, "cpu_ms": 123, "current_wait": "wait/io/file/innodb/innodb_data_file",
                         "wait_matches_statement": 1,
                         "sql_text": "SELECT '采集状态=COMPLETE' AS synthetic_mysql"},
     {"检查行数（当前语句截至采集）": "40 行", "影响行数（当前语句截至采集）": "0 行"},
     "检查行数与影响行数按原生语句事件展示", "00:00:01（1250 毫秒）",
     "wait/io/file/innodb/innodb_data_file", "当前等待事件"),
    (DatabaseType.POSTGRESQL, {"pid": 42, "duration_ms": 420, "datname": "fixture_pg", "cpu_ms": 123,
                              "reads": 8, "wait_event": "DataFileRead", "wait_event_type": "IO",
                              "query": "SELECT synthetic_pg"},
     {}, "pg_stat_activity 不提供单条执行的 CPU 或读取计数",
     "00:00:00（420 毫秒）", "DataFileRead", "当前等待事件"),
    (DatabaseType.ORACLE, {"sid": 42, "inst_id": 2, "sql_id": "synthetic", "duration_seconds": 3,
                           "duration_source": "LAST_CALL_ET_ACTIVE", "sql_cumulative_cpu_us": 9000,
                           "sql_cumulative_buffer_gets": 12, "sql_cumulative_disk_reads": 0,
                           "state": "WAITED KNOWN TIME", "event": "db file sequential read",
                           "sql_text": "SELECT synthetic_oracle"},
     {}, "V$SQL 子游标累计值不作为单次执行指标",
     "00:00:03（活动调用估计，3 秒）", "db file sequential read", "采样事件（当前等待未确认）"),
])
def test_slow_resource_cards_preserve_native_units_and_scopes(
    engine: DatabaseType, row: dict, expected: dict, scope: str, runtime: str, event: str, timing_label: str,
) -> None:
    instance = DatabaseInstance("fixture", "Fixture", engine, "192.0.2.1", 1, "monitor")
    report = SlowReport(instance, datetime(2026, 11, 10, tzinfo=timezone.utc), "slow", (),
                        {"active_requests": [row], "blocking_graph": {"roots": [], "children": {}}})
    original = asdict(report)
    model = build_report_model(report, build_incident_summary(report))
    request = next(section for section in model.sections if section.section_id == "current-request-001")
    assert runtime in dict(request.fields).values()
    assert set(expected).isdisjoint(dict(request.fields))
    card = next(section for section in model.sections if section.section_id == "sql-resource-001")
    metrics = dict(card.fields)
    assert {key: metrics[key] for key in expected} == expected
    assert metrics[timing_label] == event
    assert {"性能分析", "统计口径", "请求级资源计数"}.isdisjoint(metrics)
    sql_list = next(section for section in model.sections if section.section_id == "wb-sql-list")
    assert scope in sql_list.summary
    assert "返回行数" not in metrics and all("累计" not in key for key in metrics)
    assert runtime not in metrics.values()
    if engine is DatabaseType.ORACLE:
        assert "当前等待事件" not in metrics and "当前等待时长" not in metrics
        assert not any("子游标" in key for key in metrics)
        assert "9,000" not in "".join(metrics.values()) and "V$SQL" not in "".join(metrics.values())
    else:
        assert metrics["当前等待时长"] == "未采集"
    page = HtmlReportRenderer().render(model)
    assert 'id="sql-resource-001"' in page and 'href="#current-request-001"' in page
    if engine is DatabaseType.ORACLE:
        observed = page.split('id="sql-resource-001"', 1)[1].split("</section>", 1)[0]
        assert timing_label in observed and event in observed and "当前等待时长" not in observed
    assert "资源计数自请求开始累计至采集时刻" not in page
    assert "9,000 µs" not in page and "子游标累计 CPU" not in page
    if engine is DatabaseType.MYSQL:
        assert "采集状态=COMPLETE" in page.split('id="sql-resource-001"', 1)[1].split("</section>", 1)[0]
    assert asdict(report) == original


@pytest.mark.parametrize(("engine", "row", "identity", "access", "port"), [
    (DatabaseType.SQLSERVER, {"session_id": 61, "elapsed_ms": 10, "query_hash": "0xAB",
                              "statement_sql_text": "SELECT 1"},
     "query_hash 0xAB", "dba diagnose fixture plan --session 61",
     "未采集"),
    (DatabaseType.ORACLE, {"sid": 61, "sql_id": "synthetic", "child_number": 2, "duration_seconds": 1,
                           "sql_text": "SELECT 1 FROM dual"},
     "SQL_ID synthetic / CHILD_NUMBER 2", "dba diagnose fixture plan --sql-id synthetic --child-number 2",
     "未知（V$SESSION.PORT 无有效值）"),
    (DatabaseType.POSTGRESQL, {"pid": 61, "duration_ms": 10, "client_port": 50432, "query": "SELECT 1"},
     "执行身份未采集", "未生成计划参考", "50432"),
    (DatabaseType.MYSQL, {"processlist_id": 61, "duration_ms": 10, "sql_text": "SELECT 1"},
     "执行身份未采集", "未生成计划参考",
     "未知（客户端主机来源未确认）"),
])
def test_slow_workbench_states_plan_port_and_resource_scope_without_fabricating(
    engine: DatabaseType, row: dict, identity: str, access: str, port: str,
) -> None:
    instance = DatabaseInstance("fixture", "Fixture", engine, "192.0.2.1", 1521, "monitor")
    report = SlowReport(instance, datetime(2026, 11, 10, tzinfo=timezone.utc), "slow", (),
                        {"active_requests": [row], "blocking_graph": {"roots": [], "children": {}}})
    original = asdict(report)
    model = build_report_model(report, build_incident_summary(report))
    assert ("Endpoint", "192.0.2.1:1521") in model.metadata
    request = next(section for section in model.sections if section.section_id == "current-request-001")
    assert dict(request.detail_fields)["客户端源端口"] == port
    plan = next(section for section in model.sections if section.section_id == "plan-status")
    plan_row = plan.tables[0].rows[0]
    plan_state = "未采集"
    assert plan_row[0] == "1" and plan_row[3] == identity
    assert plan_row[5] == plan_row[6] == plan_state and plan_row[7].startswith(access)
    assert plan.tables[0].cell_links == ((0, 1, "#current-request-001"),)
    resources = next(section for section in model.sections if section.section_id == "wb-resources")
    scope = dict(resources.fields)
    assert scope["区间增量"] == "未采集"
    assert scope["并发"] == ("1 个活动请求" if engine is DatabaseType.SQLSERVER
                            else "已观察 1 个活动请求（部分证据）")
    assert all(not key.startswith("主机") and value != "待开发" for key, value in scope.items() if key != "区间增量")
    assert resources.summary == "活动请求采样不完整，暂不判断数据库资源压力。"
    page = HtmlReportRenderer().render(model)
    assert all(f'data-tab="{tab}"' in page for tab in (
        "page-overview", "page-sessions", "page-blocking", "page-sql", "page-plans", "page-resources"))
    plans = page.split('id="plans"', 1)[1].split('id="page-resources"', 1)[0]
    assert 'href="#current-request-001"' in plans and "执行计划树" not in plans
    assert ">未采集<" not in plans
    if engine in (DatabaseType.POSTGRESQL, DatabaseType.MYSQL):
        assert plan_row[8] == PLAN_REFERENCE_SKIP_REASON
        assert PLAN_REFERENCE_SKIP_REASON in plans and "查看采样 SQL" in plans
        assert "EXPLAIN" not in plans
    chips = page.split('aria-label="当前诊断目标实例">', 1)[1].split("</div>", 1)[0]
    assert "192.0.2.1:1521" in chips and "版本未知" not in chips and "不可用" not in chips
    assert '<span class="detail-label">版本</span>' not in page
    assert asdict(report) == original


@pytest.mark.parametrize(("engine", "request_row", "session_rows", "counters", "previous"), [
    (DatabaseType.POSTGRESQL, {"pid": 42, "duration_ms": 10, "query": "SELECT 42"},
     [{"pid": 42, "state": "active", "query": "SELECT 42"},
      {"pid": 43, "state": "idle in transaction", "query": "UPDATE fixture_rows SET v = 1"},
      {"pid": 44, "state": "active"}],
     ("未知", "—"),
     {"43": ("上一条 SQL（pg_stat_activity.query，会话非 active）", "UPDATE fixture_rows SET v = 1"),
      "44": ("上一条 SQL", "未采集")}),
    (DatabaseType.MYSQL, {"processlist_id": 42, "duration_ms": 10, "sql_text": "SELECT 42"},
     [{"processlist_id": 42, "command": "Query"}, {"processlist_id": 43, "command": "Sleep"}],
     ("未采集", "未采集"),
     {"43": ("上一条 SQL", "未采集")}),
    (DatabaseType.ORACLE, {"sid": 42, "duration_seconds": 1, "sql_text": "SELECT 42 FROM dual"},
     [{"sid": 42, "status": "ACTIVE"}, {"sid": 43, "status": "INACTIVE"}],
     ("—",), {"43": ("上一条 SQL", "未采集")}),
])
def test_slow_workbench_previous_sql_and_counters_only_use_reliable_sources(
    engine: DatabaseType, request_row: dict, session_rows: list[dict], counters: tuple[str, ...],
    previous: dict[str, tuple[str, str]],
) -> None:
    instance = DatabaseInstance("fixture", "Fixture", engine, "192.0.2.1", 1, "monitor")
    report = SlowReport(instance, datetime(2026, 11, 10, tzinfo=timezone.utc), "slow", (),
                        {"active_requests": [request_row], "all_sessions": session_rows,
                         "blocking_graph": {"roots": [], "children": {}}})
    original = asdict(report)
    model = build_report_model(report, build_incident_summary(report))
    sections = {section.section_id: section for section in model.sections}
    session_table = sections["wb-sessions"].tables[0]
    request_index = next(i for i, row in enumerate(session_table.rows) if row[0] == "42")
    counter_start = session_table.headers.index("运行时间") + 1
    assert session_table.rows[request_index][counter_start:counter_start + len(counters)] == counters
    details = sections["wb-session-details"].tables[0]
    by_session = {row[0]: row for row in details.rows}
    sql_index = details.headers.index("SQL 来源")
    assert details.headers[sql_index:sql_index + 2] == ("SQL 来源", "SQL 文本")
    assert ("42", sql_index, "#current-request-001") in {
        (details.rows[r][0], c, link) for r, c, link in details.cell_links}
    assert {sid: by_session[sid][sql_index:sql_index + 2] for sid in previous} == previous
    resources = dict(sections["wb-resources"].fields)
    assert resources["并发"] == "已观察 1 个活动请求（部分证据）"
    assert resources["区间增量"] == "未采集"
    assert resources["内存授予等待"] == "不支持"
    assert resources["CPU 调度等待"] == ("未知" if engine is DatabaseType.ORACLE else "不支持")
    assert resources["I/O 等待"] == "未知"
    assert all("待开发" not in value for name, value in sections["wb-engine-signals"].fields)
    page = HtmlReportRenderer().render(model)
    overview = page.split('id="page-overview"', 1)[1].split('id="page-sql"', 1)[0]
    assert "SELECT 42" not in overview and "UPDATE fixture_rows" not in overview
    sessions = page.split('id="page-sessions"', 1)[1].split('id="session-appendix"', 1)[0]
    assert sessions.count('data-session-detail="') == len(details.rows)
    assert 'id="sessionFilter"' in sessions and 'id="sessionStateFilter"' in sessions and 'data-native-state="' in sessions
    if engine is DatabaseType.POSTGRESQL:
        assert sessions.count("<code>UPDATE fixture_rows SET v = 1</code>") == 1
    assert asdict(report) == original


def test_slow_plan_status_without_current_requests_does_not_show_history() -> None:
    instance = DatabaseInstance("fixture", "Fixture", DatabaseType.SQLSERVER, "192.0.2.1", 1433, "monitor")
    report = SlowReport(instance, datetime(2026, 11, 10, tzinfo=timezone.utc), "slow", (),
                        {"active_requests": [], "blocking_graph": {"roots": [], "children": {}}})
    model = build_report_model(report, build_incident_summary(report))
    plan = next(section for section in model.sections if section.section_id == "plan-status")
    assert plan.tables == () and plan.summary == "本次采样没有当前活动 SQL，不展示历史 SQL 的执行计划。"


def _report() -> SlowReport:
    instance = DatabaseInstance("sqlserver2022", "SQL <Server>", DatabaseType.SQLSERVER,
                                "localhost", 1433, "monitor", environment="test")
    root = {"session_id": 57, "login_name": "app", "host_name": "host-a",
            "program_name": "<img src=x onerror=alert(1)>", "status": "sleeping",
            "blocked_count": 2, "open_transaction_count": 1,
            "transaction_age_seconds": 77}
    findings = (Finding("ROOT_BLOCKER", Severity.CRITICAL, root,
                        "Review the owning transaction.",
                        (ReferenceCommand("KILL 57;", "Manual review only."),), session="57"),)
    details = {
        "version": "16.0.4305.5", "incomplete": False,
        "concurrency": {"active_requests": 3, "blocked_requests": 2},
        "roots": [root],
        "blocking_graph": {"roots": [57], "children": {57: [59], 59: [67]}, "anomalies": []},
        "all_sessions": [{"session_id": sid, "login_name": "app", "host_name": "host-a",
                          "program_name": "simulator", "database_name": "AppDb", "status": "sleeping"}
                         for sid in (57, 59, 67, 68)],
        "all_requests": [
            {"session_id": 59, "status": "suspended", "database_name": "AppDb",
             "elapsed_ms": 77135, "wait_type": "LCK_M_X", "blocking_session_id": 57,
             "sql_text": "UPDATE t SET value = '<script>alert(1)</script>'"},
            {"session_id": 67, "status": "suspended", "database_name": "AppDb",
             "elapsed_ms": 50120, "wait_type": "LCK_M_X", "blocking_session_id": 59,
             "sql_text": "UPDATE t SET value = 2"},
            {"session_id": 68, "status": "running", "database_name": "AppDb",
             "elapsed_ms": 62000, "wait_type": "WAITFOR", "cpu_ms": 0,
             "logical_reads": 0, "reads": 0, "writes": 0,
             "sql_text": "WAITFOR DELAY '00:02:00'"},
        ],
        "transactions": [{"session_id": 57, "transaction_id": "tx-1",
                          "transaction_age_seconds": 77, "used_ublk": 4}],
        "long_running": [
            {"session_id": 59, "status": "suspended", "database_name": "AppDb",
             "elapsed_ms": 77135, "wait_type": "LCK_M_X", "blocking_session_id": 57,
             "sql_text": "UPDATE t SET value = 1"},
            {"session_id": 67, "status": "suspended", "database_name": "AppDb",
             "elapsed_ms": 50120, "wait_type": "LCK_M_X", "blocking_session_id": 59},
            {"session_id": 68, "status": "running", "database_name": "AppDb",
             "elapsed_ms": 62000, "wait_type": "WAITFOR", "cpu_ms": 0,
             "logical_reads": 0, "reads": 0, "writes": 0,
             "sql_text": "WAITFOR DELAY '00:02:00'"},
        ],
        "samples": [{"collector": name, "success": True, "truncated": False,
                     "row_count": 1} for name in
                    ("active_sessions", "active_requests", "blocking", "transactions", "connections")],
    }
    return SlowReport(instance, datetime(2026, 10, 17, tzinfo=timezone.utc), "slow", findings, details)


@pytest.mark.parametrize(("transaction_evidence", "expected"), [
    ({}, "UNKNOWN"),
    ({"transaction_observed": True, "transaction_identity_verified": False,
      "unfinished_transaction_confirmed": True}, "UNKNOWN"),
    ({"transaction_observed": True, "transaction_identity_verified": True,
      "unfinished_transaction_confirmed": True}, "YES"),
    ({"transaction_observed": False, "transaction_identity_verified": None,
      "unfinished_transaction_confirmed": False}, "NO"),
])
def test_sqlserver_incident_open_transaction_requires_identity_evidence(
    transaction_evidence: dict[str, bool | None], expected: str,
) -> None:
    report = _report()
    report.details["roots"][0].update(transaction_evidence)
    summary = build_incident_summary(report)
    candidate = summary.root_cause_candidate
    assert candidate is not None
    assert candidate["session"] == 57
    assert candidate["open_transaction"] == expected
    assert (" and verified open transaction" in candidate["reason"]) is (expected == "YES")
    assert summary.recovery_actions[0].open_transaction == expected
    if not transaction_evidence:
        assert candidate["transaction_identity_verified"] == "UNKNOWN"
        page = HtmlReportRenderer().render(build_report_model(report, summary))
        assert "还不能确认这个会话和未结束事务是不是同一个" in page


def _top_sql_payload(database_type: DatabaseType = DatabaseType.MYSQL, *,
                     completeness: str = "PARTIAL", visibility: str = "PARTIAL",
                     association_status: str = "UNMATCHED") -> dict[str, object]:
    engine = database_type.value
    identity_fields: dict[str, object] = ({"digest": "digest-001", "schema_name": "app"}
        if database_type is DatabaseType.MYSQL else
        {"queryid": 8107, "dbid": 16384, "userid": 10, "toplevel": True})
    identity = {"database_engine": engine, "kind": "STATEMENT", "fields": identity_fields}
    return {
        "database_engine": engine,
        "database_version": "16.15 (Debian 16.15-1)" if database_type is DatabaseType.POSTGRESQL else "8.4.11",
        "collection_status": "COLLECTED", "completeness": completeness,
        "data_visibility": visibility, "profile_id": f"{engine}_top_sql",
        "collection_timestamp": "2026-11-04T23:58:13+00:00",
        "ranking_metric": "total_exec_time" if database_type is DatabaseType.POSTGRESQL else "sum_timer_wait",
        "ranking_direction": "DESCENDING", "metric_name": "total_exec_time" if database_type is DatabaseType.POSTGRESQL else "sum_timer_wait",
        "metric_unit": "milliseconds" if database_type is DatabaseType.POSTGRESQL else "picoseconds",
        "metric_semantics": "CUMULATIVE", "metric_scope": "SQL_STATEMENT",
        "collection_scope": "INSTANCE", "evidence_source": "pg_stat_statements" if database_type is DatabaseType.POSTGRESQL else "performance_schema.events_statements_summary_by_digest",
        "limitations": ["COUNTER_EPOCH_UNKNOWN", "SOURCE_COVERAGE_INCOMPLETE"]
        if completeness == "PARTIAL" else [],
        "source_metadata": {"statement_instrument_count": 214,
                            "statement_instrument_disabled_count": 15,
                            "statement_instrument_untimed_count": 15}
        if database_type is DatabaseType.MYSQL else {},
        "items": [{"rank": 1, "metric_value": 9876, "sql_identity": identity,
                   "sql_text_association": {"status": association_status,
                                            "sql_text": "MUST_NOT_BE_SHOWN"}}],
    }


def _top_sql_report(database_type: DatabaseType = DatabaseType.MYSQL, *,
                    completeness: str = "PARTIAL", visibility: str = "PARTIAL") -> TopSQLDiagnosticReport:
    instance = DatabaseInstance("synthetic-top-sql", "Synthetic Top SQL", database_type,
                                "localhost", 1, "synthetic-monitor", environment="test")
    details: dict[str, object] = {"version": "160015" if database_type is DatabaseType.POSTGRESQL else "8.4.11",
                                  "top_sql": _top_sql_payload(database_type,
                                      completeness=completeness, visibility=visibility)}
    return TopSQLDiagnosticReport(instance, datetime(2026, 11, 4, tzinfo=timezone.utc),
                                  "top-sql", (), details)


class _HTMLReferences(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: list[str] = []
        self.fragments: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        identifier = values.get("id")
        if identifier:
            self.ids.append(identifier)
        href = values.get("href")
        if href and href.startswith("#"):
            self.fragments.append(href[1:])


def test_html_slow_report_formats_incident_evidence_and_escapes_database_text() -> None:
    report = _report()
    report.details["all_requests"][-1].update(
        request_kind="ACTIVE_WAIT", request_interpretation="WAITFOR 主动等待")
    report.details["long_running"] = report.details["long_running"][:-1]
    summary = build_incident_summary(report, "reports/sqlserver2022_slow.html")
    page = HtmlReportRenderer().render(build_report_model(report, summary))
    assert '<html lang="zh-CN">' in page
    assert page.index('id="summary"') < page.index('id="root-assessment"')
    assert page.index('id="root-assessment"') < page.index('id="blocking-chain"')
    assert page.index('id="blocking-chain"') < page.index('id="manual-action"')
    assert "锁与阻塞链" in page and "会话身份与来源" in page
    assert "未结束事务" in page and "请求列表" in page
    assert "59" in page and "67" in page
    workload = next(section for section in build_report_model(report, summary).sections
                    if section.section_id == "workload-summary")
    assert workload.summary == "长运行请求 2 条 · 阻塞相关 2 条 · 非阻塞 0 条。"
    assert workload.summary not in page
    assert 'class="report-section manual-action"' in page
    assert "Toolkit 不执行 KILL" in page
    assert "KILL 57;" in page and "Toolkit 是否执行" in page and "回滚风险" in page
    assert "WAITFOR（主动延迟）" in page and "LCK_M_X" in page
    blocking = next(section for section in build_report_model(report, summary).sections
                    if section.section_id == "blocking")
    assert [row[0].strip().removeprefix("└─ ") for row in blocking.tables[0].rows] == ["57", "59", "67"]
    assert [row[2] for row in blocking.tables[0].rows] == ["—", "57", "59"]
    assert [row[3] for row in blocking.tables[0].rows] == ["0", "1", "2"]
    assert "共" in page and "省略0条" not in page
    command_index = page.index("KILL 57;")
    assert "<details" in page[:command_index] and "动手前请先重新核对会话身份" in page
    assert "00:01:17" in page
    assert "<img src=x" not in page
    assert "<script>alert(1)</script>" not in page
    assert re.search(r'data-copy(?:-value)?="UPDATE t SET value = &#x27;&lt;script&gt;alert\(1\)', page)
    assert '<details' in page and "会话 59 · 当前执行语句" in page
    assert "请求 未知" not in page
    assert "UPDATE t SET value = 1" in page[page.index('id="session-appendix"'):]
    assert '{"session_id"' not in page and "{'session_id'" not in page
    assert "https://" not in page and "http://" not in page
    assert '<script src=' not in page and "<script>alert(1)</script>" not in page
    assert "<script>" in page  # Inline interaction code is required by the approved offline template.


def test_slow_template_is_model_driven_and_contains_no_approved_template_demo_values() -> None:
    report = _report()
    page = HtmlReportRenderer().render(build_report_model(
        report, build_incident_summary(report, "reports/report.html")))

    assert 'id="summary"' in page and 'id="root-assessment"' in page
    assert 'id="blocking-chain"' in page and 'id="manual-action"' in page
    assert 'id="collection-quality"' in page and 'id="session-appendix"' in page
    assert "SQL &lt;Server&gt;" in page and "16.0.4305.5" in page
    assert "mysql-test-01" not in page and "APP-SRV-01" not in page
    assert "TRX-88421" not in page and "2026-11-01 20:31:02" not in page
    assert "10.0.1.25" not in page and "OrderService" not in page
    assert '<link rel="stylesheet" href="http' not in page
    assert '<script src="http' not in page


def test_slow_report_colors_sessions_from_blocking_evidence_not_runtime_guessing() -> None:
    report = _report()
    page = HtmlReportRenderer().render(build_report_model(
        report, build_incident_summary(report, "reports/report.html")))

    assert 'data-diagnostic-state="blocked"' in page
    assert 'data-diagnostic-state="clear"' in page
    assert "已确认参与阻塞" in page
    assert "完整采样确认未参与阻塞" in page
    assert 'data-session-search="true"' in page
    assert "MySQL PROCESSLIST_ID" not in page

    partial = _report()
    partial.details["blocking_graph"] = {"roots": [], "children": {}, "anomalies": []}
    partial.details["samples"] = [
        {**sample, "success": False} if sample["collector"] == "active_requests" else sample
        for sample in partial.details["samples"]]
    partial_page = HtmlReportRenderer().render(build_report_model(
        partial, build_incident_summary(partial, "reports/report.html")))
    assert 'data-diagnostic-state="partial"' in partial_page
    assert "阻塞状态未能确认" in partial_page


def test_slow_template_is_self_contained_responsive_and_keyboard_operable() -> None:
    template_path = Path(__file__).parents[1] / "dba" / "reporting" / "templates" / "slow_report.html"
    template = template_path.read_text(encoding="utf-8")
    root_tokens = re.search(r":root\s*\{[^}]*\}", template, re.DOTALL)
    assert root_tokens is not None
    remaining_css = template.replace(root_tokens.group(0), "", 1)

    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", remaining_css)
    assert "overflow-x:clip" in template
    assert "100vw" not in template
    assert "max-width:1120px" in template
    assert "max-width:850px" in template
    assert "max-width:560px" in template
    assert ":focus-visible" in template and ":active" in template and ":disabled" in template
    assert "aria-busy" in template and ".toast.success" in template and ".toast.error" in template
    assert "prefers-reduced-motion:reduce" in template
    assert not re.search(r"<(?:script|link|img)\b[^>]+(?:src|href)=\"https?://", template, re.IGNORECASE)


def test_slow_hero_status_is_green_only_for_complete_healthy_evidence() -> None:
    report = _report()
    base = build_report_model(report, build_incident_summary(report, "reports/report.html"))
    renderer = HtmlReportRenderer()

    healthy = replace(base, incident_summary=replace(
        base.incident_summary, status="HEALTHY", severity="INFO", data_completeness="COMPLETE"))
    assert 'status-pill clear' in renderer.render(healthy)

    unknown = replace(base, incident_summary=replace(
        base.incident_summary, status="UNKNOWN", severity="INFO", data_completeness="COMPLETE"))
    assert 'status-pill unknown' in renderer.render(unknown)

    incomplete = replace(base, incident_summary=replace(
        base.incident_summary, status="HEALTHY", severity="INFO", data_completeness="PARTIAL"))
    assert 'status-pill caution' in renderer.render(incomplete)


def test_slow_report_renders_multiple_roots_and_unbounded_depth_as_direct_edges() -> None:
    report = _report()
    report.details["blocking_graph"] = {
        "roots": [57, 70],
        "children": {57: [59], 59: [67], 67: [71], 71: [72], 70: [73]},
        "anomalies": [],
    }
    page = HtmlReportRenderer().render(build_report_model(
        report, build_incident_summary(report, "reports/report.html")))

    assert "70" in page and "72" in page and "73" in page
    assert "Direct Blocker" not in page
    assert "直接阻塞者" in page
    assert "71" in page and "72" in page


@pytest.mark.parametrize("database_type,session,extra_headers,extra_values", [
    (DatabaseType.MYSQL, {"processlist_id": 36, "thread_id": 8036},
     ("MySQL PROCESSLIST_ID", "THREAD_ID"), ("36", "8036")),
    (DatabaseType.POSTGRESQL, {"pid": 236}, ("PostgreSQL PID",), ("236",)),
    (DatabaseType.SQLSERVER, {"session_id": 57}, ("会话",), ("57",)),
    (DatabaseType.ORACLE, {"inst_id": 2, "sid": 57, "serial_number": 901},
     ("Oracle INST_ID", "Oracle SID", "SERIAL#"), ("2", "57", "901")),
])
def test_slow_html_preserves_native_session_identity_by_database(
        database_type: DatabaseType, session: dict[str, int],
        extra_headers: tuple[str, ...], extra_values: tuple[str, ...]) -> None:
    report = _report()
    report = replace(report, instance=DatabaseInstance(
        "synthetic", "Synthetic", database_type, "localhost", 1, "monitor", environment="test"))
    identity = {**session, "login_name": "monitor-user", "host_name": "workload-host",
                "database_name": "TestDb", "status": "sleeping"}
    request = {**session, "status": "suspended", "sql_text": "SELECT synthetic_current_sql",
               "blocking_session_id": None}
    sid = f"{session['inst_id']}:{session['sid']}" if database_type == DatabaseType.ORACLE else str(
        next(iter(session.values())))
    child = f"{session['inst_id']}:58" if database_type == DatabaseType.ORACLE else str(int(sid) + 1)
    report.details.update({
        "all_sessions": [identity, {**session, **({"sid": 58} if database_type == DatabaseType.ORACLE else
                                                  {"pid": int(sid) + 1} if database_type == DatabaseType.POSTGRESQL else
                                                  {"processlist_id": int(sid) + 1, "thread_id": 8037}
                                                  if database_type == DatabaseType.MYSQL else
                                                  {"session_id": int(sid) + 1})}],
        "all_requests": [request],
        "blocking_graph": {"roots": [sid], "children": {sid: [child]}, "anomalies": []},
        "samples": [{"collector": name, "success": True, "truncated": False, "row_count": 1}
                    for name in ("active_sessions", "active_requests", "blocking", "transactions", "connections")],
    })
    page = HtmlReportRenderer().render(build_report_model(
        report, build_incident_summary(report, "reports/report.html")))
    for value in (*extra_headers, *extra_values):
        assert value in page
    assert "synthetic_current_sql" in page


def test_sqlserver_current_request_cards_keep_statement_and_exact_session_sources_together() -> None:
    report = _report()
    report.details.update({
        "all_sessions": [
            {"session_id": 70, "login_name": "login-a", "original_login_name": "original-a",
             "nt_user_name": "DOMAIN\\a", "host_name": "same-host",
             "client_net_address": "192.0.2.70", "program_name": "client-a",
             "client_interface_name": "ODBC", "host_process_id": 7000,
             "database_name": "AppDb"},
            {"session_id": 71, "login_name": "login-b", "original_login_name": "original-b",
             "nt_user_name": "DOMAIN\\b", "host_name": "same-host",
             "client_net_address": "192.0.2.71", "program_name": "client-b",
             "client_interface_name": ".Net SqlClient", "host_process_id": 7100,
             "database_name": "AppDb"},
        ],
        "all_requests": [
            {"session_id": 70, "request_id": 1, "status": "running", "database_id": 5,
             "database_name": "AppDb", "start_time": "2026-11-08T12:00:00+00:00",
             "elapsed_ms": 2000, "cpu_ms": 125, "logical_reads": 8, "reads": 2, "writes": 1,
             "wait_type": None, "wait_ms": 0, "blocking_session_id": 0, "wait_resource": None,
             "sql_text": "BATCH_SQL_MUST_NOT_APPEAR: SELECT 0; SELECT first_stmt",
             "statement_start_offset": 32, "statement_end_offset": 60,
             "statement_sql_text": "SELECT first_stmt", "statement_sql_text_truncated": False},
            {"session_id": 70, "request_id": 2, "status": "suspended", "database_id": 5,
             "database_name": "AppDb", "start_time": "2026-11-08T12:00:01+00:00",
             "elapsed_ms": 3000, "cpu_ms": 250, "logical_reads": 18, "reads": 3, "writes": 0,
             "wait_type": "LCK_M_X", "wait_ms": 1500, "blocking_session_id": 72,
             "wait_resource": "KEY: 5:7200", "sql_text": "BATCH_SQL_MUST_NOT_APPEAR: SELECT 0; SELECT second_stmt",
             "statement_start_offset": 32, "statement_end_offset": 62,
             "statement_sql_text": "SELECT second_stmt", "statement_sql_text_truncated": False},
            {"session_id": 71, "request_id": 1, "status": "running", "database_id": 5,
             "database_name": "AppDb", "elapsed_ms": 1000, "cpu_ms": 5,
             "logical_reads": 1, "reads": 0, "writes": 0, "wait_type": None,
             "wait_ms": 0, "blocking_session_id": 0, "wait_resource": None,
             "sql_text": "BATCH_SQL_MUST_NOT_APPEAR: SELECT third_stmt",
             "statement_sql_text": "SELECT third_stmt", "statement_sql_text_truncated": False},
        ],
        "long_running": [],
        "blocking_graph": {"roots": [], "children": {}, "anomalies": []},
        "samples": [{"collector": "active_requests", "success": True,
                     "truncated": False, "row_count": 3}],
    })
    model = build_report_model(report, build_incident_summary(report, "reports/current.html"))
    page = HtmlReportRenderer().render(model)
    serialized = json.dumps(asdict(report), ensure_ascii=False, default=str)

    assert "BATCH_SQL_MUST_NOT_APPEAR" in serialized
    assert "statement_sql_text" in serialized and "SELECT second_stmt" in serialized
    assert page.count('id="current-request-') == 3
    assert "BATCH_SQL_MUST_NOT_APPEAR" not in page
    assert "SELECT first_stmt" in page and "SELECT second_stmt" in page
    first = re.search(r'<section class="report-section" id="current-request-001">.*?</section>',
                      page, re.DOTALL)
    second = re.search(r'<section class="report-section" id="current-request-002">.*?</section>',
                       page, re.DOTALL)
    third = re.search(r'<section class="report-section" id="current-request-003">.*?</section>',
                      page, re.DOTALL)
    assert first and second and third
    assert "login-a" in first.group() and "SELECT first_stmt" in first.group()
    assert "login-a" in second.group() and "SELECT second_stmt" in second.group()
    assert "login-b" in third.group() and "192.0.2.71" in third.group()
    assert "CPU 时间" not in first.group() and "逻辑读取" not in first.group()
    assert "阻塞者" not in second.group() and "LCK_M_X" not in second.group()
    resources = {section.section_id: dict(section.fields) for section in model.sections
                 if section.section_id.startswith("sql-resource-")}
    assert resources["sql-resource-001"]["CPU 时间（自请求开始累计）"] == "125 ms"
    assert resources["sql-resource-001"]["逻辑读取（自请求开始累计）"] == "8 页（按 8 KiB/页折合 64 KiB）"
    assert resources["sql-resource-001"]["写入计数（自请求开始累计）"] == "1 次"
    assert "统计口径" not in resources["sql-resource-001"]
    assert page.count("CPU、读取和写入为当前请求自开始累计至采集时刻") == 1
    assert resources["sql-resource-002"]["当前等待事件"].startswith("LCK_M_X")
    assert resources["sql-resource-002"]["阻塞者"] == "72"


def test_slow_sql_cards_retain_non_info_severity_badges() -> None:
    report = _report()
    model = build_report_model(report, build_incident_summary(report))
    severities = {"current-request-001": "WARNING", "sql-resource-001": "CRITICAL"}
    model = replace(model, sections=tuple(
        replace(section, severity=severities[section.section_id]) if section.section_id in severities else section
        for section in model.sections))
    page = HtmlReportRenderer().render(model)
    for section_id, severity in severities.items():
        card = page.split(f'id="{section_id}"', 1)[1].split("</section>", 1)[0]
        assert f'class="badge {severity}"' in card


def test_sqlserver_current_request_without_exact_session_does_not_borrow_another_identity() -> None:
    report = _report()
    report.details.update({
        "all_sessions": [{"session_id": 81, "login_name": "unrelated-user",
                          "host_name": "unrelated-host"}],
        "all_requests": [{"session_id": 82, "request_id": 1, "status": "running",
                          "database_name": "AppDb", "elapsed_ms": 1, "cpu_ms": 0,
                          "logical_reads": 0, "reads": 0, "writes": 0,
                          "wait_type": None, "wait_ms": 0, "blocking_session_id": 0,
                          "sql_text": "batch", "statement_sql_text": "SELECT '<script>unmatched</script>'",
                          "statement_sql_text_truncated": True}],
        "long_running": [],
        "blocking_graph": {"roots": [], "children": {}, "anomalies": []},
        "samples": [{"collector": "active_requests", "success": True,
                     "truncated": False, "row_count": 1}],
    })
    page = HtmlReportRenderer().render(build_report_model(
        report, build_incident_summary(report, "reports/unmatched.html")))
    card = re.search(r'<section class="report-section" id="current-request-001">.*?</section>',
                     page, re.DOTALL)

    assert card is not None
    assert "unrelated-user" not in card.group()
    assert "没有找到相同会话 ID 的会话采样" in card.group()
    assert "SELECT &#x27;&lt;script&gt;unmatched&lt;/script&gt;&#x27;" in card.group()
    assert "<script>unmatched</script>" not in page and "已截断" in card.group()


def test_sqlserver_current_request_never_labels_batch_text_as_statement_when_offsets_exist() -> None:
    report = _report()
    report.details.update({
        "all_sessions": [{"session_id": 91, "login_name": "exact-user"}],
        "all_requests": [{"session_id": 91, "request_id": 2, "status": "running",
                          "database_name": "AppDb", "elapsed_ms": 1,
                          "statement_start_offset": 10, "statement_end_offset": 30,
                          "sql_text": "BATCH_ONLY_MUST_NOT_BE_PRESENT"}],
        "long_running": [],
        "blocking_graph": {"roots": [], "children": {}, "anomalies": []},
        "samples": [{"collector": "active_requests", "success": True,
                     "truncated": False, "row_count": 1}],
    })
    page = HtmlReportRenderer().render(build_report_model(
        report, build_incident_summary(report, "reports/missing-statement.html")))
    card = re.search(r'<section class="report-section" id="current-request-001">.*?</section>',
                     page, re.DOTALL)

    assert card is not None
    assert "BATCH_ONLY_MUST_NOT_BE_PRESENT" not in page
    assert "采集器未返回按当前语句偏移提取的 SQL 文本" in card.group()


@pytest.mark.parametrize(
    "success,expected",
    [(True, "本次采样没有活动请求"), (False, "活动请求采集失败；本次不能据此判断实例没有活动 SQL")],
)
def test_sqlserver_current_request_empty_state_distinguishes_no_rows_from_failure(
    success: bool, expected: str,
) -> None:
    report = _report()
    report.details.update({
        "all_sessions": [], "all_requests": [], "long_running": [],
        "blocking_graph": {"roots": [], "children": {}, "anomalies": []},
        "samples": [{"collector": "active_requests", "success": success,
                     "truncated": False, "row_count": 0}],
    })
    page = HtmlReportRenderer().render(build_report_model(
        report, build_incident_summary(report, "reports/empty.html")))

    assert expected in page
    if success:
        assert "活动请求采集失败" not in page
    else:
        assert "本次采样没有活动请求" not in page


def test_mysql_recent_statement_evidence_is_escaped_and_collapsed() -> None:
    report = _report()
    report = replace(report, instance=DatabaseInstance(
        "mysql-test", "MySQL", DatabaseType.MYSQL, "localhost", 3306,
        "monitor", environment="test"))
    report.details["sessions"] = [{"processlist_id": 36, "thread_id": 41}]
    report.details["recent_statements"] = [{
        "session_id": 36, "thread_id": 41, "evidence_status": "AVAILABLE", "statements": [{
            "session_id": 36, "thread_id": 41, "event_id": 105, "duration_ms": 4,
            "source": "performance_schema.events_statements_history",
            "evidence_status": "AVAILABLE", "sql_text_redacted": "SELECT '&lt;script&gt;'<script>alert(1)</script>",
            "truncated": False,
        }],
    }]
    page = HtmlReportRenderer().render(build_report_model(
        report, build_incident_summary(report, "reports/mysql.html")))
    assert "最近执行 SQL" in page
    assert "不保证属于当前事务" in page and "不保证是持锁 SQL" in page
    assert "performance_schema.events_statements_history" in page
    assert "<details" in page and "连接 36 事件 105" in page
    assert "<script>alert(1)</script>" not in page


def test_mysql_recent_statement_html_keeps_1000_character_limit_independent_of_cli() -> None:
    report = replace(_report(), instance=DatabaseInstance(
        "mysql-test", "MySQL", DatabaseType.MYSQL, "localhost", 3306,
        "monitor", environment="test"))
    sql = "SELECT " + "x" * 1200
    report.details["sessions"] = [{"processlist_id": 36, "thread_id": 41}]
    report.details["recent_statements"] = [{
        "session_id": 36, "thread_id": 41, "evidence_status": "AVAILABLE", "statements": [{
            "session_id": 36, "thread_id": 41, "event_id": 105, "duration_ms": 4,
            "source": "performance_schema.events_statements_history",
            "evidence_status": "AVAILABLE", "sql_text_redacted": sql,
            "truncated": False,
        }],
    }]
    report.details["recent_statements_elapsed_ms"] = 0.02
    model = build_report_model(report, build_incident_summary(report, "reports/mysql.html"))
    section = next(item for item in model.sections if item.section_id == "mysql-recent-statements")
    assert len(section.code_blocks[0].content) > 1000
    assert section.code_blocks[0].content.startswith(sql[:1000])
    assert "omitted by 1000 character report limit" in section.code_blocks[0].content
    assert ("采集耗时（毫秒）", "<0.1") in section.fields
    page = HtmlReportRenderer().render(model)
    assert "SQL 文本截断" in page and "<details" in page


def test_human_report_tables_have_fixed_columns_and_hide_unrelated_session_fields() -> None:
    report = _report()
    report.details["all_sessions"].append({"session_id": 999, "status": "sleeping",
                                           "secret_internal_field": "must not appear"})
    page = HtmlReportRenderer().render(build_report_model(report,
        build_incident_summary(report, "reports/report.html")))
    assert "secret internal field" not in page
    assert "must not appear" not in page
    assert "会话身份与来源" in page and "请求列表" in page
    assert "Open Txn" not in page or "Open Transaction" in page
    assert 'data-session="999"' in page
    assert "其他会话（附录）" not in page


def test_report_policy_bounds_high_concurrency_and_discloses_omissions() -> None:
    from dba.reporting import HumanReportPolicy, render_bounded

    report = _report()
    sessions = report.details["all_sessions"]
    requests = report.details["all_requests"]
    for sid in range(1000, 2000):
        sessions.append({"session_id": sid, "status": "sleeping", "login_name": "app"})
    for sid in range(2000, 2300):
        requests.append({"session_id": sid, "status": "suspended", "wait_type": "LCK_M_X",
                         "blocking_session_id": 57, "elapsed_ms": sid})
    report.details["blocking_graph"]["children"][57].extend(range(2000, 2300))
    report = replace(report, findings=(*report.findings, Finding(
        "LONG_RUNNING_SQL", Severity.WARNING, {"threshold_seconds": 1, "count": 303},
        "Review request runtime.")))
    policy = HumanReportPolicy(max_root_blockers=5, max_blocking_nodes_per_root=10,
                               max_related_sessions=20, max_blocked_requests=5,
                               max_nonblocked_long_running=3, max_transactions=4,
                               max_wait_rows=5, max_appendix_sessions=7,
                               max_sql_chars=256, max_plan_operators=4,
                               soft_report_bytes=2 * 1024 * 1024,
                               hard_report_bytes=8 * 1024 * 1024)
    summary = build_incident_summary(report, "reports/report.html")
    model = build_report_model(report, summary, policy=policy)
    page = render_bounded(model, HtmlReportRenderer().render, policy)
    assert "省略" in page
    assert "人工处置参考" in page and "根因候选" in page
    workload = next(section for section in model.sections if section.section_id == "workload-summary")
    assert workload.summary == "长运行请求 303 条 · 阻塞相关 302 条 · 非阻塞 1 条。"
    assert workload.summary not in page
    assert len(page.encode("utf-8")) < policy.hard_report_bytes
    assert page.count("<tr>") < 100


def test_sql_server_naive_times_remain_unzoned_and_aware_times_convert() -> None:
    naive = datetime(2026, 10, 18, 13, 29, 56)
    assert _local_time(naive) == "2026-10-18 13:29:56"
    assert "13:29:56" in _local_time("2026-10-18T13:29:56")

    utc_value = datetime(2026, 10, 18, 23, 30, tzinfo=timezone.utc)
    assert _local_time(utc_value) == utc_value.astimezone().isoformat(sep=" ", timespec="seconds")
    assert utc_value.astimezone(ZoneInfo("Asia/Shanghai")).day == 19

    dst_value = datetime(2026, 11, 1, 1, 30, tzinfo=ZoneInfo("America/New_York"), fold=1)
    assert _local_time(dst_value) == dst_value.astimezone().isoformat(sep=" ", timespec="seconds")


def test_hard_report_size_fallback_keeps_incident_and_recovery() -> None:
    from dba.reporting import HumanReportPolicy, render_bounded

    report = _report()
    report.details["all_sessions"] *= 100
    summary = build_incident_summary(report, "reports/report.html")
    policy = HumanReportPolicy(soft_report_bytes=4096, hard_report_bytes=16 * 1024)
    page = render_bounded(build_report_model(report, summary, policy=policy),
                          HtmlReportRenderer().render, policy)
    assert "故障概况" in page
    assert "人工处置参考" in page
    assert "根因候选" in page
    assert "证据完整性" in page
    assert "报告达到大小上限，已收敛部分证据内容" in page
    assert len(page.encode("utf-8")) <= policy.hard_report_bytes
    parser = _HTMLReferences()
    parser.feed(page)
    assert not any(target.startswith("current-request-") for target in parser.fragments)
    assert set(parser.fragments).issubset(set(parser.ids))


def test_transaction_enums_are_database_specific_and_unknown_values_remain_visible() -> None:
    report = _report()
    report.details["transactions"] = [{"session_id": 57, "transaction_id": 775180,
        "transaction_begin_time": "2026-10-17T00:59:54+00:00", "transaction_age_seconds": 2563,
        "transaction_type": 1, "transaction_state": 2}]
    report.details["transactions"].append({"session_id": 58, "transaction_id": 775181,
        "transaction_age_seconds": 4, "transaction_type": 99, "transaction_state": 99})
    summary = build_incident_summary(report, "reports/report.html")
    page = HtmlReportRenderer().render(build_report_model(report, summary))
    assert "读写事务" in page and "活动中" in page
    assert "未知（原始值 99）" in page


def test_displayed_sql_obeys_report_character_policy() -> None:
    from dba.reporting import HumanReportPolicy

    report = _report()
    report.details["long_running"][0]["sql_text"] = "SELECT " + "x" * 500
    report.details["long_running"][0]["sql_text_truncated"] = False
    policy = HumanReportPolicy(max_sql_chars=32)
    page = HtmlReportRenderer().render(build_report_model(
        report, build_incident_summary(report, "reports/report.html"), policy=policy))
    assert "SQL 文本因人工报告长度上限而省略" in page
    assert "x" * 100 not in page


@pytest.mark.parametrize("session_count", [20, 50, 100, 500, 1000, 5000])
def test_default_human_report_budget_for_high_session_counts(session_count: int) -> None:
    from dba.reporting import DEFAULT_HUMAN_REPORT_POLICY, render_bounded

    report = _report()
    report.details["all_sessions"] = [
        {"session_id": sid, "login_name": "app", "host_name": "worker",
         "program_name": "synthetic", "database_name": "AppDb", "status": "sleeping"}
        for sid in range(session_count)]
    blocked_count = min(300, max(0, session_count - 1))
    report.details["all_requests"] = [
        {"session_id": sid, "status": "suspended", "database_name": "AppDb",
         "elapsed_ms": sid * 1000, "wait_type": "LCK_M_X", "blocking_session_id": 57}
        for sid in range(1, blocked_count + 1)]
    report.details["blocking_graph"] = {
        "roots": [57], "children": {57: list(range(1, blocked_count + 1))}, "anomalies": []}
    summary = build_incident_summary(report, "reports/synthetic.html")
    page = render_bounded(build_report_model(report, summary), HtmlReportRenderer().render)
    assert "人工处置参考" in page and "根因候选" in page
    assert "省略0条" not in page
    assert len(page.encode("utf-8")) <= DEFAULT_HUMAN_REPORT_POLICY.hard_report_bytes
    assert len(page.encode("utf-8")) < 5 * 1024 * 1024


def test_report_filename_timestamp_and_collision(monkeypatch: pytest.MonkeyPatch,
                                                tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    frozen = datetime(2026, 10, 17, 0, 1, 11, tzinfo=datetime.now().astimezone().tzinfo)

    class FrozenDateTime:
        @staticmethod
        def now() -> datetime:
            return frozen

    from dba import cli

    monkeypatch.setattr(cli, "datetime", FrozenDateTime)
    first = _diagnostic_report_path("sqlserver2022", "slow", None)
    assert first == Path("reports/sqlserver2022_slow_20261017_000111.html")
    first.parent.mkdir(parents=True)
    first.touch()
    second = _diagnostic_report_path("sqlserver2022", "slow", None)
    assert second.name == "sqlserver2022_slow_20261017_000111_02.html"
    assert not re.search(r"[0-9a-f]{32}", first.name)
    assert _diagnostic_report_path("sqlserver2022", "slow", Path("reports/custom.md")) == Path(
        "reports/custom.html"
    )
    for scenario in ("plan", "disk-growth", "replication", "active-sql", "top-sql", "memory-grant"):
        candidate = _diagnostic_report_path("test", scenario, None)
        candidate.with_suffix(".json").write_text("{}", encoding="utf-8")
        assert _diagnostic_report_path("test", scenario, None).stem == f"{candidate.stem}_02"
    next_plan = _diagnostic_report_path("test", "plan", None)
    next_plan.with_suffix(".sqlplan").touch()
    assert _diagnostic_report_path("test", "plan", None).stem.endswith("_03")


def test_mysql_top_sql_quality_distinguishes_collection_from_partial_completeness() -> None:
    report = _top_sql_report()
    model = build_report_model(report, build_incident_summary(report))
    page = HtmlReportRenderer().render(model)
    assert "status-collected" in page and "completeness-partial" in page
    assert "已采集" in page and "部分可用" in page
    assert "COUNTER_EPOCH_UNKNOWN" in page and "数据源覆盖不完整" in page
    top_sql = next(section for section in model.sections if section.section_id == "top-sql")
    top_sql_fields = dict(top_sql.fields)
    assert top_sql_fields["Database Engine"] == "MySQL"
    source_metadata = top_sql_fields["Source Metadata"]
    assert "Statement Instrument Count: 214" in source_metadata
    assert "Statement Instrument Disabled Count: 15" in source_metadata
    assert "Statement Instrument Untimed Count: 15" in source_metadata


@pytest.mark.parametrize(("completeness", "visibility", "expected"), [
    ("COMPLETE", "COMPLETE", "完整"),
    ("UNKNOWN", "UNKNOWN", "未知"),
    ("COMPLETE", "UNKNOWN", "完整"),
])
def test_top_sql_quality_never_promotes_unknown_to_complete(
        completeness: str, visibility: str, expected: str) -> None:
    report = _top_sql_report(completeness=completeness, visibility=visibility)
    model = build_report_model(report, build_incident_summary(report))
    page = HtmlReportRenderer().render(model)
    assert f'completeness-{completeness.lower()}' in page
    assert expected in page
    section = next(section for section in model.sections if section.section_id == "top-sql")
    assert dict(section.fields)["Data Visibility"] == {"UNKNOWN": "未知", "COMPLETE": "完整"}[visibility]


def test_top_sql_completeness_does_not_raise_incomplete_slow_core() -> None:
    report = replace(_report(), instance=DatabaseInstance(
        "mysql-test", "MySQL", DatabaseType.MYSQL, "localhost", 3306,
        "synthetic-monitor", environment="test"))
    report.details["incomplete"] = True
    report.details["samples"] = [
        {**sample, "success": False} if sample["collector"] == "active_requests" else sample
        for sample in report.details["samples"]]
    report.details["top_sql"] = _top_sql_payload(completeness="COMPLETE", visibility="COMPLETE")
    model = build_report_model(report, build_incident_summary(report))
    quality = next(section for section in model.sections if section.section_id == "collection-quality")
    assert all(row[0] != "mysql_top_sql" for row in quality.tables[0].rows)
    assert all(section.section_id != "top-sql" for section in model.sections)
    assert model.incident_summary.data_completeness != "COMPLETE"


def test_mysql_recent_sql_empty_and_failed_states_are_distinct() -> None:
    empty = replace(_report(), instance=DatabaseInstance(
        "mysql-test", "MySQL", DatabaseType.MYSQL, "localhost", 3306,
        "synthetic-monitor", environment="test"))
    empty.details["recent_statements"] = [{
        "status": "NOT_APPLICABLE",
        "reason": "No confirmed root blocker or idle transaction candidate.",
    }]
    empty_model = build_report_model(empty, build_incident_summary(empty))
    empty_section = next(section for section in empty_model.sections
                         if section.section_id == "mysql-recent-statements")
    empty_text = " ".join(value for _, value in empty_section.fields)
    assert "当前快照未发现可展示的最近执行 SQL" in empty_text
    assert "连接 不可用 状态" not in empty_text
    assert "连接不可用" not in empty_text

    empty_result = replace(_report(), instance=empty.instance)
    empty_result.details["samples"] = [*empty_result.details["samples"], {
        "collector": "recent_statements", "success": True, "truncated": False, "row_count": 0,
    }]
    empty_result.details["recent_statements"] = []
    empty_result_model = build_report_model(empty_result, build_incident_summary(empty_result))
    empty_result_section = next(section for section in empty_result_model.sections
                                if section.section_id == "mysql-recent-statements")
    assert dict(empty_result_section.fields)["采集状态"] == "COLLECTED"
    assert "当前快照未发现可展示的最近执行 SQL" in dict(empty_result_section.fields)["最近执行 SQL"]

    failed = replace(_report(), instance=empty.instance)
    failed.details["samples"] = [*failed.details["samples"], {
        "collector": "recent_statements", "success": False,
        "error_type": "QueryFailed", "error_message": "statement history collection failed",
    }]
    failed.details["recent_statements"] = [{
        "session_id": 36, "evidence_status": "QUERY_FAILED", "statements": [],
        "reason": "Recent statement history query failed; see sanitized collection evidence.",
    }]
    failed_model = build_report_model(failed, build_incident_summary(failed))
    failed_section = next(section for section in failed_model.sections
                          if section.section_id == "mysql-recent-statements")
    failed_fields = dict(failed_section.fields)
    assert failed_fields["采集状态"] == "FAILED"
    assert failed_fields["连接 36 最近 SQL 状态"] == "QUERY_FAILED"
    assert "当前快照未发现可展示的最近执行 SQL" not in " ".join(failed_fields.values())


@pytest.mark.parametrize(("value", "expected"), [
    (160015, "16.15"), ("160015", "16.15"), (100000, "10.0"),
    (100001, "10.1"), (90624, "9.6.24"), ("90624", "9.6.24"),
    ("9.6.24", "9.6.24"), ("16.15 (Debian 16.15-1)", "16.15"),
])
def test_postgresql_version_display_supports_legacy_and_modern_formats(
        value: object, expected: str) -> None:
    from dba.reporting.normalizers import postgresql_version_label

    assert postgresql_version_label(value) == expected


def test_postgresql_slow_version_is_readable_and_retains_raw_server_version_num() -> None:
    report = replace(_report(), instance=DatabaseInstance(
        "pg-test", "PostgreSQL", DatabaseType.POSTGRESQL, "localhost", 5432,
        "synthetic-monitor", environment="test"))
    report.details.update(version="160015", server_version_num=160015)
    model = build_report_model(report, build_incident_summary(report))
    metadata = dict(model.metadata)
    assert metadata["Version"] == "16.15"
    assert metadata["server_version_num (raw)"] == "160015"
    page = HtmlReportRenderer().render(model)
    assert "版本" in page and "16.15" in page and "160015" in page


@pytest.mark.parametrize("database_type", list(DatabaseType))
def test_slow_html_ids_are_unique_and_navigation_fragments_resolve(database_type: DatabaseType) -> None:
    report = replace(_report(), instance=DatabaseInstance(
        "synthetic", "Synthetic", database_type, "localhost", 1,
        "synthetic-monitor", environment="test"))
    page = HtmlReportRenderer().render(build_report_model(
        report, build_incident_summary(report, "reports/synthetic.html")))
    parser = _HTMLReferences()
    parser.feed(page)

    assert len(parser.ids) == len(set(parser.ids))
    assert parser.ids.count("collection-quality") == 1
    assert "collection-quality-panel" in parser.ids
    assert set(parser.fragments).issubset(set(parser.ids))
    assert 'href="#collection-quality"' in page
    anchors = ("summary", "root-assessment", "current-requests", "blocking-chain",
               "transactions", "evidence", "session-appendix")
    assert [parser.ids.index(anchor) for anchor in anchors] == sorted(parser.ids.index(anchor) for anchor in anchors)
    assert '<details class="panel-group" id="session-appendix" data-expandable>' in page
    blocking = page.split('id="blocking-chain"', 1)[1].split('id="blocking-relations"', 1)[0]
    assert 'href="#current-request-001"' in blocking and "直接阻塞者" in blocking
    assert "等待" not in blocking and "LCK_M_X" not in blocking
    assert 'id="blocking-evidence"' in page.split('id="session-appendix"', 1)[1]


def test_independent_top_sql_report_uses_statistics_summary_without_native_identity() -> None:
    report = _top_sql_report(DatabaseType.POSTGRESQL, completeness="PARTIAL", visibility="PARTIAL")
    page = HtmlReportRenderer().render(build_report_model(report, build_incident_summary(report)))

    for expected in ("数据库类型", "PostgreSQL", "数据库版本", "16.15", "采集状态",
                     "证据完整性", "部分可用", "返回记录数", "排序指标", "指标单位",
                     "累计统计", "统计范围", "数据来源", "采集时间", "名称未采集"):
        assert expected in page
    assert "queryid=8107" not in page
    for inappropriate in ("严重程度", "主要问题", "当前观测", "采集开始", "初报完成", "N/A"):
        assert inappropriate not in page
    assert "MUST_NOT_BE_SHOWN" not in page
    assert "http://" not in page and "https://" not in page

    complete_report = _top_sql_report(DatabaseType.MYSQL, completeness="COMPLETE", visibility="COMPLETE")
    complete_page = HtmlReportRenderer().render(build_report_model(
        complete_report, build_incident_summary(complete_report)))
    assert "证据完整性" in complete_page and "完整" in complete_page
    assert "部分可用" not in complete_page


def test_mysql_wait_detail_unavailable_does_not_mark_active_requests_failed() -> None:
    report = replace(_report(), instance=DatabaseInstance(
        "mysql-test", "MySQL", DatabaseType.MYSQL, "localhost", 3306,
        "synthetic-monitor", environment="test"))
    report.details["wait_detail_status"] = "UNAVAILABLE"
    report.details["wait_detail_reason"] = (
        "events_waits_current consumer is disabled; fallback intentionally projects NULL.")
    model = build_report_model(report, build_incident_summary(report))
    quality = next(section for section in model.sections if section.section_id == "collection-quality")
    rows = {row[0]: row for row in quality.tables[0].rows}
    assert rows["活动请求（active_requests）"][1] == "完整"
    assert rows["当前等待详情（current_wait_detail）"][1] == "UNAVAILABLE"
    assert "intentionally projects NULL" in rows["当前等待详情（current_wait_detail）"][2]


def test_postgresql_healthy_slow_html_describes_only_this_snapshot() -> None:
    report = replace(_report(), instance=DatabaseInstance(
        "pg-test", "PostgreSQL", DatabaseType.POSTGRESQL, "localhost", 5432,
        "synthetic-monitor", environment="test"), findings=())
    report.details.update(version="160015", server_version_num=160015,
                          concurrency={"active_requests": 0, "blocked_requests": 0},
                          roots=[], blocking_graph={"roots": [], "children": {}, "anomalies": []},
                          all_requests=[], long_running=[], transactions=[])
    summary = build_incident_summary(report)
    assert summary.status == "HEALTHY"
    page = HtmlReportRenderer().render(build_report_model(report, summary))
    assert page.count("判断范围：当前采样。") == 1
    assert "主要问题：" not in page
    assert "健康 · 提示" not in page

    abnormal = replace(report, findings=_report().findings)
    abnormal_summary = build_incident_summary(abnormal)
    abnormal_page = HtmlReportRenderer().render(build_report_model(abnormal, abnormal_summary))
    assert abnormal_summary.status == "DEGRADED"
    assert "判断范围：当前采样。" not in abnormal_page
    assert "当前未观测到阻塞" not in abnormal_page


@pytest.mark.parametrize(("database_type", "scenario"), [
    (DatabaseType.MYSQL, "slow"), (DatabaseType.MYSQL, "top-sql"),
    (DatabaseType.POSTGRESQL, "slow"), (DatabaseType.POSTGRESQL, "top-sql"),
])
def test_four_mysql_postgresql_report_variants_generate_self_contained_html(
        database_type: DatabaseType, scenario: str) -> None:
    report = (_top_sql_report(database_type) if scenario == "top-sql" else
              replace(_report(), instance=DatabaseInstance(
                  f"{database_type.value}-test", database_type.value, database_type,
                  "localhost", 1, "synthetic-monitor", environment="test")))
    model = build_report_model(report, build_incident_summary(report))
    page = HtmlReportRenderer().render(model)
    assert "<html lang=\"zh-CN\">" in page
    assert "<script src=\"http" not in page
    assert '<link rel="stylesheet" href="http' not in page
