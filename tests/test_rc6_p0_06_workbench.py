"""HTML workbench layout for the four slow-report engines."""
import re
from dataclasses import replace

import pytest
from test_mysql import INSTANCE as MY
from test_mysql import result as mysql_result
from test_mysql import session as mysql_session
from test_oracle import _oracle_chain_results, _result, fixture
from test_rc6_mysql_blocking import edge as mysql_edge
from test_rc6_mysql_blocking import transaction as mysql_transaction
from test_rc6_postgresql_blocking import edge as pg_edge
from test_rc6_postgresql_blocking import pg_session
from test_rc6_postgresql_blocking import result as pg_result
from test_slow import edge as sql_edge
from test_slow import report as sql_report

from dba.incident import build_incident_summary
from dba.mysql_slow import build_slow_report as mysql_report
from dba.mysql_slow import publish_mysql_recent_history
from dba.oracle_slow import build_slow_report as oracle_report
from dba.postgresql_slow import build_slow_report as pg_report
from dba.presentation import render_emergency_triage, render_incident_summary
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.settings import MySQLSettings, OracleSettings, PostgreSQLSettings

HISTORY = "SELECT /* workbench_history */ 1"
CURRENT = "SELECT /* workbench_current */ 1"


def page(report) -> str:
    return HtmlReportRenderer().render(build_report_model(report, build_incident_summary(report)))


def _workbench_rows(model, section):
    table = next(item for item in model.sections if item.section_id == section).tables[0]
    return [dict(zip(table.headers, row, strict=True)) for row in table.rows]


@pytest.mark.parametrize("reuse_sid", [False, True])
def test_oracle_request_and_drawer_show_identity_bound_session_wait(reuse_sid):
    instance, *_ = fixture()
    sessions, requests, transactions, blocking, previous = _oracle_chain_results()
    request_rows = [{**row, "logon_time": "2026-01-01 00:00:00"} for row in requests.rows]
    if reuse_sid:
        request_rows[1]["serial_number"] += 1
    block_rows = [dict(row) for row in blocking.rows]
    block_rows[0].update(event="enq: TX - row lock contention", state="WAITING", current_wait_us=1250500)
    report = oracle_report(instance, (sessions, replace(requests, rows=tuple(request_rows)), transactions,
                                      replace(blocking, rows=tuple(block_rows)), previous), OracleSettings(), "23.0")
    summary = build_incident_summary(report)
    model = build_report_model(report, summary)
    sql = {row["Session / Request"]: row for row in _workbench_rows(model, "wb-sql-list")}
    drawers = {row["会话"]: row for row in _workbench_rows(model, "wb-session-details")}
    assert "V$SESSION 活跃会话采样" in sql["1:58:38001"]["等待事件"] == drawers["1:58"]["等待事件"]
    assert sql["1:58:38001"]["等待时长"] == "1,250.500 ms"
    if reuse_sid:
        assert sql["1:46:38003"]["等待事件"] == "未采集"
        assert drawers["1:46"]["请求状态"] == "采样间身份冲突"
        assert drawers["1:46"]["等待事件"] == "enq: TX - row lock contention"
    else:
        assert "V$SESSION 活跃会话采样" in sql["1:46:38002"]["等待事件"] == drawers["1:46"]["等待事件"]
        assert sql["1:46:38002"]["等待时长"] == "未采集"
    assert drawers["1:58"]["SERIAL#"] == "38001"
    assert "event" not in report.details["active_requests"][0]
    html = HtmlReportRenderer().render(model)
    assert "SQL Server 独立计划解析" not in html
    if not reuse_sid:
        assert summary.recovery_actions and summary.recovery_actions[0].rollback_risk == "UNKNOWN"
        assert _visible_rollback_unknowns(html)


def _visible_rollback_unknowns(html):
    recovery = html.split('id="immediate-recovery"', 1)[1].split("</table>", 1)[0]
    return "回滚风险" in recovery and "回滚耗时" in recovery and ">未知</td><td>未知</td>" in recovery


def test_oracle_lock_timeout_keeps_verified_root_separate_from_lock_source():
    instance, *_ = fixture()
    report = oracle_report(instance, _oracle_chain_results(), OracleSettings(), "23.0")
    report.details["samples"].append({"collector": "blocking_locks", "success": False,
        "error_type": "QueryTimeout", "database_error": {"error_category": "TIMEOUT",
            "vendor_code": "DPY-4024", "timeout": {"effective_timeout_seconds": 10, "execution_phase": "Execute"}}})
    report.details["oracle_lock_evidence_reason"] = "optional lock query failed"
    html = page(report)
    assert "锁明细采集超时 · DPY-4024 · Execute · 有效超时 10 秒" in html
    assert "具体锁资源和取得锁的语句未确认" in html
    assert "未结束事务已核验" in html


@pytest.mark.parametrize("reuse_thread", [False, True])
def test_mysql_transaction_verification_is_consistent_for_blocked_session(reuse_thread):
    waiter = mysql_transaction(3, **({"thread_id": 203} if reuse_thread else {}))
    report = mysql_report(MY, (
        mysql_result("active_sessions", [mysql_session(1, "Sleep"), mysql_session(3)]),
        mysql_result("active_requests", [mysql_session(3)]),
        mysql_result("transactions", [mysql_transaction(1), waiter]),
        mysql_result("blocking", [mysql_edge(1, "fixture")]),
    ), MySQLSettings(), "8.4.11")
    incident = build_incident_summary(report)
    model = build_report_model(report, incident)
    session = next(row for row in _workbench_rows(model, "wb-sessions") if row["Session"] == "3")
    drawer = next(row for row in _workbench_rows(model, "wb-session-details") if row["会话"] == "3")
    tx = next(row for row in _workbench_rows(model, "transaction-analysis") if row["Transaction ID"] == "403")
    if reuse_thread:
        assert "已核验" not in session["事务状态"] and "未核验" in tx["事务关联核验"]
    else:
        assert session["事务状态"] == "未结束事务 403（已核验）"
        assert drawer["事务"].startswith(session["事务状态"]) and drawer["THREAD_ID"] == "103"
        assert tx["事务关联核验"] == "已确认"
        assert incident.recovery_actions[0].rollback_duration == "UNKNOWN"
        assert _visible_rollback_unknowns(HtmlReportRenderer().render(model))
    assert "事务 DMV" not in HtmlReportRenderer().render(model)


def test_mysql_lock_fetch_timeout_keeps_verified_wait_without_inventing_edges():
    failed = replace(mysql_result("blocking", []), success=False, error_type="FetchTimeout")
    report = mysql_report(MY, (
        mysql_result("active_sessions", [mysql_session(3)]),
        mysql_result("active_requests", [mysql_session(3)]),
        mysql_result("transactions", [mysql_transaction(3)]),
        failed,
    ), MySQLSettings(), "8.4.11")
    summary = build_incident_summary(report)
    model = build_report_model(report, summary)
    assert report.details["concurrency"]["blocked_sessions"] is None
    assert summary.primary_problem == "INNODB_LOCK_WAIT"
    assert summary.impact["innodb_lock_wait_sessions"] == 1
    assert "blocked_requests" not in summary.impact and not summary.recovery_actions
    assert summary.blocking_counts is None
    assert not report.details["shared_blocking_graph"]["edges"]
    drawer = _workbench_rows(model, "wb-session-details")[0]
    assert drawer["等待事件"] == "InnoDB 锁等待"
    assert "9,123 ms" in drawer["等待时长"]
    html = HtmlReportRenderer().render(model)
    assert "阻塞请求数：未知" in html and "InnoDB LOCK WAIT 会话：1" in html
    assert "受阻会话总数未知" in html and "被阻塞 0" not in html
    assert "1 个会话已核验处于 InnoDB LOCK WAIT" in html
    cli = render_incident_summary(summary)
    assert "阻塞会话总数：未知" in cli and "已确认受阻会话 0" not in cli


@pytest.mark.parametrize("collected", [False, True])
def test_postgresql_lock_waits_are_independent_of_blocking_edge_count(collected):
    report = pg_report(INSTANCE_PG(), (
        pg_result("active_sessions", [
            {**pg_session(pid), "query_truncated": False,
             "wait_event_type": "Lock", "wait_event": "tuple" if pid < 9 else "transactionid"}
            for pid in (7, 8, 9)
        ]),
        replace(pg_result("blocking", []), success=collected, error_type=None if collected else "ExecuteTimeout"),
        pg_result("long_running", []), pg_result("transactions", []),
    ), PostgreSQLSettings(high_concurrency_threshold=1), "160015")
    summary = build_incident_summary(report)
    assert report.details["pg_lock_wait_events"] == {"tuple": 2, "transactionid": 1}
    assert report.details["concurrency"]["lock_wait_sessions"] == 3
    assert report.details["concurrency"]["blocked_sessions"] == (0 if collected else None)
    assert not report.details["shared_blocking_graph"]["edges"] and not summary.recovery_actions
    assert summary.root_cause_candidate is None
    html = HtmlReportRenderer().render(build_report_model(report, summary))
    if not collected:
        assert summary.primary_problem == "LOCK_WAIT" and "blocked_requests" not in summary.impact
        assert "3 个已观测锁等待会话（tuple 2、transactionid 1）" in html
        assert "阻塞会话数：未知" in html and "被阻塞 0" not in html
        assert "阻塞会话总数：未知" in render_incident_summary(summary)
        assert "PostgreSQL 锁等待：3 个已观测会话" in render_emergency_triage(
            report, capture_started_at=report.diagnosed_at.isoformat(),
        )
        assert html.count("无法确认数据库返回时是否截断；工具采集时未再截断") == 1
        assert "源端完整性未知 · 采集未截断" in html
        assert "终止不等于立即恢复" not in html and "执行前复核会话身份、事务归属及回滚风险" not in html
    else:
        assert summary.primary_problem == "HIGH_CONCURRENCY" and summary.impact["blocked_requests"] == 0


def test_postgresql_idle_in_transaction_does_not_imply_verified_transaction_count():
    report = pg_report(INSTANCE_PG(), (
        pg_result("active_sessions", [pg_session(7, state="idle in transaction", xact_start=None), pg_session(9)]),
        pg_result("blocking", [pg_edge(7)]), pg_result("long_running", []), pg_result("transactions", []),
    ), PostgreSQLSettings(), "160015")
    model = build_report_model(report, build_incident_summary(report))
    row = next(row for row in _workbench_rows(model, "wb-sessions") if row["Session"] == "7")
    assert row["状态"] == "idle in transaction" and row["事务状态"] == "事务归属未核验"
    html = HtmlReportRenderer().render(model)
    assert "已核验事务记录" in html and "未结束事务总数未知" in html
    assert "未结束事务数：0" not in html


def tree_node(html: str, session_id: str) -> str:
    marker = f'id="shared-node-{session_id}"'
    start = html.find(marker)
    assert start > 0
    return html[start:start + 700]


def test_mysql_sleep_root_shows_history_without_calling_it_the_lock_sql():
    report = mysql_report(MY, (
        mysql_result("active_sessions", [mysql_session(1, "Sleep"), mysql_session(3)]),
        mysql_result("blocking", [mysql_edge(1, "fixture")]),
        mysql_result("active_requests", [{**mysql_session(1), "sql_text": HISTORY, "duration_ms": 5000}]),
        mysql_result("transactions", []),
    ), MySQLSettings(), "8.4.11")
    html = page(report)
    assert "shared-blocking-tree" in html
    assert "上一条 SQL（历史记录，不是当前执行语句" in html
    assert "上一条 SQL 仅供参考，不能确定是否属于当前事务或持有当前锁" in html
    assert "持锁 SQL" not in html
    node = tree_node(html, "1")
    assert 'data-impact-direct="1"' in node


def test_mysql_current_sql_stays_separate_from_history():
    report = mysql_report(MY, (
        mysql_result("active_sessions", [{**mysql_session(1), "sql_text": CURRENT}, mysql_session(3)]),
        mysql_result("blocking", [mysql_edge(1, "fixture")]),
        mysql_result("active_requests", []),
        mysql_result("transactions", []),
    ), MySQLSettings(), "8.4.11")
    publish_mysql_recent_history(report, [{
        "session_id": 1, "thread_id": 101, "evidence_status": "AVAILABLE",
        "statements": [{"session_id": 1, "thread_id": 101, "event_id": 40,
                        "evidence_status": "AVAILABLE", "sql_text_redacted": HISTORY}],
    }], 1.0)
    html = page(report)
    assert CURRENT in html and HISTORY in html
    assert "当前 SQL" in html and "不是当前执行语句" in html


def test_many_mysql_waiters_fold_without_changing_the_impact_count():
    sessions = [mysql_session(1, "Sleep"), *[mysql_session(pid) for pid in range(3, 82)]]
    edges = [mysql_edge(1, str(pid), blocked_pid=pid, blocked_thread_id=pid + 100) for pid in range(3, 82)]
    report = mysql_report(MY, (
        mysql_result("active_sessions", sessions), mysql_result("blocking", edges),
        mysql_result("active_requests", []), mysql_result("transactions", []),
    ), MySQLSettings(), "8.4.11")
    html = page(report)
    node = tree_node(html, "1")
    assert 'data-impact-total="79"' in node
    assert "另有 76 个关系" in html
    assert html.count('id="shared-node-') >= 80


def test_postgresql_multi_parent_is_kept_on_one_node():
    samples = (pg_result("active_sessions", [pg_session(7), pg_session(8), pg_session(9)]),
               pg_result("blocking", [pg_edge(), pg_edge(7, 3)]), pg_result("long_running", []))
    report = pg_report(INSTANCE_PG(), samples, PostgreSQLSettings(), "160015")
    html = page(report)
    assert "其他阻塞者" in html
    assert html.count('id="shared-node-9"') == 1
    assert html.count('data-blocking-child="9"') == 2
    assert 'data-blocking-parent="7" data-blocking-child="9"' in html
    assert 'data-blocking-parent="8" data-blocking-child="9"' in html
    assert 'href="#shared-node-9">会话 9</a>' in html
    assert "PID 0" not in tree_node(html, "9") or "0" not in tree_node(html, "9")


def test_postgresql_pid_zero_is_not_a_counted_root():
    samples = (pg_result("active_sessions", [pg_session(8), pg_session(9)]),
               pg_result("blocking", [pg_edge(0, 4)]), pg_result("long_running", []))
    report = pg_report(INSTANCE_PG(), samples, PostgreSQLSettings(), "160015")
    html = page(report)
    assert 'id="shared-node-0"' not in html


def test_oracle_incomplete_root_does_not_borrow_identity_and_complete_root_keeps_kill():
    instance, *_ = fixture()
    samples = _oracle_chain_results()
    complete = page(oracle_report(instance, samples, OracleSettings(), "23.0"))
    assert "227,37872" in complete and "KILL SESSION" in complete
    sessions = [dict(row) for row in samples[0].rows]
    transactions = [dict(row) for row in samples[2].rows]
    edges = [dict(row) for row in samples[3].rows]
    sessions[0].update(username="other_sid_user", serial_number=99999)
    transactions[0]["serial_number"] = 99999
    edges[0]["blocker_serial_number"] = None
    incomplete = page(oracle_report(instance, (
        _result("active_sessions", sessions), samples[1], _result("transactions", transactions),
        _result("blocking", edges), samples[4],
    ), OracleSettings(), "23.0"))
    root_view = incomplete[incomplete.find('id="shared-node-1:227"'):incomplete.find('id="shared-node-1:227"') + 800]
    assert "other_sid_user" not in root_view
    assert "99999" not in root_view
    assert "KILL SESSION" not in incomplete
    assert "事务归属未核验" in incomplete


def test_sqlserver_candidate_root_has_no_kill_and_key_resource_remains():
    request = sql_edge(56, 58, request_id=1, status="suspended", elapsed_ms=25000,
                       start_time="2026-11-28T12:00:00", wait_type="LCK_M_X",
                       wait_resource="KEY: 5:72057594043105280 (abc)", sql_text="SELECT waiting")
    sessions = [{"session_id": 56, "login_time": "2026-11-28T12:00:00", "login_name": "waiter"},
                {"session_id": 58, "login_time": "2026-11-28T11:45:00", "login_name": "holder",
                 "status": "sleeping"}]
    report = sql_report([request], sessions)
    html = page(report)
    assert "KILL 58" not in html
    assert "KEY:" in html or "锁资源" in html


def test_permission_failure_does_not_invent_a_root_or_kill():
    block = mysql_result("blocking", [])
    from dataclasses import replace
    block = replace(block, success=False, error_type="PermissionDenied", error_message="Access denied",
                    database_error={"error_category": "PERMISSION_DENIED"})
    report = mysql_report(MY, (
        mysql_result("active_sessions", [mysql_session(1, "Sleep")]),
        mysql_result("active_requests", []), mysql_result("transactions", []), block,
    ), MySQLSettings(), "8.4.11")
    html = page(report)
    assert "shared-blocking-tree" not in html
    assert "KILL CONNECTION" not in html
    assert "权限" in html


def test_healthy_report_has_no_blocking_tree():
    report = mysql_report(MY, (
        mysql_result("active_sessions", [mysql_session(1)]),
        mysql_result("active_requests", []), mysql_result("transactions", []),
        mysql_result("blocking", []),
    ), MySQLSettings(), "8.4.11")
    html = page(report)
    assert "shared-blocking-tree" not in html


def test_unresolved_lock_keeps_native_resource_without_a_guessed_table():
    report = mysql_report(MY, (
        mysql_result("active_sessions", [mysql_session(1, "Sleep"), mysql_session(3)]),
        mysql_result("blocking", [mysql_edge(1, "native-lock", requested_object_name=None,
                                            requested_object_schema=None)]),
        mysql_result("active_requests", []), mysql_result("transactions", []),
    ), MySQLSettings(), "8.4.11")
    html = page(report)
    assert "wb-lock-board" in html
    assert "native-lock" in html or "原生" in html


def INSTANCE_PG():
    from test_postgresql import INSTANCE
    return INSTANCE


def _before_appendix(html: str) -> str:
    return html.split('id="session-appendix"', 1)[0]


def test_preview_hides_placeholder_field_rows():
    instance, *_ = fixture()
    pages = (
        mysql_report(MY, (
            mysql_result("active_sessions", [mysql_session(1, "Sleep"), mysql_session(3)]),
            mysql_result("blocking", [mysql_edge(1, "fixture")]),
            mysql_result("active_requests", []), mysql_result("transactions", []),
        ), MySQLSettings(), "8.4.11"),
        pg_report(INSTANCE_PG(), (
            pg_result("active_sessions", [pg_session(7), pg_session(8), pg_session(9)]),
            pg_result("blocking", [pg_edge(), pg_edge(7, 3)]), pg_result("long_running", []),
        ), PostgreSQLSettings(), "160015"),
        oracle_report(instance, _oracle_chain_results(), OracleSettings(), "23.0"),
        sql_report([
            sql_edge(56, 58, request_id=1, status="suspended", elapsed_ms=25000,
                     start_time="2026-11-28T12:00:00", wait_type="LCK_M_X",
                     wait_resource="KEY: 5:72057594043105280 (abc)", sql_text="SELECT waiting"),
        ], [
            {"session_id": 56, "login_time": "2026-11-28T12:00:00", "login_name": "waiter"},
            {"session_id": 58, "login_time": "2026-11-28T11:45:00", "login_name": "holder", "status": "sleeping"},
        ]),
    )
    for report in pages:
        main = _before_appendix(page(report))
        main = re.sub(r'<article class="card kpi">.*?</article>', "", main, flags=re.S)
        for token in (">未知</strong>", ">未知</dd>", ">N/A<"):
            assert token not in main
    truncated = page(mysql_report(MY, (
        mysql_result("active_sessions", [mysql_session(1, "Sleep"), mysql_session(3)]),
        mysql_result("blocking", [mysql_edge(1, "a")], truncated=True),
        mysql_result("active_requests", []), mysql_result("transactions", []),
    ), MySQLSettings(), "8.4.11"))
    assert "截断" in truncated or "根阻塞候选" in truncated


def test_postgresql_lock_board_requires_lock_evidence():
    bare = pg_report(INSTANCE_PG(), (
        pg_result("active_sessions", [pg_session(7), pg_session(8), pg_session(9)]),
        pg_result("blocking", [pg_edge(), pg_edge(7, 3)]), pg_result("long_running", []),
    ), PostgreSQLSettings(), "160015")
    assert "wb-lock-board" not in page(bare)
    assert "shared-blocking-tree" in page(bare)
    locked = pg_report(INSTANCE_PG(), (
        pg_result("active_sessions", [pg_session(8), pg_session(9)]),
        pg_result("blocking", [pg_edge()]),
        pg_result("blocking_locks", []),
        pg_result("long_running", []),
    ), PostgreSQLSettings(), "160015")
    locked.details["pg_blocking_evidence"]["edges"] = [{
        "blocker_pid": 8, "blocked_pid": 9, "relation_type": "HARD",
        "waiting_lock": {"object_schema": "public", "object_name": "fixture_table",
                         "mode": "AccessShareLock", "locktype": "relation", "granted": False},
        "blocking_lock": {"mode": "AccessExclusiveLock", "granted": True},
    }, {
        "blocker_pid": 7, "blocked_pid": 9, "relation_type": "UNKNOWN",
        "waiting_lock": {"object_schema": "public", "object_name": "fixture_table",
                         "mode": "AccessShareLock", "locktype": "relation", "granted": False},
    }]
    html = page(locked)
    assert "fixture_table" in html and "wb-lock-board" in html
    board = html.split('id="wb-lock-board"', 1)[1].split("</section>", 1)[0]
    assert "<td>AccessExclusiveLock</td><td>AccessShareLock</td>" in board
    assert "未核验</span></td><td>AccessShareLock</td>" in board or "<td>未核验</td><td>AccessShareLock</td>" in board
    unnamed = pg_report(INSTANCE_PG(), (
        pg_result("active_sessions", [pg_session(8), pg_session(9)]),
        pg_result("blocking", [pg_edge()]), pg_result("long_running", []),
    ), PostgreSQLSettings(), "160015")
    unnamed.details["pg_blocking_evidence"]["edges"] = [{
        "blocker_pid": 8, "blocked_pid": 9,
        "waiting_lock": {"relation": 4242, "locktype": "relation", "mode": "ShareLock"},
    }]
    native = page(unnamed)
    assert "relation=4242" in native and "fixture_table" not in native


def test_sqlserver_lock_board_uses_verified_lock_waits_only():
    from test_slow import edge as sql_edge
    from test_slow import report as sql_report
    key = sql_edge(56, 58, request_id=1, status="suspended", elapsed_ms=25000,
                   start_time="2026-11-28T12:00:00", wait_type="LCK_M_X",
                   wait_resource="KEY: 5:72057594043105280 (abc)", sql_text="SELECT waiting")
    page_wait = sql_edge(56, 58, request_id=1, status="suspended", elapsed_ms=25000,
                         start_time="2026-11-28T12:00:00", wait_type="LCK_M_S",
                         wait_resource="PAGE: 5:1:104", sql_text="SELECT page")
    object_wait = sql_edge(56, 58, request_id=1, status="suspended", elapsed_ms=25000,
                           start_time="2026-11-28T12:00:00", wait_type="LCK_M_SCH_S",
                           wait_resource="OBJECT: 5:123:0", sql_text="SELECT object")
    io_wait = sql_edge(56, 58, request_id=1, status="suspended", elapsed_ms=25000,
                       start_time="2026-11-28T12:00:00", wait_type="PAGEIOLATCH_SH",
                       wait_resource="5:1:104", sql_text="SELECT io")
    sessions = [{"session_id": 56, "login_time": "2026-11-28T12:00:00", "login_name": "waiter"},
                {"session_id": 58, "login_time": "2026-11-28T11:45:00", "login_name": "holder",
                 "status": "sleeping"}]
    html = page(sql_report([key], sessions))
    assert "KEY: 5:72057594043105280 (abc)" in html and "wb-lock-board" in html
    board = html.split('id="wb-lock-board"', 1)[1].split("</section>", 1)[0]
    assert "PAGEIOLATCH_SH" not in board and "LCK_M_X" not in board
    assert "wb-lock-board" not in page(sql_report([dict(key, wait_resource=None)], sessions))
    assert "wb-lock-board" in page(sql_report([page_wait], sessions))
    assert "PAGE: 5:1:104" in page(sql_report([page_wait], sessions))
    assert "OBJECT: 5:123:0" in page(sql_report([object_wait], sessions))
    io_html = page(sql_report([io_wait], sessions))
    assert "wb-lock-board" not in io_html
    reused = dict(key)
    reused["start_time"] = "2026-11-28T11:00:00"
    reused_html = page(sql_report([reused], sessions))
    assert "KEY: 5:72057594043105280 (abc)" not in reused_html.split('id="wb-lock-board"', 1)[-1] if "wb-lock-board" in reused_html else True
    assert "wb-lock-board" not in reused_html or "KEY:" not in reused_html.split('id="wb-lock-board"', 1)[1].split("</section>", 1)[0]


def test_complete_graph_is_not_labeled_only_as_candidate():
    html = page(mysql_report(MY, (
        mysql_result("active_sessions", [mysql_session(1, "Sleep"), mysql_session(3)]),
        mysql_result("blocking", [mysql_edge(1, "fixture")]),
        mysql_result("active_requests", []), mysql_result("transactions", []),
    ), MySQLSettings(), "8.4.11"))
    assert "根阻塞会话 1" in html or "根阻塞 ·" in html
    assert "根阻塞候选会话 1" not in html
