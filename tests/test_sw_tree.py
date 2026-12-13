"""Offline coverage for graph rendering and native PostgreSQL lock relationships."""

import re
import tracemalloc
from collections import Counter
from dataclasses import replace

import pytest
from test_rc6_postgresql_blocking import INSTANCE, WAIT, edge, lock, pg_session, result

from dba.incident import build_incident_summary
from dba.postgresql_slow import build_slow_report
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.reporting.html_renderer import _shared_blocking_tree
from dba.reporting.model import HumanReportPolicy
from dba.reporting.presenters import render_bounded
from dba.reporting.workbench import _shared_tree
from dba.settings import PostgreSQLSettings


def tree(pairs, roots, *, truncated=False):
    children, parents = {}, {}
    for parent, child in pairs:
        children.setdefault(parent, []).append(child)
        parents.setdefault(child, []).append(parent)
    graph = {"roots": roots, "children": children, "parents": parents,
             "truncated": truncated, "completeness": "PARTIAL" if truncated else "COMPLETE",
             "impact": [{"node": sid, "root_status": "OBSERVED_ROOT"} for sid in roots]}
    section = _shared_tree({"shared_blocking_graph": graph})
    assert section is not None
    return section


def check_edges(html, pairs):
    nodes = {node for pair in pairs for node in pair}
    assert Counter(re.findall(r'id="shared-node-([^"]+)"', html)) == Counter(nodes)
    edges = re.findall(r'data-blocking-parent="([^"]+)" data-blocking-child="([^"]+)"', html)
    assert Counter(edges) == Counter(set(pairs))
    assert f'已观测阻塞关系（{len(set(pairs))} 条）' in html
    assert 'id="blockingEdgeList"' in html
    assert html.count("<details") == html.count("</details>")


@pytest.mark.parametrize("size", [125, 250, 500])
def test_chain_has_linear_render_budget(size):
    pairs = [(str(i), str(i + 1)) for i in range(1, size)]
    section = tree(pairs, ["1"])
    labels = {str(i): str(i) for i in range(1, size + 1)}
    details = set(labels)
    tracemalloc.start()
    try:
        html = _shared_blocking_tree(section, labels, details)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    check_edges(html, pairs)
    assert html.count('data-open-session=') == size
    assert peak < 16 * len(html.encode("utf-8"))


def test_parallel_edges_multiple_roots_cycle_truncation_and_references():
    pairs = [("7", "9"), ("7", "9"), ("8", "9"), ("8", "10"), ("8", "11"),
             ("8", "12"), ("13", "14"), ("14", "13")]
    section = tree(pairs, ["7", "8"], truncated=True)
    html = _shared_blocking_tree(section, {}, {"7", "8"})
    check_edges(html, pairs)
    assert html.count('href="#shared-node-9"') == html.count('href="#shared-node-13"') == 1
    assert "另有 1 个关系" in html and "未定位到根会话" in html
    assert "采样已截断" in html and html.count("根阻塞候选") == 2
    assert 'data-open-session="9"' not in html


def test_postgresql_lock_board_preserves_hard_and_soft_without_fabricating_held_mode():
    target = {"locktype": "relation", "database": 25, "relation": 111, "object_name": "fixture"}
    locks = [lock(9, **target, mode="AccessShareLock", granted=False, waitstart=WAIT),
             lock(8, **target, mode="AccessExclusiveLock", granted=True),
             lock(7, **target, mode="AccessExclusiveLock", granted=False,
                  waitstart="2026-11-27T12:00:02+00:00")]
    samples = (result("active_sessions", [pg_session(pid) for pid in (7, 8, 9)]),
               result("transactions", []), result("blocking", [edge(), edge(7, 2)]),
               result("blocking_locks", locks), result("long_running", []))
    report = build_slow_report(INSTANCE, samples, PostgreSQLSettings(), "160015")
    assert [row["relation_type"] for row in report.details["pg_blocking_evidence"]["edges"]] == ["HARD", "SOFT"]
    model = build_report_model(report, build_incident_summary(report))
    board = next(section.tables[0] for section in model.sections if section.section_id == "wb-lock-board")
    rows = {row[0]: dict(zip(board.headers, row, strict=True)) for row in board.rows}
    assert rows["8"]["持有锁模式"] == "AccessExclusiveLock"
    assert rows["7"]["持有锁模式"] == "未核验"
    html = HtmlReportRenderer().render(model)
    panel = html.split('id="wb-lock-board"', 1)[1].split("</section>", 1)[0]
    assert "硬阻塞（HARD · 已授予冲突锁）" in panel
    assert "软阻塞（SOFT · 等待队列前序）" in panel
    assert 'id="wb-pg-blocking-edges"' in html
    check_edges(html, [("7", "9"), ("8", "9")])


def test_soft_budget_does_not_turn_a_truncated_child_list_into_false_ids():
    pairs = [("7", str(n)) for n in range(1000, 1125)]
    samples = (result("active_sessions", [pg_session(7)]), result("transactions", []),
               result("blocking", []), result("blocking_locks", []), result("long_running", []))
    report = build_slow_report(INSTANCE, samples, PostgreSQLSettings(), "160015")
    model = build_report_model(report, build_incident_summary(report))
    model = replace(model, sections=(*model.sections, tree(pairs, ["7"])))
    policy = HumanReportPolicy(soft_report_bytes=1024, max_sql_chars=512)
    html = render_bounded(model, HtmlReportRenderer().render, policy)
    check_edges(html, pairs)
    assert len(html.encode("utf-8")) < policy.hard_report_bytes
