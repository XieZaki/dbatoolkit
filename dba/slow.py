"""Bounded, non-atomic DMV snapshot analysis. No command execution path."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from dba.collectors import CollectorResult
from dba.core import (
    DatabaseInstance,
    DatabaseType,
    DiagnosticReport,
    Finding,
    ReferenceCommand,
    Severity,
)
from dba.errors import ToolkitError
from dba.logging import redact
from dba.settings import SQLServerSettings
from dba.slow_profiles import (
    collection_completeness,
    emergency_collectors_for_adapter,
    optional_collectors_for_adapter,
    profile_for_adapter,
    required_collectors_for_adapter,
    slow_reconnect_failure,
)
from dba.sqlserver import SQLServerAdapter
from dba.sqlserver_collectors import (
    ActiveRequestsCollector,
    ActiveSessionsCollector,
    ConnectionsCollector,
    LockResourcesCollector,
    TransactionsCollector,
)
from dba.sqlserver_locks import LOCK_COLLECTOR, build_lock_evidence, held_resource_ids


@dataclass(frozen=True)
class SlowReport(DiagnosticReport):
    details: dict[str, Any] = field(default_factory=dict)


def number(value: Any) -> int:
    return value if type(value) is int else 0


# sys.dm_exec_requests.status values; anything else (NULL, missing, unrecognised) stays UNKNOWN.
SQLSERVER_REQUEST_STATUSES = {
    "running": "RUNNING", "runnable": "RUNNABLE", "suspended": "SUSPENDED",
    "sleeping": "SLEEPING", "background": "BACKGROUND",
}


def sqlserver_request_status(value: Any) -> str:
    """Normalise only the request status column; wait_type is never used to infer it."""
    return SQLSERVER_REQUEST_STATUSES.get(value.strip().lower(), "UNKNOWN") if isinstance(value, str) else "UNKNOWN"


def sqlserver_request_counts(requests: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """Request-status and wait-type tallies; each tally sums to the number of requests."""
    statuses = dict.fromkeys((*SQLSERVER_REQUEST_STATUSES.values(), "UNKNOWN"), 0)
    waits = {"LOCK": 0, "WAITFOR": 0, "OTHER": 0, "NONE": 0}
    for row in requests:
        statuses[sqlserver_request_status(row.get("status"))] += 1
        wait = str(row.get("wait_type") or "").strip().upper()
        waits["LOCK" if wait.startswith("LCK_M_") else "WAITFOR" if wait == "WAITFOR"
              else "OTHER" if wait else "NONE"] += 1
    return {"request_status_counts": statuses, "wait_type_counts": waits}


def blocking_graph(requests: list[dict[str, Any]]) -> dict[str, Any]:
    children: dict[int, set[int]] = {}
    parents: dict[int, set[int]] = {}
    anomalies: list[dict[str, Any]] = []
    special = {
        -2: "orphaned distributed transaction",
        -3: "deferred recovery",
        -4: "latch owner unknown",
        -5: "asynchronous/latch owner not tracked",
    }
    for row in requests:
        sid, blocker = number(row.get("session_id")), number(row.get("blocking_session_id"))
        if blocker < 0:
            anomalies.append(
                {
                    "session_id": sid,
                    "blocking_session_id": blocker,
                    "reason": special.get(blocker, "unknown negative blocker"),
                }
            )
        elif blocker > 32767 or (blocker > 0 and (sid <= 0 or sid > 32767 or sid == blocker)):
            anomalies.append(
                {
                    "session_id": sid,
                    "blocking_session_id": blocker,
                    "reason": "invalid or self-referencing edge",
                }
            )
        elif blocker > 0:
            children.setdefault(blocker, set()).add(sid)
            parents.setdefault(sid, set()).add(blocker)
    roots = sorted(set(children) - set(parents))
    # Kahn's algorithm: every edge processed once, no recursive stack growth.
    nodes = set(children) | set(parents)
    indegree = {node: len(parents.get(node, set())) for node in nodes}
    queue = [node for node in nodes if indegree[node] == 0]
    processed: set[int] = set()
    while queue:
        node = queue.pop()
        processed.add(node)
        for child in children.get(node, set()):
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)
    unresolved = sorted(nodes - processed)
    if unresolved:
        anomalies.append(
            {
                "reason": "cycle or descendant of cycle; root attribution unavailable",
                "sessions": unresolved,
            }
        )
    for sid, owners in parents.items():
        if len(owners) > 1:
            anomalies.append(
                {
                    "session_id": sid,
                    "reason": "multiple request blockers",
                    "blockers": sorted(owners),
                }
            )
    normalized_children = {k: sorted(v) for k, v in children.items()}
    root_descendants = {root: descendants(root, normalized_children) for root in roots}
    influence: list[dict[str, Any]] = []
    for node in sorted(nodes):
        affected = descendants(node, normalized_children)
        influence.append({
            "session_id": node,
            "direct_blocker_ids": sorted(parents.get(node, set())),
            "root_blocker_ids": [root for root in roots if node in root_descendants[root]],
            "waiter_relation": "UNKNOWN" if node in unresolved else
                               "DIRECT" if any(root in parents.get(node, set()) for root in roots) else
                               "DOWNSTREAM" if node in parents else "NONE",
            "role": "UNKNOWN" if node in unresolved else
                    "INTERMEDIATE_BLOCKER" if node in parents and node in children else
                    "ROOT_BLOCKER" if node in children else "WAITER",
            "direct_blocked_count": len(children.get(node, set())),
            "downstream_blocked_count": len(affected),
            "indirect_blocked_count": len(affected - children.get(node, set())),
            "evidence_status": "UNKNOWN" if anomalies else "SAMPLED",
        })
    influence.sort(key=lambda row: (-row["downstream_blocked_count"], -row["direct_blocked_count"],
                                    row["session_id"]))
    return {
        "influence": influence,
        "roots": roots,
        "children": {k: sorted(v) for k, v in children.items()},
        "anomalies": anomalies,
        "unresolved": unresolved,
    }


def descendants(root: int, children: dict[int, list[int]]) -> set[int]:
    seen = {root}
    pending = [root]
    while pending:
        for child in children.get(pending.pop(), []):
            if child not in seen:
                seen.add(child)
                pending.append(child)
    return seen - {root}


def _unique_session_rows(
    sessions: list[dict[str, Any]],
) -> tuple[dict[int, dict[str, Any]], set[int]]:
    """Index only unambiguous session IDs from the separately sampled session set."""
    sessions_by_id: dict[int, dict[str, Any]] = {}
    ambiguous_session_ids: set[int] = set()
    for session_row in sessions:
        session_id = session_row.get("session_id")
        if type(session_id) is not int:
            continue
        if session_id in sessions_by_id:
            ambiguous_session_ids.add(session_id)
        else:
            sessions_by_id[session_id] = session_row
    for session_id in ambiguous_session_ids:
        sessions_by_id.pop(session_id, None)
    return sessions_by_id, ambiguous_session_ids


def _attach_session_identity_to_normalized_requests(
    requests: list[dict[str, Any]], sessions: list[dict[str, Any]],
) -> None:
    """Fill missing request identity from one exact, unambiguous session row."""
    sessions_by_id, ambiguous_session_ids = _unique_session_rows(sessions)

    identity_sources = (
        ("username", "login_name"),
        ("client_host", "host_name"),
        ("client_ip", "client_net_address"),
        ("application", "program_name"),
    )
    for request in requests:
        session_id = request.get("session_id")
        if type(session_id) is not int or session_id in ambiguous_session_ids:
            continue
        matched_session = sessions_by_id.get(session_id)
        normalized_value = request.get("normalized")
        if matched_session is None or not isinstance(normalized_value, dict):
            continue

        normalized = dict(normalized_value)
        changed = False
        for target, source in identity_sources:
            source_value = matched_session.get(source)
            if normalized.get(target) in (None, "") and source_value not in (None, ""):
                normalized[target] = source_value
                changed = True
        if changed:
            request["normalized"] = normalized


def _attach_client_tcp_ports(
    requests: list[dict[str, Any]],
    sessions: list[dict[str, Any]],
    connections_by_session: dict[int, list[dict[str, Any]]],
    ambiguous_session_ids: set[int],
    sample: CollectorResult | None,
) -> None:
    """Bind ports to the sampled physical connection behind each request or session."""
    def attach(row: dict[str, Any], status: str, source: dict[str, Any] | None = None) -> None:
        port = None
        if source is not None:
            transport = str(source.get("net_transport") or "").strip().casefold()
            value = source.get("client_tcp_port")
            if transport and transport != "tcp":
                status = "NON_TCP"
            elif "client_tcp_port" not in source:
                status = "NOT_COLLECTED"
            elif value is None:
                status = "NOT_PROVIDED"
            elif transport == "tcp" and type(value) is int and 0 < value <= 65535:
                port, status = value, "AVAILABLE"
            else:
                status = "UNKNOWN"
        row.update(client_tcp_port=port, client_tcp_port_status=status,
                   client_tcp_port_connection_id=source.get("connection_id") if source else None)

    if sample is None or not sample.success:
        status = "NOT_COLLECTED"
        if sample is not None:
            category = (sample.database_error or {}).get("error_category")
            status = {"QueryDenied": "PERMISSION_DENIED", "UnsupportedVersion": "VERSION_UNSUPPORTED"}.get(
                sample.error_type or "", "TIMEOUT" if "Timeout" in (sample.error_type or "") else "FAILED")
            if category in ("PERMISSION_DENIED", "TIMEOUT", "VERSION_UNSUPPORTED"):
                status = str(category)
        for row in (*requests, *sessions):
            attach(row, status)
        return

    def key(value: Any) -> str:
        return str(value).strip().casefold() if value is not None else ""

    connections_by_id: dict[str, list[dict[str, Any]]] = {}
    for rows in connections_by_session.values():
        for connection in rows:
            if identity := key(connection.get("connection_id")):
                connections_by_id.setdefault(identity, []).append(connection)

    missing = "TRUNCATED" if sample.truncated else "NO_MATCH"

    def physical(connection_id: Any, sid: int) -> tuple[str, dict[str, Any] | None]:
        matches = connections_by_id.get(key(connection_id), [])
        if len(matches) > 1:
            return "AMBIGUOUS", None
        if not matches or matches[0].get("session_id") != sid:
            return missing, None
        connection = matches[0]
        parent_id = key(connection.get("parent_connection_id"))
        if not parent_id and key(connection.get("net_transport")) != "session":
            return "UNKNOWN", connection
        # MARS logical connections carry the request identity. Only the native
        # parent link identifies the physical transport and its TCP port.
        parents = connections_by_id.get(parent_id, [])
        if len(parents) > 1:
            return "AMBIGUOUS", None
        if not parents or parents[0].get("parent_connection_id") or key(parents[0].get("net_transport")) == "session":
            return missing, None
        return "UNKNOWN", parents[0]

    for request in requests:
        sid = number(request.get("session_id"))
        if "connection_id" in request and sid > 0:
            attach(request, *physical(request["connection_id"], sid))
        else:
            attach(request, "NOT_COLLECTED" if "connection_id" not in request else "NO_MATCH")

    for session in sessions:
        sid = number(session.get("session_id"))
        login_time = session.get("login_time")
        matches = [
            row for row in connections_by_session.get(sid, [])
            if sid > 0 and (login_time is None or row.get("session_login_time") in (None, login_time))
        ]
        resolved = [physical(row.get("connection_id"), sid) for row in matches]
        physical_sources = {key(source["connection_id"]): source for _, source in resolved if source is not None}
        if (sid in ambiguous_session_ids or len(physical_sources) > 1 or
                any(status == "AMBIGUOUS" for status, _ in resolved)):
            attach(session, "AMBIGUOUS")
        elif sample.truncated:
            attach(session, "TRUNCATED")
        elif resolved and all(source is not None for _, source in resolved):
            attach(session, "UNKNOWN", next(iter(physical_sources.values())))
        elif len(matches) > 1:
            attach(session, "AMBIGUOUS")
        else:
            attach(session, "NO_MATCH")


def build_slow_report(
    instance: DatabaseInstance,
    results: tuple[CollectorResult, ...],
    settings: SQLServerSettings,
    version: str = "unavailable",
    required_collectors: tuple[str, ...] = ("active_requests", "active_sessions", "transactions", "connections"),
    optional_collectors: tuple[str, ...] = (),
) -> SlowReport:
    if instance.db_type != DatabaseType.SQLSERVER:
        raise ToolkitError("NotImplemented", "Not implemented for this database type.")
    by_name = {r.collector_name: r for r in results}
    quality: list[str] = [
        "Sequential DMV samples are not an atomic snapshot; counts are observed values."
    ]

    def rows(name: str) -> list[dict[str, Any]]:
        result = by_name.get(name)
        if result is None or not result.success:
            quality.append(
                f"{name}: unavailable ({result.error_type if result else 'not collected'})"
            )
            return []
        if result.truncated:
            quality.append(
                f"{name}: truncated; counts are lower bounds and roots may be incomplete"
            )
        return [dict(row) for row in result.rows]

    # Keep the blocking graph independent; final quality also reports supplementary lock gaps.
    lock_expected = LOCK_COLLECTOR in optional_collectors
    optional_collectors = tuple(name for name in optional_collectors if name != LOCK_COLLECTOR)
    requests, sessions = rows("active_requests"), rows("active_sessions")
    _attach_session_identity_to_normalized_requests(requests, sessions)
    transactions, connections = rows("transactions"), rows("connections")
    transactions_incomplete, _ = collection_completeness(results, ("transactions",))
    unfinished_transactions = [r for r in transactions if r.get("transaction_state") in (2, 4, 5)
                               and r.get("transaction_type") in (1, 2, 4)]
    # The DMV joins transaction-to-session mappings. Count each transaction once.
    transaction_ids = {max(0, number(r.get("transaction_id"))) for r in unfinished_transactions}
    unclassified_sessions = {
        row.get("session_id") for row in transactions
        if number(row.get("transaction_type")) not in (1, 2, 3, 4)
        or (row.get("transaction_type") != 3 and
            (type(row.get("transaction_state")) is not int or row["transaction_state"] not in range(9)))
    }
    count_limitation = None
    if transactions_incomplete:
        count_limitation = "事务样本缺失、采集失败或已截断，无法确认未结束事务数量。"
    elif 0 in transaction_ids or unclassified_sessions:
        count_limitation = "事务样本中的事务 ID、状态或类型不可用，无法确认未结束事务数量。"
    if count_limitation:
        quality.append(count_limitation)
    transaction_identity_incomplete, _ = collection_completeness(results, ("active_sessions", "transactions"))
    session_map, ambiguous_session_ids = _unique_session_rows(sessions)
    connection_map: dict[int, list[dict[str, Any]]] = {}
    for connection in connections:
        connection_map.setdefault(number(connection.get("session_id")), []).append(connection)
    _attach_client_tcp_ports(requests, sessions, connection_map, ambiguous_session_ids, by_name.get("connections"))
    session_port_status = {number(row.get("session_id")): row["client_tcp_port_status"] for row in sessions}
    for request in requests:
        session_id = number(request.get("session_id"))
        session = session_map.get(session_id, {})
        if session_id not in ambiguous_session_ids:
            for key in (
                "login_name",
                "original_login_name",
                "nt_user_name",
                "host_name",
                "program_name",
                "client_net_address",
                "client_interface_name",
                "host_process_id",
                "open_transaction_count",
            ):
                if request.get(key) in (None, "") and session.get(key) not in (None, ""):
                    request[key] = session[key]
        request.setdefault("cpu_time", request.get("cpu_ms"))
        request.setdefault("wait_time_ms", request.get("wait_ms"))
    requests.sort(key=lambda row: number(row.get("elapsed_ms")), reverse=True)
    waiting = [r for r in requests
               if r.get("wait_type") or sqlserver_request_status(r.get("status")) == "SUSPENDED"]
    blocked = [r for r in requests if number(r.get("blocking_session_id")) > 0]
    graph = blocking_graph(requests)
    lock_wait_by_blocker: dict[int, int] = {}
    for request in blocked:
        request_sid = number(request.get("session_id"))
        blocker_sid = number(request.get("blocking_session_id"))
        wait = request.get("wait_time_ms")
        if (request_sid in graph["children"].get(blocker_sid, ())
                and str(request.get("wait_type") or "").upper().startswith("LCK_M_")
                and type(wait) is int and wait >= 0):
            lock_wait_by_blocker[blocker_sid] = max(lock_wait_by_blocker.get(blocker_sid, 0), wait)
    blocking_sessions = set(graph["children"]) | {
        r.get("session_id") for r in requests if number(r.get("blocking_session_id")) != 0
    }
    open_transaction_sessions = {
        r.get("session_id") for r in sessions if number(r.get("open_transaction_count")) > 0
    } | {
        r.get("session_id") for r in transactions
        if r.get("transaction_type") != 3 and r.get("transaction_state") not in (6, 8)
    }
    wait_evidence_incomplete, _ = collection_completeness(
        results, ("active_requests", "active_sessions", "transactions"))
    unverified_waitfor = False
    for request in requests:
        if (str(request.get("command", "")).strip().upper() != "WAITFOR"
                or str(request.get("wait_type", "")).strip().upper() != "WAITFOR"):
            continue
        sid = request.get("session_id")
        if (sid in blocking_sessions or sid in open_transaction_sessions
                or number(request.get("open_transaction_count")) > 0):
            request["request_interpretation"] = "WAITFOR 同时存在阻塞或未结束事务证据，需复核。"
            continue
        request["request_kind"] = "ACTIVE_WAIT"
        blocker = request.get("blocking_session_id")
        transaction_count = session_map.get(sid, {}).get("open_transaction_count") if type(sid) is int else None
        if (wait_evidence_incomplete or type(sid) is not int or sid <= 0
                or type(blocker) is not int or blocker != 0
                or type(transaction_count) is not int or transaction_count != 0):
            unverified_waitfor = True
            request["request_interpretation"] = "已识别 WAITFOR 主动等待，阻塞或事务证据不足，需复核。"
        else:
            request["request_interpretation"] = "WAITFOR 主动等待，本次采样未发现该会话的阻塞或未结束事务。"
    diagnostic_waits = [r for r in waiting if r.get("request_kind") != "ACTIVE_WAIT"]
    counts = sqlserver_request_counts(requests)
    requests_complete = (
        by_name.get("active_requests") is not None and by_name["active_requests"].success
        and not by_name["active_requests"].truncated
    )
    graph_nodes = set(graph["children"]) | {child for kids in graph["children"].values() for child in kids}
    in_graph = sum(number(r.get("session_id")) in graph_nodes for r in requests)
    graph_complete = requests_complete and not graph["anomalies"]
    concurrency = {
        "connected_sessions": len(session_map),
        "active_sessions": len({r.get("session_id") for r in requests}),
        "active_requests": len(requests),
        "running_requests": counts["request_status_counts"]["RUNNING"],
        "waiting_requests": len(waiting),
        "blocked_requests": len(blocked),
        **counts,
        "requests_in_blocking_graph": in_graph,
        "blocking_graph_complete": graph_complete,
    }
    # Blocking participation describes overlap, never suppresses the independent concurrency threshold.
    concurrency_from_blocking = (
        bool(blocked) and graph_complete and bool(requests) and in_graph == len(requests)
        and len(requests) >= settings.high_concurrency_threshold
    )
    concurrency["high_concurrency_explained_by_blocking"] = concurrency_from_blocking
    lock_result = by_name.get(LOCK_COLLECTOR)
    lock_evidence = build_lock_evidence(
        lock_result.rows if lock_result is not None and lock_result.success else (),
        collected=lock_result is not None, success=lock_result is not None and lock_result.success,
        truncated=lock_result is not None and lock_result.truncated, requests=requests)
    if lock_evidence["status"] in {"FAILED", "TRUNCATED"}:
        quality.append(f"{LOCK_COLLECTOR}: {lock_evidence['status'].lower()} "
                       f"({lock_result.error_type if lock_result else 'not collected'}); "
                       "lock objects are shown only for the rows actually read")
    elif lock_evidence["unmatched_lock_waits"]:
        quality.append("lock_resources: some lock waits had no matching pending lock row; "
                       "samples are sequential, lock-object association is incomplete")
    findings: list[Finding] = []
    if blocked:
        blocking_evidence: dict[str, Any] = {"blocked_requests": len(blocked), "edges": graph["children"]}
        if concurrency_from_blocking:
            blocking_evidence.update(active_requests=len(requests), requests_in_blocking_graph=in_graph,
                                     high_concurrency_threshold=settings.high_concurrency_threshold)
        findings.append(
            Finding(
                "BLOCKING",
                Severity.CRITICAL,
                blocking_evidence,
                "核对阻塞链和业务事务；联系应用负责人确认提交或回滚方案。",
            )
        )
    if graph["anomalies"]:
        findings.append(
            Finding(
                "BLOCKING_GRAPH_ANOMALY",
                Severity.WARNING,
                {"anomalies": graph["anomalies"]},
                "存在特殊等待所有者、循环或不一致采样；重新只读采样，不推断缺失根节点。",
            )
        )
    roots: list[dict[str, Any]] = []
    for sid in graph["roots"]:
        session = session_map.get(sid, {})
        active = [r for r in requests if r.get("session_id") == sid]
        associated = [r for r in transactions if r.get("session_id") == sid]
        unfinished = [r for r in unfinished_transactions if r.get("session_id") == sid]
        identity_quality = "CONFIRMED"
        session_login_time = session.get("login_time")
        transaction_login_times = {str(row.get("login_time")) for row in unfinished
                                   if row.get("login_time") is not None}
        if len(unfinished) > 1:
            identity_quality = "AMBIGUOUS"
        elif unfinished and (transaction_identity_incomplete or sid in unclassified_sessions
                             or session_login_time in (None, "")
                             or str(session_login_time) not in transaction_login_times
                             or number(unfinished[0].get("transaction_id")) <= 0):
            identity_quality = "RECHECK_REQUIRED"
        elif not unfinished and (sid in unclassified_sessions or number(session.get("open_transaction_count")) > 0 or any(
            number(row.get("open_transaction_count")) > 0 for row in active
        )):
            identity_quality = "RECHECK_REQUIRED"
        transaction_observed = (True if unfinished else
                                None if transactions_incomplete or sid in unclassified_sessions else False)
        transaction_verified = identity_quality == "CONFIRMED" if unfinished else None
        unfinished_confirmed = (True if transaction_verified else
                                False if transaction_observed is False and identity_quality == "CONFIRMED"
                                and session.get("open_transaction_count") == 0
                                else None)
        sources = connection_map.get(sid, [])
        last = [r.get("last_sql") for r in sources if r.get("last_sql")]
        affected = descendants(sid, graph["children"])
        root: dict[str, Any] = {
            "session_id": sid,
            "status": session.get("status"),
            **{
                key: session.get(key)
                for key in (
                    "login_name",
                    "host_name",
                    "program_name",
                    "client_net_address",
                    "client_tcp_port",
                    "client_tcp_port_connection_id",
                    "database_name",
                    "open_transaction_count",
                    "login_time",
                    "last_request_start_time",
                    "last_request_end_time",
                )
            },
            "client_tcp_port_status": session_port_status.get(sid, "NOT_COLLECTED"),
            "current_sql": [r.get("sql_text") for r in active if r.get("sql_text")],
            "last_sql": last,
            "connections": sources,
            "transactions": associated,
            "transaction_id": unfinished[0]["transaction_id"] if transaction_verified else None,
            "transaction_observed": transaction_observed,
            "transaction_identity_verified": transaction_verified,
            "transaction_identity_quality": ("NOT_CONFIRMED" if not unfinished and identity_quality == "CONFIRMED"
                                             else identity_quality),
            "transaction_begin_time": min(
                (
                    str(r["transaction_begin_time"])
                    for r in unfinished
                    if r.get("transaction_begin_time")
                ),
                default=None,
            ),
            "transaction_age_seconds": max(
                (
                    r["transaction_age_seconds"]
                    for r in unfinished
                    if type(r.get("transaction_age_seconds")) is int
                ),
                default=None,
            ),
            "blocked_session_count": len(affected),
            "blocked_sessions": sorted(affected),
            "longest_blocked_lock_wait_ms": max(
                (lock_wait_by_blocker[blocker] for blocker in affected | {sid} if blocker in lock_wait_by_blocker),
                default=None),
            "session_available": bool(session),
            "held_lock_resource_ids": held_resource_ids(lock_evidence, sid),
            "unfinished_transaction_confirmed": unfinished_confirmed,
            "sql_note": "Current/last batch is contextual evidence, not proof of the statement that acquired a lock.",
        }
        if not root["client_net_address"]:
            root["client_net_address"] = next(
                (r.get("client_net_address") for r in sources if r.get("client_net_address")), None
            )
        roots.append(root)
        reference_evidence_complete = all(
            by_name.get(name) is not None and by_name[name].success and not by_name[name].truncated
            for name in ("active_requests", "active_sessions", "transactions")
        ) and not graph["anomalies"]
        identity_complete = all(session.get(key) not in (None, "") for key in (
            "login_time", "login_name", "host_name", "program_name"
        ))
        references = (
            (
                ReferenceCommand(
                    f"KILL {sid};", "仅供 DBA 人工审核；重新核对 session_id、login_time、transaction_id 及回滚影响。"
                ),
            )
            if session and sid > 0 and affected and reference_evidence_complete and identity_complete
            and identity_quality not in {"AMBIGUOUS", "RECHECK_REQUIRED"}
            else ()
        )
        root["manual_action"] = {
            "status": "AVAILABLE" if references else "SUPPRESSED",
            "target_type": "SQL_SERVER_SESSION_ID",
            "target": sid if references else None,
            "reason": None if references else (
                "Blocking graph contains anomalies." if graph["anomalies"] else
                "Root session or downstream impact is not confirmed." if not session or sid <= 0 or not affected else
                "Required active-request, session, or transaction evidence is incomplete." if
                not reference_evidence_complete else
                "Session identity fields are incomplete." if not identity_complete else
                "Session or transaction identity is ambiguous or may have been reused."
            ),
            "identity_evidence": {key: root.get(key) for key in (
                "session_id", "login_time", "login_name", "host_name", "program_name",
                "transaction_id", "unfinished_transaction_confirmed",
                "transaction_identity_quality", "blocked_session_count",
            )},
            "recheck_required": True,
            "toolkit_executed": False,
        }
        findings.append(
            Finding(
                "ROOT_BLOCKER",
                Severity.WARNING,
                root,
                "检查来源和事务证据；采样变化或截断可能导致根节点信息不完整。",
                references,
                session=str(sid),
            )
        )
        if (
            requests_complete
            and not active
            and session.get("status") == "sleeping"
            and number(session.get("open_transaction_count")) > 0
            and unfinished and identity_quality == "CONFIRMED"
        ):
            findings.append(
                Finding(
                    "IDLE_TRANSACTION_BLOCKER",
                    Severity.CRITICAL,
                    root,
                    f"Root blocker 处于 sleeping，事务 DMV 确认存在未结束事务；当前阻塞 {len(affected)} 个会话。联系事务所属应用处理。",
                    session=str(sid),
                )
            )
    long = [
        r for r in requests if r.get("request_kind") != "ACTIVE_WAIT"
        and number(r.get("elapsed_ms")) >= settings.long_running_seconds * 1000
    ]
    if long:
        findings.append(
            Finding(
                "LONG_RUNNING_SQL",
                Severity.WARNING,
                {
                    "threshold_seconds": settings.long_running_seconds,
                    "count": len(long),
                    "requests": long[: settings.slow_top_n],
                },
                "核对业务预期耗时、当前等待及阻塞证据；耗时本身不证明 CPU/IO 根因。",
            )
        )
    if len(requests) >= settings.high_concurrency_threshold:
        concurrency_evidence: dict[str, Any] = {
            "active_requests": len(requests),
            "threshold": settings.high_concurrency_threshold,
        }
        if blocked:
            concurrency_evidence.update(requests_in_blocking_graph=in_graph,
                                        requests_outside_blocking_graph=len(requests) - in_graph,
                                        blocking_graph_complete=graph_complete)
        findings.append(
            Finding(
                "HIGH_CONCURRENCY",
                Severity.WARNING,
                concurrency_evidence,
                "核对业务并发基线和连接池；不将 connected sessions 当作并发 SQL。",
            )
        )
    if diagnostic_waits:
        findings.append(
            Finding(
                "WAITING_SQL",
                Severity.WARNING,
                {"count": len(diagnostic_waits), "requests": diagnostic_waits[: settings.slow_top_n]},
                "结合 wait_type 和阻塞链解释当前等待，不据单次快照推断资源根因。",
            )
        )
    incomplete, visibility = collection_completeness(results, required_collectors, optional_collectors)
    if visibility == "PARTIAL":
        quality.append("Optional evidence is unavailable or truncated; visibility is partial.")
    if (lock_result is not None or lock_expected) and not lock_evidence["complete"]:
        incomplete, visibility = True, "PARTIAL"
        quality.append("锁资源证据不完整：DMV=" + str(lock_evidence["dmv_status"])
                       + "，等待关联=" + str(lock_evidence["association_status"])
                       + "，对象解析=" + str(lock_evidence["object_resolution_status"]))
    if unverified_waitfor:
        incomplete, visibility = True, "PARTIAL"
        quality.append("WAITFOR 已观测到，但阻塞或事务证据不足，无法确认该会话没有伴随异常。")
    if incomplete:
        findings.append(
            Finding(
                "INCOMPLETE_SNAPSHOT",
                Severity.WARNING,
                {"limitations": quality},
                "采集不完整；计数、根节点及未发现问题均不能解释为完整实例结论。",
            )
        )
    return SlowReport(
        instance,
        datetime.now(timezone.utc),
        "slow",
        tuple(findings),
        redact(
            {
                "version": version,
                "sqlserver_long_transaction_seconds": settings.sqlserver_long_transaction_seconds,
                "compatibility": "Only SQL Server 2022 tested; 2008 R2+ is a compatibility target.",
                "concurrency": concurrency,
                "top_requests": requests[: settings.slow_top_n],
                "all_sessions": sessions,
                "all_requests": requests,
                "long_running": long[: settings.slow_top_n],
                "blocking_graph": graph,
                "roots": roots,
                "lock_resources": lock_evidence,
                "transactions": transactions,
                "open_transaction_count": None if count_limitation else len(transaction_ids),
                "longest_blocked_lock_wait_ms": max(lock_wait_by_blocker.values(), default=None),
                "sources": connections,
                "quality": quality,
                "incomplete": incomplete,
                "data_visibility": visibility,
                "samples": [
                    {
                        "collector": r.collector_name,
                        "started_at": r.started_at,
                        "finished_at": r.finished_at,
                        "row_count": r.row_count,
                        "truncated": r.truncated,
                        "success": r.success,
                        "error_type": r.error_type,
                        "error_message": r.error_message,
                        "database_error": r.database_error,
                    }
                    for r in results
                ],
            }
        ),
    )


def diagnose_slow(adapter: SQLServerAdapter) -> SlowReport:
    version = adapter.get_server_version()
    results: list[CollectorResult] = []
    routed = profile_for_adapter(adapter) is not None
    required = set(required_collectors_for_adapter(
        adapter, ("active_requests", "active_sessions", "transactions", "connections")
    ))
    fatal = required if routed else {"active_requests", "active_sessions"}
    # Essential samples first. Optional DMV failure retains the useful snapshot;
    # the adapter still closes on failure, so no subsequent query uses that handle.
    for collector in (
        ActiveRequestsCollector,
        ActiveSessionsCollector,
        TransactionsCollector,
        ConnectionsCollector,
    ):
        result = collector(adapter).collect(adapter.instance)
        results.append(result)
        if not result.success and result.collector_name in fatal:
            raise ToolkitError(
                result.error_type or "QueryFailed",
                result.error_message or "Required sample unavailable.",
                database_error=result.database_error,
            )
        if not result.success:
            break
    return build_slow_report(adapter.instance, tuple(results), adapter.settings, version,
                             tuple(required), optional_collectors_for_adapter(adapter))


_STAGED_COLLECTORS = {
    "active_requests": ActiveRequestsCollector,
    "active_sessions": ActiveSessionsCollector,
    "transactions": TransactionsCollector,
    "connections": ConnectionsCollector,
    LOCK_COLLECTOR: LockResourcesCollector,
}


def collect_slow_phase(adapter: SQLServerAdapter, names: tuple[str, ...],
                       existing: tuple[CollectorResult, ...] = ()) -> tuple[CollectorResult, ...]:
    """Collect only the requested reviewed SQL slots, preserving prior samples."""
    results = list(existing)
    have = {item.collector_name for item in results}
    supplemental = bool(existing)
    reconnect_pending = False
    for name in names:
        if name in have:
            continue
        if reconnect_pending:
            started_at = datetime.now(timezone.utc)
            try:
                adapter.connect()
            except ToolkitError as exc:
                results.append(slow_reconnect_failure(adapter.instance.id, started_at, exc))
                break
            reconnect_pending = False
        collector = _STAGED_COLLECTORS.get(name)
        if collector is None:
            continue
        result = collector(adapter).collect(adapter.instance)
        results.append(result)
        have.add(name)
        if not result.success:
            if supplemental and name != names[-1]:
                reconnect_pending = True
            else:
                break
    return tuple(results)


def build_slow_phase_report(adapter: SQLServerAdapter, results: tuple[CollectorResult, ...],
                            *, emergency: bool, version: str) -> SlowReport:
    required = (emergency_collectors_for_adapter(adapter) if emergency else
                required_collectors_for_adapter(
                    adapter, ("active_requests", "active_sessions", "transactions", "connections")))
    optional = () if emergency else optional_collectors_for_adapter(adapter)
    report = build_slow_report(adapter.instance, results, adapter.settings, version, required, optional)
    optional = tuple(name for name in optional if name != LOCK_COLLECTOR)
    by_name = {item.collector_name: item for item in results}
    core = emergency_collectors_for_adapter(adapter)
    emergency_complete = all(name in by_name and by_name[name].success and not by_name[name].truncated
                             for name in core)
    full_complete = all(name in by_name and by_name[name].success and not by_name[name].truncated
                        for name in required + optional) and not report.details["incomplete"]
    report.details.update({
        "diagnostic_phase": "EMERGENCY" if emergency else "FINAL",
        "emergency_evidence_complete": emergency_complete,
        "emergency_evidence_status": "COMPLETE" if emergency_complete else "INCOMPLETE",
        "full_profile_evidence_complete": full_complete if not emergency else False,
        "full_profile_evidence_status": ("PENDING" if emergency else
                                          "COMPLETE" if full_complete else "PARTIAL"),
        "supplemental_not_collected": tuple(
            name for name in required + optional if name not in by_name) if emergency else (),
    })
    return report
