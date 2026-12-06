from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone

import pytest

from dba.core import DatabaseInstance, DatabaseType, DiagnosticReport, Finding, Severity
from dba.incident import build_incident_summary, build_performance_triage, build_priority_candidates
from dba.presentation import render_emergency_triage, render_json
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.settings import SQLSERVER_LONG_TRANSACTION_SECONDS
from dba.slow import SlowReport

NOW = datetime(2026, 10, 20, 10, 0, tzinfo=timezone.utc)


def _report(db_type: DatabaseType, details: dict, findings: tuple[Finding, ...] = ()) -> DiagnosticReport:
    instance = DatabaseInstance("lab", "Lab", db_type, "192.0.2.1", 1, "monitor")
    return SlowReport(instance, NOW, "slow", findings, details)


def _samples(db_type: DatabaseType, *, truncated: bool = False) -> list[dict]:
    graph_source = {DatabaseType.SQLSERVER: "active_requests", DatabaseType.ORACLE: "active_sessions"}.get(
        db_type, "blocking")
    names = {graph_source, "transactions", "long_running"}
    return [{"collector": name, "success": True, "truncated": truncated if name == graph_source else False,
             "started_at": NOW.isoformat(), "finished_at": NOW.isoformat()} for name in names]


def _chain_report(*, truncated: bool = False) -> DiagnosticReport:
    age = SQLSERVER_LONG_TRANSACTION_SECONDS
    details = {
        "version": "16.0",
        "samples": [*_samples(DatabaseType.SQLSERVER, truncated=truncated),
                    {"collector": "active_sessions", "success": True, "truncated": False}],
        "blocking_graph": {"roots": [10], "children": {10: [20], 20: [30]}, "anomalies": []},
        "roots": [{"session_id": 10, "blocked_count": 2, "transaction_age_seconds": age,
                   "transaction_id": 101, "elapsed_ms": 17000, "transaction_observed": True,
                   "transaction_identity_verified": True, "unfinished_transaction_confirmed": True}],
        "all_sessions": [{"session_id": sid} for sid in (10, 20, 30, 40)],
        "all_requests": [
            {"session_id": 20, "request_id": 1, "blocking_session_id": 10, "elapsed_ms": 90000},
            {"session_id": 30, "request_id": 1, "blocking_session_id": 20, "elapsed_ms": 80000},
            {"session_id": 40, "request_id": 1, "elapsed_ms": 14000},
        ],
        "long_running": [
            {"session_id": 10, "elapsed_ms": 17000},
            {"session_id": 20, "blocking_session_id": 10, "elapsed_ms": 90000},
            {"session_id": 40, "elapsed_ms": 14000},
        ],
    }
    return _report(DatabaseType.SQLSERVER, details)


@pytest.mark.parametrize(("age", "status"), [(59, "NOT_TRIGGERED"), (60, "CONFIRMED")])
def test_postgresql_root_long_transaction_uses_effective_idle_threshold(age: int, status: str) -> None:
    report = _report(DatabaseType.POSTGRESQL, {
        "postgresql_idle_transaction_seconds": 60,
        "samples": [*_samples(DatabaseType.POSTGRESQL), {"collector": "active_sessions", "success": True}],
        "blocking_graph": {"roots": [10], "children": {10: [20]}, "anomalies": []},
        "roots": [{"pid": 10, "blocked_count": 1, "xact_start": NOW.isoformat(),
                   "backend_start": NOW.isoformat(), "datid": 100,
                   "unfinished_transaction_confirmed": True, "transaction_identity_verified": True,
                   "transaction_age_seconds": age}],
    })
    assessment = build_performance_triage(report)["assessments"][0]
    evidence = assessment["classification_evidence"]["LONG_RUNNING_TRANSACTION"]
    assert evidence["status"] == status
    assert evidence["evidence_references"][0]["facts"]["threshold_seconds"] == 60
    assert ("LONG_RUNNING_TRANSACTION" in assessment["classifications"]) is (status == "CONFIRMED")


def test_three_level_chain_preserves_victim_intermediate_root_and_independent_labels() -> None:
    report = _chain_report()
    triage = build_performance_triage(report)
    by_sid = {item["native_identity"]["session_id"]: item for item in triage["assessments"]}

    assert by_sid[10]["classifications"] == ["ROOT_BLOCKER", "LONG_RUNNING_TRANSACTION"]
    assert by_sid[10]["priority_basis"]["transaction_age_seconds"] == SQLSERVER_LONG_TRANSACTION_SECONDS
    assert by_sid[10]["priority_basis"]["runtime_seconds"] == 17.0
    assert "INDEPENDENT_SLOW_SQL" not in by_sid[10]["classifications"]
    assert by_sid[10]["classification_evidence"]["ROOT_BLOCKER"]["rule_id"] == "TRIAGE-ROOT-01"
    assert by_sid[10]["classification_evidence"]["LONG_RUNNING_TRANSACTION"]["evidence_references"]
    assert by_sid[20]["classifications"] == ["BLOCKING_VICTIM", "INTERMEDIATE_BLOCKER"]
    assert by_sid[20]["classification_evidence"]["INTERMEDIATE_BLOCKER"]["rule_id"] == "TRIAGE-INTERMEDIATE-01"
    assert "LONG_RUNNING_SQL" in by_sid[20]["observed_signals"]
    assert by_sid[30]["classifications"] == ["BLOCKING_VICTIM"]
    assert by_sid[40]["classifications"] == ["INDEPENDENT_SLOW_SQL"]
    assert all(item["root_cause_status"] == "NOT_ESTABLISHED" for item in triage["assessments"])
    assert all(item["evidence_references"] for item in triage["assessments"])
    assert all(ref["collector"] and ref["source_path"] and ref["integrity"]
               for item in triage["assessments"] for ref in item["evidence_references"])


def test_blocked_slow_request_is_not_reclassified_as_independent_slow_sql() -> None:
    triage = build_performance_triage(_chain_report())
    intermediate = next(item for item in triage["assessments"]
                        if item["native_identity"].get("session_id") == 20)
    assert "INDEPENDENT_SLOW_SQL" not in intermediate["classifications"]
    assert "BLOCKING_VICTIM" in intermediate["classifications"]


def test_truncated_block_graph_withholds_root_and_independence_conclusions() -> None:
    triage = build_performance_triage(_chain_report(truncated=True))
    assert triage["status"] == "PARTIAL"
    assert triage["root_cause_status"] == "NOT_ESTABLISHED"
    assert any("truncated" in reason for reason in triage["unknown_reasons"])
    by_sid = {item["native_identity"]["session_id"]: item for item in triage["assessments"]}
    assert "ROOT_BLOCKER" not in by_sid[10]["classifications"]
    assert "LONG_RUNNING_TRANSACTION" in by_sid[10]["classifications"]
    assert "INDEPENDENT_SLOW_SQL" not in by_sid[40]["classifications"]
    assert by_sid[40]["classification_status"] == "UNKNOWN"


@pytest.mark.parametrize("visibility_details", [
    {"data_visibility": "PARTIAL"},
    {"data_visibility": "UNKNOWN"},
    {"full_profile_evidence_status": "INCOMPLETE"},
])
def test_partial_data_visibility_withholds_independent_slow_classification(
    visibility_details: dict,
) -> None:
    row = {"processlist_id": 12, "thread_id": 54, "database_name": "sakila",
           "duration_ms": 70000, "wait_type": None}
    details = {
        "samples": [
            {"collector": "blocking", "success": True, "truncated": False,
             "finished_at": NOW.isoformat()},
            {"collector": "long_running", "success": True, "truncated": False,
             "finished_at": NOW.isoformat()},
        ],
        "blocking_graph": {"roots": [], "children": {}, "anomalies": []},
        "all_requests": [row], "long_running": [row],
        **visibility_details,
    }
    report = _report(DatabaseType.MYSQL, details, (
        Finding("LONG_RUNNING_SQL", Severity.WARNING, {"threshold_seconds": 10},
                "Review observed request duration."),
    ))

    triage = build_performance_triage(report)
    assessment = next(item for item in triage["assessments"]
                      if item["native_identity"].get("processlist_id") == 12)

    assert "INDEPENDENT_SLOW_SQL" not in assessment["classifications"]
    assert assessment["classification_status"] == "UNKNOWN"
    assert assessment["classification_evidence"]["INDEPENDENT_SLOW_SQL"]["status"] == "UNKNOWN"
    assert any("independence cannot be confirmed" in reason for reason in triage["unknown_reasons"])


@pytest.mark.parametrize("db_type,source,identity", [
    (DatabaseType.SQLSERVER, "active_requests", {"session_id": 52, "request_id": 7}),
    (DatabaseType.POSTGRESQL, "blocking", {"pid": 52, "backend_start": "2026-10-20T09:00:00Z", "datid": 25}),
    (DatabaseType.MYSQL, "blocking", {"processlist_id": 52, "thread_id": 900, "trx_id": "trx-1"}),
    (DatabaseType.ORACLE, "active_sessions", {"inst_id": 2, "sid": "52", "serial_number": 8,
                                                "sql_id": "abc123", "transaction_id": "xid-1"}),
])
def test_native_database_identity_is_not_collapsed(db_type: DatabaseType, source: str,
                                                   identity: dict) -> None:
    row = {**identity, "elapsed_ms": 30000}
    details = {
        "version": "test",
        "samples": [{"collector": source, "success": True, "truncated": False,
                     "finished_at": NOW.isoformat()},
                    {"collector": "long_running", "success": True, "truncated": False,
                     "finished_at": NOW.isoformat()}],
        "blocking_graph": {"roots": [], "children": {}, "anomalies": []},
        "all_requests": [row], "long_running": [row],
    }
    assessment = build_performance_triage(_report(db_type, details))["assessments"][0]
    native = assessment["native_identity"]
    for name, value in identity.items():
        assert native[name] == value
    if db_type == DatabaseType.MYSQL:
        assert native["processlist_id"] != native["thread_id"]
        assert native["trx_id"] == "trx-1"
    if db_type == DatabaseType.ORACLE:
        assert native["inst_id"] == 2 and native["serial_number"] == 8


def test_failed_required_sample_and_empty_snapshot_are_unknown_not_healthy() -> None:
    report = _report(DatabaseType.POSTGRESQL, {
        "samples": [{"collector": "blocking", "success": False, "truncated": False}],
    })
    triage = build_performance_triage(report)
    assert triage["status"] == "UNKNOWN"
    assert triage["assessments"] == []
    assert any("not a health assertion" in reason for reason in triage["unknown_reasons"])


def test_identity_ambiguity_and_graph_anomaly_degrade_classification() -> None:
    report = _chain_report()
    report.details["blocking_graph"]["anomalies"] = ["identity_conflict"]
    triage = build_performance_triage(report)
    assert triage["status"] == "PARTIAL"
    assert any("identity anomalies" in reason for reason in triage["unknown_reasons"])
    assert all("ROOT_BLOCKER" not in item["classifications"] for item in triage["assessments"])
    assert any("LONG_RUNNING_TRANSACTION" in item["classifications"] for item in triage["assessments"])


def test_oracle_serial_number_conflict_suppresses_sid_only_root_attribution() -> None:
    report = _report(DatabaseType.ORACLE, {
        "samples": [{"collector": "active_sessions", "success": True, "truncated": False,
                     "finished_at": NOW.isoformat()}],
        "blocking_graph": {"roots": ["1:52"], "children": {"1:52": ["1:53"]},
                           "anomalies": []},
        "roots": [{"inst_id": 1, "sid": 52, "serial_number": 8, "blocked_count": 1,
                   "transaction_age_seconds": 200, "transaction_id": "xid-1"}],
        "all_sessions": [{"inst_id": 1, "sid": 52, "serial_number": 9}],
        "all_requests": [],
    }, (Finding("LONG_TRANSACTION", Severity.WARNING,
                {"inst_id": 1, "sid": 52, "serial_number": 8,
                 "transaction_age_seconds": 200, "transaction_id": "xid-1"},
                "Review transaction."),))
    triage = build_performance_triage(report)
    root = next(item for item in triage["assessments"] if item["native_identity"].get("sid") == "52")
    assert "ROOT_BLOCKER" not in root["classifications"]
    assert root["classification_status"] == "UNKNOWN"
    assert any("SERIAL#" in reason for reason in root["uncertainty_reasons"])
    assert root["classification_evidence"]["ROOT_BLOCKER"]["status"] == "UNKNOWN"
    assert root["classification_evidence"]["ROOT_BLOCKER"]["evidence_references"]
    assert root["classification_evidence"]["LONG_RUNNING_TRANSACTION"]["status"] == "UNKNOWN"


def test_cli_and_html_share_labels_sources_and_uncertainty_without_sql_text() -> None:
    report = _chain_report()
    triage = build_performance_triage(report)
    report.details["performance_triage"] = triage
    report.details["priority_candidates"] = build_priority_candidates(
        report, include_blocking_victims=True)
    console = render_emergency_triage(report, build_priority_candidates(
        report, include_blocking_victims=True),
                                      capture_started_at=NOW.isoformat())
    json_result = json.loads(render_json({"report": asdict(report)}))
    serialized_triage = json_result["report"]["details"]["performance_triage"]
    html = HtmlReportRenderer().render(build_report_model(
        report, build_incident_summary(report, "reports/lab_slow.html")))
    assert serialized_triage["assessments"] == triage["assessments"]
    assert "依据 ROOT_BLOCKER" in console
    assert "根阻塞会话 (TRIAGE-ROOT-01" in html
    for output, classification in ((console, "INTERMEDIATE_BLOCKER"), (html, "中间阻塞会话")):
        assert classification in output
        assert "TRIAGE-INTERMEDIATE-01" in output or "TRIAGE-ROOT-01" in output
        assert "active_requests" in output or "blocking" in output
    assert "根因状态：尚未确定" in html
    assert "blocking" in html or "active_requests" in html
    assert triage["database_id"] == "lab"
    assert triage["server_version"] == "16.0"


@pytest.mark.parametrize("report,expected_status,expected_reason", [
    (_report(DatabaseType.ORACLE, {
        "version": "23.0.0.0.0",
        "samples": [{"collector": "active_sessions", "success": False,
                     "truncated": False, "finished_at": NOW.isoformat()}],
        "data_visibility": "PARTIAL",
        "emergency_evidence_complete": False,
    }), "UNKNOWN", "No triage candidate was observed"),
    (_chain_report(truncated=True), "PARTIAL", "Blocking evidence source active_requests was truncated"),
])
def test_empty_or_partial_cli_triage_exposes_status_and_evidence_limits(
    report: DiagnosticReport, expected_status: str, expected_reason: str,
) -> None:
    triage = build_performance_triage(report)
    report.details["performance_triage"] = triage
    if expected_status == "PARTIAL":
        report.details["data_visibility"] = "PARTIAL"
        triage = build_performance_triage(report)
        report.details["performance_triage"] = triage

    console = render_emergency_triage(
        report, build_priority_candidates(report, include_blocking_victims=True),
        capture_started_at=NOW.isoformat())
    json_result = json.loads(render_json({"report": asdict(report)}))["report"]
    html = HtmlReportRenderer().render(build_report_model(
        report, build_incident_summary(report, "reports/lab_slow.html")))

    assert triage["status"] == expected_status
    assert f"总体状态：{expected_status}" in console
    assert f"数据可见性：{report.details.get('data_visibility', 'UNKNOWN')}" in console
    assert any(expected_reason in reason for reason in triage["unknown_reasons"])
    assert expected_reason in console
    assert json_result["details"]["performance_triage"] == triage
    expected_html = ("总体状态：未知", "本次未观测到分诊候选") if expected_status == "UNKNOWN" else (
        "总体状态：部分可用", "阻塞证据来源 active_requests 已截断")
    assert all(fragment in html for fragment in expected_html)


def test_evidence_references_never_copy_captured_sql_or_credentials() -> None:
    report = _chain_report()
    report.details["all_requests"].append({"session_id": 50,
                                           "sql_text": "SELECT 'private-sensitive-text'",
                                           "password": "must-not-appear"})
    triage = build_performance_triage(report)
    serialized = repr(triage)
    assert "private-sensitive-text" not in serialized
    assert "must-not-appear" not in serialized
