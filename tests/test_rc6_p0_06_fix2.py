"""Display fixes from the tenth P0-06 review. No database connection."""
from test_mysql import INSTANCE as MY
from test_mysql import result as mysql_result
from test_mysql import session as mysql_session
from test_oracle import _oracle_chain_results, fixture
from test_postgresql import INSTANCE as PG
from test_rc6_mysql_blocking import edge as mysql_edge
from test_rc6_postgresql_blocking import edge as pg_edge
from test_rc6_postgresql_blocking import pg_session
from test_rc6_postgresql_blocking import result as pg_result
from test_slow import edge as sql_edge
from test_slow import report as sql_report

from dba.incident import build_incident_summary
from dba.mysql_slow import build_slow_report as mysql_report
from dba.oracle_slow import build_slow_report as oracle_report
from dba.postgresql_slow import build_slow_report as pg_report
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.settings import MySQLSettings, OracleSettings, PostgreSQLSettings

LONG_SQL = "SELECT\n" + "\n".join(f"  {index} AS line_{index}," for index in range(12)) + "\n  99 AS tail_marker"


def page(report) -> str:
    return HtmlReportRenderer().render(build_report_model(report, build_incident_summary(report)))


def sqlserver(version: str | None = None):
    report = sql_report([
        sql_edge(56, 58, request_id=1, status="suspended", elapsed_ms=25000,
                 start_time="2026-11-28T12:00:00", wait_type="LCK_M_X",
                 wait_resource="KEY: 5:72057594043105280 (abc)", sql_text="SELECT waiting"),
    ], [
        {"session_id": 56, "login_time": "2026-11-28T12:00:00", "login_name": "waiter"},
        {"session_id": 58, "login_time": "2026-11-28T11:45:00", "login_name": "holder", "status": "sleeping"},
    ])
    if version is not None:
        report.details["version"] = version
    return report


def test_missing_sqlserver_version_is_hidden_without_changing_the_instance():
    html = page(sqlserver())
    assert "版本未知" not in html and '<span class="detail-label">版本</span>' not in html
    assert "SQL Server" in html and "Test" in html and "test.invalid:1433" in html
    assert "不可用" not in html.split('aria-label="当前诊断目标实例">', 1)[1].split("</div>", 1)[0]


def test_failed_sqlserver_version_stays_hidden_and_json_keeps_the_raw_value():
    report = sqlserver("unavailable")
    original = report.details["version"]
    html = page(report)
    assert report.details["version"] == original == "unavailable"
    assert "版本未知" not in html and '<span class="detail-label">版本</span>' not in html


def test_collected_sqlserver_version_stays_visible():
    html = page(sqlserver("16.0.4305.5"))
    assert "SQL Server 16.0.4305.5" in html
    assert '<span class="detail-label">版本</span><strong>16.0.4305.5</strong>' not in html


def test_other_engines_keep_a_collected_version():
    mysql = page(mysql_report(MY, (
        mysql_result("active_sessions", [mysql_session(1, "Sleep")]),
        mysql_result("blocking", []), mysql_result("active_requests", []), mysql_result("transactions", []),
    ), MySQLSettings(), "8.4.11"))
    postgres = page(pg_report(PG, (
        pg_result("active_sessions", [pg_session(7)]), pg_result("blocking", []), pg_result("long_running", []),
    ), PostgreSQLSettings(), "160015"))
    instance, *_ = fixture()
    oracle = page(oracle_report(instance, _oracle_chain_results(), OracleSettings(), "23.0"))
    assert "MySQL 8.4.11" in mysql and "160015" in postgres and "Oracle 23.0" in oracle
    assert all("版本未知" not in item for item in (mysql, postgres, oracle))


def test_missing_request_id_is_omitted_for_every_engine():
    mysql = page(mysql_report(MY, (
        mysql_result("active_sessions", [mysql_session(1, "Sleep"), mysql_session(3)]),
        mysql_result("blocking", [mysql_edge(1, "fixture")]),
        mysql_result("active_requests", [{**mysql_session(1), "sql_text": "SELECT 1", "duration_ms": 5}]),
        mysql_result("transactions", []),
    ), MySQLSettings(), "8.4.11"))
    postgres = page(pg_report(PG, (
        pg_result("active_sessions", [pg_session(7)]),
        pg_result("blocking", [pg_edge()]), pg_result("long_running", []),
    ), PostgreSQLSettings(), "160015"))
    instance, *_ = fixture()
    oracle = page(oracle_report(instance, _oracle_chain_results(), OracleSettings(), "23.0"))
    sql = page(sqlserver())
    assert "请求 未知" not in mysql and "会话 1 · 历史 SQL" in mysql
    assert "请求 未知" not in postgres and "会话 7 · 当前执行语句" in postgres
    assert "请求 未知" not in oracle and "会话 1:58:38001 · SQL 文本" in oracle
    assert "会话 56 / 请求 1" in sql and "请求 未知" not in sql


def test_sqlserver_key_is_not_repeated_beside_the_lock_board():
    html = page(sqlserver())
    board = html.split('id="wb-lock-board"', 1)[1].split("</section>", 1)[0]
    card = html.split('id="wb-root-blocker-001"', 1)[1].split("</details>", 1)[0]
    assert "KEY: 5:72057594043105280 (abc)" in board
    assert "锁等待资源（原始值）" not in card
    assert "KEY: 5:72057594043105280 (abc)" not in card
    assert "本次未采集锁 DMV" in card
    assert "AdventureWorks" not in board


def test_distinct_lock_resources_stay_on_the_board_without_a_guessed_table():
    sessions = [{"session_id": 56, "login_time": "2026-11-28T12:00:00", "login_name": "waiter"},
                {"session_id": 58, "login_time": "2026-11-28T11:45:00", "login_name": "holder", "status": "sleeping"}]
    waits = [
        sql_edge(56, 58, request_id=1, status="suspended", elapsed_ms=1, start_time="2026-11-28T12:00:00",
                 wait_type="LCK_M_X", wait_resource="KEY: 5:1 (a)", sql_text="SELECT key"),
        sql_edge(57, 58, request_id=1, status="suspended", elapsed_ms=1, start_time="2026-11-28T12:00:00",
                 wait_type="LCK_M_S", wait_resource="PAGE: 5:1:104", sql_text="SELECT page"),
        sql_edge(59, 58, request_id=1, status="suspended", elapsed_ms=1, start_time="2026-11-28T12:00:00",
                 wait_type="LCK_M_U", wait_resource="RID: 5:1:104:7", sql_text="SELECT rid"),
        sql_edge(60, 58, request_id=1, status="suspended", elapsed_ms=1, start_time="2026-11-28T12:00:00",
                 wait_type="LCK_M_SCH_S", wait_resource="OBJECT: 5:123:0", sql_text="SELECT object"),
    ]
    sessions.extend({"session_id": sid, "login_time": "2026-11-28T12:00:00", "login_name": "waiter"}
                    for sid in (57, 59, 60))
    html = page(sql_report(waits, sessions))
    board = html.split('id="wb-lock-board"', 1)[1].split("</section>", 1)[0]
    for resource in ("KEY: 5:1 (a)", "PAGE: 5:1:104", "RID: 5:1:104:7", "OBJECT: 5:123:0"):
        assert resource in board
    assert "fixture_table" not in board


def test_long_sql_can_expand_and_its_copy_button_keeps_the_full_text():
    report = mysql_report(MY, (
        mysql_result("active_sessions", [mysql_session(1)]),
        mysql_result("blocking", []),
        mysql_result("active_requests", [{**mysql_session(1), "sql_text": LONG_SQL, "duration_ms": 5}]),
        mysql_result("transactions", []),
    ), MySQLSettings(), "8.4.11")
    html = page(report)
    assert "data-sql-expand" in html and "sql-preview" in html
    assert "tail_marker" in html
    copied = [part.split('"', 1)[0] for part in html.split('data-copy="')[1:]]
    assert any("tail_marker" in part and "line_0" in part for part in copied)
    short = page(mysql_report(MY, (
        mysql_result("active_sessions", [mysql_session(1)]),
        mysql_result("blocking", []),
        mysql_result("active_requests", [{**mysql_session(1), "sql_text": "SELECT 1", "duration_ms": 5}]),
        mysql_result("transactions", []),
    ), MySQLSettings(), "8.4.11"))
    assert 'sql-preview"><code>SELECT 1</code>' not in short and "SELECT 1" in short
