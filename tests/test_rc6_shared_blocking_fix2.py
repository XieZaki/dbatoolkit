import json
from dataclasses import asdict

from test_rc6_postgresql_blocking import BACKEND, WAIT, edge, pg_session, result
from test_rc6_postgresql_blocking import INSTANCE as PG
from test_slow import edge as sql_edge
from test_slow import report as sql_report

from dba.incident import build_incident_summary, build_priority_candidates, manual_action_decisions
from dba.postgresql_slow import build_slow_report
from dba.presentation import render_emergency_triage, render_json
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.settings import PostgreSQLSettings


def channels(report):
    incident = build_incident_summary(report)
    candidates = build_priority_candidates(report, include_blocking_victims=True)
    report.details["priority_candidates"] = candidates
    report.details["manual_action_decisions"] = manual_action_decisions(report)
    model = build_report_model(report, incident)
    return (
        json.loads(render_json({"report": asdict(report), "incident": asdict(incident)})),
        {section.section_id: section for section in model.sections},
        HtmlReportRenderer().render(model),
        render_emergency_triage(report, candidates, capture_started_at=BACKEND),
    )


def session_columns(sections, session_id):
    table = sections["wb-sessions"].tables[0]
    row = next(row for row in table.rows if row[0] == session_id)
    return dict(zip(table.headers, row, strict=True))


def test_postgresql_conflict_is_native_evidence_only():
    value = build_slow_report(PG, (result("active_sessions", [pg_session(8, backend_start=WAIT), pg_session(9)]),
                                   result("blocking", [{**edge(), "blocker_datid": None}])),
                              PostgreSQLSettings(), "160015")
    payload, sections, html, cli = channels(value)
    graph = payload["report"]["details"]["shared_blocking_graph"]
    assert not graph["edges"] and not graph["impact"]
    assert graph["native_edges"][0]["status"] == "IDENTITY_CONFLICT"
    row = session_columns(sections, "9")
    assert row["阻塞者"] == "—" and row["分类"] != "被阻塞"
    assert "IDENTITY_CONFLICT" in html and "IDENTITY_CONFLICT" in cli
    assert payload["incident"]["impact"]["blocked_requests"] == 0


def test_postgresql_historical_report_keeps_native_fallback():
    value = build_slow_report(PG, (result("active_sessions", [pg_session(8), pg_session(9)]),
                                   result("blocking", [edge()])), PostgreSQLSettings(), "160015")
    value.details.pop("shared_blocking_graph")
    value.details.pop("blocking_graph")
    _, sections, html, _ = channels(value)
    row = session_columns(sections, "9")
    assert (row["阻塞者"], row["分类"]) == ("8", "被阻塞") and "被阻塞" in html


def test_sqlserver_reused_sid_does_not_drive_blocking_or_enrich_old_request():
    request = sql_edge(56, 58, request_id=1, status="suspended", elapsed_ms=25000,
                       start_time="2026-11-28T12:00:00", wait_type="LCK_M_X", sql_text="SELECT 1")
    sessions = [{"session_id": 56, "login_time": "2026-11-28T12:00:03", "login_name": "new_fixture_user",
                 "host_name": "new_fixture_host", "program_name": "new_fixture_program",
                 "client_net_address": "192.0.2.51"},
                {"session_id": 58, "login_time": "2026-11-28T11:45:00"}]
    payload, sections, html, cli = channels(sql_report([request], sessions))
    details, incident = payload["report"]["details"], payload["incident"]
    graph = details["shared_blocking_graph"]
    assert not graph["children"] and not graph["impact"]
    assert graph["native_edges"][0]["status"] == "IDENTITY_CONFLICT"
    assert graph["native_edges"][0]["native"]["blocking_session_id"] == 58
    assert details["concurrency"]["blocked_requests"] == 0
    assert not any(finding["title"] == "BLOCKING" for finding in payload["report"]["findings"])
    old = details["all_requests"][0]
    assert all(not old.get(key) for key in ("login_name", "host_name", "program_name", "client_net_address"))
    assert incident["primary_problem"] != "BLOCKING" and incident["impact"]["root_blockers"] == 0
    assert not incident["recovery_actions"] and not details["manual_action_decisions"]
    assert "阻塞者" not in dict(sections["sql-resource-001"].fields)
    assert "IDENTITY_CONFLICT" in html and "IDENTITY_CONFLICT" in cli
    assert "阻塞会话/请求：0" in cli and "KILL 58" not in cli


def test_sqlserver_missing_waiter_separates_sampling_from_attribution():
    login = "2026-11-28T12:00:00"
    value = sql_report([sql_edge(56, 58, request_id=1, start_time=login, wait_type="LCK_M_X")],
                       [{"session_id": 58, "login_time": login}])
    payload, sections, _, cli = channels(value)
    details, incident = payload["report"]["details"], payload["incident"]
    assert all(sample["success"] and not sample["truncated"] for sample in details["samples"])
    assert details["shared_blocking_graph"]["completeness"] == "PARTIAL"
    assert not details["concurrency"]["blocking_graph_complete"]
    assert incident["data_completeness"] == "COMPLETE"
    assert incident["blocking_evidence_completeness"] == "PARTIAL"
    assert details["concurrency"]["blocked_requests"] == 0 and incident["primary_problem"] != "BLOCKING"
    assert incident["impact"]["root_blockers"] == 0 and incident["impact"]["root_candidates"] == 1
    root = incident["root_cause_candidate"]
    assert (root["direct_blocked_sessions"], root["indirect_blocked_sessions"], root["blocked_sessions"]) == (1, 0, 1)
    assert root["root_status"] == "ROOT_CANDIDATE"
    assert "根阻塞候选 58" in sections["wb-root-blocker-001"].title and "根阻塞候选：58" in cli
    assert not incident["recovery_actions"]



def test_sqlserver_channels_share_direct_indirect_and_request_membership():
    login = "2026-11-28T11:00:00"
    requests = [
        sql_edge(56, 58, request_id=1, wait_type="LCK_M_X"),
        sql_edge(57, 56, request_id=1, wait_type="LCK_M_X"),
        sql_edge(56, 0, request_id=2, elapsed_ms=12000, sql_text="SELECT 2"),
    ]
    sessions = [{"session_id": sid, "login_time": login} for sid in (56, 57, 58)]
    payload, sections, html, cli = channels(sql_report(requests, sessions))
    details, incident = payload["report"]["details"], payload["incident"]
    graph = details["shared_blocking_graph"]
    assert graph["children"] == {"58": ["56"], "56": ["57"]}
    assert graph["completeness"] == incident["blocking_evidence_completeness"] == "COMPLETE"
    assert details["concurrency"]["blocked_requests"] == incident["impact"]["blocked_requests"] == 2
    assert incident["primary_problem"] == "BLOCKING" and incident["impact"]["root_blockers"] == 1
    root = incident["root_cause_candidate"]
    projected = details["roots"][0]
    assert (root["direct_blocked_sessions"], root["indirect_blocked_sessions"], root["blocked_sessions"]) == (1, 1, 2)
    assert projected["blocked_session_count"] == root["blocked_sessions"]
    card = sections["wb-root-blocker-001"]
    assert "根阻塞会话 58" in card.title and "根阻塞会话 58" in html
    fields = dict(card.fields)
    assert (fields["直接影响"], fields["间接影响"], fields["影响会话数"]) == ("1", "1", "2")
    assert "直接影响：1；间接影响：1；总影响：2" in cli
    request = next(section for section in sections.values() if section.title == "会话 56 / 请求 2"
                   and section.section_id.startswith("sql-resource-"))
    assert "阻塞者" not in dict(request.fields)


def test_sqlserver_missing_request_start_cannot_borrow_sources_or_confirm_edge():
    request = sql_edge(56, 58, start_time=None, sql_text="SELECT 1", wait_type="LCK_M_X")
    sessions = [{"session_id": 56, "login_time": "2026-11-28T11:00:00", "login_name": "unattached_user"},
                {"session_id": 58, "login_time": "2026-11-28T11:00:00"}]
    payload, sections, _, cli = channels(sql_report([request], sessions))
    details = payload["report"]["details"]
    old = details["all_requests"][0]
    assert old["request_session_identity"] == old["blocking_attribution_status"] == "IDENTITY_INCOMPLETE"
    assert old["blocking_session_id"] == 58 and not old.get("login_name")
    assert details["concurrency"]["blocked_requests"] == 0
    assert "阻塞者" not in dict(sections["sql-resource-001"].fields)
    assert "IDENTITY_INCOMPLETE" in cli

