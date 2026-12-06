import json
from dataclasses import asdict, replace

import pytest
from test_mysql import INSTANCE as MYSQL
from test_mysql import result as my_result
from test_mysql import session as my_session
from test_rc6_mysql_blocking import edge as my_edge
from test_rc6_postgresql_blocking import BACKEND, WAIT, edge, pg_session, result
from test_rc6_postgresql_blocking import INSTANCE as PG
from test_slow import INSTANCE as MSSQL
from test_slow import edge as sql_edge
from test_slow import sample as sql_sample

from dba.blocking import NativeEdge, shared_graph
from dba.incident import build_incident_summary, build_priority_candidates, manual_action_decisions
from dba.mysql_slow import build_slow_report as mysql
from dba.postgresql_blocking import IdentityStatus, backend_identity
from dba.postgresql_slow import build_slow_report as postgres
from dba.presentation import render_emergency_triage, render_json
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.settings import MySQLSettings, PostgreSQLSettings, SQLServerSettings
from dba.slow import build_slow_report as sqlserver


@pytest.mark.parametrize(("patch", "expected"), [
    ({"backend_start": WAIT, "datid": None}, IdentityStatus.CONFLICT),
    ({"backend_start": None, "datid": 50}, IdentityStatus.CONFLICT),
    ({"backend_start": WAIT, "datid": 50}, IdentityStatus.CONFLICT),
    ({"backend_start": None, "datid": None}, IdentityStatus.INCOMPLETE),
    ({}, IdentityStatus.MATCHED),
])
def test_pg_conflict_beats_missing(patch, expected):
    old = pg_session(8)
    assert backend_identity(old, {**old, **patch}) == expected


def test_pg_recycled_pid_does_not_reach_any_trusted_report_view():
    report = postgres(PG, (
        result("active_sessions", [pg_session(8, backend_start=WAIT), pg_session(9)]),
        result("blocking", [{**edge(), "blocker_datid": None}]),
    ), PostgreSQLSettings(), "160015")
    report.details["priority_candidates"] = build_priority_candidates(report)
    report.details["manual_action_decisions"] = manual_action_decisions(report)
    payload = json.loads(render_json(asdict(report)))["details"]
    graph = payload["shared_blocking_graph"]
    assert graph["nodes"]["8"]["session_source"] is None
    assert graph["native_edges"][0]["status"] == "IDENTITY_CONFLICT"
    assert not graph["children"] and not payload["blocking_graph"]["children"] and not payload["roots"]
    incident = build_incident_summary(report)
    assert not incident.root_cause_candidate
    model = build_report_model(report, incident)
    assert not any(section.section_id.startswith("wb-root-blocker-") for section in model.sections)
    cli = render_emergency_triage(report, report.details["priority_candidates"], capture_started_at=BACKEND)
    assert "总影响：1" not in cli and "根阻塞会话：8" not in cli
    assert "影响会话数 1</summary>" not in HtmlReportRenderer().render(model)


@pytest.mark.parametrize("thread,tx,status", [
    (None, "999", "IDENTITY_CONFLICT"),
    (None, "401", "IDENTITY_INCOMPLETE"),
    (101, "999", "IDENTITY_CONFLICT"),
    (101, "401", "OBSERVED"),
])
def test_mysql_endpoint_checks_activity_transaction_even_with_empty_transaction_sample(thread, tx, status):
    holder = {**my_session(1, "Sleep"), "transaction_id": tx}
    native = my_edge(1, "fixture", blocker_thread_id=thread)
    report = mysql(MYSQL, (my_result("active_sessions", [holder, my_session(3)]),
                          my_result("active_requests", []), my_result("transactions", []),
                          my_result("blocking", [native])), MySQLSettings(), "5.7")
    graph = report.details["shared_blocking_graph"]
    assert graph["native_edges"][0]["status"] == status
    assert bool(graph["children"]) == (status == "OBSERVED")
    assert (graph["completeness"] == "COMPLETE") == (status == "OBSERVED")


@pytest.mark.parametrize("mode", ["missing", "conflict", "truncated", "complete", "optional_denied"])
def test_sqlserver_reference_uses_core_shared_graph(mode):
    login = "2026-11-28T10:00:00"
    sessions = [{"session_id": 58, "login_time": login, "login_name": "fixture",
                 "host_name": "fixture", "program_name": "fixture"}]
    if mode != "missing":
        sessions.append({"session_id": 56, "login_time": login})
    requests = [sql_edge(56, 58, start_time=("2026-11-28T09:00:00" if mode == "conflict" else login))]
    report = sqlserver(MSSQL, (
        sql_sample("active_requests", requests, truncated=mode == "truncated"),
        sql_sample("active_sessions", sessions),
        sql_sample("transactions", [{"session_id": 58, "login_time": login, "transaction_id": 1,
                                    "transaction_type": 1, "transaction_state": 2}]),
        *( (sql_sample("lock_resources", [], success=False),) if mode == "optional_denied" else () ),
    ), SQLServerSettings())
    references = [cmd for finding in report.findings for cmd in finding.reference_commands]
    expected = mode in {"complete", "optional_denied"}
    assert bool(references) == expected
    assert any(row["status"] == "AVAILABLE" for row in manual_action_decisions(report)) == expected
    assert any(action.evidence_complete for action in build_incident_summary(report).recovery_actions) == expected


def test_direct_shared_model_rejects_foreign_asset_same_pid():
    sessions = result("active_sessions", [pg_session(8), pg_session(9)])
    foreign = replace(result("blocking", []), database_id="foreign")
    graph = shared_graph(PG, (sessions, foreign),
                         ((str(row["pid"]), row) for row in sessions.rows),
                         [NativeEdge("8", "9", "blocking", {})])
    assert graph["completeness"] != "COMPLETE" and not graph["edges"]


def test_foreign_optional_lock_isolated_from_core_graph():
    report = postgres(PG, (
        result("active_sessions", [pg_session(8), pg_session(9)]),
        result("blocking", [edge()]),
        replace(result("blocking_locks", []), database_id="foreign"),
    ), PostgreSQLSettings(), "160015")
    assert report.details["shared_blocking_graph"]["completeness"] == "COMPLETE"
    assert report.details["pg_blocking_evidence"]["status"] != "AVAILABLE"


def test_direct_shared_model_cannot_bind_foreign_optional_resource():
    base = (result("active_sessions", [pg_session(8), pg_session(9)]), result("blocking", []))
    foreign = replace(result("blocking_locks", []), database_id="foreign")
    graph = shared_graph(PG, (*base, foreign), ((str(row["pid"]), row) for row in base[0].rows),
                         [NativeEdge("8", "9", "blocking", {}),
                          NativeEdge("9", "8", "optional", {}, collector="blocking_locks")],
                         supplementary_evidence={"lock": "foreign"}, supplementary_collector="blocking_locks")
    assert graph["completeness"] == "COMPLETE" and graph["children"] == {"8": ["9"]}
    assert not graph["supplementary_evidence"]
    assert graph["asset_mismatch_collectors"] == ["blocking_locks"]


def test_foreign_core_adapter_result_cannot_supply_a_root_or_resources():
    report = postgres(PG, (
        result("active_sessions", [pg_session(8), pg_session(9)]),
        replace(result("blocking", [edge()]), database_id="foreign"),
    ), PostgreSQLSettings(), "160015")
    assert report.details["shared_blocking_graph"]["completeness"] == "FAILED"
    assert not report.details["blocking_graph"]["children"] and not report.details["roots"]
    assert not report.details["pg_blocking_evidence"]["edges"]


def test_historical_html_falls_back_to_legacy_topology_without_shared_field():
    report = postgres(PG, (
        result("active_sessions", [pg_session(8), pg_session(9)]),
        result("blocking", [edge()]),
    ), PostgreSQLSettings(), "160015")
    assert report.details.pop("shared_blocking_graph")["impact"][0]["total"] == 1
    summary = build_incident_summary(report)
    model = build_report_model(report, summary)
    card = next(section for section in model.sections if section.section_id == "wb-root-blocker-001")
    assert dict(card.fields)["影响会话数"] == "1"
    assert " · 影响会话数 1</summary>" in HtmlReportRenderer().render(model)


@pytest.mark.parametrize("version", ["5.7", "8.4.11"])
def test_mysql_partial_identity_preserves_an_independently_verified_resource(version):
    holder = {**my_session(1, "Sleep"), "transaction_id": "401"}
    report = mysql(MYSQL, (my_result("active_sessions", [holder, my_session(3)]),
                          my_result("active_requests", []),
                          my_result("blocking", [my_edge(1, "one"), my_edge(1, "two", blocker_thread_id=None)])),
                   MySQLSettings(), version)
    graph = report.details["shared_blocking_graph"]
    assert graph["completeness"] == "PARTIAL"
    assert [row["status"] for row in graph["native_edges"]] == ["OBSERVED", "IDENTITY_INCOMPLETE"]
    assert graph["edges"][0]["native_observations"] == [0]
    assert graph["impact"][0]["total"] == 1 and graph["impact"][0]["root_status"] == "ROOT_CANDIDATE"
    assert not any(finding.reference_commands for finding in report.findings)
