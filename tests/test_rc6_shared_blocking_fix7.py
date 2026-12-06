"""MySQL historical SQL through the Slow phase builder, including ambiguous events."""
import inspect
import json
from pathlib import Path
from types import SimpleNamespace

from test_mysql import INSTANCE as MY
from test_mysql import result as ms
from test_mysql import session as mysql_session
from test_rc6_mysql_blocking import edge as mysql_edge
from test_rc6_shared_blocking_fix2 import channels

from dba.mysql_slow import build_slow_phase_report
from dba.settings import MySQLSettings

LATEST = "SELECT /* own_latest */ 1"
OLDER = "SELECT /* own_older */ 1"
FOREIGN = "SELECT /* other_thread_history */ 1"
FIRST = "SELECT /* first_text */ 1"
SECOND = "SELECT /* second_text */ 1"
CURRENT = "SELECT /* current_mysql */ 1"
MISSING = "SELECT /* missing_event */ 1"
WRONG_PROCESS = "SELECT /* wrong_process */ 1"
DISABLED = "SELECT /* consumer_disabled */ 1"


def _statement(thread_id, event_id, sql, session_id=1):
    return {"session_id": session_id, "thread_id": thread_id, "event_id": event_id,
            "evidence_status": "AVAILABLE", "sql_text_redacted": sql}


def _phase(sessions, requests, statements, *, status="AVAILABLE", sample_thread=101, sample_session=1):
    rows = [{"session_id": sample_session, "thread_id": sample_thread, "evidence_status": status,
             "statements": statements}]
    adapter = SimpleNamespace(instance=MY, settings=MySQLSettings(), statement_script="active_requests")
    report = build_slow_phase_report(adapter, (
        ms("active_sessions", sessions), ms("active_requests", requests),
        ms("transactions", []), ms("blocking", [mysql_edge(1, "fixture")]),
        ms("recent_statements", rows),
    ), emergency=False, version="8.4.11")
    return report, rows


def _rendered(sessions, requests, statements, **kwargs):
    report, rows = _phase(sessions, requests, statements, **kwargs)
    return (*channels(report), report, rows)


def _sleep():
    return [mysql_session(1, "Sleep"), mysql_session(3)]


def test_phase_builder_is_the_production_history_binding_point():
    source = inspect.getsource(build_slow_phase_report)
    assert "publish_mysql_recent_history" in source
    cli = (Path(__file__).resolve().parents[1] / "dba" / "cli.py").read_text(encoding="utf-8")
    start = cli.index("recent_result = collect_mysql_recent_statements")
    end = cli.index("final_candidates = build_priority_candidates", start)
    window = cli[start:end]
    assert window.index("phase_build") < window.index("publish_mysql_recent_history")


def test_slow_phase_report_binds_the_newest_matching_history():
    payload, sections, html, cli, report, _rows = _rendered(_sleep(), [], [
        _statement(999, 500, FOREIGN), _statement(101, 10, OLDER), _statement(101, 40, LATEST),
    ])
    root = payload["report"]["details"]["roots"][0]
    incident = payload["incident"]["root_cause_candidate"]
    assert report.details["diagnostic_phase"] == "FINAL"
    assert root["processlist_id"] == 1 and root["thread_id"] == 101
    assert root["command_name"] == "Sleep" and root["current_sql"] is None
    assert root["last_sql"] == LATEST and root["last_sql_source"] == "recent_statements"
    assert root["last_sql_thread_id"] == 101 and root["last_sql_event_id"] == 40
    assert root["last_sql_identity_status"] == "MATCHED"
    assert "不是当前执行语句" in root["last_sql_reason"]
    assert incident["last_sql"] == LATEST and incident["last_sql_event_id"] == 40
    assert incident["last_sql_thread_id"] == 101
    assert incident["last_sql_source"] == "recent_statements"
    assert incident["last_sql_identity_status"] == "MATCHED"
    card = sections["wb-root-blocker-001"]
    assert any(LATEST in block.content and "不是当前执行语句" in block.title for block in card.code_blocks)
    assert LATEST in cli and "EVENT_ID 40" in cli and "THREAD_ID 101" in cli
    assert "recent_statements" in cli and "事务归属未证实" in cli
    for token in (FOREIGN, OLDER):
        assert token not in cli
        assert token not in json.dumps(incident, ensure_ascii=False)
        assert token not in repr(card)
    assert LATEST in html and FOREIGN not in repr(card)


def test_history_choice_is_independent_of_list_order():
    forward, _, _, forward_cli, _, _ = _rendered(
        _sleep(), [], [_statement(101, 10, OLDER), _statement(101, 40, LATEST)])
    backward, _, _, backward_cli, _, _ = _rendered(
        _sleep(), [], [_statement(101, 40, LATEST), _statement(101, 10, OLDER)])
    assert forward["report"]["details"]["roots"][0]["last_sql"] == LATEST
    assert backward["report"]["details"]["roots"][0]["last_sql"] == LATEST
    assert "EVENT_ID 40" in forward_cli and "EVENT_ID 40" in backward_cli
    assert OLDER not in forward_cli and OLDER not in backward_cli


def test_duplicate_event_id_is_ambiguous_in_every_channel():
    payload, sections, html, cli, _report, rows = _rendered(_sleep(), [], [
        _statement(101, 40, FIRST), _statement(101, 40, SECOND),
    ])
    _assert_ambiguous(payload, sections, html, cli)
    assert rows[0]["statements"][0]["sql_text_redacted"] == FIRST
    assert rows[0]["statements"][1]["sql_text_redacted"] == SECOND


def test_duplicate_event_id_reverse_order_has_the_same_result():
    first, first_sections, first_html, first_cli, _, _ = _rendered(_sleep(), [], [
        _statement(101, 40, FIRST), _statement(101, 40, SECOND),
    ])
    second, second_sections, second_html, second_cli, _, _ = _rendered(_sleep(), [], [
        _statement(101, 40, SECOND), _statement(101, 40, FIRST),
    ])
    _assert_ambiguous(first, first_sections, first_html, first_cli)
    _assert_ambiguous(second, second_sections, second_html, second_cli)
    left = first["report"]["details"]["roots"][0]
    right = second["report"]["details"]["roots"][0]
    for key in ("last_sql", "last_sql_source", "last_sql_thread_id", "last_sql_event_id",
                "last_sql_identity_status", "last_sql_reason"):
        assert left[key] == right[key]
    assert first["incident"]["root_cause_candidate"] == second["incident"]["root_cause_candidate"]


def test_distinct_event_ids_are_not_ambiguous_and_foreign_thread_is_ignored():
    payload, sections, _, cli, _, _ = _rendered(_sleep(), [], [
        _statement(999, 500, FOREIGN), _statement(101, 10, OLDER), _statement(101, 40, LATEST),
    ])
    root = payload["report"]["details"]["roots"][0]
    assert root["last_sql"] == LATEST and root["last_sql_identity_status"] == "MATCHED"
    assert root["last_sql_event_id"] == 40
    assert "AMBIGUOUS_EVENT_ID" not in cli
    assert FOREIGN not in repr(sections["wb-root-blocker-001"])


def test_missing_event_id_does_not_select_history():
    payload, sections, _, cli, _, _ = _rendered(
        _sleep(), [], [_statement(101, None, MISSING)])
    root = payload["report"]["details"]["roots"][0]
    assert root["last_sql"] is None and root["last_sql_identity_status"] != "MATCHED"
    _hidden(payload, sections, cli, MISSING)


def test_processlist_mismatch_does_not_bind_history():
    payload, sections, _, cli, _, _ = _rendered(
        _sleep(), [], [_statement(101, 40, WRONG_PROCESS, session_id=2)], sample_session=2)
    root = payload["report"]["details"]["roots"][0]
    assert root["last_sql"] is None and root["last_sql_identity_status"] != "MATCHED"
    _hidden(payload, sections, cli, WRONG_PROCESS)


def test_missing_thread_id_does_not_bind_history():
    session = {**mysql_session(1, "Sleep"), "thread_id": None}
    payload, sections, _, cli, _, _ = _rendered(
        [session, mysql_session(3)], [], [_statement(101, 40, LATEST)])
    roots = payload["report"]["details"]["roots"]
    assert all(root.get("last_sql") is None for root in roots)
    assert all(root.get("last_sql_identity_status") != "MATCHED" for root in roots)
    _hidden(payload, sections, cli, LATEST)


def test_thread_mismatch_does_not_bind_history():
    payload, sections, _, cli, _, _ = _rendered(
        _sleep(), [], [_statement(999, 40, FOREIGN)])
    root = payload["report"]["details"]["roots"][0]
    assert root["thread_id"] == 101 and root["last_sql"] is None
    assert root["last_sql_identity_status"] != "MATCHED"
    _hidden(payload, sections, cli, FOREIGN)


def test_disabled_consumer_does_not_bind_history():
    payload, sections, html, cli, _, _ = _rendered(
        _sleep(), [], [_statement(101, 40, DISABLED)], status="CONSUMER_DISABLED")
    root = payload["report"]["details"]["roots"][0]
    assert root["last_sql"] is None and root["last_sql_identity_status"] != "MATCHED"
    assert "语句历史 consumer 未启用" in root["last_sql_reason"]
    assert "语句历史 consumer 未启用" in html and "语句历史 consumer 未启用" in cli
    _hidden(payload, sections, cli, DISABLED)


def test_current_sql_stays_when_history_does_not_match():
    session = {**mysql_session(1), "sql_text": CURRENT}
    payload, sections, _, cli, _, _ = _rendered(
        [session, mysql_session(3)], [], [_statement(999, 40, FOREIGN)])
    root = payload["report"]["details"]["roots"][0]
    assert root["current_sql"] == CURRENT and root["last_sql"] is None
    assert dict(sections["wb-root-blocker-001"].fields)["当前 SQL"] == CURRENT
    assert f"当前 SQL：{CURRENT}" in cli
    _hidden(payload, sections, cli, FOREIGN)


def test_current_sql_and_history_stay_in_separate_fields():
    session = {**mysql_session(1), "sql_text": CURRENT}
    payload, sections, _, cli, _, _ = _rendered(
        [session, mysql_session(3)], [], [_statement(101, 40, LATEST)])
    root = payload["report"]["details"]["roots"][0]
    incident = payload["incident"]["root_cause_candidate"]
    assert root["current_sql"] == CURRENT and root["last_sql"] == LATEST
    assert root["current_sql"] != root["last_sql"]
    card = sections["wb-root-blocker-001"]
    assert dict(card.fields)["当前 SQL"] == CURRENT
    assert any(LATEST in block.content and "不是当前执行语句" in block.title for block in card.code_blocks)
    assert f"当前 SQL：{CURRENT}" in cli and LATEST in cli and "EVENT_ID 40" in cli
    assert incident["last_sql"] == LATEST
    assert CURRENT not in incident["last_sql"]


def _assert_ambiguous(payload, sections, html, cli):
    root = payload["report"]["details"]["roots"][0]
    incident = payload["incident"]["root_cause_candidate"]
    report_json = json.dumps(payload["report"], ensure_ascii=False)
    incident_json = json.dumps(incident, ensure_ascii=False)
    assert root["last_sql"] is None
    assert root["last_sql_identity_status"] == "AMBIGUOUS_EVENT_ID"
    assert root["last_sql_identity_status"] != "MATCHED"
    assert root["last_sql_event_id"] == 40 and root["last_sql_thread_id"] == 101
    assert "AMBIGUOUS_EVENT_ID" in root["last_sql_reason"]
    assert incident["last_sql"] is None
    assert incident["last_sql_identity_status"] == "AMBIGUOUS_EVENT_ID"
    assert incident["last_sql_event_id"] == 40
    assert "无法唯一确定" in cli and "AMBIGUOUS_EVENT_ID" in cli
    card = repr(sections["wb-root-blocker-001"])
    assert "未采集" in card and "AMBIGUOUS_EVENT_ID" in card
    for token in (FIRST, SECOND):
        assert token not in report_json
        assert token not in incident_json
        assert token not in html
        assert token not in cli
        assert token not in card


def _hidden(payload, sections, cli, token):
    incident = json.dumps(payload["incident"], ensure_ascii=False)
    card = sections.get("wb-root-blocker-001")
    assert token not in cli and token not in incident
    assert card is None or token not in repr(card)
