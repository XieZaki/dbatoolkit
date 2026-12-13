import json
import re
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from test_postgresql import INSTANCE, adapter, result, session

from dba.incident import build_incident_summary, build_priority_candidates, manual_action_decisions
from dba.inventory import ValidationError
from dba.postgresql_blocking import lock_evidence
from dba.postgresql_collectors import collect_blocking_locks
from dba.postgresql_slow import build_slow_report, collect_slow_phase
from dba.presentation import render_emergency_triage, render_json
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.reporting.normalizers import postgresql_client_source
from dba.settings import PostgreSQLSettings

BACKEND = "2026-11-27T12:00:00+00:00"
EDGE_AT = "2026-11-27T12:00:05+00:00"
LOCK_AT = "2026-11-27T12:00:06+00:00"
WAIT = "2026-11-27T12:00:03+00:00"


def pg_session(pid, **fields):
    return session(pid, **{"backend_start": BACKEND, "datid": 25, **fields})


def edge(blocker=8, order=1):
    return {"blocked_pid": 9, "blocker_pid": blocker, "native_order": order,
            "blocked_backend_start": BACKEND, "blocked_datid": 25, "blocker_backend_start": BACKEND,
            "blocker_datid": 25, "edge_sampled_at": EDGE_AT, "wait_event_type": "Lock", "wait_event": "transactionid"}


def lock(pid, **fields):
    return {"pid": pid, "datid": 25, "backend_start": BACKEND, "lock_sampled_at": LOCK_AT,
            **fields}


@pytest.mark.parametrize(("blocker_granted", "holder_start", "expected"), [
    (True, None, "HARD"),
    (False, "2026-11-27T12:00:02+00:00", "SOFT"),
    (False, WAIT, "UNKNOWN"),
    (False, None, "UNKNOWN"),
])
def test_conflicting_relation_lock_and_queue_classification(blocker_granted, holder_start, expected):
    target = {"locktype": "relation", "database": 25, "relation": 111, "object_schema": "public",
              "object_name": "fixture"}
    rows = [lock(9, **target, mode="AccessShareLock", granted=False, waitstart=WAIT),
            lock(8, **target, mode="AccessExclusiveLock", granted=blocker_granted, waitstart=holder_start)]
    evidence = lock_evidence([edge()], {pid: pg_session(pid) for pid in (8, 9)},
                             result("blocking_locks", rows), True, True)
    assert evidence["edges"][0]["relation_type"] == expected


@pytest.mark.parametrize(("change", "status"), [
    ("tag", "AVAILABLE"), ("identity", "AVAILABLE"), ("time", "AVAILABLE"),
    ("mode", "AVAILABLE"), ("text_visibility", "AVAILABLE"),
    ("truncated", "TRUNCATED"), ("permission", "PERMISSION_DENIED"),
])
def test_missing_conflict_evidence_keeps_native_edge_unknown(change, status):
    rows = [lock(9, locktype="tuple", database=25, relation=111, page=1, tuple=2,
                 mode="ShareLock", granted=False, waitstart=WAIT),
            lock(8, locktype="tuple", database=25, relation=111, page=1, tuple=2,
                 mode="ExclusiveLock", granted=True)]
    source = edge()
    if change == "tag":
        rows[1]["tuple"] = 3
    elif change == "identity":
        rows[1]["backend_start"] = WAIT
    elif change == "time":
        rows[0]["waitstart"] = LOCK_AT
    elif change == "mode":
        rows[1]["mode"] = "AccessShareLock"
    elif change == "text_visibility":
        source["blocker_backend_start"] = None
    sample = result("blocking_locks", rows, truncated=change == "truncated")
    if change == "permission":
        sample = replace(sample, success=False, database_error={"error_category": "PERMISSION_DENIED"})
    evidence = lock_evidence([source], {pid: pg_session(pid) for pid in (8, 9)}, sample, True, True)
    assert evidence["status"] == status
    assert evidence["native_edges"] == [source]
    assert evidence["edges"][0]["relation_type"] == "UNKNOWN"


@pytest.mark.parametrize(("version", "name"), [("130022", "blocking_locks_pg13"), ("160015", "blocking_locks")])
def test_observed_pids_are_bound_through_versioned_registry(version, name):
    target, _ = adapter()
    with (patch.object(target, "get_server_version", return_value=version),
          patch.object(target, "execute_blocking_locks", return_value=result("locks", [])) as execute):
        collected = collect_blocking_locks(target, result("blocking", [edge(), edge(0, 2), edge(8, 3)]))
    script, pids = execute.call_args.args
    assert (script.metadata.name, pids) == (name, [8, 9])
    assert "ANY(%s::int[])" in script.text
    assert (".waitstart" in script.text) == (version != "130022")
    assert collected is not None and collected.collector_name == "blocking_locks"
    assert "l.database = (SELECT oid FROM pg_database" in script.text


def test_report_preserves_native_edges_and_renders_current_client_wait_and_lock_evidence():
    root = pg_session(8, state="idle in transaction", wait_event_type="Client", wait_event="ClientRead")
    waiter = pg_session(9, wait_event_type="Lock", wait_event="transactionid")
    rows = [lock(9, locktype="transactionid", transactionid="42", mode="ShareLock", granted=False,
                 waitstart=WAIT, lock_wait_ms=3000),
            lock(8, locktype="transactionid", transactionid="42", mode="ExclusiveLock", granted=True)]
    samples = (result("active_sessions", [root, waiter, pg_session(7)]), result("transactions", [root]),
               result("blocking", [edge(), edge(8, 2), edge(7, 3), edge(0, 4)]),
               result("blocking_locks", rows), result("long_running", []))
    report = build_slow_report(INSTANCE, samples, PostgreSQLSettings(), "160015")
    evidence = report.details["pg_blocking_evidence"]
    assert [row["blocker_pid"] for row in evidence["native_edges"]] == [8, 8, 7, 0]
    assert report.details["blocking_graph"]["parents"]["9"] == [7, 8]
    assert report.details["concurrency"]["blocked_sessions"] == 1
    assert report.details["roots"][1]["transaction_age_seconds"] == 120
    assert evidence["edges"][-1]["prepared_transaction"] is True
    assert evidence["edges"][0]["waiting_lock"].get("object_name") is None
    html = HtmlReportRenderer().render(build_report_model(report, build_incident_summary(report)))
    cli = render_emergency_triage(report, capture_started_at=EDGE_AT)
    for token in ("硬阻塞", "transactionid=42"):
        assert token in html and token in cli
    for token in ("ClientRead", "3,000 ms", "预备事务（PID 0）", "120"):
        assert token in html


def test_transaction_identity_change_invalidates_age_and_reference():
    root = pg_session(8, state="idle in transaction")
    samples = (result("active_sessions", [root, pg_session(9)]),
               result("transactions", [pg_session(8, backend_start=WAIT)]),
               result("blocking", [edge()]), result("long_running", []))
    report = build_slow_report(INSTANCE, samples, PostgreSQLSettings(), "160015")
    blocker = report.details["roots"][0]
    assert blocker["transaction_age_seconds"] is None
    assert "backend_start" in blocker["transaction_reason"]
    assert not blocker["manual_action"]["commands"]


def test_historical_556_unique_impact_baseline():
    fixture = json.loads(Path(__file__).with_name("rc6_pg_blocker_556.json").read_text(encoding="utf-8"))
    rows = [{"blocker_pid": int(parent), "blocked_pid": child}
            for parent, children in fixture["children"].items() for child in children]
    assert len(rows) == 3082
    samples = (result("active_sessions", []), result("transactions", []), result("blocking", rows),
               result("long_running", []))
    report = build_slow_report(INSTANCE, samples, PostgreSQLSettings(), "160015")
    assert len(report.details["shared_blocking_graph"]["native_edges"]) == 3082
    assert not report.details["roots"] and not report.details["shared_blocking_graph"]["edges"]
    from dba.blocking import analyze_edges

    topology = analyze_edges((row["blocker_pid"], row["blocked_pid"]) for row in rows)
    assert topology.impact(556) == (1, 78, 79)


@pytest.mark.parametrize(("address", "port", "host", "expected"), [
    ("172.17.0.1/32", 33996, None, ("172.17.0.1", "33996", "172.17.0.1:33996", "")),
    ("2001:db8::1/128", 5433, "pg-client", ("2001:db8::1", "5433", "[2001:db8::1]:5433", "pg-client（数据库已提供）")),
    (None, -1, None, ("本地 Unix 套接字", "本地 Unix 套接字（无 TCP 端口）", "本地 Unix 套接字", "")),
    ("172.17.0.1", None, None, ("172.17.0.1", "未知", "172.17.0.1", "")),
    (None, 5433, None, ("未知", "5433", "未知", "")),
])
def test_postgresql_client_endpoint_display(address, port, host, expected):
    assert postgresql_client_source({"client_addr": address, "client_port": port, "client_hostname": host}) == expected


def test_client_source_flows_from_sessions_to_blocking_roles_and_report_channels():
    sessions = [
        pg_session(8, state="idle in transaction", client_addr="172.17.0.1/32", client_port=33996,
                   application_name="root-app"),
        pg_session(9, client_addr="2001:db8::1/128", client_port=33997, client_hostname="middle-peer"),
        pg_session(10, client_addr="192.0.2.3/32", client_port=33998),
    ]
    edges = [edge(), {**edge(9), "blocked_pid": 10}]
    results = (result("active_sessions", sessions), result("transactions", sessions),
               result("blocking", edges), result("blocking_locks", []), result("long_running", []))
    report = build_slow_report(INSTANCE, results, PostgreSQLSettings(), "160015")
    report.details["manual_action_decisions"] = manual_action_decisions(report)
    doc = json.loads(render_json(report))
    details = doc["details"]
    root = details["roots"][0]
    finding = next(f for f in doc["findings"] if f["title"] == "ROOT_BLOCKER")
    identities = details["pg_blocking_evidence"]["session_identities"]
    assert set(identities) == {"8", "9", "10"}
    for source in sessions:
        expected = {key: source[key] for key in ("pid", "backend_start", "datid", "datname", "usename", "application_name",
                                                "client_addr", "client_port", "client_hostname", "xact_start")}
        assert identities[str(source["pid"])] == expected
        related = [r for r in details["sessions"] + details["transactions"] + details["active_requests"]
                   if r["pid"] == source["pid"]]
        if source["pid"] == 8:
            related += [root, finding["evidence"], root["manual_action"]["identity_evidence"],
                        details["idle_transactions"][0], details["manual_action_decisions"][0]["identity_evidence"]]
        assert all({key: row[key] for key in expected} == expected for row in related)
    assert details["manual_action_decisions"][0]["recheck_required"] is True
    candidates = build_priority_candidates(report, include_blocking_victims=True)
    assert {str(row["session_id"]): row["session_source"] for row in candidates} == identities
    model = build_report_model(report, build_incident_summary(report))
    drawers = next(s.tables[0] for s in model.sections if s.section_id == "wb-session-details")
    drawer_endpoints = {row[0]: row[drawers.headers.index("数据库观测对端")] for row in drawers.rows}
    assert drawer_endpoints == {"8": "172.17.0.1:33996", "9": "[2001:db8::1]:33997", "10": "192.0.2.3:33998"}
    root_card = next(s for s in model.sections if s.section_id == "wb-root-blocker-001")
    assert dict(root_card.fields)["客户端源端口"] == "33996"
    assert dict(root_card.fields)["数据库"] == "postgres"
    html = HtmlReportRenderer().render(model)
    cli = render_emergency_triage(report, candidates, capture_started_at=EDGE_AT)
    for token in ("172.17.0.1:33996", "root-app", "可能经过 NAT"):
        assert token in html and token in cli
    assert "[2001:db8::1]:33997" in cli


def test_recycled_pid_does_not_supply_source_to_blocking_identity_or_root_card():
    recycled = pg_session(8, backend_start=WAIT, client_port=49999, client_addr="192.0.2.40",
                          state="idle in transaction")
    waiting = pg_session(9)
    samples = (result("active_sessions", [recycled, waiting]), result("transactions", [recycled]),
               result("blocking", [edge()]), result("blocking_locks", []), result("long_running", []))
    report = build_slow_report(INSTANCE, samples, PostgreSQLSettings(), "160015")
    graph = report.details["shared_blocking_graph"]
    assert report.details["blocking_graph"]["identity_conflicts"] == [8]
    assert "8" not in report.details["pg_blocking_evidence"]["session_identities"]
    assert graph["nodes"]["8"]["session_source"] is None
    assert not report.details["roots"] and not manual_action_decisions(report)
    assert report.details["idle_transactions"][0]["blocked_pids"] == []
    assert report.details["sessions"][0]["client_port"] == 49999
    assert all("ROOT_BLOCKER" not in candidate["categories"] for candidate in build_priority_candidates(report))
    model = build_report_model(report, build_incident_summary(report))
    assert not any(s.section_id == "wb-root-blocker-001" for s in model.sections)


@pytest.mark.parametrize(("updates", "status"), [
    ({"backend_start": None}, "IDENTITY_INCOMPLETE"),
    ({"datid": None}, "IDENTITY_INCOMPLETE"),
    ({"datid": 99}, "IDENTITY_CONFLICT"),
    ({"backend_start": WAIT}, "IDENTITY_CONFLICT"),
])
def test_strict_backend_identity_blocks_inaccurate_source_and_transaction_assignment(updates, status):
    root = pg_session(8, state="idle in transaction", **updates)
    waiter = pg_session(9)
    rows = (result("active_sessions", [root, waiter]), result("transactions", [root]),
            result("blocking", [edge()]), result("long_running", []))
    report = build_slow_report(INSTANCE, rows, PostgreSQLSettings(), "160015")
    assert report.details["blocking_graph"]["identity_status"]["8"] == status
    assert report.details["pg_blocking_evidence"]["edges"][0]["blocker_identity_status"] == status
    shared = report.details["shared_blocking_graph"]
    assert shared["nodes"]["8"]["session_source"] is None and not shared["edges"]
    assert shared["native_edges"][0]["status"] == status
    assert not report.details["roots"] and not manual_action_decisions(report)


@pytest.mark.parametrize(("change", "status"), [
    ({"datid": None}, "IDENTITY_INCOMPLETE"), ({"datid": 30}, "IDENTITY_CONFLICT"),
    ({"xact_start": None}, "IDENTITY_INCOMPLETE"), ({"xact_start": WAIT}, "IDENTITY_CONFLICT"),
])
def test_transaction_identity_status_is_structured(change, status):
    root = pg_session(8, state="idle in transaction")
    samples = (result("active_sessions", [root, pg_session(9)]),
               result("transactions", [{**root, **change}]),
               result("blocking", [edge()]), result("long_running", []))
    report = build_slow_report(INSTANCE, samples, PostgreSQLSettings(), "160015")
    assert report.details["roots"][0]["transaction_match_status"] == status
    assert report.details["roots"][0]["transaction_age_seconds"] is None


@pytest.mark.parametrize("reverse", [False, True])
def test_reused_pid_is_a_separate_idle_candidate_without_old_blocking_role(reverse):
    recycled = pg_session(8, backend_start=WAIT, datid=45, state="idle in transaction",
                          transaction_age_seconds=10000, client_port=44998)
    sessions = [recycled, pg_session(9)]
    edges = [edge(), edge(8, 2)]
    if reverse:
        sessions.reverse()
        edges.reverse()
    rows = (result("active_sessions", sessions), result("transactions", [recycled]),
            result("blocking", edges), result("long_running", []))
    report = build_slow_report(INSTANCE, rows, PostgreSQLSettings(), "160015")
    candidates = [row for row in build_priority_candidates(report) if row["session_id"] == 8]
    idle = next(row for row in candidates if "IDLE_OPEN_TRANSACTION" in row["categories"])
    shared = report.details["shared_blocking_graph"]
    assert shared["nodes"]["8"]["session_source"] is None and shared["native_edges"]
    assert all("ROOT_BLOCKER" not in row["categories"] for row in candidates)
    assert idle["session_source"]["client_port"] == 44998 and idle["blocked_session_count"] == 0
    assert "ROOT_BLOCKER" not in idle["categories"]


@pytest.mark.parametrize(("variant", "state", "longest"), [
    ("healthy", "OBSERVED", 4500),
    ("truncated", "PARTIAL", 4500),
    ("null", "UNKNOWN", None),
    ("pg13", "UNSUPPORTED", None),
    ("permission", "PERMISSION_DENIED", None),
    ("timeout", "TIMEOUT", None),
    ("failure", "QUERY_FAILED", None),
])
def test_longest_lock_wait_is_identity_checked_and_deduplicated(variant, state, longest):
    records = [
        lock(9, locktype="transactionid", transactionid="42", mode="ShareLock", granted=False, waitstart=WAIT,
             lock_wait_ms=3000),
        lock(10, locktype="relation", database=70, relation=85, mode="AccessShareLock", granted=False, waitstart=WAIT,
             lock_wait_ms=4500, object_resolution="CROSS_DATABASE", lock_database_name="fixture_other"),
        lock(8, locktype="transactionid", transactionid="42", mode="ExclusiveLock", granted=True),
        lock(8, locktype="relation", database=70, relation=85, mode="AccessExclusiveLock", granted=True),
    ]
    if variant in {"null", "pg13"}:
        for row in records:
            row["waitstart"] = None
    collected = result("blocking_locks", records, truncated=variant == "truncated")
    if variant in {"failure", "timeout", "permission"}:
        error = {"timeout": "TIMEOUT", "permission": "PERMISSION_DENIED"}.get(variant)
        collected = replace(collected, success=False, database_error={"error_category": error}, error_message="fixture")
    edges = [edge(), edge(7, 2), {**edge(), "blocked_pid": 10, "wait_event": "relation"}]
    rows = (result("active_sessions", [pg_session(pid, duration_ms=900000) for pid in (7, 8, 9, 10)]),
            result("transactions", []), result("blocking", edges), collected, result("long_running", []))
    report = build_slow_report(INSTANCE, rows, PostgreSQLSettings(), "130022" if variant == "pg13" else "160015")
    assert report.details["blocking_graph"]["native_edges_complete"]
    summary = report.details["pg_blocking_evidence"]["wait_summary"]
    assert (summary["status"], summary["longest_ms"], summary["wait_count"]) == (state, longest, 2 if longest else 0)
    incident = build_incident_summary(report)
    html = HtmlReportRenderer().render(build_report_model(report, incident))
    cli = render_emergency_triage(report, capture_started_at=EDGE_AT)
    if longest:
        assert incident.timing["longest_lock_wait"] == "4,500 ms"
        assert "4,500 ms" in html and "最长锁等待：4,500 ms" in cli
        assert "fixture_other" in html and "跨库 OID" in html
    else:
        assert "longest_lock_wait" not in incident.timing
    if variant == "pg13":
        assert "PG13 无 waitstart" in cli and "PG13 无 waitstart" in html


@pytest.mark.parametrize(("error", "status"), [
    (FileNotFoundError("fixture"), "REGISTRY_MISSING"),
    (ValidationError("Invalid SQL metadata document"), "REGISTRY_INVALID"),
    (ValidationError("SQL or metadata changed after registration"), "REGISTRY_INVALID"),
])
def test_optional_registry_failure_keeps_the_native_blocking_graph(error, status):
    target, _ = adapter()
    evidence = (result("active_sessions", [pg_session(8), pg_session(9)]), result("transactions", []),
                result("blocking", [edge()]), result("long_running", []))
    with (patch.object(target, "get_server_version", return_value="160015"),
          patch.object(target.registry, "get", side_effect=error)):
        collected = collect_slow_phase(target, ("blocking",), evidence)
    report = build_slow_report(INSTANCE, collected, PostgreSQLSettings(), "160015")
    assert report.details["pg_blocking_evidence"]["status"] == status
    assert report.details["blocking_graph"]["native_edges_complete"]
    assert report.details["roots"][0]["pid"] == 8
    assert report.details["data_visibility"] == "PARTIAL"


def test_unverified_pg19_lock_route_does_not_query_registry():
    target, _ = adapter()
    with (patch.object(target, "get_server_version", return_value="190000"),
          patch.object(target.registry, "get") as lookup):
        collected = collect_slow_phase(target, ("blocking",), (result("blocking", [edge()]),))
    lookup.assert_not_called()
    assert collected[-1].error_type == "UNSUPPORTED_VERSION"


def test_dag_has_one_main_node_per_pid_and_preserves_all_parents():
    edges = [edge(), edge(7, 2), *({**edge(), "blocked_pid": pid} for pid in (10, 11, 12, 13))]
    rows = (result("active_sessions", [pg_session(pid) for pid in range(7, 14)]), result("transactions", []),
            result("blocking", edges), result("blocking_locks", []), result("long_running", []))
    report = build_slow_report(INSTANCE, rows, PostgreSQLSettings(), "160015")
    assert report.details["pg_blocking_evidence"]["native_edges"] == edges
    assert report.details["blocking_graph"]["parents"]["9"] == [7, 8]
    model = build_report_model(report, build_incident_summary(report))
    tree = next(section.tables[0] for section in model.sections if section.section_id == "wb-pg-tree")
    waiter = next(row for row in tree.rows if row[0] == "9")
    assert waiter[tree.headers.index("根归属")] == "7、8（多个候选根）"
    assert waiter[tree.headers.index("直接阻塞者")] == "8、7"
    html = HtmlReportRenderer().render(model)
    assert html.count('id="shared-node-9"') == 1
    assert '<details open class="chain-node" id="shared-node-8"' in html
    rendered = re.findall(r'data-blocking-parent="(\d+)" data-blocking-child="(\d+)"', html)
    assert sorted(rendered) == sorted((str(e["blocker_pid"]), str(e["blocked_pid"])) for e in edges)
    assert sorted(map(int, re.findall(r'id="shared-node-(\d+)"', html))) == list(range(7, 14))
    assert 'href="#shared-node-9"' in html and '<details id="blockingEdgeList">' in html
    assert "已观测阻塞关系（6 条）" in html
    assert "下游被阻塞会话" not in html
    session_table = next(section.tables[0] for section in model.sections if section.section_id == "wb-sessions")
    assert "主机" not in session_table.headers
