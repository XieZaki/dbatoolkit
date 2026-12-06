"""Shared blocking topology and capture-scoped evidence. Native collection stays engine-specific."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Generic, TypeVar
from uuid import uuid4

from dba.collectors import CollectorResult
from dba.core import DatabaseInstance

NodeId = TypeVar("NodeId", int, str)

_LIFESPAN_FIELDS = {
    "sqlserver": ("login_time",), "mysql": ("thread_id",),
    "postgresql": ("backend_start", "datid"), "oracle": ("serial_number", "logon_time"),
}


def reachable(root: NodeId, children: Mapping[NodeId, Iterable[NodeId]]) -> set[NodeId]:
    seen = {root}
    pending = [root]
    while pending:
        node = pending.pop()
        for child in children.get(node, ()):
            if child not in seen:
                seen.add(child)
                pending.append(child)
    return seen - {root}


@dataclass(frozen=True)
class Topology(Generic[NodeId]):
    children: dict[NodeId, list[NodeId]]
    parents: dict[NodeId, list[NodeId]]
    roots: list[NodeId]
    cycles: list[list[NodeId]]
    cycle_edges: list[tuple[NodeId, NodeId]]
    unresolved: list[NodeId]

    def impact(self, node: NodeId) -> tuple[int, int, int]:
        direct = len(self.children.get(node, ()))
        total = len(reachable(node, self.children))
        return direct, total - direct, total


def analyze_edges(edges: Iterable[tuple[NodeId, NodeId]]) -> Topology[NodeId]:
    children: dict[NodeId, set[NodeId]] = defaultdict(set)
    parents: dict[NodeId, set[NodeId]] = defaultdict(set)
    for parent, child in edges:
        if parent != child:
            children[parent].add(child)
            parents[child].add(parent)
    nodes = children.keys() | parents.keys()
    roots = sorted(children.keys() - parents.keys())

    # Remove the acyclic prefix. Remaining nodes include the cycle descendants.
    indegree = {node: len(parents.get(node, ())) for node in nodes}
    pending = list(roots)
    while pending:
        node = pending.pop()
        for child in children.get(node, ()):
            indegree[child] -= 1
            if indegree[child] == 0:
                pending.append(child)
    remainder = {node for node, degree in indegree.items() if degree}

    # Iterative Kosaraju on the remainder distinguishes actual cycle members
    # and edges from downstream nodes whose root attribution is unresolved.
    seen: set[NodeId] = set()
    finished: list[NodeId] = []
    for start in sorted(remainder):
        stack = [(start, False)]
        while stack:
            node, visited = stack.pop()
            if visited:
                finished.append(node)
            elif node not in seen:
                seen.add(node)
                stack.append((node, True))
                stack.extend((child, False) for child in children.get(node, ()) if child in remainder)
    cycles: list[list[NodeId]] = []
    cycle_edges: list[tuple[NodeId, NodeId]] = []
    seen.clear()
    for start in reversed(finished):
        if start in seen:
            continue
        component: set[NodeId] = set()
        pending = [start]
        seen.add(start)
        while pending:
            node = pending.pop()
            component.add(node)
            for parent in parents.get(node, ()):
                if parent in remainder and parent not in seen:
                    pending.append(parent)
                    seen.add(parent)
        if len(component) > 1:
            cycles.append(sorted(component))
            cycle_edges.extend((node, child) for node in component for child in children[node] & component)
    return Topology({key: sorted(value) for key, value in children.items()},
                    {key: sorted(value) for key, value in parents.items()}, roots,
                    sorted(cycles), sorted(cycle_edges), sorted(remainder))


def numeric_blocking_graph(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compatibility shape shared by the MySQL and PostgreSQL report producers."""
    pairs: list[tuple[int, int]] = []
    anomalies: list[dict[str, Any]] = []
    for row in rows:
        blocked, blocker = row.get("blocked_pid"), row.get("blocker_pid")
        if type(blocked) is not int or type(blocker) is not int or min(blocked, blocker) <= 0 or blocked == blocker:
            anomalies.append({"blocked_pid": blocked, "blocker_pid": blocker,
                              "reason": "invalid or self blocking edge"})
        else:
            pairs.append((blocker, blocked))
    graph = analyze_edges(pairs)
    if graph.unresolved:
        anomalies.append({"pids": graph.unresolved, "reason": "cycle or unresolved blocking component"})
    return {"roots": graph.roots, "children": {str(pid): links for pid, links in graph.children.items()},
            "parents": {str(pid): links for pid, links in graph.parents.items()},
            "unresolved": graph.unresolved, "anomalies": anomalies}


@dataclass(frozen=True)
class NativeEdge:
    blocker: str | None
    blocked: str | None
    source: str
    evidence: dict[str, Any]
    status: str = "OBSERVED"
    collector: str | None = None
    retain_unverified: bool = False


def asset_samples(instance: DatabaseInstance, results: tuple[CollectorResult, ...]) -> tuple[CollectorResult, ...]:
    """Isolate a foreign collector result before any report analyzer uses its rows."""
    return tuple(result if result.database_id == instance.id else replace(
        result, database_id=instance.id, rows=(), row_count=0, success=False,
        error_type="CollectorAssetMismatch",
        error_message=f"Collector result belongs to a different asset ({result.database_id}).",
        database_error=None,
    ) for result in results)


def shared_graph(
    instance: DatabaseInstance,
    results: tuple[CollectorResult, ...],
    sessions: Iterable[tuple[str, dict[str, Any]]],
    observations: Iterable[NativeEdge],
    *,
    collector: str = "blocking",
    limited: bool = False,
    conflicted: Iterable[str] = (),
    identity_unverified: Iterable[str] = (),
    limits: Iterable[Any] = (),
    supplementary_evidence: dict[str, Any] | None = None,
    supplementary_collector: str | None = None,
) -> dict[str, Any]:
    """Export observed, deduplicated relationships with independent native evidence."""
    engine = instance.db_type.value
    capture_id = uuid4().hex
    by_name = {result.collector_name: result for result in results}
    sample, session_sample = by_name.get(collector), by_name.get("active_sessions")
    foreign = {item.collector_name for item in results
               if item.database_id != instance.id or item.error_type == "CollectorAssetMismatch"}
    foreign_core = bool(foreign.intersection((collector, "active_sessions")))
    conflict_ids, unverified_ids = set(conflicted), set(identity_unverified)
    identities: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if not foreign_core:
        for native_id, record in sessions:
            identities[native_id].append(record)
    conflict_ids.update(key for key, records in identities.items() if len(records) > 1)
    pairs: dict[tuple[str, str], list[int]] = defaultdict(list)
    native_edges: list[dict[str, Any]] = []
    participants: set[str] = set()
    for row in observations:
        if row.collector in foreign:
            # Foreign optional samples have their own failure record. They
            # cannot add a relationship or reduce independently valid core evidence.
            continue
        participants.update(node for node in (row.blocker, row.blocked) if node is not None)
        status = row.status
        if foreign_core:
            status = "ASSET_MISMATCH"
        elif status == "OBSERVED" or row.retain_unverified and status == "IDENTITY_INCOMPLETE":
            if row.blocker is None or row.blocked is None or row.blocker == row.blocked:
                status = "UNRESOLVED"
            elif conflict_ids.intersection((row.blocker, row.blocked)):
                status = "IDENTITY_CONFLICT"
            elif unverified_ids.intersection((row.blocker, row.blocked)):
                status = "IDENTITY_INCOMPLETE"
            if status == "OBSERVED" or row.retain_unverified and status == "IDENTITY_INCOMPLETE":
                if row.blocker is not None and row.blocked is not None:
                    pairs[(row.blocker, row.blocked)].append(len(native_edges))
        native_edges.append({"blocker": row.blocker, "blocked": row.blocked,
                             "source": row.source, "status": status, "native": row.evidence})
    graph = analyze_edges(pairs)
    nodes: dict[str, dict[str, Any]] = {}
    for native_id in sorted(participants):
        matching = identities[native_id]
        conflict = native_id in conflict_ids or len(matching) > 1
        if conflict or not matching or native_id in unverified_ids:
            session: dict[str, Any] = {}
        else:
            session = matching[0]
        lifespan = {field: session.get(field) for field in _LIFESPAN_FIELDS[engine]}
        identity_status = ("CONFLICT" if conflict else "MISSING" if not matching else
                           "OBSERVED" if not session or not all(lifespan.values()) else "MATCHED")
        state = next((session[name] for name in ("state", "status", "command_name", "state_name")
                      if session.get(name) is not None), None)
        nodes[native_id] = {
            "id": f"{capture_id}/{instance.id}/{native_id}", "native_id": native_id,
            "identity_status": identity_status, "identity": lifespan, "state": state,
            "database": next((session[name] for name in ("datname", "database_name", "database_id", "con_id")
                              if session.get(name) is not None), None),
            "instance_member": native_id.split(":", 1)[0] if engine == "oracle" else None,
            "waiting": (True if native_id in graph.parents else
                        session["state"] == "WAITING" if engine == "oracle" and session.get("state") else
                        bool(session.get("wait_event")) if engine == "postgresql" and "wait_event" in session else None),
            "session_source": ({"collector": "active_sessions", "session_key": native_id,
                                "path": "details.all_sessions" if engine == "sqlserver" else "details.sessions"}
                               if session else None),
            "sample_at": session_sample.started_at if session and session_sample else None,
        }
    unresolved = sorted(key for key, node in nodes.items() if node["identity_status"] != "MATCHED")
    unresolved_set = set(unresolved)
    observed_upstream = {row["blocked"] for row in native_edges}
    unlinked_upstream = observed_upstream - graph.parents.keys()
    roots = set(graph.roots) - unlinked_upstream
    truncated = any(item is not None and item.truncated for item in (sample, session_sample))
    errors = [item.error_type or "QUERY_FAILED" for item in (sample, session_sample)
              if item is not None and not item.success]
    if foreign_core:
        completeness = "FAILED"
        errors.append("CollectorAssetMismatch")
    elif sample is None:
        completeness = "UNKNOWN"
    elif not sample.success:
        completeness = "FAILED"
    elif (limited or truncated or errors or session_sample is None or unresolved or graph.cycles
          or any(edge["status"] != "OBSERVED" for edge in native_edges)):
        completeness = "PARTIAL"
    else:
        completeness = "COMPLETE"
    cycle_edges = set(graph.cycle_edges)
    impacts: list[dict[str, Any]] = []
    for node in sorted(set(graph.parents) | set(graph.children)):
        direct, indirect, total = graph.impact(node)
        impacts.append({"node": node, "direct": direct, "indirect": indirect, "total": total,
                        "root_status": ("OBSERVED_ROOT" if completeness == "COMPLETE" else "ROOT_CANDIDATE")
                        if node in roots else None})
    impacts.sort(key=lambda item: (-item["total"], -item["direct"], item["node"]))
    return {
        "schema_version": 1, "capture_id": capture_id, "engine": engine, "instance_id": instance.id,
        "configured_database": instance.database or instance.service_name,
        "source": collector, "sample_started_at": sample.started_at if sample else None,
        "sample_finished_at": sample.finished_at if sample else None,
        "scope": "INSTANCE_LOCAL_OBSERVED_SESSIONS", "completeness": completeness,
        "truncated": truncated, "failures": errors, "limitations": list(limits), "unresolved_nodes": unresolved,
        "failed_samples": [{"collector": item.collector_name, "code": item.error_type, "reason": item.error_message}
                           for item in (sample, session_sample) if item is not None and not item.success],
        "cycle_members": graph.cycles,
        "unresolved_attribution": sorted(set(graph.unresolved) | (unlinked_upstream & participants)),
        "nodes": nodes,
        "children": graph.children, "parents": graph.parents, "roots": sorted(roots),
        "edges": [{"blocker": parent, "blocked": child, "native_observations": indexes,
                   "status": "UNRESOLVED_IDENTITY" if ({parent, child} & unresolved_set or
                   not any(native_edges[index]["status"] == "OBSERVED" for index in indexes)) else
                   "CYCLE" if (parent, child) in cycle_edges else "OBSERVED"}
                  for (parent, child), indexes in sorted(pairs.items())],
        "native_edges": native_edges,
        "supplementary_evidence": (supplementary_evidence or {}) if supplementary_collector not in foreign else {},
        "asset_mismatch_collectors": sorted(foreign), "impact": impacts,
    }


def sqlserver_request_identity(request_start: Any, login_time: Any) -> str:
    """Check whether an observed request fits the sampled session lifetime."""
    try:
        started = datetime.fromisoformat(request_start) if isinstance(request_start, str) else request_start
        logged_in = datetime.fromisoformat(login_time) if isinstance(login_time, str) else login_time
        if isinstance(started, datetime) and isinstance(logged_in, datetime):
            return "IDENTITY_CONFLICT" if started < logged_in else "MATCHED"
    except (TypeError, ValueError):
        pass
    return "IDENTITY_INCOMPLETE"


def sqlserver_connection_key(value: Any) -> str:
    return str(value).strip().casefold() if value is not None else ""


def sqlserver_request_key(row: dict[str, Any]) -> tuple[str, ...]:
    return tuple(str(row.get(field)) for field in (
        "session_id", "request_id", "connection_id", "start_time", "blocking_session_id",
    ))


def sqlserver_blocking_requests(graph: dict[str, Any]) -> dict[tuple[str, ...], str]:
    """Index accepted shared observations by native request, including partial evidence."""
    native = graph.get("native_edges", ())
    return {sqlserver_request_key(native[index]["native"]): edge["status"]
            for edge in graph.get("edges", ()) for index in edge["native_observations"]}



def verified_blocking_parents(graph: dict[str, Any]) -> dict[str, list[str]]:
    parents: dict[str, list[str]] = defaultdict(list)
    for edge in graph.get("edges", ()):
        if edge["status"] in {"OBSERVED", "CYCLE"}:
            parents[edge["blocked"]].append(edge["blocker"])
    return dict(parents)


def shared_impact(details: dict[str, Any]) -> dict[str, dict[str, Any]]:
    graph = details.get("shared_blocking_graph")
    if not isinstance(graph, dict):
        return {}
    return {str(row["node"]): row for row in graph.get("impact", ())
            if isinstance(row, dict) and "node" in row}


def project_topology(legacy: dict[str, Any], shared: dict[str, Any], *, oracle: bool = False) -> None:
    """Provide the old topology keys using current shared relationships and impact."""
    def native(key: str) -> str | int:
        return key if oracle else int(key)

    children = {key if oracle else int(key): sorted(native(node) for node in values)
                for key, values in shared["children"].items()}
    roots = sorted(native(key) for key in shared["roots"])
    legacy.update(children=children if oracle or "influence" in legacy
                  else {str(key): values for key, values in children.items()}, roots=roots)
    legacy["unresolved"] = sorted(native(key) for key in
                                  set(shared["unresolved_attribution"]) | set(shared["unresolved_nodes"]))
    if "cycles" in legacy:
        legacy["cycles"] = shared["cycle_members"]
    if "native_edges_complete" in legacy:
        legacy["native_edges_complete"] = shared["completeness"] == "COMPLETE"
    parents = {key: sorted(native(node) for node in values) for key, values in shared["parents"].items()}
    if oracle:
        legacy["direct_parents"] = parents
        legacy["parents"] = {key: values[0] for key, values in parents.items()}
    elif "parents" in legacy:
        legacy["parents"] = parents
    if "influence" in legacy:
        unresolved = set(shared["unresolved_attribution"]) | set(shared["unresolved_nodes"])
        confirmed_waiters = {edge["blocked"] for edge in shared["edges"]
                             if edge["status"] in {"OBSERVED", "CYCLE"}}
        roots_by_node = {root: reachable(root, shared["children"]) for root in shared["roots"]}
        legacy["influence"] = [
            {"session_id": native(row["node"]),
             "direct_blocker_ids": parents.get(row["node"], []),
             "root_blocker_ids": [native(root) for root, reachable_nodes in roots_by_node.items()
                                  if row["node"] in reachable_nodes],
             "waiter_relation": "UNKNOWN" if (row["node"] in unresolved or
                                               row["node"] in parents and row["node"] not in confirmed_waiters) else
                                "DIRECT" if any(parent in roots for parent in parents.get(row["node"], ())) else
                                "DOWNSTREAM" if row["node"] in parents else "NONE",
             "role": "ROOT_CANDIDATE" if row["root_status"] == "ROOT_CANDIDATE" else
                     "ROOT_BLOCKER" if row["root_status"] == "OBSERVED_ROOT" else
                     "UNKNOWN" if row["node"] in unresolved or row["node"] not in confirmed_waiters else
                     "INTERMEDIATE_BLOCKER" if row["node"] in shared["children"] else "WAITER",
             "direct_blocked_count": row["direct"], "indirect_blocked_count": row["indirect"],
             "downstream_blocked_count": row["total"],
             "evidence_status": "SAMPLED" if shared["completeness"] == "COMPLETE" else "UNKNOWN"}
            for row in shared["impact"]
        ]
        legacy["influence"].sort(key=lambda row: (-row["downstream_blocked_count"],
                                                  -row["direct_blocked_count"], row["session_id"]))


def blocking_view(details: dict[str, Any]) -> dict[str, Any]:
    legacy = details.get("blocking_graph")
    old = legacy if isinstance(legacy, dict) else {}
    graph = details.get("shared_blocking_graph")
    if not isinstance(graph, dict):
        return old
    return {**old, **graph, "unresolved": graph["unresolved_attribution"],
            "native_edges_complete": graph["completeness"] == "COMPLETE"}


def shared_root_eligible(graph: dict[str, Any], node: str) -> bool:
    return graph.get("completeness") == "COMPLETE" and node in graph.get("roots", ())
