"""Offline checks for row budgets, request binding and measured concurrency."""

import re
from copy import deepcopy
from html import unescape

from test_slow import edge, report
from test_slow_workbench_production import production_shape_report

from dba.incident import build_incident_summary
from dba.reporting import HtmlReportRenderer, build_report_model, render_bounded
from dba.reporting.model import HumanReportPolicy


def render(value, limit):
    policy = HumanReportPolicy(max_related_sessions=limit)
    model = build_report_model(value, build_incident_summary(value), policy=policy)
    renderer = HtmlReportRenderer(companion_json="test #预算.json")
    return {s.section_id: s for s in model.sections}, render_bounded(model, renderer.render, policy)


def test_selection_precedes_limit_and_keeps_session_metrics_and_sql_bound():
    value = production_shape_report()
    requests = value.details["active_requests"]
    final = next(r for r in requests if r["sid"] == 1032)
    requests.remove(final)
    requests.append(final)
    first = requests[0]
    first.update(duration_seconds=None, duration_source=None)
    requests[1].update(duration_seconds=0, duration_source="SQL_EXEC_START")
    before = deepcopy(requests)
    sections, page = render(value, 4)
    sql = sections["wb-sql-list"].tables[0]
    assert len(sql.rows) == 4
    assert sql.rows[0][2] == "1:1032:40642"
    assert [r[5] for r in sql.rows] == ["fixture1032", "fixture219", "fixture218", "fixture217"]
    assert "0 ms" in sql.rows[0] and "NULL" in sql.rows[0]
    assert "会话累计" in page and "PGA 为采样时会话占用" in page
    for i, _, anchor in sql.cell_links:
        panel = sections[anchor[1:]]
        assert panel.code_blocks[0].content == sql.rows[i][1]
        assert f'id="{panel.section_id}"' in page
    assert "共56条，显示4条，省略52条。" in page
    assert requests == before
    sections, page = render(value, 100)
    sql = sections["wb-sql-list"]
    assert sorted(r[5] for r in sql.tables[0].rows[-2:]) == ["fixture31", "fixture35"]
    assert all(not duration for _, duration in sql.detail_fields[-2:])
    assert sql.tables[0].rows[-3][5] == "fixture32"
    assert "活动调用估计" in page


def test_session_and_drawer_limits_do_not_change_json_or_truncate_edges():
    value = production_shape_report()
    sections, page = render(value, 26)
    assert len(value.details["sessions"]) == 100
    assert len(sections["wb-sessions"].tables[0].rows) == 26
    assert len(sections["wb-session-details"].tables[0].rows) == 26
    assert len(re.findall(r' data-session="', page)) == page.count("<article data-session-detail=") == 26
    assert "共100条，显示26条，省略74条。" in page
    assert 'href="./test%20%23%E9%A2%84%E7%AE%97.json"' in page
    assert len(re.findall(r' data-blocking-parent="', page)) == 51
    assert page.count("单次有界采集") == 1


def test_sqlserver_measured_aggregate_and_request_after_limit():
    rows = [edge(50 + i, 0, request_id=0, database_id=5, database_name="fixture",
                 statement_sql_text="SELECT 41" if i < 3 else "SELECT 73", sql_handle="0x01" if i < 3 else "0x02",
                 statement_start_offset=0, statement_end_offset=-1, status="runnable", cpu_ms=7,
                 logical_reads=11, wait_type="SOS_SCHEDULER_YIELD", elapsed_ms=i * 1234) for i in range(4)]
    value = report(rows, high_concurrency_threshold=2)
    sections, page = render(value, 2)
    table = sections["diagnosis-sql-concurrency"].tables[0]
    assert table.rows[0][1:5] == ("3", "21 ms", "33 页", "3")
    assert page.count('id="diagnosis-sql-concurrency"') == 1
    assert "21 ms" in page and "33 页" in page and "4 条记录了 SOS_SCHEDULER_YIELD" in page
    for i, _, link in table.cell_links:
        sql = sections[link[1:]].code_blocks[0].content
        assert sql in unescape(table.rows[i][0])
    assert sections["current-request-001"].code_blocks[0].content == "SELECT 73"
    assert sections["wb-sql-list"].tables[0].rows[0][2] == "53 / 0"
    assert len(value.details["all_requests"]) == 4
