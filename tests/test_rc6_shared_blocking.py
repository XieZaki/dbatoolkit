"""Offline verification of the RC6-P0-05 topology and existing report entry points."""

import json
from dataclasses import asdict, replace
from datetime import datetime, timezone

import pytest
from test_oracle import _oracle_chain_results, _result, fixture
from test_rc6_mysql_blocking import build as mysql_report
from test_rc6_mysql_blocking import edge as mysql_edge
from test_rc6_postgresql_blocking import INSTANCE as PG_INSTANCE
from test_rc6_postgresql_blocking import edge as pg_edge
from test_rc6_postgresql_blocking import pg_session, result
from test_slow import edge as sqlserver_edge
from test_slow import report as sqlserver_report

from dba.blocking import NativeEdge, analyze_edges, shared_graph
from dba.incident import build_incident_summary
from dba.oracle_slow import build_slow_report as oracle_report
from dba.postgresql_slow import build_slow_report as pg_report
from dba.presentation import render_json
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.settings import OracleSettings, PostgreSQLSettings


@pytest.mark.parametrize(("pairs", "direct", "indirect", "total"), [
    ([(1, 2), (2, 3)], 1, 1, 2),
    ([(1, 2), (1, 3), (1, 4)], 3, 0, 3),
    ([(1, 2), (1, 3), (2, 4), (3, 5)], 2, 2, 4),
    ([(1, 2), (1, 3), (2, 4), (3, 4)], 2, 1, 3),
    ([(1, 2), (1, 2), (2, 3), (1, 3)], 2, 0, 2),
])
def test_shared_impact_sets(pairs, direct, indirect, total):
    topology = analyze_edges(pairs)
    assert topology.impact(1) == (direct, indirect, total)
    assert topology.roots == [1]


def test_cycle_members_exclude_downstream_and_keep_repeatable_counts():
    topology = analyze_edges([(1, 2), (2, 3), (3, 1), (3, 4), (4, 5)])
    assert topology.cycles == [[1, 2, 3]]
    assert topology.cycle_edges == [(1, 2), (2, 3), (3, 1)]
    assert topology.unresolved == [1, 2, 3, 4, 5] and topology.roots == []
    assert topology.impact(2) == (1, 3, 4)


@pytest.mark.parametrize(("mode", "status"), [
    ("complete", "COMPLETE"), ("missing", "PARTIAL"), ("truncated", "PARTIAL"),
    ("failed", "FAILED"), ("unknown", "UNKNOWN"),
])
def test_capture_evidence_completeness(mode, status):
    rows = [pg_session(7), pg_session(9)] if mode != "missing" else [pg_session(7)]
    pairs = [NativeEdge("7", "9", "fixture", {"lock_id": "one"}),
             NativeEdge("7", "9", "fixture", {"lock_id": "two"})]
    sample = replace(result("blocking", []), truncated=mode == "truncated",
                     success=mode != "failed", error_type="QueryDenied" if mode == "failed" else None)
    results = (result("active_sessions", rows),) + (() if mode == "unknown" else (sample,))
    graph = shared_graph(PG_INSTANCE, results, ((str(row["pid"]), row) for row in rows), pairs)
    assert graph["completeness"] == status
    assert graph["truncated"] == (mode == "truncated")
    assert [row["native"]["lock_id"] for row in graph["native_edges"]] == ["one", "two"]
    assert graph["edges"][0]["native_observations"] == [0, 1] and len(graph["edges"]) == 1
    assert graph["impact"][0]["total"] == 1
    assert graph["impact"][0]["root_status"] == ("OBSERVED_ROOT" if mode == "complete" else "ROOT_CANDIDATE")
    if mode == "missing":
        assert graph["unresolved_nodes"] == ["9"]
        assert graph["nodes"]["9"]["session_source"] is None and graph["nodes"]["9"]["state"] is None


def test_instance_and_capture_identity_isolation():
    rows = [pg_session(7), pg_session(9)]
    sample = (result("active_sessions", rows), result("blocking", []))
    observations = [NativeEdge("7", "9", "fixture", {})]

    def capture(asset):
        own_samples = tuple(replace(item, database_id=asset.id) for item in sample)
        return shared_graph(asset, own_samples, ((str(row["pid"]), row) for row in rows), observations)

    a, b, c = capture(PG_INSTANCE), capture(PG_INSTANCE), capture(replace(PG_INSTANCE, id="another-instance"))
    assert len({g["nodes"]["7"]["id"] for g in (a, b, c)}) == 3
    assert a["instance_id"] == b["instance_id"] != c["instance_id"]
    assert all(g["nodes"]["7"]["identity"]["datid"] == 25 for g in (a, b, c))


def test_pg_keeps_paused_and_duplicate_native_rows_and_avoids_prepared_root():
    sessions = result("active_sessions", [pg_session(7), pg_session(9)])
    edges = [pg_edge(7, 1), pg_edge(7, 2), {**pg_edge(0, 1), "blocked_pid": 7}]
    graph = pg_report(PG_INSTANCE, (sessions, result("blocking", edges)),
                      PostgreSQLSettings(), "160015").details["shared_blocking_graph"]
    assert graph["parents"] == {"9": ["7"]} and graph["roots"] == []
    assert [row["native"]["native_order"] for row in graph["native_edges"]] == [1, 2, 1]
    assert graph["native_edges"][-1]["status"] == "PREPARED_TRANSACTION"
    assert graph["unresolved_attribution"] == ["7"]


def test_sqlserver_special_owner_and_reused_session_not_associated():
    stamp = datetime(2026, 11, 28, 10, tzinfo=timezone.utc)
    report = sqlserver_report([sqlserver_edge(6, -2), sqlserver_edge(9, 8, start_time="2026-11-28T09:00:00+00:00")],
                              [{"session_id": s, "login_time": stamp} for s in (6, 8, 9)])
    graph = report.details["shared_blocking_graph"]
    assert graph["children"] == {} and "-2" not in graph["nodes"]
    assert graph["native_edges"][0]["native"]["blocking_session_id"] == -2
    assert {row["status"] for row in graph["native_edges"]} == {"SPECIAL_BLOCKER", "IDENTITY_CONFLICT"}
    assert graph["nodes"]["9"]["identity_status"] == "CONFLICT"
    assert not any(finding.reference_commands for finding in report.findings)


def test_oracle_keeps_all_direct_parents_and_never_promotes_final_blocker():
    instance, _, _, _ = fixture()
    results = list(_oracle_chain_results())
    direct = [dict(row) for row in results[3].rows]
    direct[0].update(final_blocking_session=998, final_blocking_instance=9)
    direct.append({**direct[0], "blocker_inst_id": 2, "blocker_sid": 227})
    results[3] = _result("blocking", direct)
    report = oracle_report(instance, tuple(results), OracleSettings(), "23.0")
    shared = report.details["shared_blocking_graph"]
    assert shared["parents"]["1:58"] == ["1:227", "2:227"]
    assert shared["nodes"]["1:227"]["id"] != shared["nodes"]["2:227"]["id"]
    assert "9:998" not in shared["nodes"]
    assert shared["native_edges"][0]["native"]["final_blocking_session"] == 998
    victim = next(row for row in report.details["blocked_victims"] if row["session_key"] == "1:58")
    assert victim["direct_blocker_id"] is None and victim["root_blocker_id"] is None


@pytest.mark.parametrize("engine", ["sqlserver", "mysql", "postgresql", "oracle"])
def test_four_engine_reports_use_same_json_and_html_impact(engine):
    if engine == "sqlserver":
        report = sqlserver_report([sqlserver_edge(9, 8), sqlserver_edge(7, 9)],
                                  [{"session_id": s, "login_time": "2026-11-28T10:00:00"}
                                   for s in (7, 8, 9)])
        expected = 2
    elif engine == "mysql":
        report, expected = mysql_report([mysql_edge(1, "a"), mysql_edge(1, "b")]), 1
    elif engine == "postgresql":
        report = pg_report(PG_INSTANCE, (
            result("active_sessions", [pg_session(8), pg_session(9)]),
            result("blocking", [pg_edge(), pg_edge(order=2)]),
        ), PostgreSQLSettings(), "160015")
        expected = 1
    else:
        instance, _, _, _ = fixture()
        report, expected = oracle_report(instance, _oracle_chain_results(), OracleSettings(), "23.0"), 2
    payload = json.loads(render_json(asdict(report)))["details"]["shared_blocking_graph"]
    root = next(row for row in payload["impact"] if row["root_status"])
    assert root["total"] == expected
    model = build_report_model(report, build_incident_summary(report))
    card = next(section for section in model.sections if section.section_id == "wb-root-blocker-001")
    assert dict(card.fields)["影响会话数"] == str(expected)
    html = HtmlReportRenderer().render(model)
    assert f'data-impact-total="{expected}"' in html
    assert f"总影响 {expected}" in html
