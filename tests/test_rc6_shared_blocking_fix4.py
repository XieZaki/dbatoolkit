"""Fourth-review counterexamples for shared blocking identity and presentation."""
import pytest
from test_mysql import INSTANCE as MY
from test_mysql import result as ms
from test_mysql import session as mysql_session
from test_oracle import _oracle_chain_results, _result, fixture
from test_rc6_mysql_blocking import edge as mysql_edge
from test_rc6_postgresql_blocking import INSTANCE as PG
from test_rc6_postgresql_blocking import edge as pg_edge
from test_rc6_postgresql_blocking import pg_session
from test_rc6_postgresql_blocking import result as ps
from test_rc6_shared_blocking_fix2 import channels, session_columns
from test_slow import edge, report

from dba.mysql_slow import build_slow_report as mysql
from dba.oracle_slow import build_slow_report as oracle
from dba.postgresql_slow import build_slow_report as postgres
from dba.settings import MySQLSettings, OracleSettings, PostgreSQLSettings

OLD_LOGIN = "2026-11-29T11:00:00"
NEW_LOGIN = "2026-11-29T12:00:03"
REQUEST_START = "2026-11-29T12:00:04"
CONN = "6df80096-c62f-48a9-9ea4-b142e0ec0ea4"
STALE = "SELECT /* stale_mysql_fixture */ 99"


def _root_session():
    return {"session_id": 58, "login_time": OLD_LOGIN, "login_name": "root_fixture",
            "host_name": "root_host", "program_name": "root_program", "status": "sleeping",
            "open_transaction_count": 0}


def _old_session(**changes):
    row = {"session_id": 56, "login_time": OLD_LOGIN, "login_name": "old_fixture_user",
           "host_name": "old_fixture_host", "program_name": "old_fixture_program",
           "client_net_address": "192.0.2.56"}
    row.update(changes)
    return row


def _request():
    return edge(56, 58, request_id=1, status="suspended", wait_type="LCK_M_X", sql_text="SELECT 52",
                start_time=REQUEST_START, connection_id=CONN, elapsed_ms=5000)


def test_sqlserver_missing_exact_connection_does_not_reuse_old_sid():
    payload, sections, html, cli = channels(report(
        [_request()], [_old_session(), _root_session()], connections=[]))
    details, incident = payload["report"]["details"], payload["incident"]
    row = details["all_requests"][0]
    graph = details["shared_blocking_graph"]
    assert row["request_session_identity"] == "IDENTITY_INCOMPLETE"
    assert row.get("login_name") in (None, "")
    assert row.get("client_net_address") in (None, "")
    assert row.get("client_tcp_port") is None
    assert graph["completeness"] == "PARTIAL"
    assert graph["native_edges"][0]["status"] == "IDENTITY_INCOMPLETE"
    assert graph["impact"][0]["root_status"] == "ROOT_CANDIDATE"
    assert incident["blocking_evidence_completeness"] == "PARTIAL"
    assert incident["impact"]["root_blockers"] == 0
    assert not incident["recovery_actions"]
    assert "KILL 58" not in html and "KILL 58" not in cli
    assert "old_fixture_user" not in repr(sections["current-request-001"])
    assert "根阻塞候选" in sections["wb-root-blocker-001"].title
    assert "根阻塞会话 58" not in sections["wb-root-blocker-001"].title
    banner_at = html.find('class="blocker-banner"')
    banner = html[banner_at:banner_at + 240]
    assert "根阻塞候选" in banner and "根阻塞会话" not in banner
    assert sections["session-sources"].tables[0].rows[0][1] == "根阻塞候选"


def test_sqlserver_missing_connection_login_does_not_splice_old_ip_and_new_port():
    connection = {"session_id": 56, "connection_id": CONN, "session_login_time": None,
                  "net_transport": "TCP", "client_tcp_port": 53211, "client_net_address": "192.0.2.200"}
    payload, _, html, cli = channels(report(
        [_request()], [_old_session(), _root_session()], connections=[connection]))
    details = payload["report"]["details"]
    request = details["all_requests"][0]
    session = next(row for row in details["all_sessions"] if row["session_id"] == 56)
    assert request["request_session_identity"] == "IDENTITY_INCOMPLETE"
    assert request.get("client_tcp_port") is None
    assert session.get("client_net_address") == "192.0.2.56"
    assert session.get("client_tcp_port") is None
    assert "53211" not in html
    assert "KILL 58" not in cli
    assert payload["incident"]["blocking_evidence_completeness"] == "PARTIAL"


def test_sqlserver_same_connection_lifecycle_still_matches():
    connection = {"session_id": 56, "connection_id": CONN, "session_login_time": OLD_LOGIN,
                  "net_transport": "TCP", "client_tcp_port": 53211, "client_net_address": "192.0.2.56"}
    payload, _, html, cli = channels(report(
        [_request()], [_old_session(), _root_session()], connections=[connection]))
    row = payload["report"]["details"]["all_requests"][0]
    assert row["request_session_identity"] == "MATCHED"
    assert row["login_name"] == "old_fixture_user"
    assert row["client_tcp_port"] == 53211
    assert payload["report"]["details"]["shared_blocking_graph"]["completeness"] == "COMPLETE"
    assert "KILL 58" in html and "KILL 58" in cli


def test_mysql_conflicting_thread_sql_is_not_current_sql():
    request = {**mysql_session(1), "thread_id": 999, "sql_text": STALE, "duration_ms": 5000}
    result = mysql(MY, (ms("active_sessions", [mysql_session(1, "Sleep"), mysql_session(3)]),
                        ms("blocking", [mysql_edge(1, "fixture")]), ms("active_requests", [request]),
                        ms("transactions", [])), MySQLSettings(), "8.4.11")
    payload, sections, html, cli = channels(result)
    root = payload["report"]["details"]["roots"][0]
    assert root["current_sql"] is None and root["thread_id"] == 101 and root["command_name"] == "Sleep"
    assert root["last_sql"] is None
    assert STALE not in repr(sections["wb-root-blocker-001"])
    assert STALE not in repr(sections["wb-sql-list"])
    assert "待核验" in repr(sections["wb-unverified-sql"]) and STALE in repr(sections["wb-unverified-sql"])
    assert sections["wb-sessions"].tables[0].rows[0][1] == "Sleep"
    assert "999" not in sections["session-sources"].tables[0].rows[0]
    assert "当前 SQL：无" in cli and STALE not in cli


def test_mysql_missing_thread_is_not_attributed_to_the_root():
    request = {**mysql_session(1), "thread_id": None, "sql_text": STALE, "duration_ms": 5000}
    result = mysql(MY, (ms("active_sessions", [mysql_session(1, "Sleep"), mysql_session(3)]),
                        ms("blocking", [mysql_edge(1, "fixture")]), ms("active_requests", [request]),
                        ms("transactions", [])), MySQLSettings(), "8.4.11")
    payload, sections, _, cli = channels(result)
    assert payload["report"]["details"]["active_requests"][0]["request_session_identity"] == "IDENTITY_INCOMPLETE"
    assert payload["report"]["details"]["roots"][0]["current_sql"] is None
    assert STALE not in repr(sections["wb-sql-list"])
    assert "IDENTITY_INCOMPLETE" in cli


def test_mysql_matching_sleep_thread_is_historical_sql():
    request = {**mysql_session(1), "sql_text": STALE, "duration_ms": 5000}
    result = mysql(MY, (ms("active_sessions", [mysql_session(1, "Sleep"), mysql_session(3)]),
                        ms("blocking", [mysql_edge(1, "fixture")]), ms("active_requests", [request]),
                        ms("transactions", [])), MySQLSettings(), "8.4.11")
    payload, sections, html, cli = channels(result)
    root = payload["report"]["details"]["roots"][0]
    assert root["current_sql"] is None and root["last_sql"] == STALE and root["command_name"] == "Sleep"
    assert sections["wb-sessions"].tables[0].rows[0][1] == "Sleep"
    assert "· 历史 SQL（不是当前执行语句）" in repr(sections["current-request-001"])
    assert "· 当前执行语句" not in repr(sections["current-request-001"])
    assert STALE not in repr(sections["wb-sql-list"])
    assert "上一条 SQL（历史记录，不是当前执行语句）" in cli
    assert "当前执行语句" not in html or "历史 SQL（不是当前执行语句）" in html


def test_mysql_active_root_keeps_only_matched_current_sql():
    active = {**mysql_session(1), "sql_text": None}
    result = mysql(MY, (ms("active_sessions", [active, mysql_session(3)]),
                        ms("blocking", [mysql_edge(1, "fixture")]),
                        ms("active_requests", [
                            {**mysql_session(1), "thread_id": 999, "sql_text": "SELECT 999", "duration_ms": 12000},
                            {**mysql_session(1), "sql_text": "SELECT 101", "duration_ms": 4000},
                        ]),
                        ms("transactions", [])), MySQLSettings(), "8.4.11")
    payload, sections, _, _ = channels(result)
    assert payload["report"]["details"]["roots"][0]["current_sql"] == "SELECT 101"
    assert dict(sections["wb-root-blocker-001"].fields)["当前 SQL"] == "SELECT 101"
    assert "SELECT 999" not in repr(sections["wb-sql-list"])
    assert "SELECT 999" in repr(sections["wb-unverified-sql"])


@pytest.mark.parametrize("missing", ["blocker_serial_number", "blocker_logon_time", "both"])
def test_oracle_same_sid_sample_does_not_complete_native_identity(missing):
    instance, *_ = fixture()
    samples = _oracle_chain_results()
    sessions = [dict(row) for row in samples[0].rows]
    requests = [dict(row) for row in samples[1].rows]
    transactions = [dict(row) for row in samples[2].rows]
    raw = dict(samples[3].rows[0])
    if missing in ("blocker_serial_number", "both"):
        sessions[0]["serial_number"] = 99999
        transactions[0]["serial_number"] = 99999
        requests.append({"inst_id": 1, "sid": 227, "serial_number": 99999,
                         "logon_time": raw.get("blocker_logon_time"), "duration_seconds": 8,
                         "sql_text": "SELECT /* other_sid_sql */ 1", "sql_id": "othersql"})
        raw["blocker_serial_number"] = None
    if missing in ("blocker_logon_time", "both"):
        sessions[0]["logon_time"] = "2026-11-29 12:00:03"
        transactions[0]["logon_time"] = "2026-11-29 12:00:03"
        raw["blocker_logon_time"] = None
    sessions[0]["username"] = "other_sid_user"
    edges = [raw, *[dict(row) for row in samples[3].rows[1:]]]
    rebuilt = (_result("active_sessions", sessions), _result("active_requests", requests),
               _result("transactions", transactions), _result("blocking", edges), samples[4])
    payload, sections, html, cli = channels(oracle(instance, rebuilt, OracleSettings(), "23.0"))
    root = payload["report"]["details"]["roots"][0]
    graph = payload["report"]["details"]["shared_blocking_graph"]
    assert graph["native_edges"][0]["status"] == "IDENTITY_INCOMPLETE"
    assert graph["completeness"] == "PARTIAL"
    assert root["root_status"] == "ROOT_CANDIDATE"
    assert root["serial_number"] is None and root["username"] is None and root["logon_time"] is None
    assert root["transaction_identity_verified"] is not True
    assert "other_sid_user" not in repr(sections["wb-root-blocker-001"])
    assert "99999" not in repr(sections["wb-root-blocker-001"])
    assert "SERIAL#=通过" not in cli
    assert "SERIAL#=缺失" in cli or "LOGON_TIME=缺失" in cli
    assert not payload["incident"]["recovery_actions"]
    assert "未用于阻塞身份" in html
    assert any(row.get("username") == "other_sid_user" for row in payload["report"]["details"]["sessions"])


def test_oracle_complete_identity_still_offers_kill_session():
    instance, *_ = fixture()
    payload, _, html, cli = channels(oracle(instance, _oracle_chain_results(), OracleSettings(), "23.0"))
    assert payload["report"]["details"]["shared_blocking_graph"]["completeness"] == "COMPLETE"
    assert payload["incident"]["recovery_actions"][0]["reference_command"] == (
        "ALTER SYSTEM KILL SESSION '227,37872' IMMEDIATE;")
    assert "227,37872" in html and "KILL SESSION '227,37872'" in cli


def test_sqlserver_partial_html_keeps_candidate_role():
    value = report([edge(56, 58, start_time=OLD_LOGIN, wait_type="LCK_M_X")], [_root_session()])
    payload, sections, html, cli = channels(value)
    influence = payload["report"]["details"]["blocking_graph"]["influence"]
    assert influence[0]["role"] == "ROOT_CANDIDATE"
    assert sections["blocking"].tables[0].rows[0][1] == "根阻塞候选"
    assert sections["session-sources"].tables[0].rows[0][1] == "根阻塞候选"
    assert "Root Blocker" not in repr(sections["session-sources"])
    assert "根阻塞候选 58" in sections["wb-root-blocker-001"].title
    assert "已观察影响" in html and "根阻塞会话 58" not in html[html.find("blocker-banner"):html.find("blocker-banner") + 220]
    assert "根阻塞候选" in cli
    assert payload["incident"]["impact"]["root_blockers"] == 0
    assert payload["incident"]["impact"]["blocked_requests"] == 0


def test_postgresql_pid_zero_is_not_an_ordinary_blocked_session():
    result = postgres(PG, (ps("active_sessions", [pg_session(8), pg_session(9)]),
                           ps("blocking", [pg_edge(0)])), PostgreSQLSettings(), "160015")
    payload, sections, html, cli = channels(result)
    counts = payload["report"]["details"]["shared_blocking_graph"]["blocking_counts"]
    assert counts["confirmed_session_blocked_count"] == 0
    assert counts["prepared_transaction_blocking_count"] == 1
    assert payload["incident"]["blocking_counts"] == counts
    row = session_columns(sections, "9")
    assert row["分类"] == "预备事务阻塞提示"
    assert row["阻塞者"] == "预备事务（PID 0）"
    assert "BLOCKING" not in [item["title"] for item in payload["report"]["findings"]]
    assert "预备事务阻塞提示 1" in html and "预备事务阻塞提示 1" in cli


def test_postgresql_duplicate_pid_zero_does_not_inflate_confirmed_sessions():
    rows = [pg_edge(0, order=index + 1) for index in range(3)]
    result = postgres(PG, (ps("active_sessions", [pg_session(8), pg_session(9)]), ps("blocking", rows)),
                      PostgreSQLSettings(), "160015")
    payload, sections, _, _ = channels(result)
    counts = payload["report"]["details"]["shared_blocking_graph"]["blocking_counts"]
    assert counts == {"native_observation_count": 3, "confirmed_session_blocked_count": 0,
                      "prepared_transaction_blocking_count": 3, "unverified_blocking_count": 0}
    assert payload["incident"]["blocking_counts"] == counts
    row = next(row for row in sections["wb-sessions"].tables[0].rows if row[0] == "9")
    assert row[-1] == "预备事务阻塞提示"


def test_postgresql_pid_zero_does_not_change_ordinary_parent_count():
    rows = [pg_edge(), pg_edge(10, order=2), pg_edge(0, order=3)]
    result = postgres(PG, (ps("active_sessions", [pg_session(8), pg_session(9), pg_session(10)]),
                           ps("blocking", rows)), PostgreSQLSettings(), "160015")
    payload, sections, _, cli = channels(result)
    counts = payload["report"]["details"]["shared_blocking_graph"]["blocking_counts"]
    assert counts["confirmed_session_blocked_count"] == 1
    assert counts["prepared_transaction_blocking_count"] == 1
    waiter = session_columns(sections, "9")
    assert waiter["阻塞者"] == "2 个直接阻塞者（见阻塞关系详情）"
    assert "3 个直接阻塞者" not in repr(sections["wb-sessions"])
    assert payload["incident"]["blocking_counts"] == counts
    assert "已确认受阻会话 1" in cli


def test_postgresql_historical_report_without_shared_graph_still_shows_blocker():
    value = postgres(PG, (ps("active_sessions", [pg_session(8), pg_session(9)]), ps("blocking", [pg_edge()])),
                     PostgreSQLSettings(), "160015")
    value.details.pop("shared_blocking_graph")
    value.details.pop("blocking_graph")
    _, sections, html, _ = channels(value)
    row = session_columns(sections, "9")
    assert (row["阻塞者"], row["分类"]) == ("8", "被阻塞") and "被阻塞" in html
