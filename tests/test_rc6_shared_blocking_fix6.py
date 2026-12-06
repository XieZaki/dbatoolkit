"""Sixth-review regressions for Oracle transaction binding and MySQL history."""
import json

from test_mysql import INSTANCE as MY
from test_mysql import result as ms
from test_mysql import session as mysql_session
from test_oracle import _oracle_chain_results, _result, fixture
from test_rc6_mysql_blocking import edge as mysql_edge
from test_rc6_shared_blocking_fix2 import channels

from dba.mysql_slow import bind_mysql_recent_history
from dba.mysql_slow import build_slow_report as mysql_report
from dba.oracle_slow import build_slow_report as oracle_report
from dba.settings import MySQLSettings, OracleSettings

OTHER_XID = "9:9:9"
SECOND_XID = "8:8:8"
OTHER_SQL = "SELECT /* other_sid_sql */ 1"
HISTORY = "SELECT /* verified_history */ 1"
OLDER = "SELECT /* own_older */ 1"
LATEST = "SELECT /* own_latest */ 1"
FOREIGN = "SELECT /* other_thread_history */ 1"
CURRENT = "SELECT /* current_mysql */ 1"


def _oracle(drop_serial: bool = False, drop_logon: bool = False, *, extra_transactions=(),
            extra_sessions=(), reverse: bool = False):
    instance, *_ = fixture()
    samples = _oracle_chain_results()
    sessions = [dict(row) for row in samples[0].rows]
    requests = [dict(row) for row in samples[1].rows]
    transactions = [dict(row) for row in samples[2].rows]
    edges = [dict(row) for row in samples[3].rows]
    if drop_serial or drop_logon:
        sessions[0].update(username="other_sid_user", machine="app-host", program="client", status="ACTIVE")
        transactions[0].update(xidusn=9, xidslot=9, xidsqn=9, transaction_age_seconds=44,
                               transaction_start_time="2026-11-29 12:00:04")
    if drop_serial:
        sessions[0]["serial_number"] = 99999
        transactions[0]["serial_number"] = 99999
        edges[0]["blocker_serial_number"] = None
    if drop_logon:
        sessions[0]["logon_time"] = "2026-11-29 12:00:03"
        transactions[0]["logon_time"] = "2026-11-29 12:00:03"
        edges[0]["blocker_logon_time"] = None
    if drop_serial or drop_logon:
        requests.append({
            "inst_id": 1, "sid": 227, "serial_number": sessions[0]["serial_number"],
            "logon_time": sessions[0]["logon_time"], "duration_seconds": 8,
            "sql_text": OTHER_SQL, "sql_id": "othersql",
        })
    sessions.extend(extra_sessions)
    transactions.extend(extra_transactions)
    if reverse:
        transactions.reverse()
    payload, sections, html, cli = channels(oracle_report(instance, (
        _result("active_sessions", sessions), _result("active_requests", requests),
        _result("transactions", transactions), _result("blocking", edges), samples[4],
    ), OracleSettings(), "23.0"))
    return payload, sections, html, cli


def _detail_transaction(sections) -> str:
    table = sections["wb-session-details"].tables[0]
    row = next(item for item in table.rows if item[0] == "1:227")
    return dict(zip(table.headers, row, strict=False))["事务"]


def _drawer_html(html: str, sections) -> str:
    rows = sections["wb-sessions"].tables[0].rows
    index = next(position for position, row in enumerate(rows) if row[0] == "1:227")
    start = html.find(f'data-session-detail="{index}"')
    end = html.find('data-session-detail="', start + 10)
    return html[start:end if end > start else start + 1500]


def _assert_unverified_root(payload, sections, html, cli, forbidden):
    root = payload["report"]["details"]["roots"][0]
    incident = json.dumps(payload["incident"], ensure_ascii=False)
    assert root["inst_id"] == 1 and root["sid"] == 227
    assert root["serial_number"] is None and root["logon_time"] is None and root["username"] is None
    assert root["transaction_id"] is None
    assert root["transaction_identity_quality"] == "UNCONFIRMED"
    assert payload["report"]["details"]["shared_blocking_graph"]["completeness"] == "PARTIAL"
    assert root["root_status"] == "ROOT_CANDIDATE"
    assert payload["incident"]["recovery_actions"] == []
    assert payload["incident"]["blocking_evidence_completeness"] == "PARTIAL"
    card = dict(sections["wb-root-blocker-001"].fields)
    assert card["事务"] == "事务归属未核验"
    assert card["用户"] == "未采集"
    session_row = next(row for row in sections["wb-sessions"].tables[0].rows if row[0] == "1:227")
    assert "other_sid_user" not in session_row
    drawer = _drawer_html(html, sections)
    detail = _detail_transaction(sections)
    assert detail == "事务归属未核验"
    for token in forbidden:
        assert token not in detail
        assert token not in drawer
        assert token not in incident
        assert token not in cli
        assert token not in json.dumps(card, ensure_ascii=False)
    observed = sections["transaction-analysis"].tables[0].rows
    assert observed
    assert all(row[-2] == "已观察，关联身份未核验" for row in observed if row[0] == "1:227")


def test_oracle_complete_transaction_stays_visible():
    payload, sections, html, cli = _oracle()
    root = payload["report"]["details"]["roots"][0]
    assert root["transaction_identity_verified"] is True
    assert root["transaction_id"] == "4:2:781"
    assert dict(sections["wb-root-blocker-001"].fields)["事务"] == "未结束事务 4:2:781"
    assert _detail_transaction(sections).startswith("未结束事务 4:2:781")
    assert "4:2:781" in cli
    assert "未结束事务 4:2:781" in _drawer_html(html, sections)
    assert payload["incident"]["root_cause_candidate"]["transaction_id"] == "4:2:781"
    assert payload["incident"]["recovery_actions"][0]["reference_command"] == (
        "ALTER SYSTEM KILL SESSION '227,37872' IMMEDIATE;")


def test_oracle_missing_serial_does_not_show_same_sid_transaction():
    _assert_unverified_root(*_oracle(drop_serial=True), (OTHER_XID, "99999", "other_sid_user"))


def test_oracle_missing_logon_does_not_show_same_sid_transaction():
    _assert_unverified_root(*_oracle(drop_logon=True), (OTHER_XID, "other_sid_user"))


def test_oracle_missing_serial_and_logon_hides_every_unverified_transaction():
    extra = {"inst_id": 1, "sid": 227, "serial_number": 88888, "logon_time": "2026-11-29 18:00:00",
             "xidusn": 8, "xidslot": 8, "xidsqn": 8, "transaction_age_seconds": 12}
    first = _oracle(True, True, extra_transactions=(extra,))
    second = _oracle(True, True, extra_transactions=(extra,), reverse=True)
    _assert_unverified_root(*first, (OTHER_XID, SECOND_XID))
    _assert_unverified_root(*second, (OTHER_XID, SECOND_XID))
    assert _detail_transaction(first[1]) == _detail_transaction(second[1])


def test_oracle_same_sid_different_identity_is_not_selected_by_order():
    extra_sessions = ({"inst_id": 1, "sid": 227, "serial_number": 88888, "username": "second_sid_user",
                       "logon_time": "2026-11-29 18:00:00", "status": "INACTIVE"},)
    extra_transactions = ({"inst_id": 1, "sid": 227, "serial_number": 88888,
                           "logon_time": "2026-11-29 18:00:00", "xidusn": 8, "xidslot": 8, "xidsqn": 8,
                           "transaction_age_seconds": 12},)
    payload, sections, html, cli = _oracle(True, True, extra_sessions=extra_sessions,
                                           extra_transactions=extra_transactions, reverse=True)
    roots = payload["report"]["details"]["roots"]
    assert all(root.get("serial_number") is None and root.get("username") is None for root in roots)
    drawer = _drawer_html(html, sections)
    assert "8:8:8" not in drawer and "9:9:9" not in drawer and "second_sid_user" not in drawer
    assert "8:8:8" not in cli and "second_sid_user" not in cli
    assert payload["incident"]["recovery_actions"] == []


def test_oracle_same_sid_on_another_instance_is_not_linked():
    extra_transactions = ({"inst_id": 2, "sid": 227, "serial_number": 77777,
                           "logon_time": "2026-11-29 19:00:00", "xidusn": 7, "xidslot": 7, "xidsqn": 7,
                           "transaction_age_seconds": 5},)
    payload, sections, html, cli = _oracle(True, True, extra_transactions=extra_transactions)
    _assert_unverified_root(payload, sections, html, cli, ("7:7:7", OTHER_XID))
    assert payload["report"]["details"]["roots"][0]["inst_id"] == 1


def test_oracle_complete_transaction_row_does_not_repair_native_identity():
    payload, sections, _, cli = _oracle(True, True)
    root = payload["report"]["details"]["roots"][0]
    assert root["serial_number"] is None and root["logon_time"] is None and root["username"] is None
    assert "99999" not in cli
    assert dict(sections["wb-root-blocker-001"].fields)["登录时间"] == "未采集"


def _mysql(sessions, requests, recent=None):
    value = mysql_report(MY, (
        ms("active_sessions", sessions), ms("blocking", [mysql_edge(1, "fixture")]),
        ms("active_requests", requests), ms("transactions", []),
    ), MySQLSettings(), "8.4.11")
    if recent is not None:
        value.details["recent_statements"] = recent
        bind_mysql_recent_history(value.details)
    return channels(value)


def _history(statements):
    return [{"session_id": 1, "thread_id": 101, "evidence_status": "AVAILABLE", "statements": statements}]


def _statement(thread_id, event_id, sql):
    return {"session_id": 1, "thread_id": thread_id, "event_id": event_id,
            "evidence_status": "AVAILABLE", "sql_text_redacted": sql}


def _assert_history(payload, sections, cli, text, event_id):
    root = payload["report"]["details"]["roots"][0]
    incident = payload["incident"]["root_cause_candidate"]
    assert root["current_sql"] is None and root["last_sql"] == text
    assert root["last_sql_thread_id"] == 101 and root["last_sql_identity_status"] == "MATCHED"
    assert root["last_sql_event_id"] == event_id
    assert incident["last_sql"] == text and incident["last_sql_event_id"] == event_id
    assert incident["last_sql_thread_id"] == 101
    card = sections["wb-root-blocker-001"]
    assert any(text in block.content and "不是当前执行语句" in block.title for block in card.code_blocks)
    assert text not in repr(sections["wb-sql-list"])
    assert text in cli and "不是当前执行语句" in cli and "事务归属未证实" in cli
    if event_id is not None:
        assert f"EVENT_ID {event_id}" in cli


def test_mysql_matched_request_history_is_shared_by_every_channel():
    payload, sections, _, cli = _mysql(
        [mysql_session(1, "Sleep"), mysql_session(3)],
        [{**mysql_session(1), "sql_text": HISTORY, "duration_ms": 5000}])
    _assert_history(payload, sections, cli, HISTORY, None)


def test_mysql_recent_statement_history_fills_the_same_root_fields():
    payload, sections, _, cli = _mysql(
        [mysql_session(1, "Sleep"), mysql_session(3)], [],
        _history([_statement(101, 40, LATEST)]))
    root = payload["report"]["details"]["roots"][0]
    assert root["last_sql_source"] == "recent_statements"
    _assert_history(payload, sections, cli, LATEST, 40)


def test_mysql_newer_other_thread_event_is_not_selected():
    payload, sections, _, cli = _mysql(
        [mysql_session(1, "Sleep"), mysql_session(3)], [],
        _history([_statement(999, 500, FOREIGN), _statement(101, 10, OLDER), _statement(101, 40, LATEST)]))
    _assert_history(payload, sections, cli, LATEST, 40)
    assert FOREIGN not in cli
    assert FOREIGN not in repr(sections["wb-root-blocker-001"])
    assert FOREIGN not in json.dumps(payload["incident"], ensure_ascii=False)


def test_mysql_history_choice_uses_event_id_not_list_position():
    forward, sections, _, cli = _mysql(
        [mysql_session(1, "Sleep"), mysql_session(3)], [],
        _history([_statement(101, 10, OLDER), _statement(101, 40, LATEST)]))
    backward, _, _, backward_cli = _mysql(
        [mysql_session(1, "Sleep"), mysql_session(3)], [],
        _history([_statement(101, 40, LATEST), _statement(101, 10, OLDER)]))
    assert forward["report"]["details"]["roots"][0]["last_sql"] == LATEST
    assert backward["report"]["details"]["roots"][0]["last_sql"] == LATEST
    assert "EVENT_ID 40" in cli and "EVENT_ID 40" in backward_cli
    assert OLDER not in repr(sections["wb-root-blocker-001"])


def test_mysql_sleep_without_history_is_uncollected_everywhere():
    payload, sections, _, cli = _mysql([mysql_session(1, "Sleep"), mysql_session(3)], [])
    root = payload["report"]["details"]["roots"][0]
    assert root["current_sql"] is None and root["last_sql"] is None
    assert "last_sql" not in payload["incident"]["root_cause_candidate"]
    fields = dict(sections["wb-root-blocker-001"].fields)
    assert fields["上一条 SQL"] == "未采集"
    assert "当前 SQL：无" in cli and "历史 SQL：未采集" in cli


def test_mysql_active_current_sql_is_not_replaced_by_history():
    payload, sections, _, cli = _mysql(
        [{**mysql_session(1), "sql_text": None}, mysql_session(3)],
        [{**mysql_session(1), "sql_text": CURRENT, "duration_ms": 4000}],
        _history([_statement(101, 40, LATEST)]))
    root = payload["report"]["details"]["roots"][0]
    assert root["current_sql"] == CURRENT and root["last_sql"] == LATEST
    assert dict(sections["wb-root-blocker-001"].fields)["当前 SQL"] == CURRENT
    assert any(LATEST in block.content and "不是当前执行语句" in block.title
               for block in sections["wb-root-blocker-001"].code_blocks)
    assert f"当前 SQL：{CURRENT}" in cli and "不是当前执行语句" in cli
    assert payload["incident"]["root_cause_candidate"]["last_sql"] == LATEST


def test_mysql_same_process_different_thread_has_no_history():
    payload, sections, _, cli = _mysql(
        [mysql_session(1, "Sleep"), mysql_session(3)],
        [{**mysql_session(1), "thread_id": 999, "sql_text": FOREIGN, "duration_ms": 5000}])
    root = payload["report"]["details"]["roots"][0]
    assert root["current_sql"] is None and root["last_sql"] is None and root["thread_id"] == 101
    assert FOREIGN not in repr(sections["wb-root-blocker-001"])
    assert FOREIGN not in cli
    assert FOREIGN not in json.dumps(payload["incident"], ensure_ascii=False)


def test_mysql_missing_thread_id_is_not_historical():
    payload, _, _, cli = _mysql(
        [mysql_session(1, "Sleep"), mysql_session(3)],
        [{**mysql_session(1), "thread_id": None, "sql_text": FOREIGN, "duration_ms": 5000}])
    root = payload["report"]["details"]["roots"][0]
    assert root["last_sql"] is None
    assert FOREIGN not in cli
