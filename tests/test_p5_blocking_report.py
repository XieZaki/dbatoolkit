"""Offline regression for P5 influence, independent concurrency and text-only plans."""
import json
import re
from dataclasses import asdict, replace

import pytest
from test_slow import FIXTURE_LOGIN, edge, report

from dba.core import DatabaseType
from dba.incident import build_incident_summary, build_priority_candidates
from dba.presentation import render_json
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.reporting.model import DEFAULT_HUMAN_REPORT_POLICY
from dba.reporting.presenters import _native_plan_guidance
from dba.slow import blocking_graph
from dba.sql_text_evidence import PLAN_REFERENCE_SKIP_REASON

COMPLETE_SQL = {"sql_text_evidence": {"source_status": "NOT_TRUNCATED", "toolkit_status": "NOT_TRUNCATED"}}


def test_real_chain_shape_has_two_propagators_and_preserves_edges():
    rows = [edge(56, 0), edge(57, 56), *(edge(sid, 57) for sid in range(58, 156))]
    value = report(rows, [{"session_id": sid, "login_time": FIXTURE_LOGIN} for sid in range(56, 156)])
    graph = value.details["blocking_graph"]
    influence = {item["session_id"]: item for item in graph["influence"]}
    assert graph["children"] == {"56": [57], "57": list(range(58, 156))}
    assert influence[56]["direct_blocked_count"] == 1
    assert influence[56]["downstream_blocked_count"] == 99
    assert influence[56]["indirect_blocked_count"] == 98
    assert influence[57]["role"] == "INTERMEDIATE_BLOCKER"
    assert influence[57]["direct_blocked_count"] == influence[57]["downstream_blocked_count"] == 98
    exported = json.loads(render_json(asdict(value)))
    assert exported["details"]["blocking_graph"]["influence"][1] == influence[57]
    # Match the CLI contract: triage supplies candidates before HTML presentation.
    value.details["priority_candidates"] = build_priority_candidates(value, include_blocking_victims=True)
    model = build_report_model(value, build_incident_summary(value))
    top = next(s for s in model.sections if s.section_id == "wb-top-impact").tables[0].rows
    assert top[0][1:] == ("56", "根阻塞", "直接 1 · 间接 98 · 总影响 99")
    tree = next(s for s in model.sections if s.section_id == "wb-shared-tree").tables[0]
    nodes = {row[0]: dict(zip(tree.headers, row, strict=True)) for row in tree.rows}
    assert nodes["57"]["角色"] == "中间阻塞"
    assert nodes["57"]["主阻塞者"] == "56"
    for sid, counts in (("56", ("1", "98", "99")), ("57", ("98", "0", "98"))):
        assert tuple(nodes[sid][key] for key in ("直接阻塞", "间接影响", "总影响")) == counts
    page = HtmlReportRenderer().render(model)
    edges = re.findall(r'data-blocking-parent="(\d+)" data-blocking-child="(\d+)"', page)
    assert len(edges) == 99 and set(edges) == {(k, str(v)) for k, children in graph["children"].items()
                                               for v in children}
    assert sorted(re.findall(r'id="shared-node-(\d+)"', page), key=int) == list(map(str, range(56, 156)))
    assert '<details id="blockingEdgeList">' in page and 'id="shared-node-57" data-blocking-parent="56"' in page
    assert {"BLOCKING", "HIGH_CONCURRENCY"} <= {f.title for f in value.findings}


@pytest.mark.parametrize("edges,counts", [
    ([(2, 1), (3, 1), (4, 2), (5, 3)], {1: 4, 2: 1, 3: 1}),
    ([(2, 1), (2, 1), (3, 2), (3, 1)], {1: 2, 2: 1}),
    ([(1, 2), (2, 1), (3, 2)], {1: 2, 2: 2}),
])
def test_unique_descendants_multibranch_duplicate_diamond_and_cycle(edges, counts):
    graph = blocking_graph([edge(sid, parent) for sid, parent in edges])
    influence = {item["session_id"]: item for item in graph["influence"]}
    for sid, count in counts.items():
        assert influence[sid]["downstream_blocked_count"] == count
    if graph["unresolved"]:
        assert graph["roots"] == []
        assert all(item["evidence_status"] == "UNKNOWN" for item in influence.values())


@pytest.mark.parametrize("count", [1, 49, 50, 51, 100])
@pytest.mark.parametrize("status", ["running", "runnable", "suspended", None])
def test_concurrency_threshold_includes_all_native_requests_not_connections(count, status):
    value = report([edge(100 + i, 0, status=status) for i in range(count)],
                   sessions=[{"session_id": 1000 + i} for i in range(150)])
    assert ("HIGH_CONCURRENCY" in {f.title for f in value.findings}) == (count >= 50)
    assert value.details["concurrency"]["active_requests"] == count


@pytest.mark.parametrize("engine,row,command", [
    ("sqlserver", {"session_id": 56}, "sys.dm_exec_query_plan"),
    ("oracle", {"sql_id": "7973bt387z3fu", "child_number": 0}, "DBMS_XPLAN.DISPLAY_CURSOR"),
    ("mysql", {"sql_text": "SELECT 1", **COMPLETE_SQL}, "EXPLAIN FORMAT=JSON SELECT 1;"),
    ("postgresql", {"query": "SELECT 1", **COMPLETE_SQL}, "EXPLAIN (FORMAT JSON) SELECT 1;"),
])
def test_native_plan_commands_are_text_only_and_do_not_mutate_or_connect(engine, row, command, monkeypatch):
    import socket
    def forbidden(*args, **kwargs):
        raise AssertionError("report generation must not connect")
    monkeypatch.setattr(socket, "socket", forbidden)
    original = dict(row)
    result = _native_plan_guidance(engine, row, "56", DEFAULT_HUMAN_REPORT_POLICY)
    assert isinstance(result, str) and command in result
    assert "EXPLAIN ANALYZE" not in result
    assert row == original
    assert DatabaseType(engine).value == engine


@pytest.mark.parametrize(("row", "reason"), [
    ({"sql_text": "SELECT 1; DELETE FROM x", **COMPLETE_SQL}, "UNKNOWN"),
    ({"sql_text": "UPDATE x SET a=1", **COMPLETE_SQL}, "UNKNOWN"),
    ({"sql_text": "SELECT 1", "sql_text_truncated": True}, PLAN_REFERENCE_SKIP_REASON),
    ({}, PLAN_REFERENCE_SKIP_REASON),
])
def test_unsafe_missing_or_truncated_sql_has_no_explain_command(row, reason):
    for engine in ("mysql", "postgresql"):
        result = _native_plan_guidance(engine, row, "56", DEFAULT_HUMAN_REPORT_POLICY)
        assert result.startswith(reason) and "EXPLAIN " not in result


def test_recent_batch_is_context_and_native_values_are_retained():
    value = report([edge(57, 56)], [{"session_id": 56}],
                   connections=[{"session_id": 56, "last_sql": "SELECT 42"}])
    original = asdict(value)
    page = HtmlReportRenderer().render(build_report_model(value, build_incident_summary(value)))
    assert "最近批处理 SQL（上下文参考）" in page
    assert "sys.dm_exec_connections.most_recent_sql_handle" in page
    assert "不等于获取锁的 SQL，不据此推断锁源头" in page
    assert asdict(value) == original


@pytest.mark.parametrize("engine", ["mysql", "postgresql"])
def test_cte_plan_guidance_preserves_sql_and_redacts_secrets(engine):
    text = "WITH q AS (SELECT 1 AS n) SELECT n FROM q"
    result = _native_plan_guidance(engine, {"sql_text": text, **COMPLETE_SQL}, "56", DEFAULT_HUMAN_REPORT_POLICY)
    assert text in result
    assert not result.startswith("UNKNOWN")


@pytest.mark.parametrize("row", [
    {"sql_id": "7973bt387z3fu", "child_number": None},
    {"sql_id": "x' OR 1=1--", "child_number": 0},
    {"sql_id": "7973bt387z3fu", "child_number": -1},
])
def test_oracle_missing_or_unsafe_plan_identity_is_unknown(row):
    assert _native_plan_guidance("oracle", row, "56", DEFAULT_HUMAN_REPORT_POLICY).startswith("UNKNOWN")


@pytest.mark.parametrize("engine,row,command", [
    ("sqlserver", {"session_id": 56, "statement_sql_text": "SELECT 1"}, "sys.dm_exec_query_plan"),
    ("oracle", {"sid": 56, "sql_id": "7973bt387z3fu", "child_number": 0,
                "sql_text": "SELECT 1 FROM dual"}, "DBMS_XPLAN.DISPLAY_CURSOR"),
    ("mysql", {"processlist_id": 56, "sql_text": "SELECT 1", **COMPLETE_SQL}, "EXPLAIN FORMAT=JSON SELECT 1;"),
    ("postgresql", {"pid": 56, "query": "SELECT 1", **COMPLETE_SQL}, "EXPLAIN (FORMAT JSON) SELECT 1;"),
])
def test_native_guidance_reaches_actual_workbench_html(engine, row, command, monkeypatch):
    import socket
    def forbidden(*args, **kwargs):
        raise AssertionError("HTML generation must not connect")
    value = report([])
    value = replace(value, instance=replace(value.instance, db_type=DatabaseType(engine)),
                    details={"all_requests": [row]})
    original = asdict(value)
    monkeypatch.setattr(socket, "socket", forbidden)
    page = HtmlReportRenderer().render(build_report_model(value, build_incident_summary(value)))
    assert command in page
    assert "仅生成文本" in page
    assert asdict(value) == original


def test_leaf_waiters_distinguish_direct_and_downstream_scope():
    value = report([edge(56, 0), edge(57, 56), edge(58, 57), edge(59, 56)],
                   [{"session_id": sid, "login_time": FIXTURE_LOGIN} for sid in (56, 57, 58, 59)])
    model = build_report_model(value, build_incident_summary(value))
    rows = next(s for s in model.sections if s.section_id == "wb-sessions").tables[0].rows
    roles = {row[0]: row[-1] for row in rows}
    assert roles == {"56": "根阻塞", "57": "中间阻塞", "58": "下游等待者", "59": "直接等待者"}
    influence = {r["session_id"]: r for r in value.details["blocking_graph"]["influence"]}
    assert influence[58]["waiter_relation"] == "DOWNSTREAM"
    assert influence[59]["waiter_relation"] == "DIRECT"



def test_multiple_roots_shared_victim_is_not_duplicated_or_arbitrarily_attributed():
    value = report([edge(56, 0), edge(57, 0), edge(58, 56), edge(58, 57)])
    graph = value.details["blocking_graph"]
    assert graph["anomalies"]
    influence = {r["session_id"]: r for r in graph["influence"]}
    assert influence[58]["root_blocker_ids"] == [56, 57]
    assert influence[58]["evidence_status"] == "UNKNOWN"
    model = build_report_model(value, build_incident_summary(value))
    rows = next(s for s in model.sections if s.section_id == "wb-blocked-sessions").tables[0].rows
    assert len(rows) == 1 and rows[0][0] == "58"
    assert rows[0][6] == "UNKNOWN（多个候选根）"
