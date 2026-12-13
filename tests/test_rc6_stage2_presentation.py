import json
import re
from dataclasses import asdict, replace
from html import unescape
from pathlib import Path

import pytest
from test_mysql import INSTANCE as MYSQL
from test_mysql import result as mysql_result
from test_mysql import session as mysql_session
from test_oracle import _oracle_chain_results, _result, fixture
from test_postgresql import INSTANCE as POSTGRESQL
from test_postgresql import pg_sleep_session
from test_postgresql import result as pg_result
from test_postgresql import session as pg_session
from test_slow_localization import VisibleText

from dba.core import DatabaseType
from dba.incident import build_incident_summary, build_priority_candidates
from dba.mysql_slow import build_slow_report as build_mysql
from dba.oracle_slow import build_slow_report as build_oracle
from dba.postgresql_slow import build_slow_report as build_postgresql
from dba.presentation import render_emergency_triage, render_json
from dba.registry import SqlScriptRegistry
from dba.reporting import DEFAULT_HUMAN_REPORT_POLICY, HtmlReportRenderer, build_report_model
from dba.settings import MySQLSettings, OracleSettings, PostgreSQLSettings
from dba.sql_text_evidence import PLAN_REFERENCE_SKIP_REASON, record_sql_text_evidence


def outputs(report, policy=DEFAULT_HUMAN_REPORT_POLICY):
    incident = build_incident_summary(report)
    page = HtmlReportRenderer().render(build_report_model(report, incident, policy))
    terminal = render_emergency_triage(report, build_priority_candidates(report), capture_started_at="sample")
    payload = json.loads(render_json(asdict(report)))
    return payload["details"], unescape(page), terminal


@pytest.mark.parametrize("lock_type", ["TX", "TM"])
def test_oracle_blocking_banner_and_tree_keep_native_session_id(lock_type):
    instance, _, _, _ = fixture()
    samples = list(_oracle_chain_results())
    edges = [{**row, "state": "WAITING", "wait_sequence": 25, "event": f"enq: {lock_type} - contention"}
             for row in samples[3].rows]
    samples[3] = _result("blocking", edges)
    locks = [{**row, "con_id": 3, "lock_type": lock_type, "lock_id1": 79485, "lock_id2": 0,
              "held_mode": 6, "request_mode": 6, "block_flag": 1, "object_id": 79485}
             for row in edges] if lock_type == "TX" else []
    samples.append(_result("blocking_locks", locks))
    report = build_oracle(instance, tuple(samples), OracleSettings(), "23.0.0.0.0")
    data, page, terminal = outputs(report)
    assert re.search(r'<div class="blocker-banner"><button[^>]+data-open-session="1:227"[^>]*>'
                     r'根阻塞会话 1:227:37872</button>', page)
    for sid in ("1:227", "1:58", "1:46"):
        assert f'data-open-session="{sid}"' in page
    root_row = re.search(r'<tr[^>]+data-session="1:227"[^>]+data-detail-index="(\d+)"', page)
    assert root_row
    root_drawer = page.split(f'<article data-session-detail="{root_row[1]}">', 1)[1].split("</article>", 1)[0]
    assert "会话身份" in root_drawer and "1:227" in root_drawer and "根阻塞" in root_drawer
    assert {(e["blocker"], e["blocked"]) for e in data["shared_blocking_graph"]["edges"]} == {
        ("1:58", "1:46"), ("1:227", "1:58")}
    if lock_type == "TM":
        assert not data["oracle_lock_resources"]
        reason = data["oracle_lock_evidence_reason"]
        assert reason == "some observed edges have no matching native lock pair"
        assert "部分阻塞关系未关联到原生锁对。" in page
        assert "Oracle 锁明细采集：" + reason in terminal
    else:
        assert {row["lock_type"] for row in data["oracle_lock_resources"]} == {"TX"}
        assert "TX (79485, 0)" in page and "TX (79485, 0)" in terminal


@pytest.mark.parametrize(("engine", "byte_count", "expected"), [
    (DatabaseType.MYSQL, 1024, "LIMIT_REACHED"),
    (DatabaseType.POSTGRESQL, 1023, "LIMIT_REACHED"),
    (DatabaseType.POSTGRESQL, 1022, "UNKNOWN"),
])
@pytest.mark.parametrize("clipped", [False, True])
def test_active_sql_source_and_toolkit_extent_in_all_outputs(engine, byte_count, expected, clipped):
    prefix = "SELECT /* RC6_HEAD "
    source_text = prefix + "x" * (byte_count - len(prefix))
    text = source_text[:100] if clipped else source_text
    metadata = {"source_text_limit_bytes": 1024, "source_text_bytes": byte_count}
    if engine == DatabaseType.MYSQL:
        row = {**mysql_session(4), **metadata, "sql_text": text, "sql_text_truncated": int(clipped),
               "source_text_setting": "performance_schema_max_sql_text_length",
               "source_text_view": "performance_schema.events_statements_current.SQL_TEXT"}
        report = build_mysql(MYSQL, (mysql_result("active_sessions", [mysql_session(4)]),
                                    mysql_result("active_requests", [row]), mysql_result("transactions", []),
                                    mysql_result("blocking", [])), MySQLSettings(), "8.4.11",
                             statement_script="active_requests_no_waits")
    else:
        row = pg_session(4, **metadata, query=text, query_truncated=clipped, source_text_encoding="UTF8",
                         source_text_setting="track_activity_query_size", source_text_view="pg_stat_activity.query")
        report = build_postgresql(POSTGRESQL, (pg_result("active_sessions", [row]), pg_result("long_running", []),
                                              pg_result("transactions", []), pg_result("blocking", [])),
                                  PostgreSQLSettings(), "160015")
    data, page, terminal = outputs(report)
    evidence = data["active_requests"][0]["sql_text_evidence"]
    assert evidence == {
        "source": row["source_text_view"], "source_limit_setting": row["source_text_setting"],
        "source_limit_bytes": 1024, "source_text_bytes": byte_count, "source_encoding": row.get("source_text_encoding"),
        "source_status": expected, "toolkit_status": "TRUNCATED" if clipped else "NOT_TRUNCATED",
    }
    source_label = ("达到数据库源端限制，可能截断" if expected == "LIMIT_REACHED" else "数据库源端文本完整性无法确认")
    toolkit_label = "Toolkit 采集时二次裁剪" if clipped else "Toolkit 采集时未二次裁剪"
    for output in (page, terminal):
        assert source_label in output and toolkit_label in output
        assert f"源端返回 {byte_count} 字节" in output
        assert "数据库源端已截断" not in output
    if engine == DatabaseType.MYSQL:
        reason = data["wait_detail_reason"]
        assert "events_waits_current consumer is disabled" in reason
        assert reason in page and "MySQL 等待明细采集：" + reason in terminal
    else:
        assert "服务端编码 UTF8" in page and "服务端编码 UTF8" in terminal


def test_confirmed_source_truncation_is_independent_of_html_display_limit():
    text = "SELECT '" + ("x" * 200) + "RC6_TAIL'"
    row = pg_session(4, query=text, query_truncated=False, source_text_truncated=True)
    report = build_postgresql(POSTGRESQL, (pg_result("active_sessions", [row]),), PostgreSQLSettings(), "160015")
    data, page, terminal = outputs(report, replace(DEFAULT_HUMAN_REPORT_POLICY, max_sql_chars=32))
    evidence = data["active_requests"][0]["sql_text_evidence"]
    assert evidence["source_status"] == "TRUNCATED"
    assert evidence["toolkit_status"] == "NOT_TRUNCATED"
    assert data["active_requests"][0]["query"] == text
    visible = VisibleText()
    visible.feed(page)
    assert all("RC6_TAIL" not in value for value in visible.text)
    assert any("SQL 文本因人工报告长度上限而省略" in value for value in visible.text)
    assert f'data-copy="{text}"' in page
    assert all("数据库源端已截断；Toolkit 采集时未二次裁剪" in output for output in (page, terminal))


def test_mysql_processlist_has_no_performance_schema_statement_text_limit():
    row = {"source_text_view": "performance_schema.threads.PROCESSLIST_INFO",
           "source_text_bytes": 1024, "sql_text_truncated": 0}
    record_sql_text_evidence(row, "sql_text_truncated")
    assert row["sql_text_evidence"]["source_limit_bytes"] is None
    assert row["sql_text_evidence"]["source_status"] == "UNKNOWN"
    assert row["sql_text_evidence"]["toolkit_status"] == "NOT_TRUNCATED"


def test_source_lengths_are_measured_before_toolkit_text_limit():
    registry = SqlScriptRegistry(Path(__file__).resolve().parents[1] / "sql")
    for name in ("active_requests", "active_requests_no_waits"):
        mysql = registry.get(name, DatabaseType.MYSQL).text.lower()
        assert "@@global.performance_schema_max_sql_text_length as source_text_limit_bytes" in mysql
        assert "octet_length(e.sql_text) as source_text_bytes" in mysql
        assert "left(e.sql_text, 16384/*dba_text_chars*/)" in mysql
    pg = registry.get("active_sessions", DatabaseType.POSTGRESQL).text.lower()
    assert "pg_size_bytes(current_setting('track_activity_query_size')) as source_text_limit_bytes" in pg
    assert "current_setting('server_encoding') as source_text_encoding" in pg
    assert "octet_length(a.query) as source_text_bytes" in pg
    assert "left(a.query, 16384/*dba_text_chars*/)" in pg


@pytest.mark.parametrize("engine", [DatabaseType.MYSQL, DatabaseType.POSTGRESQL])
@pytest.mark.parametrize(("case", "source_flag", "toolkit_flag", "source_status", "toolkit_status"), [
    ("source_truncated", True, False, "TRUNCATED", "NOT_TRUNCATED"),
    ("limit_reached", None, False, "LIMIT_REACHED", "NOT_TRUNCATED"),
    ("toolkit_truncated", False, True, "NOT_TRUNCATED", "TRUNCATED"),
    ("unknown_source", None, False, "UNKNOWN", "NOT_TRUNCATED"),
    ("unknown_toolkit", False, None, "NOT_TRUNCATED", "UNKNOWN"),
    ("complete", False, False, "NOT_TRUNCATED", "NOT_TRUNCATED"),
])
def test_plan_reference_requires_complete_sql_in_all_outputs(engine, case, source_flag, toolkit_flag,
                                                            source_status, toolkit_status):
    is_mysql = engine == DatabaseType.MYSQL
    max_payload = 1024 if is_mysql else 1023
    prefix = "SELECT 1".ljust(max_payload) if case == "limit_reached" else "SELECT 1"
    original_sql = prefix + " FROM plan_fixture"
    source_length = len(original_sql) if case == "toolkit_truncated" else len(prefix)
    raw = {"source_text_limit_bytes": 1024, "source_text_bytes": source_length,
           "source_text_truncated": source_flag,
           "source_text_setting": "performance_schema_max_sql_text_length" if is_mysql else "track_activity_query_size",
           "source_text_view": "performance_schema.events_statements_current.SQL_TEXT" if is_mysql
           else "pg_stat_activity.query"}
    if is_mysql:
        request = {**mysql_session(4), **raw, "sql_text": prefix, "sql_text_truncated": toolkit_flag}
        report = build_mysql(MYSQL, (mysql_result("active_sessions", [mysql_session(4)]),
                                    mysql_result("active_requests", [request]), mysql_result("blocking", [])),
                             MySQLSettings(), "8.4.11")
    else:
        request = pg_session(4, **raw, query=prefix, query_truncated=toolkit_flag)
        report = build_postgresql(POSTGRESQL, (pg_result("active_sessions", [request]),),
                                  PostgreSQLSettings(), "160015")
    assert "sql_text_evidence" not in request
    data, page, terminal = outputs(report)
    observed = data["active_requests"][0]
    assert observed["sql_text" if is_mysql else "query"] == prefix
    assert observed["source_text_truncated"] is source_flag
    assert observed["sql_text_evidence"]["source_status"] == source_status
    assert observed["sql_text_evidence"]["toolkit_status"] == toolkit_status
    if case == "complete":
        assert observed["plan_reference_skip_reason"] is None
        assert PLAN_REFERENCE_SKIP_REASON not in page and PLAN_REFERENCE_SKIP_REASON not in terminal
        assert ("EXPLAIN FORMAT=JSON SELECT 1;" if is_mysql else "EXPLAIN (FORMAT JSON) SELECT 1;") in page
    else:
        assert observed["plan_reference_skip_reason"] == PLAN_REFERENCE_SKIP_REASON
        assert PLAN_REFERENCE_SKIP_REASON in page and PLAN_REFERENCE_SKIP_REASON in terminal
        assert "未生成计划参考" in page and "查看采样 SQL" in page
        assert "EXPLAIN " not in page and "EXPLAIN " not in terminal


def test_postgresql_active_wait_retains_sql_evidence_in_json_html_and_cli():
    query = "SELECT pg_sleep(1)"
    row = pg_sleep_session(86, query)
    report = build_postgresql(POSTGRESQL, (pg_result("active_sessions", [row]),),
                              PostgreSQLSettings(), "160015")
    data, page, terminal = outputs(report)
    assert data["active_requests"] == []
    persisted, = data["sessions"]
    wait, = data["active_waits"]
    assert wait["pid"] == 86 and wait["request_kind"] == "ACTIVE_WAIT"
    assert wait["sql"] == persisted["query"] == query
    assert wait["sql_text_evidence"] == persisted["sql_text_evidence"] == {
        "source": "pg_stat_activity.query", "source_limit_setting": "track_activity_query_size",
        "source_limit_bytes": 1024, "source_encoding": "UTF8", "source_text_bytes": 18,
        "source_status": "UNKNOWN", "toolkit_status": "NOT_TRUNCATED",
    }
    assert wait["plan_reference_skip_reason"] == persisted["plan_reference_skip_reason"] == PLAN_REFERENCE_SKIP_REASON
    for output in (page, terminal):
        assert "数据库源端文本完整性无法确认；Toolkit 采集时未二次裁剪" in output
        assert "来源 pg_stat_activity.query；track_activity_query_size=1024 字节；源端返回 18 字节" in output
        assert PLAN_REFERENCE_SKIP_REASON in output and "EXPLAIN " not in output
    assert f"会话 86 {PLAN_REFERENCE_SKIP_REASON}" in terminal


def test_legacy_postgresql_active_wait_renders_without_inferred_completeness():
    row = pg_sleep_session(86, "SELECT pg_sleep(1)")
    report = build_postgresql(POSTGRESQL, (pg_result("active_sessions", [row]),),
                              PostgreSQLSettings(), "160015")
    for sample in [*report.details["active_waits"], *report.details["sessions"]]:
        del sample["sql_text_evidence"]
        del sample["plan_reference_skip_reason"]
    data, page, terminal = outputs(report)
    assert "sql_text_evidence" not in data["active_waits"][0]
    assert "SELECT pg_sleep(1)" in page and PLAN_REFERENCE_SKIP_REASON in page and PLAN_REFERENCE_SKIP_REASON in terminal
    assert "EXPLAIN " not in page and "数据库源端确认未截断" not in page


def _postgresql_cli_report(rows):
    return build_postgresql(POSTGRESQL, (pg_result("active_sessions", rows),), PostgreSQLSettings(), "160015")


def test_postgresql_cli_active_wait_keeps_evidence_after_five_regular_requests():
    rows = [pg_session(pid, query="SELECT 1", query_truncated=False) for pid in range(11, 16)]
    rows.append(pg_sleep_session(86, "SELECT pg_sleep(1)"))
    terminal = render_emergency_triage(_postgresql_cli_report(rows), capture_started_at="sample")
    summary, _, active_waits = terminal.partition("【主动等待语句】")

    assert re.findall(r"(?m)^会话 (\d+) SQL 文本完整性：", summary) == ["11", "12", "13", "14", "15"]
    assert "另有 1 条 SQL 文本完整性记录" not in terminal
    assert "PID 86；" in active_waits and "SQL：SELECT pg_sleep(1)" in active_waits
    assert "会话 86 SQL 文本完整性：数据库源端文本完整性无法确认" in active_waits
    assert f"会话 86 {PLAN_REFERENCE_SKIP_REASON}" in active_waits
    assert "EXPLAIN " not in terminal


def test_postgresql_cli_each_active_wait_uses_its_own_evidence_and_skip_reason_once():
    rows = [
        pg_sleep_session(86, "SELECT pg_sleep(1)".ljust(1023)),
        pg_sleep_session(87, "SELECT pg_sleep(200)", source_text_truncated=True),
        pg_sleep_session(88, "SELECT pg_sleep(3000)", source_text_truncated=False),
    ]
    report = _postgresql_cli_report(rows)
    # Historical reports could store these two incomplete samples as active waits.
    requests = report.details["active_requests"]
    assert [row["pid"] for row in requests] == [86, 87]
    report.details["active_waits"][:0] = [
        {**row, "sql": row["query"], "request_kind": "ACTIVE_WAIT"} for row in requests
    ]
    report.details["active_requests"] = []
    terminal = render_emergency_triage(report, capture_started_at="sample")
    blocks = dict(re.findall(r"(?ms)^PID (\d+)；(.*?)(?=^PID \d+；|^【|\Z)", terminal))
    expected = {
        "86": ("SELECT pg_sleep(1)", "达到数据库源端限制，可能截断", 1023, True),
        "87": ("SELECT pg_sleep(200)", "数据库源端已截断", 20, True),
        "88": ("SELECT pg_sleep(3000)", "数据库源端确认未截断", 21, False),
    }
    assert set(blocks) == set(expected)
    for pid, (sql, state, byte_count, skipped) in expected.items():
        assert f"SQL：{sql}" in blocks[pid]
        assert f"会话 {pid} SQL 文本完整性：{state}" in blocks[pid]
        assert f"源端返回 {byte_count} 字节" in blocks[pid]
        assert (PLAN_REFERENCE_SKIP_REASON in blocks[pid]) is skipped
        assert terminal.count(f"会话 {pid} SQL 文本完整性：") == 1
        assert terminal.count(f"会话 {pid} {PLAN_REFERENCE_SKIP_REASON}") == int(skipped)


def test_postgresql_cli_legacy_active_wait_shows_unknown_in_its_own_section():
    report = _postgresql_cli_report([pg_sleep_session(86, "SELECT pg_sleep(1)")])
    for row in [*report.details["sessions"], *report.details["active_waits"]]:
        del row["sql_text_evidence"]
        del row["plan_reference_skip_reason"]
    terminal = render_emergency_triage(report, capture_started_at="sample")
    active_waits = terminal.partition("【主动等待语句】")[2]

    assert "PID 86；" in active_waits and "SQL：SELECT pg_sleep(1)" in active_waits
    assert "会话 86 SQL 文本完整性：未知" in active_waits
    assert f"会话 86 {PLAN_REFERENCE_SKIP_REASON}" in active_waits
    assert "数据库源端确认未截断" not in terminal and "EXPLAIN " not in terminal


def test_postgresql_cli_regular_integrity_summary_keeps_first_five_in_input_order():
    pids = [30, 11, 44, 27, 16, 92]
    rows = [pg_session(pid, query="SELECT 1", query_truncated=False) for pid in pids]
    terminal = render_emergency_triage(_postgresql_cli_report(rows), capture_started_at="sample")

    summary = re.findall(r"(?m)^会话 (\d+) SQL 文本完整性：(.+)$", terminal)
    assert summary == [(str(pid), "数据库源端文本完整性无法确认；Toolkit 采集时未二次裁剪") for pid in pids[:5]]
    assert terminal.count(PLAN_REFERENCE_SKIP_REASON) == 5
    assert terminal.count("另有 1 条 SQL 文本完整性记录，详见报告。") == 1
    assert "【主动等待语句】" not in terminal


def _postgresql_sleep_report(row, version="160015", blocking=False):
    sessions = [row, pg_session(87, "idle")] if blocking else [row]
    edges = [{"blocked_pid": 86, "blocker_pid": 87}] if blocking else []
    results = (pg_result("active_sessions", sessions), pg_result("long_running", [row]),
               pg_result("transactions", []), pg_result("blocking", edges))
    return build_postgresql(POSTGRESQL, results, PostgreSQLSettings(long_running_seconds=60), version)


def _assert_postgresql_pg_sleep_outputs(report, active_wait, blocking=False):
    data, page, terminal = outputs(report)
    expected_requests = [] if active_wait else [86]
    assert [row["pid"] for row in data["active_waits"]] == ([86] if active_wait else [])
    for key in ("active_requests", "top_queries", "long_running"):
        assert [row["pid"] for row in data[key]] == expected_requests
    assert ("<dt>请求类型</dt><dd>主动等待</dd>" in page) is active_wait
    assert ("【主动等待语句】" in terminal) is active_wait
    assert ("PID 86；" in terminal) is active_wait
    if not active_wait:
        assert data["active_requests"][0]["query"] == data["sessions"][0]["query"]
    findings = {finding.title for finding in report.findings}
    has_wait_event = bool(data["sessions"][0]["wait_event_type"])
    assert ("WAITING_SQL" in findings) is (has_wait_event and not active_wait)
    assert ("LONG_RUNNING_SQL" in findings) is not active_wait
    assert ("BLOCKING" in findings) is blocking
    return data


@pytest.mark.parametrize(("query", "overrides", "version", "active_wait"), [
    pytest.param("SELECT pg_sleep(1)", {}, "160015", True, id="18-bytes"),
    pytest.param("SELECT pg_sleep(1)".ljust(1019), {}, "160015", True, id="1019-bytes"),
    pytest.param("SELECT pg_sleep(1)".ljust(1020), {}, "160015", False, id="1020-bytes"),
    pytest.param("SELECT pg_sleep(1)".ljust(1021), {}, "160015", False, id="1021-bytes"),
    pytest.param("SELECT pg_sleep(1)".ljust(1022), {}, "160015", False, id="1022-bytes"),
    pytest.param("SELECT pg_sleep(1)".ljust(1023), {}, "160015", False, id="1023-bytes"),
    pytest.param("SELECT pg_sleep(1)", {"source_text_truncated": True}, "160015", False, id="source-clipped"),
    pytest.param("SELECT pg_sleep(1)", {"query_truncated": True, "source_text_bytes": 1019},
                 "160015", False, id="toolkit-clipped"),
    pytest.param("SELECT pg_sleep(1)", {"query_truncated": None, "source_text_bytes": None},
                 "160015", False, id="both-unknown"),
    pytest.param("SELECT pg_sleep(1)", {"source_text_encoding": "LATIN1"}, "160015", False, id="non-utf8"),
    pytest.param("SELECT pg_sleep(1)", {"source_same_database": False, "datname": "another_db"},
                 "160015", False, id="cross-db"),
    pytest.param("SELECT pg_sleep(1)", {"source_same_database": None}, "160015", False, id="unproven-db"),
    pytest.param("SELECT pg_sleep(1)", {"datname": None}, "160015", False, id="missing-datname"),
    pytest.param("SELECT pg_sleep(1)", {"source_text_setting": None}, "160015", False, id="unknown-setting"),
    pytest.param("SELECT pg_sleep(1)", {"source_text_view": None}, "160015", False, id="unknown-source"),
    pytest.param("SELECT pg_sleep(1)", {}, "160014", False, id="different-version"),
    pytest.param("SELECT pg_sleep(1)", {}, "", False, id="unknown-version"),
    pytest.param("SELECT pg_sleep(1)", {"source_text_bytes": 17}, "160015", False, id="byte-count-mismatch"),
    pytest.param("SELECT pg_sleep(1)", {"source_text_bytes": 1024}, "160015", False, id="above-native-limit"),
    pytest.param("SELECT pg_sleep(1)", {"source_text_limit_bytes": 90}, "160015", False, id="invalid-limit"),
    pytest.param("SELECT pg_sleep(1)", {"query_truncated": 0}, "160015", False, id="non-boolean-toolkit-flag"),
    pytest.param("SELECT pg_sleep(1) FROM generate_series(1,1)", {},
                 "160015", False, id="complete-with-from"),
    pytest.param("SELECT 1", {"wait_event": None, "wait_event_type": None}, "160015", False, id="regular-sql"),
    pytest.param("SELECT pg_sleep(1); -- comment", {}, "160015", False, id="comment"),
])
def test_postgresql_pg_sleep_requires_proven_complete_sample(query, overrides, version, active_wait):
    row = pg_sleep_session(86, query, **overrides)
    data = _assert_postgresql_pg_sleep_outputs(_postgresql_sleep_report(row, version), active_wait)
    assert data["sessions"][0]["query"] == query
    if active_wait:
        assert data["active_waits"][0]["sql_text_evidence"] == data["sessions"][0]["sql_text_evidence"]
        assert data["active_waits"][0]["plan_reference_skip_reason"] == PLAN_REFERENCE_SKIP_REASON


@pytest.mark.parametrize("alias", ["x", "é", "数", "𐐀"], ids=["ascii", "utf8-2", "utf8-3", "utf8-4"])
def test_postgresql_pg_sleep_truncated_prefix_never_bypasses_from(alias):
    alias_bytes = len(alias.encode("utf-8"))
    prefix_bytes = 1024 - alias_bytes
    original = "SELECT pg_sleep(1)".ljust(prefix_bytes) + f"{alias} FROM generate_series(1,1)"
    raw = original.encode("utf-8")
    clipped = raw[:1023].decode("utf-8", errors="ignore")
    assert len(raw) > 1023 and " FROM " in original and " FROM " not in clipped
    assert len(clipped.encode("utf-8")) == prefix_bytes
    full = _postgresql_sleep_report(pg_sleep_session(86, original, source_text_limit_bytes=2048))
    sampled = _postgresql_sleep_report(pg_sleep_session(86, clipped))
    full_data = _assert_postgresql_pg_sleep_outputs(full, False)
    clipped_data = _assert_postgresql_pg_sleep_outputs(sampled, False)
    assert full_data["active_requests"][0]["query"] == original
    request = clipped_data["active_requests"][0]
    assert request["query"] == clipped
    assert request["sql_text_evidence"]["source_status"] == ("LIMIT_REACHED" if alias_bytes == 1 else "UNKNOWN")
    assert request["plan_reference_skip_reason"] == PLAN_REFERENCE_SKIP_REASON


def test_postgresql_pg_sleep_with_native_blocker_remains_in_blocking_diagnosis():
    report = _postgresql_sleep_report(pg_sleep_session(86, "SELECT pg_sleep(1)"), blocking=True)
    data = _assert_postgresql_pg_sleep_outputs(report, False, blocking=True)
    assert data["concurrency"]["blocked_sessions"] == 1
    assert [(edge["blocker"], edge["blocked"]) for edge in data["shared_blocking_graph"]["edges"]] == [("87", "86")]
