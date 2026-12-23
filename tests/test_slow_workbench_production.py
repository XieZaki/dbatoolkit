"""Offline regressions for the Slow Workbench production feedback."""

import json
import re
from dataclasses import asdict, replace
from datetime import datetime, timezone

import pytest

from dba.blocking import NativeEdge, shared_graph
from dba.collectors import CollectorResult
from dba.core import DatabaseInstance, DatabaseType
from dba.incident import build_incident_summary
from dba.oracle_slow import build_slow_report
from dba.presentation import render_json
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.reporting.workbench import workbench_sections
from dba.settings import OracleSettings

INSTANCE = DatabaseInstance("synthetic-oracle", "Oracle 合成样本", DatabaseType.ORACLE, "192.0.2.10", 1521, "fixture")
CAPTURE = datetime(2026, 12, 11, 1, 12, 53, tzinfo=timezone.utc)
LOGON = "2026-12-10 08:00:00"


def sample(name, rows=(), **changes):
    return replace(CollectorResult(INSTANCE.id, name, CAPTURE, CAPTURE, 1, tuple(rows), len(rows), False, True),
                   **changes)


def production_shape_samples():
    direct = [1032, *range(100, 130)]
    indirect = list(range(200, 220))
    active = {*direct, *indirect, 31, 32, 33, 34, 35}
    transactions = {75: 52_975, 1032: 46_585, 32: 4_351, 1155: 542, 820: 260}
    sids = {75, 1155, 820, *active, *range(500, 541)}
    parents = {**dict.fromkeys(direct, 75), **dict.fromkeys(indirect, 1032)}
    sessions = {}
    for sid in sorted(sids):
        sessions[sid] = {
            "inst_id": 1, "sid": sid, "serial_number": {75: 32490, 1032: 40642}.get(sid, sid + 5000),
            "logon_time": LOGON, "username": "fixture", "machine": "fixture-client", "program": "fixture-program",
            "saddr": f"session-{sid}", "taddr": f"tx-{sid}" if sid in transactions else None,
            "status": "ACTIVE" if sid in active else "INACTIVE",
            "state": "WAITING" if sid in parents else "WAITED KNOWN TIME",
            "event": "enq: TX - row lock contention" if sid in parents else "SQL*Net message from client",
            "blocking_session_status": "VALID" if sid in parents else "NOT IN WAIT",
            "current_wait_us": 0 if sid == 100 else 1255000 if sid in parents else None,
            "sql_id": f"fixture{sid}" if sid in active else None,
        }
    requests = [{
        **sessions[sid], "session_status": "ACTIVE", "sql_text": f"SELECT {sid} FROM dual",
        "sql_child_number": 0, "duration_source": "LAST_CALL_ET_ACTIVE" if sid == 35 else "SQL_EXEC_START",
        "duration_seconds": 80_000 if sid == 35 else sid,
        "sql_cumulative_cpu_us": 123_456,
    } for sid in sorted(active)]
    tx_rows = [{
        **sessions[sid], "transaction_addr": f"tx-{sid}", "xidusn": 1, "xidslot": 2, "xidsqn": sid,
        "saddr": "different-sample-address" if sid == 32 else sessions[sid]["saddr"],
        "transaction_start_time": "2026-12-10 08:10:00", "transaction_age_seconds": age,
        "transaction_status": "ACTIVE",
    } for sid, age in transactions.items()]
    edges = [{
        "inst_id": 1, "blocker_inst_id": 1, "blocked_sid": sid, "blocker_sid": parent,
        "blocker_serial_number": sessions[parent]["serial_number"], "blocked_serial_number": sessions[sid]["serial_number"],
        "blocked_logon_time": LOGON, "blocker_logon_time": LOGON, "wait_sequence": 1, "con_id": 3,
        "event": "enq: TX - row lock contention", "state": "WAITING", "current_wait_us": sessions[sid]["current_wait_us"],
    } for sid, parent in parents.items()]
    locks = [{**edge, "lock_type": "TX", "lock_id1": 138, "lock_id2": 7060,
              "request_mode": 6, "held_mode": 6} for edge in edges if edge["blocked_sid"] != 219]
    metrics = [{
        "inst_id": 1, "sid": 1032, "serial_number": 40642, "logon_time": LOGON, "session_cpu_ms": 0,
        "session_pga_bytes": 1048576, "session_physical_reads": 0, "session_logical_reads": None,
    }, {
        "inst_id": 1, "sid": 100, "serial_number": 101, "logon_time": LOGON, "session_cpu_ms": 9,
        "session_pga_bytes": 2, "session_physical_reads": 3, "session_logical_reads": 4,
    }]
    return (sample("active_sessions", list(sessions.values())), sample("active_requests", requests),
            sample("transactions", tx_rows), sample("blocking", edges), sample("blocking_locks", locks),
            sample("session_capacity", [{"inst_id": 1, "con_id": 3, "current_con_id": 3,
                                         "current_con_name": "FIXTUREPDB", "resource_name": "sessions",
                                         "current_utilization": 130, "limit_value": "600"}]),
            sample("session_metrics", metrics), sample("previous_sql"))


def production_shape_report():
    return replace(build_slow_report(INSTANCE, production_shape_samples(), OracleSettings(), "19.0"),
                   diagnosed_at=CAPTURE)


def views(report):
    model = build_report_model(report, build_incident_summary(report))
    return {section.section_id: section for section in model.sections}, HtmlReportRenderer().render(model)


def table_rows(sections, name):
    table = sections[name].tables[0]
    return [dict(zip(table.headers, row, strict=True)) for row in table.rows]


def test_production_topology_and_overview_do_not_count_middle_blocker_twice():
    report = production_shape_report()
    sections, html = views(report)
    assert report.details["concurrency"] == {
        "total_sessions": 100, "active_sessions": 56, "active_sql_sessions": 56, "waiting_sessions": 51,
        "blocked_sessions": 51, "open_transactions": 5, "idle_transaction_sessions": 3,
    }
    assert dict(sections["wb-session-capacity"].fields) == {
        "总会话数": "130", "数据库最大会话数": "600", "已观测用户会话数": "100",
    }
    priorities = table_rows(sections, "wb-top-impact")
    assert [row["Session"] for row in priorities] == ["1:75", "1:32"]
    assert priorities[0]["影响"] == "直接 31 · 间接 20 · 总影响 51"
    assert priorities[1]["类型"] == "复核事务归属"
    assert len(re.findall(r' data-blocking-parent="[^"]+" data-blocking-child="[^"]+"', html)) == 51
    assert html.count('data-blocking-parent="1:1032"') == 20
    assert len(table_rows(sections, "wb-lock-board")) == 50
    assert "1:75:32490" in html and "1:1032:40642" in html
    assert "时区未知" not in html
    assert 'data-page-title="当前 SQL 性能"' in html


def test_oracle_metrics_and_transaction_verification_share_native_evidence():
    report = production_shape_report()
    sections, html = views(report)
    sessions = {row["会话"]: row for row in table_rows(sections, "wb-session-details")}
    assert all(sessions["1:75"][field] == "" for field in ("请求状态", "运行时间", "等待事件", "阻塞者"))
    transactions = table_rows(sections, "transaction-analysis")
    assert [row["Session"] for row in transactions[:3]] == ["1:75:32490", "1:1032:40642", "1:32:5032"]
    assert transactions[1]["事务关联核验"] == "已确认"
    assert "已核验" in sessions["1:1032"]["事务"]
    assert sections["transaction-analysis"].tables[0].row_states == ("blocked", "blocked", "partial", "clear", "clear")
    sql = table_rows(sections, "wb-sql-list")
    assert sql[0]["Session / Request"] == "1:1032:40642"
    assert sql[-1]["SQL ID"] == "fixture35" and "活动调用估计" in sql[-1]["执行时间"]
    assert sql[0]["会话累计 CPU"] == "0 ms" and sql[0]["会话累计逻辑读"] == "NULL"
    waiter = next(row for row in sql if row["SQL ID"] == "fixture100")
    assert waiter["会话累计 CPU"] == "未关联会话样本" and waiter["等待时长"] == "0.000 ms"
    assert "123,456" not in html
    data = json.loads(render_json(asdict(report)))["details"]
    assert data["transactions"][0]["transaction_start_time"] == "2026-12-10 08:10:00"
    assert data["active_requests"][0]["sql_cumulative_cpu_us"] == 123456


@pytest.mark.parametrize(("category", "label"), [("PERMISSION_DENIED", "功能受限"),
                                                ("TIMEOUT", "采集超时"),
                                                ("QUERY_FAILED", "采集失败")])
def test_optional_metric_failure_preserves_report_and_current_waits(category, label):
    results = (*production_shape_samples()[:6],
               sample("session_metrics", success=False, error_type="FixtureError",
                      database_error={"error_category": category, "vendor_code": "ORA-FIXTURE"}))
    report = build_slow_report(INSTANCE, results, OracleSettings(), "19.0",
                               optional_collectors=("session_metrics",))
    sections, html = views(report)
    assert table_rows(sections, "wb-sql-list")[0]["会话累计 CPU"] == label
    assert "ORA-FIXTURE" in html and "0.000 ms" in html
    assert report.details["shared_blocking_graph"]["completeness"] == "COMPLETE"


def test_graph_cross_references_multiple_parents_cycles_and_unknown_identity():
    graph_report = production_shape_report()
    pairs = [("1:75", "1:100"), ("1:1032", "1:100"), ("1:101", "1:102"), ("1:102", "1:101")]
    graph_report.details["shared_blocking_graph"] = shared_graph(
        INSTANCE, (sample("active_sessions"), sample("blocking")),
        (), [NativeEdge(parent, child, "fixture", {}) for parent, child in pairs])
    sections, html = views(graph_report)
    assert sections["wb-shared-tree"].summary
    assert html.count('id="shared-node-1:100"') == 1
    assert html.count('href="#shared-node-1:100"') == 1
    assert html.count('href="#shared-node-1:101"') == 1
    assert len(re.findall(r' data-blocking-parent="[^"]+" data-blocking-child="[^"]+"', html)) == len(pairs)
    assert workbench_sections(graph_report, graph_report.details)[0].section_id == "wb-shared-tree"
