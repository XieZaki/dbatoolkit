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
from test_rc6_shared_blocking_fix2 import channels
from test_slow import edge, report

from dba.mysql_slow import build_slow_report as mysql
from dba.oracle_slow import build_slow_report as oracle
from dba.postgresql_slow import build_slow_report as postgres
from dba.settings import MySQLSettings, OracleSettings, PostgreSQLSettings


@pytest.mark.parametrize("connection_login,identity", [
    ("2026-11-29T12:00:03", "IDENTITY_CONFLICT"),
    (None, "IDENTITY_INCOMPLETE"),
    ("2026-11-29T11:00:00", "MATCHED"),
])
def test_sqlserver_exact_connection_cross_checks_login_generation(connection_login, identity):
    login = "2026-11-29T11:00:00"
    req = edge(56, 58, connection_id="native-uuid", start_time="2026-11-29T12:00:04", wait_type="LCK_M_X")
    sessions = [{"session_id": 56, "login_time": login, "login_name": "old_fixture_user",
                 "host_name": "old_fixture_host", "client_net_address": "192.0.2.56"},
                {"session_id": 58, "login_time": login}]
    conn = {"session_id": 56, "connection_id": "native-uuid", "session_login_time": connection_login,
            "net_transport": "TCP", "client_tcp_port": 53211}
    payload, sections, html, cli = channels(report([req], sessions, connections=[conn]))
    details, incident = payload["report"]["details"], payload["incident"]
    row = details["all_requests"][0]
    expected = identity == "MATCHED"
    assert row["request_session_identity"] == identity
    assert bool(row.get("login_name")) is expected and row["blocking_session_id"] == 58
    assert row["client_tcp_port"] == (53211 if expected else None)
    assert ("old_fixture_user" in repr(sections["current-request-001"])) is expected
    assert details["concurrency"]["blocked_requests"] == int(expected)
    assert (incident["primary_problem"] == "BLOCKING") is expected
    if not expected:
        assert identity in html and identity in cli
        assert not incident["impact"]["root_blockers"] and not incident["recovery_actions"]


@pytest.mark.parametrize("request_thread", [999, None, 101])
def test_mysql_sleep_root_does_not_borrow_current_sql(request_thread):
    request = {**mysql_session(1), "thread_id": request_thread,
               "sql_text": "SELECT /* stale_mysql_fixture */ 99", "duration_ms": 5000}
    result = mysql(MY, (ms("active_sessions", [mysql_session(1,"Sleep"), mysql_session(3)]),
                        ms("blocking", [mysql_edge(1,"fixture")]), ms("active_requests",[request]),
                        ms("transactions",[])), MySQLSettings(), "8.4.11")
    payload, sections, html, cli = channels(result)
    details = payload["report"]["details"]
    root = details["roots"][0]
    card = sections["wb-root-blocker-001"]
    assert root["current_sql"] is None
    assert dict(card.fields).get("当前 SQL") in (None, "未采集")
    if request_thread == 101:
        assert root["last_sql"] == "SELECT /* stale_mysql_fixture */ 99"
        assert any("不是当前执行语句" in block.title
                   and "stale_mysql_fixture" in block.content for block in card.code_blocks)
    else:
        assert root["last_sql"] is None
        assert "stale_mysql_fixture" not in repr(card)
    assert "stale_mysql_fixture" in html
    if request_thread != 101:
        status = "IDENTITY_INCOMPLETE" if request_thread is None else "IDENTITY_CONFLICT"
        assert details["active_requests"][0]["request_session_identity"] == status
        assert status in cli


@pytest.mark.parametrize("missing", ["blocker_serial_number", "blocker_logon_time", "both", None])
def test_oracle_edge_needs_its_own_blocker_identity(missing):
    instance, *_ = fixture()
    samples = _oracle_chain_results()
    raw = {**samples[3].rows[0],"blocked_logon_time":"2026-01-01 00:00:00",
           "blocker_logon_time":"2026-01-01 00:00:00"}
    if missing == "both":
        raw.update(blocker_serial_number=None, blocker_logon_time=None)
    elif missing:
        raw[missing] = None
    result = oracle(instance,(*samples[:3], _result("blocking",[raw]), *samples[4:]),OracleSettings(),"23.0")
    payload, sections, html, cli = channels(result)
    graph = payload["report"]["details"]["shared_blocking_graph"]
    assert graph["native_edges"][0]["status"] == ("IDENTITY_INCOMPLETE" if missing else "OBSERVED")
    assert graph["completeness"] == ("PARTIAL" if missing else "COMPLETE")
    assert payload["incident"]["impact"]["root_blockers"] == int(not missing)
    assert bool(payload["incident"]["recovery_actions"]) is (not missing)
    if missing:
        assert "候选" in sections["wb-root-blocker-001"].title
        victim = sections["wb-blocked-sessions"]
        assert "已观察子图" in victim.title and victim.tables[0].rows[0][5] == "阻塞者待核验"
        assert "IDENTITY_INCOMPLETE" in html and "IDENTITY_INCOMPLETE" in cli


def test_sqlserver_partial_tree_and_compatibility_roles_use_candidate_scope():
    value = report([edge(56,58)], [{"session_id":58,"login_time":"2026-11-28T11:00:00"}])
    payload, sections, _, cli = channels(value)
    tree = sections["blocking"].tables[0].rows
    influence = payload["report"]["details"]["blocking_graph"]["influence"]
    assert influence[0]["role"] == "ROOT_CANDIDATE" and influence[1]["role"] == "UNKNOWN"
    assert tree[0][1] == "根阻塞候选" and tree[1][1] != "Blocked"
    assert "根阻塞候选：58" in cli and payload["incident"]["impact"]["root_blockers"] == 0


@pytest.mark.parametrize("ordinary,prepared", [(False,1),(True,1),(False,3)])
def test_pg_prepared_observations_are_separate_from_confirmed_count(ordinary, prepared):
    rows = [pg_edge(0, order=i+1) for i in range(prepared)] + ([pg_edge()] if ordinary else [])
    result = postgres(PG,(ps("active_sessions",[pg_session(8),pg_session(9)]),ps("blocking",rows)),
                      PostgreSQLSettings(),"160015")
    payload, _, html, cli = channels(result)
    details = payload["report"]["details"]
    expected = {"native_observation_count":len(rows),"confirmed_session_blocked_count":int(ordinary),
                "prepared_transaction_blocking_count":prepared,"unverified_blocking_count":0}
    assert details["shared_blocking_graph"]["blocking_counts"] == expected
    assert payload["incident"]["blocking_counts"] == expected
    assert details["concurrency"]["blocked_sessions"] == int(ordinary)
    assert "0" not in details["shared_blocking_graph"]["nodes"]
    assert ("BLOCKING" in [row["title"] for row in payload["report"]["findings"]]) is ordinary
    for token in (f"原生阻塞观察 {len(rows)}",f"已确认受阻会话 {int(ordinary)}",f"预备事务阻塞提示 {prepared}","未核验阻塞观察 0"):
        assert token in html and token in cli



def test_mysql_active_root_uses_only_its_matched_request_sql_as_fallback():
    active = {**mysql_session(1), "sql_text": None}
    stale = {**mysql_session(1), "thread_id": 999, "sql_text": "SELECT 999", "duration_ms": 12000}
    valid = {**mysql_session(1), "sql_text": "SELECT 101", "duration_ms": 4000}
    result = mysql(MY, (ms("active_sessions", [active, mysql_session(3)]),
                        ms("blocking", [mysql_edge(1, "fixture")]), ms("active_requests", [stale, valid]),
                        ms("transactions", [])), MySQLSettings(), "8.4.11")
    payload, sections, _, cli = channels(result)
    details = payload["report"]["details"]
    assert details["roots"][0]["current_sql"] == "SELECT 101"
    assert dict(sections["wb-root-blocker-001"].fields)["当前 SQL"] == "SELECT 101"
    root_candidates = [row for row in details["priority_candidates"] if row["category"] == "ROOT_BLOCKER"]
    assert root_candidates and root_candidates[0]["performance_schema_thread_id"] == 101
    assert [row["request_session_identity"] for row in details["active_requests"]] == ["IDENTITY_CONFLICT", "MATCHED"]
    assert "IDENTITY_CONFLICT" in cli

