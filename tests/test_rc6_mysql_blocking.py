from dataclasses import replace

import pytest
from test_mysql import INSTANCE, ROOT, result, session

from dba.incident import build_incident_summary, manual_action_decisions
from dba.mysql_slow import bind_mysql_recent_history, build_slow_report
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.settings import MySQLSettings


def transaction(pid, **changes):
    return {"trx_mysql_thread_id": pid, "thread_id": pid + 100, "trx_id": str(pid + 400),
            "trx_state": "LOCK WAIT" if pid == 3 else "RUNNING", "trx_started": "2026-11-26 20:00:00",
            "trx_wait_started": "2026-11-26 20:00:05" if pid == 3 else None,
            "transaction_age_seconds": 14, "innodb_lock_wait_ms": 9123 if pid == 3 else None,
            "trx_tables_locked": 1, "trx_rows_locked": 1, "trx_rows_modified": 0, **changes}


def edge(blocker, lock_id, **changes):
    return {"blocked_pid": 3, "blocker_pid": blocker, "blocked_thread_id": 103,
            "blocker_thread_id": blocker + 100, "blocked_transaction_id": 403,
            "blocker_transaction_id": blocker + 400, "lock_engine": "INNODB",
            "requested_lock_id": lock_id, "held_lock_id": str(blocker) + lock_id,
            "requested_lock_type": "RECORD", "requested_lock_mode": "X,REC_NOT_GAP",
            "requested_object_schema": "fixture_db", "requested_object_name": "test_rows",
            "requested_index_name": "PRIMARY", "held_object_name": "test_rows",
            "held_lock_mode": "X", **changes}


def build(edges, *, truncated=False, waiter=None, permission=False):
    block = result("blocking", edges, truncated=truncated)
    if permission:
        block = replace(block, success=False, error_type="PermissionDenied", error_message="Access denied",
                        database_error={"error_category": "PERMISSION_DENIED"})
    return build_slow_report(INSTANCE, (
        result("active_sessions", [session(1, "Sleep"), session(2, "Sleep"), session(3)]),
        result("active_requests", [{**session(3), "duration_ms": 12345, "current_wait": None}]),
        result("transactions", [transaction(1), transaction(2), waiter or transaction(3)]),
        block,
    ), MySQLSettings(), "8.4.11", statement_script="active_requests_no_waits")


def render(report):
    return HtmlReportRenderer().render(build_report_model(report, build_incident_summary(report)))


def test_multiple_native_locks_preserve_each_resource_without_counting_waiter_twice():
    report = build([edge(1, "a"), edge(1, "b"), edge(2, "c")])
    assert report.details["blocking_graph"]["parents"] == {"3": [1, 2]}
    assert report.details["concurrency"]["blocked_sessions"] == 1
    assert len(report.details["mysql_blocking_evidence"]["edges"]) == 3
    assert [root["direct_blocked_count"] for root in report.details["roots"]] == [1, 1]
    assert report.details["blocked_victims"][0]["direct_blocker_ids"] == [1, 2]
    assert report.details["mysql_session_transactions"]["3"]["innodb_lock_wait_ms"] == 9123
    page = render(report)
    for value in ("Sleep", "fixture_db.test_rows", "PRIMARY", "X,REC_NOT_GAP", "9,123 ms",
                  "InnoDB 锁等待", "等待 consumer 未启用", "只读核查", "锁定行 1", "起点"):
        assert value in page
    for check in report.details["roots"][0]["manual_action"]["read_only_checks"]:
        assert check in page


def test_truncation_and_missing_object_keep_raw_lock_and_suppress_action():
    locks = [edge(1, str(index), requested_object_name=None, requested_object_schema=None)
             for index in range(2000)]
    report = build(locks, truncated=True)
    evidence = report.details["mysql_blocking_evidence"]
    assert evidence["status"] == "TRUNCATED"
    assert len(evidence["edges"]) == 2000
    assert evidence["edges"][0]["requested"]["lock_id"] == "0"
    assert evidence["edges"][0]["requested"]["resolution_status"] == "NOT_COLLECTED"
    assert report.details["concurrency"]["blocked_sessions"] == 1
    assert report.details["roots"][0]["root_evidence_status"] == "ROOT_BLOCKER_CANDIDATE"
    assert report.details["blocked_victims"][0]["root_blocker_id"] is None
    assert all(not decision["commands"] for decision in manual_action_decisions(report))
    page = render(report)
    assert "根阻塞候选" in page and "阻塞采样已截断" in page and "KILL CONNECTION" not in page
    chain = next(section for section in build_report_model(report, build_incident_summary(report)).sections
                 if section.section_id == "blocking")
    assert chain.tables[0].rows[0][1] == "根阻塞候选"


@pytest.mark.parametrize("changes", [{"thread_id": 999}, {"trx_id": "800"}])
def test_reused_connection_cannot_inherit_old_wait_duration(changes):
    report = build([edge(1, "a")], waiter=transaction(3, **changes))
    assert "3" not in report.details["mysql_session_transactions"]
    assert "3" in report.details["mysql_transaction_reasons"]
    assert "9,123 ms" not in render(report)


def test_history_is_context_and_identity_mismatch_does_not_copy_sql():
    report = build([edge(1, "a")])
    history = {"session_id": 1, "thread_id": 101, "evidence_status": "AVAILABLE",
               "statements": [{"session_id": 1, "thread_id": 101, "event_id": 8,
                               "sql_text_redacted": "SELECT 1108", "evidence_status": "AVAILABLE"}]}
    report.details["recent_statements"] = [history]
    bind_mysql_recent_history(report.details)
    page = render(report)
    assert "SELECT 1108" in page and "事务归属未证实" in page
    history["thread_id"] = 999
    history["statements"][0]["thread_id"] = 999
    bind_mysql_recent_history(report.details)
    assert "SELECT 1108" not in render(report)
    history["evidence_status"] = "CONSUMER_DISABLED"
    bind_mysql_recent_history(report.details)
    assert "语句历史 consumer 未启用" in render(report)


def test_permission_failure_remains_visible_without_a_root():
    report = build([], permission=True)
    assert report.details["mysql_blocking_evidence"]["status"] == "PERMISSION_DENIED"
    assert "权限不足" in render(report)
    assert not manual_action_decisions(report)


def test_mysql_legacy_and_modern_lock_projections_use_native_identifiers_without_lock_data():
    modern = (ROOT / "sql/mysql/blocking.sql").read_text(encoding="utf8").lower()
    legacy = (ROOT / "sql/mysql/blocking_legacy.sql").read_text(encoding="utf8").lower()
    assert "requested.engine = w.engine" in modern and "held.engine = w.engine" in modern
    assert "w.requesting_trx_id as blocked_transaction_id" in legacy
    assert "w.blocking_trx_id as blocker_transaction_id" in legacy
    assert "data_lock_waits" not in legacy and "requesting_engine_transaction_id" not in legacy
    assert "lock_data" not in modern + legacy
    timers = (ROOT / "sql/mysql/transactions.sql").read_text(encoding="utf8").lower()
    assert "timestampdiff(microsecond, x.trx_wait_started, now(6)) div 1000" in timers
    assert "timestampdiff(second, x.trx_started, now(6))" in timers
