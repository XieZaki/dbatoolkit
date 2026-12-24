"""Fifth-review regressions: Oracle identity projection and MySQL historical SQL."""
import json

from test_mysql import INSTANCE as MY
from test_mysql import result as ms
from test_mysql import session as mysql_session
from test_oracle import _oracle_chain_results, _result, fixture
from test_rc6_mysql_blocking import edge as mysql_edge
from test_rc6_shared_blocking_fix2 import channels

from dba.mysql_slow import build_slow_report as mysql
from dba.oracle_slow import build_slow_report as oracle
from dba.settings import MySQLSettings, OracleSettings

OTHER_SQL = "SELECT /* other_sid_sql */ 1"
HISTORY = "SELECT /* stale_mysql_fixture */ 99"
CURRENT = "SELECT /* current_mysql_fixture */ 101"


def _oracle_borrowed(drop_serial: bool = True, drop_logon: bool = True):
    instance, *_ = fixture()
    samples = _oracle_chain_results()
    sessions = [dict(row) for row in samples[0].rows]
    requests = [dict(row) for row in samples[1].rows]
    transactions = [dict(row) for row in samples[2].rows]
    edges = [dict(row) for row in samples[3].rows]
    sessions[0]["username"] = "other_sid_user"
    sessions[0]["machine"] = "app-host"
    sessions[0]["program"] = "client"
    sessions[0]["status"] = "ACTIVE"
    if drop_serial:
        sessions[0]["serial_number"] = 99999
        transactions[0]["serial_number"] = 99999
        edges[0]["blocker_serial_number"] = None
    if drop_logon:
        sessions[0]["logon_time"] = "2026-11-29 12:00:03"
        transactions[0]["logon_time"] = "2026-11-29 12:00:03"
        edges[0]["blocker_logon_time"] = None
    requests.append({
        "inst_id": 1, "sid": 227,
        "serial_number": sessions[0]["serial_number"],
        "logon_time": sessions[0]["logon_time"],
        "duration_seconds": 8, "sql_text": OTHER_SQL, "sql_id": "othersql",
    })
    payload, sections, html, cli = channels(oracle(instance, (
        _result("active_sessions", sessions), _result("active_requests", requests),
        _result("transactions", transactions), _result("blocking", edges), samples[4],
    ), OracleSettings(), "23.0"))
    return payload, sections, html, cli


def test_oracle_missing_serial_and_logon_do_not_borrow_same_sid_identity():
    payload, sections, html, cli = _oracle_borrowed()
    details = payload["report"]["details"]
    root = details["roots"][0]
    graph = details["shared_blocking_graph"]
    incident = payload["incident"]
    assert root["inst_id"] == 1 and root["sid"] == 227
    assert root["serial_number"] is None and root["logon_time"] is None and root["username"] is None
    assert root["current_sql"] in (None, "") and root["previous_sql"] in (None, "")
    assert root["root_status"] == "ROOT_CANDIDATE"
    assert root.get("transaction_identity_verified") is not True
    assert graph["completeness"] == "PARTIAL"
    assert graph["native_edges"][0]["status"] == "IDENTITY_INCOMPLETE"
    assert graph["native_edges"][0]["blocker"] == "1:227"
    triage = json.dumps(details.get("performance_triage"), ensure_ascii=False)
    incident_text = json.dumps(incident, ensure_ascii=False)
    for borrowed in ("other_sid_user", "99999", "other_sid_sql", "app-host"):
        assert borrowed not in triage
        assert borrowed not in incident_text
        assert borrowed not in cli
    assert incident["blocking_evidence_completeness"] == "PARTIAL"
    assert incident["impact"]["root_blockers"] == 0
    assert incident["recovery_actions"] == []
    assert "KILL SESSION '227," not in cli and "227,99999" not in html

    card = dict(sections["wb-root-blocker-001"].fields)
    assert card["用户"] == "未采集" and card["客户端主机"] == "未采集"
    assert card["当前状态"] == "未采集"
    assert "根阻塞候选" in sections["wb-root-blocker-001"].title
    assert "other_sid_user" not in repr(sections["wb-root-blocker-001"])
    assert "99999" not in repr(sections["wb-root-blocker-001"])

    session_row = next(row for row in sections["wb-sessions"].tables[0].rows if row[0] == "1:227")
    assert session_row[1] == "未采集"
    assert "other_sid_user" not in session_row and "app-host" not in session_row
    assert "client" not in session_row and "活动" not in session_row
    assert session_row[-1] == "根阻塞候选"

    blocking_row = next(row for row in sections["blocking"].tables[0].rows
                        if row[0].strip().endswith("1:227") and "└─" not in row[0])
    assert blocking_row[1] == "根阻塞候选"
    assert blocking_row[4] == "—"
    assert "活动" not in blocking_row and "ACTIVE" not in blocking_row
    assert "未用于阻塞身份" in html
    observation = details["oracle_unbound_session_observations"][0]
    assert observation["session_key"] == "1:227"
    assert observation["note"] == "同 SID 会话样本，未用于补齐原生阻塞身份"


def test_oracle_complete_identity_still_matches_session_sql_and_kill_reference():
    instance, *_ = fixture()
    payload, sections, html, cli = channels(oracle(
        instance, _oracle_chain_results(), OracleSettings(), "23.0"))
    root = payload["report"]["details"]["roots"][0]
    assert payload["report"]["details"]["shared_blocking_graph"]["completeness"] == "COMPLETE"
    assert root["root_status"] == "OBSERVED_ROOT"
    assert root["inst_id"] == 1 and root["sid"] == 227 and root["serial_number"] == 37872
    assert root["username"] == "APP" and root["logon_time"]
    assert root.get("transaction_identity_verified") is True
    card = dict(sections["wb-root-blocker-001"].fields)
    assert card["用户"] == "APP"
    assert "37872" in repr(sections["session-sources"])
    command = "ALTER SYSTEM KILL SESSION '227,37872' IMMEDIATE;"
    assert payload["incident"]["recovery_actions"][0]["reference_command"] == command
    assert command in cli and "227,37872" in html
    assert "上一条 SQL 不等于一定是持锁 SQL" in cli or root.get("prev_sql_id") in (None, "")


def _mysql(sessions, requests):
    return channels(mysql(MY, (
        ms("active_sessions", sessions), ms("blocking", [mysql_edge(1, "fixture")]),
        ms("active_requests", requests), ms("transactions", []),
    ), MySQLSettings(), "8.4.11"))


def test_mysql_verified_sleep_history_is_visible_on_the_root_card():
    payload, sections, html, cli = _mysql(
        [mysql_session(1, "Sleep"), mysql_session(3)],
        [{**mysql_session(1), "sql_text": HISTORY, "duration_ms": 5000}])
    root = payload["report"]["details"]["roots"][0]
    assert root["current_sql"] is None and root["last_sql"] == HISTORY
    assert root["thread_id"] == 101 and root["command_name"] == "Sleep"
    card = sections["wb-root-blocker-001"]
    assert dict(card.fields).get("当前 SQL") in (None, "未采集")
    assert any(HISTORY in block.content and "不是当前执行语句" in block.title
               for block in card.code_blocks)
    assert HISTORY not in repr(sections["wb-sql-list"])
    assert HISTORY in cli and "不是当前执行语句" in cli and "当前 SQL：" + HISTORY not in cli
    assert sections["wb-sessions"].tables[0].rows[0][1] == "Sleep"
    assert HISTORY in html and "不是当前执行语句" in html and "不能确定是否属于当前事务或持有当前锁" in html


def test_mysql_other_thread_sql_is_not_the_root_history():
    payload, sections, _, cli = _mysql(
        [mysql_session(1, "Sleep"), mysql_session(3)],
        [{**mysql_session(1), "thread_id": 999, "sql_text": HISTORY, "duration_ms": 5000}])
    root = payload["report"]["details"]["roots"][0]
    assert root["current_sql"] is None and root["last_sql"] is None and root["thread_id"] == 101
    card = sections["wb-root-blocker-001"]
    assert HISTORY not in repr(card)
    assert all("不是当前执行语句" not in block.title or HISTORY not in block.content
               for block in card.code_blocks)
    assert HISTORY not in repr(sections["wb-sql-list"])
    assert "待核验" in repr(sections["wb-unverified-sql"]) and HISTORY in repr(sections["wb-unverified-sql"])
    assert HISTORY not in cli
    assert sections["wb-sessions"].tables[0].rows[0][1] == "Sleep"


def test_mysql_sleep_without_history_is_uncollected_in_every_channel():
    payload, sections, _, cli = _mysql([mysql_session(1, "Sleep"), mysql_session(3)], [])
    root = payload["report"]["details"]["roots"][0]
    assert root["current_sql"] is None and root["last_sql"] is None and root["command_name"] == "Sleep"
    fields = dict(sections["wb-root-blocker-001"].fields)
    assert fields["上一条 SQL"] == "未采集"
    assert sections["wb-root-blocker-001"].code_blocks == ()
    assert "当前 SQL：无" in cli and "历史 SQL：未采集" in cli
    assert payload["incident"]["recovery_actions"] == []


def test_mysql_active_current_sql_is_not_labeled_historical():
    active = {**mysql_session(1), "sql_text": None}
    payload, sections, _, cli = _mysql(
        [active, mysql_session(3)],
        [{**mysql_session(1), "sql_text": CURRENT, "duration_ms": 4000}])
    root = payload["report"]["details"]["roots"][0]
    assert root["current_sql"] == CURRENT and root["last_sql"] is None
    assert root["command_name"] == "Query"
    card = sections["wb-root-blocker-001"]
    assert dict(card.fields)["当前 SQL"] == CURRENT
    assert all("历史 SQL" not in block.title for block in card.code_blocks)
    assert f"当前 SQL：{CURRENT}" in cli
    assert "不是当前执行语句" not in cli
    assert CURRENT in repr(sections["wb-sql-list"])
    assert "历史 SQL" not in repr(sections["wb-sql-list"])
