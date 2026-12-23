"""Evidence-only PostgreSQL slow diagnosis over bounded, non-atomic snapshots."""

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from dba import postgresql_sync
from dba.blocking import (
    NativeEdge,
    asset_samples,
    numeric_blocking_graph,
    project_topology,
    reachable,
    shared_graph,
    shared_root_eligible,
)
from dba.collectors import CollectorResult, DerivedSample, derive_sample
from dba.core import DatabaseInstance, DiagnosticReport, Finding, ReferenceCommand, Severity
from dba.errors import ToolkitError
from dba.inventory import ValidationError
from dba.logging import redact
from dba.postgresql import PostgreSQLAdapter
from dba.postgresql_blocking import (
    IdentityStatus,
    backend_identity,
    edge_identity,
    lock_evidence,
    lock_wait_summary,
)
from dba.postgresql_collectors import (
    ActiveSessionsCollector,
    BlockingCollector,
    LongRunningCollector,
    TransactionsCollector,
    collect_blocking_locks,
)
from dba.settings import PostgreSQLSettings
from dba.slow_profiles import (
    collect_slow_slots,
    collection_completeness,
    emergency_collectors_for_adapter,
    normalize_slow_result,
    optional_collectors_for_adapter,
    profile_for_adapter,
    record_slow_gaps,
    required_collectors_for_adapter,
    sampled_session_capacity,
)
from dba.sql_text_evidence import record_sql_text_evidence


@dataclass(frozen=True)
class PostgreSQLSlowReport(DiagnosticReport):
    details: dict[str, Any] = field(default_factory=dict)


def _pid(value: Any) -> int | None:
    return value if type(value) is int and value > 0 else None


_PG_SLEEP_QUERY = re.compile(r"^\s*SELECT\s+(?:pg_catalog\.)?pg_sleep\s*\(\s*(?:\d+(?:\.\d*)?|\.\d+|\$[1-9]\d*)\s*\)\s*;?\s*$", re.IGNORECASE)
_SESSION_SOURCE_FIELDS = ("pid", "backend_start", "datid", "datname", "usename", "application_name",
                          "client_addr", "client_port", "client_hostname", "xact_start")


def _pg_sleep_sql_complete(row: dict[str, Any], query: str) -> bool:
    source_truncated = row.get("source_text_truncated")
    if (row.get("source_text_view") != "pg_stat_activity.query"
            or row.get("source_text_setting") != "track_activity_query_size"
            or row.get("source_same_database") is not True
            or not row.get("datname")
            or row.get("source_text_encoding") != "UTF8"
            or row.get("query_truncated") is not False
            or (source_truncated is not None and source_truncated is not False)):
        return False
    limit = row.get("source_text_limit_bytes")
    size = row.get("source_text_bytes")
    # PostgreSQL 16.15 reserves one byte for NUL and can drop up to three
    # more bytes when the remaining buffer ends within a UTF-8 character.
    if (type(limit) is not int or not 100 <= limit <= 1048576
            or type(size) is not int or not 0 < size < limit - 4):
        return False
    try:
        return len(query.encode("utf-8")) == size
    except UnicodeEncodeError:
        return False


def _session_source(session: dict[str, Any]) -> dict[str, Any]:
    return {key: session.get(key) for key in _SESSION_SOURCE_FIELDS}


def _collector_complete(by_name: dict[str, CollectorResult], name: str) -> bool:
    result = by_name.get(name)
    return result is not None and result.success and not result.truncated


def _transaction_match(session: dict[str, Any], transactions: list[dict[str, Any]],
                       transaction_counts: dict[int, int]
                       ) -> tuple[dict[str, Any] | None, IdentityStatus, str | None]:
    pid = _pid(session.get("pid"))
    if pid is None or not session.get("xact_start"):
        return None, IdentityStatus.INCOMPLETE, "session xact_start is unavailable or PID is invalid"
    count = transaction_counts.get(pid, 0)
    if count != 1:
        status = IdentityStatus.AMBIGUOUS if count > 1 else IdentityStatus.NOT_OBSERVED
        return None, status, "transaction evidence is missing or ambiguous for this PID"
    tx = next((row for row in transactions if _pid(row.get("pid")) == pid), {})
    status = backend_identity(session, tx)
    if status != IdentityStatus.MATCHED:
        return None, status, "session and transaction backend_start or database identity do not match or is missing"
    if not tx.get("xact_start"):
        return None, IdentityStatus.INCOMPLETE, "transaction xact_start is unavailable"
    if tx["xact_start"] != session["xact_start"]:
        return None, IdentityStatus.CONFLICT, "session and transaction xact_start do not match"
    return tx, IdentityStatus.MATCHED, None


def _manual_action(session: dict[str, Any] | None, root_pid: int,
                   session_counts: dict[int, int], transactions: list[dict[str, Any]],
                   transaction_counts: dict[int, int], by_name: dict[str, CollectorResult],
                   graph: dict[str, Any]) -> dict[str, Any]:
    reason: str | None = None
    command: str | None = None
    transaction_confirmed: bool | None = None
    identity = {**_session_source(session), **{key: session.get(key) for key in (
        "state", "query_start", "query_truncated")}} if session else _session_source({})
    identity["pid"] = root_pid
    if str(root_pid) in graph.get("identity_status", {}):
        reason = "backend_start or datid is missing or conflicts with the native blocking sample"
    elif graph["anomalies"]:
        reason = "blocking graph contains invalid or cyclic edges"
    elif session_counts.get(root_pid, 0) != 1 or session is None:
        reason = "root PID does not map to exactly one session sample"
    elif postgresql_sync.waiting(session):
        reason = "同步复制确认期间主库可能已提交，请先核对业务结果，不要盲目取消或重试。"
    elif not all(_collector_complete(by_name, name) for name in ("active_sessions", "blocking", "transactions")):
        reason = "session, transaction, or blocking evidence is failed or truncated"
    elif not session.get("backend_start") or session.get("datid") is None or not session.get("usename"):
        reason = "backend_start, datid or database user is unavailable"
    else:
        state = str(session.get("state") or "").lower()
        if state in {"idle in transaction", "idle in transaction (aborted)"}:
            matched_transaction, _, transaction_reason = _transaction_match(
                session, transactions, transaction_counts)
            reason = transaction_reason
            if transaction_reason is None:
                transaction_confirmed = matched_transaction is not None
                command = f"SELECT pg_terminate_backend({root_pid});"
        elif state == "active":
            if not session.get("query_start"):
                reason = "active root query_start is unavailable"
            elif not isinstance(session.get("query"), str) or not session.get("query"):
                reason = "active root query text is unavailable"
            elif session.get("query_truncated") is True:
                reason = "active root query identity is truncated"
            elif session.get("xact_start"):
                matched_transaction, _, transaction_reason = _transaction_match(
                    session, transactions, transaction_counts)
                reason = transaction_reason
                if transaction_reason is None:
                    transaction_confirmed = matched_transaction is not None
                    command = f"SELECT pg_cancel_backend({root_pid});"
            else:
                transaction_confirmed = False
                command = f"SELECT pg_cancel_backend({root_pid});"
        else:
            reason = "root session state is not a confirmed active query or idle transaction"
    available = command is not None
    return {"status": "AVAILABLE" if available else "SUPPRESSED",
            "action_type": "TERMINATE_SESSION" if command and "terminate" in command else
            "CANCEL_QUERY" if command else None,
            "target_type": "POSTGRESQL_PID", "reason": None if available else reason,
            "identity_evidence": identity, "transaction_confirmed": transaction_confirmed,
            "recheck_required": True,
            "commands": (command,) if command else ()}


def _descendants(root: int, children: dict[int, set[int]]) -> set[int]:
    return reachable(root, children)


blocking_graph = numeric_blocking_graph


def build_slow_report(instance: DatabaseInstance, results: tuple[CollectorResult, ...],
                      settings: PostgreSQLSettings, version: str,
                      required_collectors: tuple[str, ...] =
                      ("active_sessions", "long_running", "transactions", "blocking"),
                      optional_collectors: tuple[str, ...] = ()) -> PostgreSQLSlowReport:
    results = asset_samples(instance, results)
    by_name = {result.collector_name: result for result in results}

    def rows(name: str) -> list[dict[str, Any]]:
        result = by_name.get(name)
        return [dict(row) for row in result.rows] if result and result.success else []

    sessions = rows("active_sessions")
    for session_row in sessions:
        record_sql_text_evidence(session_row, "query_truncated")
    transactions = rows("transactions")
    long = rows("long_running")
    blocking = rows("blocking")
    session_counts: dict[int, int] = {}
    transaction_counts: dict[int, int] = {}
    for row in sessions:
        pid = _pid(row.get("pid"))
        if pid is not None:
            session_counts[pid] = session_counts.get(pid, 0) + 1
    for row in transactions:
        pid = _pid(row.get("pid"))
        if pid is not None:
            transaction_counts[pid] = transaction_counts.get(pid, 0) + 1
    session_map = {pid: row for row in sessions if (pid := _pid(row.get("pid"))) is not None
                   and session_counts[pid] == 1}
    matched_transactions = {pid: _transaction_match(row, transactions, transaction_counts)
                            for pid, row in session_map.items() if row.get("xact_start")}
    transaction_map = {pid: row for pid, (row, _, _) in matched_transactions.items() if row is not None}
    prepared_waiters = sorted({row["blocked_pid"] for row in blocking
                               if row.get("blocker_pid") == 0 and _pid(row.get("blocked_pid")) is not None})
    graph = blocking_graph([row for row in blocking if row.get("blocker_pid") != 0])
    if prepared_waiters:
        graph["prepared_transaction_waiters"] = prepared_waiters
        graph["roots"] = [pid for pid in graph["roots"] if pid not in prepared_waiters]
        graph["anomalies"].append({"reason": "Prepared transaction blocker has no backend PID."})
    observed_identities: set[int] = set()
    identity_issues: dict[int, IdentityStatus] = {}
    for row in blocking:
        for key in ("blocked", "blocker"):
            pid = _pid(row.get(f"{key}_pid"))
            if pid is None:
                continue
            status = edge_identity(row, key, session_map.get(pid, {}))
            if status == IdentityStatus.MATCHED:
                observed_identities.add(pid)
            elif identity_issues.get(pid) != IdentityStatus.CONFLICT:
                identity_issues[pid] = status
    if identity_issues:
        graph["identity_conflicts"] = sorted(pid for pid, status in identity_issues.items()
                                             if status == IdentityStatus.CONFLICT)
        graph["identity_status"] = {str(pid): status for pid, status in identity_issues.items()}
        graph["anomalies"].append({"reason": "Blocking backend identity changed or was not observable."})
    graph["native_edges_complete"] = (_collector_complete(by_name, "blocking")
                                      and _collector_complete(by_name, "active_sessions")
                                      and not graph["anomalies"] and not graph["unresolved"])
    pg_evidence = lock_evidence(blocking, session_map, by_name.get("blocking_locks"),
                                _collector_complete(by_name, "blocking") and _collector_complete(by_name, "active_sessions"),
                                version.isdecimal() and int(version) >= 140000)
    pg_evidence["session_identities"] = {
        str(pid): _session_source(session_map[pid]) for pid in sorted(observed_identities - identity_issues.keys())}
    pg_evidence["wait_summary"] = lock_wait_summary(pg_evidence)
    shared = shared_graph(
        instance, results, ((str(pid), row) for row in sessions if (pid := _pid(row.get("pid"))) is not None),
        (NativeEdge(str(blocker) if (blocker := _pid(edge.get("blocker_pid"))) else None,
                    str(waiter) if (waiter := _pid(edge.get("blocked_pid"))) else None,
                    "pg_blocking_pids", {**native, "lock_evidence": edge},
                    "PREPARED_TRANSACTION" if native.get("blocker_pid") == 0 else
                    "IDENTITY_CONFLICT" if IdentityStatus.CONFLICT in
                    (edge["blocker_identity_status"], edge["blocked_identity_status"]) else
                    "IDENTITY_INCOMPLETE" if any(edge[name] != IdentityStatus.MATCHED for name in
                                                ("blocker_identity_status", "blocked_identity_status"))
                    else "OBSERVED")
         for native, edge in zip(blocking, pg_evidence["edges"], strict=True)),
        conflicted=map(str, graph.get("identity_conflicts", [])),
        identity_unverified=map(str, identity_issues.keys() - observed_identities),
        limited=not graph["native_edges_complete"],
        limits=graph["anomalies"],
    )
    project_topology(graph, shared)
    children = {int(pid): set(links) for pid, links in graph["children"].items()}
    blocked_pids = {int(edge["blocked"]) for edge in shared["edges"] if edge["status"] in {"OBSERVED", "CYCLE"}}
    native_observations = shared["native_edges"]
    shared["blocking_counts"] = {
        "native_observation_count": len(native_observations),
        "confirmed_session_blocked_count": len(blocked_pids),
        "prepared_transaction_blocking_count": sum(
            row["status"] == "PREPARED_TRANSACTION" for row in native_observations),
        "unverified_blocking_count": sum(row["status"] not in {"OBSERVED", "PREPARED_TRANSACTION"}
                                         for row in native_observations),
    }
    observed_waiters = {_pid(row.get("blocked_pid")) for row in blocking}
    active = [row for row in sessions if row.get("state") == "active"]
    waiting = [row for row in active if row.get("wait_event_type")]
    lock_wait_events = Counter(
        str(row.get("wait_event") or "UNKNOWN")
        for row in session_map.values() if row.get("wait_event_type") == "Lock"
    )
    active_waits = []
    sleep_pids: set[int] = set()
    for row in active:
        query = row.get("query")
        if version != "160015" or not isinstance(query, str) or not _pg_sleep_sql_complete(row, query):
            continue
        pid = _pid(row.get("pid"))
        if (pid is not None and pid not in observed_waiters and
                row.get("wait_event_type") == "Timeout" and row.get("wait_event") == "PgSleep" and
                _PG_SLEEP_QUERY.fullmatch(query)):
            sleep_pids.add(pid)
            active_waits.append({**_session_source(row), "state": row.get("state"),
                                 "duration_ms": row.get("duration_ms"),
                                 "wait_event_type": row.get("wait_event_type"),
                                 "wait_event": row.get("wait_event"), "sql": query,
                                 "sql_text_evidence": row["sql_text_evidence"],
                                 "plan_reference_skip_reason": row["plan_reference_skip_reason"],
                                 "request_kind": "ACTIVE_WAIT",
                                 "request_interpretation": "standalone PostgreSQL pg_sleep; no lock blocker observed"})
    idle = [row for row in sessions if str(row.get("state") or "").startswith("idle in transaction")]
    concurrency = {"total_sessions": len(sessions), "active_sessions": len(active),
                   "active_queries": len(active), "waiting_sessions": len(waiting),
                   "blocked_sessions": (len(blocked_pids)
                                        if native_observations or shared["completeness"] == "COMPLETE" else None),
                   "lock_wait_sessions": sum(lock_wait_events.values()),
                   "idle_in_transaction_sessions": len(idle)}
    quality = [f"{r.collector_name}: {'failed' if not r.success else 'truncated' if r.truncated else 'ok'}"
               for r in results]
    incomplete, visibility = collection_completeness(results, required_collectors, optional_collectors)
    sync = postgresql_sync.analyze(session_map, graph, children, by_name.get("sync_rep"), settings.long_running_seconds)
    if sync and not sync["complete"]:
        visibility = "PARTIAL"
    if blocking and (pg_evidence["status"] != "AVAILABLE" or identity_issues):
        incomplete = True
        visibility = "PARTIAL"
    findings: list[Finding] = []
    if blocked_pids:
        findings.append(Finding("BLOCKING", Severity.CRITICAL,
            {"blocked_count": len(blocked_pids), "edges": graph["children"]},
            "核对锁等待链、事务状态及业务来源；采样并非原子快照。"))
    if graph["anomalies"]:
        findings.append(Finding("BLOCKING_GRAPH_ANOMALY", Severity.WARNING,
            {"anomalies": graph["anomalies"]},
            "阻塞链存在循环或无效边；重新采样，不推断缺失 Root。"))
    roots: list[dict[str, Any]] = []
    impact_by_node = {row["node"]: row for row in shared["impact"]}
    for root_pid in graph["roots"]:
        impact = impact_by_node[str(root_pid)]
        session = session_map.get(root_pid) if root_pid not in identity_issues else None
        manual_action = _manual_action(session, root_pid, session_counts, transactions,
                                        transaction_counts, by_name, graph)
        if not shared_root_eligible(shared, str(root_pid)) and manual_action["commands"]:
            manual_action.update(status="SUPPRESSED", commands=(),
                                 reason="Shared blocking graph lacks complete core root evidence.")
        affected = sorted(_descendants(root_pid, children))
        state = session.get("state") if session else None
        query = session.get("query") if session else None
        matched_tx = transaction_map.get(root_pid) if session else None
        _, tx_status, tx_reason = matched_transactions.get(root_pid, (None, IdentityStatus.NOT_OBSERVED, None))
        if root_pid in identity_issues:
            tx_status = identity_issues[root_pid]
            tx_reason = "blocking backend identity changed or was not observable"
        transaction_confirmed = (True if matched_tx else False if session and not session.get("xact_start")
                                 and not str(state or "").lower().startswith("idle in transaction") else None)
        root = {**_session_source(session or {}), "pid": root_pid,
                "client_hostname_reason": (None if session and session.get("client_hostname") else
                                           "client hostname unresolved or not provided"),
                "state": state,
                "transaction_age_seconds": (matched_tx or {}).get("transaction_age_seconds"),
                "transaction_reason": tx_reason, "transaction_match_status": tx_status,
                "unfinished_transaction_confirmed": transaction_confirmed,
                "transaction_observed": True if matched_tx else "UNKNOWN",
                "transaction_identity_verified": True if matched_tx and tx_status == IdentityStatus.MATCHED else "UNKNOWN",
                "identity_quality": ("SAMPLED_IDENTITY_VERIFIED_RECHECK_REQUIRED"
                                     if session and session_counts.get(root_pid) == 1
                                     and session.get("backend_start") is not None
                                     and session.get("usename") else
                                     "AMBIGUOUS" if session_counts.get(root_pid, 0) > 1 else
                                     "INCOMPLETE"),
                "transaction_identity_quality": ("CONFIRMED" if transaction_confirmed is True else
                                                  "CONFLICT" if tx_status == IdentityStatus.CONFLICT else
                                                  "UNKNOWN" if transaction_confirmed is None else
                                                  "NO_OPEN_TRANSACTION"),
                "query_start": session.get("query_start") if session else None,
                "wait_event_type": session.get("wait_event_type") if session else None,
                "wait_event": session.get("wait_event") if session else None,
                "current_query": query if state == "active" else None,
                "last_query": query if state != "active" else None,
                "query_reason": None if query else "unavailable or not visible",
                "direct_blocked_count": impact["direct"],
                "indirect_blocked_count": impact["indirect"],
                "blocked_count": impact["total"], "blocked_pids": affected,
                "session_available": session is not None, "manual_action": manual_action}
        manual_action["read_only_checks"] = (
            "复核 pg_stat_activity 的 PID、backend_start、数据库和事务起点。",
            "核对 pg_blocking_pids() 与 pg_locks 中同一资源上的请求及授予状态。",
        )
        manual_action["transaction_risk"] = "终止连接可能使未提交事务回滚，并中断应用请求。"
        roots.append(root)
        references = tuple(ReferenceCommand(
            command,
            "仅供 DBA 人工审核；命令针对采样 PID，执行前须实时复核 backend_start、事务和来源；Toolkit 未执行。"
        ) for command in manual_action["commands"])
        findings.append(Finding("ROOT_BLOCKER", Severity.WARNING, root,
            "确认 PID、连接来源、事务及受影响会话；人工决定处理。", references,
            session=str(root_pid)))
    idle_details: list[dict[str, Any]] = []
    for row in idle:
        pid = _pid(row.get("pid"))
        if pid is None or pid not in session_map:
            continue
        matched_tx_row, _, tx_reason = _transaction_match(row, transactions, transaction_counts)
        if matched_tx_row is None or tx_reason is not None:
            continue
        age = matched_tx_row.get("transaction_age_seconds", row.get("transaction_age_seconds"))
        if not row.get("xact_start") or type(age) is not int:
            continue
        affected = sorted(_descendants(pid, children)) if pid not in identity_issues else []
        detail = {**_session_source(row), "transaction_age_seconds": age,
                  "last_query": row.get("query"), "blocked_pids": affected}
        idle_details.append(detail)
        if affected or age >= settings.idle_transaction_seconds:
            findings.append(Finding("IDLE_IN_TRANSACTION",
                Severity.CRITICAL if affected else Severity.WARNING, detail,
                "事务空闲且未结束；若无当前查询，cancel 可能无作用。联系所属应用确认提交或回滚。"))
    def duration(row: dict[str, Any]) -> int:
        value = row.get("duration_ms")
        return value if type(value) is int else 0

    long.sort(key=duration, reverse=True)
    top_queries = []
    for row in sorted((item for item in active if _pid(item.get("pid")) not in sleep_pids),
                      key=duration, reverse=True)[:settings.slow_top_n]:
        pid = _pid(row.get("pid"))
        query_text = row.get("query")
        top_queries.append({**row,
                            "blocking_pids": graph["parents"].get(str(pid), []) if pid else [],
                            "query_summary": query_text[:500] if isinstance(query_text, str) else None})
    long = [row for row in long if _pid(row.get("pid")) not in sleep_pids]
    if long:
        findings.append(Finding("LONG_RUNNING_SQL", Severity.WARNING,
            {"threshold_seconds": settings.long_running_seconds, "queries": long[:settings.slow_top_n]},
            "核对业务预期耗时及等待，不单凭耗时判断 CPU/IO 根因。"))
    if len(active) >= settings.high_concurrency_threshold:
        findings.append(Finding("HIGH_CONCURRENCY", Severity.WARNING,
            {"active_queries": len(active), "threshold": settings.high_concurrency_threshold},
            "核对应用并发基线；总连接数不是活动 SQL 并发。"))
    relevant_waiting = [row for row in waiting if _pid(row.get("pid")) not in sleep_pids]
    if relevant_waiting:
        findings.append(Finding("WAITING_SQL", Severity.WARNING,
            {"count": len(relevant_waiting), "sessions": relevant_waiting[:settings.slow_top_n]},
            "结合 wait_event_type、wait_event 和阻塞链解释等待。"))
    if incomplete:
        findings.append(Finding("INCOMPLETE_SNAPSHOT", Severity.WARNING,
            {"quality": quality}, "采集失败或截断，不能将未发现的问题视为完整结论。"))
    return PostgreSQLSlowReport(instance, datetime.now(timezone.utc), "slow", tuple(findings),
        redact({"version": version, "concurrency": concurrency,
                "session_capacity": sampled_session_capacity(
                    results, len(sessions), "集群内可见 client backend，排除采集连接", "max_connections"),
                "postgresql_idle_transaction_seconds": settings.idle_transaction_seconds,
                "top_queries": top_queries, "long_running": long[:settings.slow_top_n],
                "active_waits": active_waits,
                "blocking_graph": graph, "shared_blocking_graph": shared, "roots": roots, "idle_transactions": idle_details,
                **({"sync_rep": sync} if sync else {}),
                "sessions": sessions,
                "active_requests": [row for row in active if _pid(row.get("pid")) not in sleep_pids],
                "transactions": transactions,
                "pg_transaction_evidence": {str(pid): row for pid, row in transaction_map.items()},
                "pg_transaction_reasons": {str(pid): reason for pid, (_, _, reason) in matched_transactions.items()
                                           if reason is not None},
                "pg_blocking_evidence": pg_evidence, "pg_lock_wait_events": dict(lock_wait_events),
                "quality": quality, "incomplete": incomplete, "data_visibility": visibility,
                "samples": [{"collector": r.collector_name, "started_at": r.started_at,
                             "finished_at": r.finished_at, "row_count": r.row_count,
                             "truncated": r.truncated, "success": r.success,
                             "error_type": r.error_type, "error_message": r.error_message,
                             "database_error": r.database_error,
                             **({"derived_from": r.derived_from} if isinstance(r, DerivedSample) else {})}
                            for r in results]}))


_LONG_FIELDS = ("pid", "datname", "usename", "application_name", "client_addr", "client_hostname",
                "client_port", "query_start", "state", "wait_event_type", "wait_event", "query",
                "query_truncated", "duration_ms")


def _long_from_sessions(adapter: PostgreSQLAdapter, source: CollectorResult) -> CollectorResult | None:
    if (not source.success or source.truncated or source.database_id != adapter.instance.id
            or source.row_count != len(source.rows) or not source.rows):
        return None
    selected = []
    seen: set[int] = set()
    for row in source.rows:
        pid = _pid(row.get("pid"))
        if pid is None or pid in seen or not row.get("state") or not row.get("backend_start"):
            return None
        seen.add(pid)
        if row["state"] != "active":
            continue
        if (not all(key in row for key in _LONG_FIELDS) or not row["query_start"]
                or type(row["duration_ms"]) is not int or not isinstance(row["query"], str)
                or row["query_truncated"] is not False):
            return None
        if row["duration_ms"] >= adapter.settings.long_running_seconds * 1000:
            selected.append({key: row[key] for key in _LONG_FIELDS})
    selected.sort(key=lambda item: (-item["duration_ms"], item["pid"]))
    sample = derive_sample(source, "long_running", tuple(selected))
    profile = profile_for_adapter(adapter)
    return normalize_slow_result(profile, sample) if profile else sample


def diagnose_slow(adapter: PostgreSQLAdapter) -> PostgreSQLSlowReport:
    version = adapter.get_server_version()
    results: list[CollectorResult] = []
    routed = profile_for_adapter(adapter) is not None
    required = set(required_collectors_for_adapter(
        adapter, ("active_sessions", "long_running", "transactions", "blocking")
    ))
    fatal = required if routed else {"active_sessions", "blocking"}
    for collector in (ActiveSessionsCollector, LongRunningCollector,
                      TransactionsCollector, BlockingCollector):
        reused = _long_from_sessions(adapter, results[0]) if collector is LongRunningCollector else None
        result = reused or collector(adapter).collect(adapter.instance)
        results.append(result)
        if not result.success and result.collector_name in fatal:
            raise ToolkitError(result.error_type or "QueryFailed",
                               result.error_message or "Required sample unavailable.",
                               database_error=result.database_error)
        if not result.success:
            break
    _append_lock_evidence(adapter, results)
    postgresql_sync.collect_sync(adapter, results)
    report = build_slow_report(adapter.instance, tuple(results), adapter.settings,
                               version, tuple(required), optional_collectors_for_adapter(adapter))
    report.details["effective_connection"] = dict(adapter.ssl_evidence)
    return report


_STAGED_COLLECTORS = {
    "active_sessions": ActiveSessionsCollector,
    "long_running": LongRunningCollector,
    "transactions": TransactionsCollector,
    "blocking": BlockingCollector,
}


def _append_lock_evidence(adapter: PostgreSQLAdapter, results: list[CollectorResult]) -> None:
    blocking = next((result for result in results if result.collector_name == "blocking"), None)
    if blocking is None or any(result.collector_name == "blocking_locks" for result in results):
        return
    if not blocking.success or not blocking.rows:
        return
    started_at = datetime.now(timezone.utc)
    try:
        evidence = collect_blocking_locks(adapter, blocking)
    except (ToolkitError, ValidationError, OSError) as exc:
        error_type, reason = (
            ("REGISTRY_MISSING", "The scoped PostgreSQL lock SQL or metadata file is missing.")
            if isinstance(exc, FileNotFoundError) else
            ("REGISTRY_INVALID", str(exc))
            if isinstance(exc, ValidationError) else
            (exc.error_type, str(exc)) if isinstance(exc, ToolkitError) else
            ("QUERY_FAILED", "The scoped PostgreSQL lock evidence could not be collected.")
        )
        evidence = CollectorResult(adapter.instance.id, "blocking_locks", started_at,
                                   datetime.now(timezone.utc), 0.0, (), 0, False, False,
                                   error_type, reason,
                                   exc.database_error_payload() if isinstance(exc, ToolkitError) else None)
    if evidence is not None:
        results.append(evidence)


def collect_slow_phase(adapter: PostgreSQLAdapter, names: tuple[str, ...],
                       existing: tuple[CollectorResult, ...] = ()) -> tuple[CollectorResult, ...]:
    prior = {item.collector_name: item for item in existing}
    if ("long_running" in names and "long_running" not in prior and "active_sessions" in prior
            and all(item.success and not item.truncated for item in existing)):
        reused = _long_from_sessions(adapter, prior["active_sessions"])
        if reused:
            existing = (*existing, reused)
    collected = collect_slow_slots(adapter, names, existing, _STAGED_COLLECTORS)
    results = list(collected)
    if "blocking" in names and results and results[-1].success:
        _append_lock_evidence(adapter, results)
    if existing:
        postgresql_sync.collect_sync(adapter, results)
    return tuple(results)


def build_slow_phase_report(adapter: PostgreSQLAdapter, results: tuple[CollectorResult, ...],
                            *, emergency: bool, version: str) -> PostgreSQLSlowReport:
    results = asset_samples(adapter.instance, results)
    required = (emergency_collectors_for_adapter(adapter) if emergency else
                required_collectors_for_adapter(adapter, ("active_sessions", "long_running", "transactions", "blocking")))
    optional = () if emergency else optional_collectors_for_adapter(adapter)
    report = build_slow_report(adapter.instance, results, adapter.settings, version,
                               required, optional)
    core = emergency_collectors_for_adapter(adapter)
    by_name = {item.collector_name: item for item in results}
    complete = all(name in by_name and by_name[name].success and not by_name[name].truncated
                   for name in core)
    full_complete = all(name in by_name and by_name[name].success and not by_name[name].truncated
                        for name in required + optional)
    if "blocking_locks" in by_name:
        full_complete = full_complete and _collector_complete(by_name, "blocking_locks")
    if "sync_rep" in report.details:
        full_complete = full_complete and report.details["sync_rep"]["complete"]
        optional += ("sync_rep",)
    report.details.update({"diagnostic_phase": "EMERGENCY" if emergency else "FINAL",
                           "emergency_evidence_complete": complete,
                           "emergency_evidence_status": "COMPLETE" if complete else "INCOMPLETE",
                           "full_profile_evidence_complete": full_complete if not emergency else False,
                           "full_profile_evidence_status": "PENDING" if emergency else
                           "COMPLETE" if full_complete else "PARTIAL",
                           "supplemental_not_collected": tuple(
                               name for name in required + optional if name not in by_name) if emergency else ()})
    record_slow_gaps(report.details, adapter, emergency)
    return report
