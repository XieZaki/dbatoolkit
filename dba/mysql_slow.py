"""Evidence-only MySQL slow diagnosis with transaction-backed idle findings."""

import copy
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from dba.blocking import (
    NativeEdge,
    asset_samples,
    numeric_blocking_graph,
    project_topology,
    reachable,
    shared_graph,
    shared_root_eligible,
)
from dba.collectors import CollectorResult
from dba.core import DatabaseInstance, DiagnosticReport, Finding, ReferenceCommand, Severity
from dba.errors import ToolkitError
from dba.logging import redact
from dba.mysql import MySQLAdapter
from dba.mysql_collectors import (
    ActiveRequestsCollector,
    ActiveSessionsCollector,
    BlockingCollector,
    TransactionsCollector,
    collect_recent_statements,
)
from dba.settings import MySQLSettings
from dba.slow_profiles import (
    collection_completeness,
    emergency_collectors_for_adapter,
    optional_collectors_for_adapter,
    profile_for_adapter,
    required_collectors_for_adapter,
    sampled_session_capacity,
    slow_reconnect_failure,
)
from dba.sql_text_evidence import record_sql_text_evidence


@dataclass(frozen=True)
class MySQLSlowReport(DiagnosticReport):
    details: dict[str, Any] = field(default_factory=dict)


def mysql_innodb_waits(details: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return identity-matched InnoDB transaction waits, without inferring graph edges."""
    return {str(pid): tx for pid, tx in details.get("mysql_session_transactions", {}).items()
            if tx.get("trx_state") == "LOCK WAIT"}


def _pid(value: Any) -> int | None:
    return value if type(value) is int and value > 0 else None


def _trx_identity(value: Any) -> str | None:
    if type(value) not in (int, str):
        return None
    text = str(value)
    return text.lstrip("0") or None if text.isascii() and text.isdecimal() else None


def _lock_side(row: dict[str, Any], prefix: str) -> dict[str, Any]:
    side = {field: row.get(f"{prefix}_{field}") for field in (
        "lock_id", "lock_type", "lock_mode", "lock_status", "object_schema", "object_name",
        "qualified_object", "partition_name", "index_name")}
    if side["object_name"] or side["qualified_object"]:
        side.update(resolution_status="AVAILABLE", resolution_reason=None)
    else:
        side.update(resolution_status="NOT_COLLECTED",
                    resolution_reason="原生锁行已变化或未返回对象字段")
    return side


def _descendants(root: int, children: dict[int, set[int]]) -> set[int]:
    return reachable(root, children)


_STANDALONE_SLEEP = re.compile(r"^\s*SELECT\s+SLEEP\s*\(\s*[^()]+\s*\)\s*;?\s*$", re.IGNORECASE)


def _standalone_sleep(row: dict[str, Any]) -> bool:
    sql = row.get("sql_text")
    state = row.get("state_name")
    return (isinstance(sql, str) and _STANDALONE_SLEEP.fullmatch(sql) is not None
            and isinstance(state, str) and state.casefold() == "user sleep")


def build_slow_report(instance: DatabaseInstance, results: tuple[CollectorResult, ...],
                      settings: MySQLSettings, version: str,
                      statement_script: str = "active_requests",
                      required_collectors: tuple[str, ...] =
                      ("active_sessions", "active_requests", "transactions", "blocking"),
                      optional_collectors: tuple[str, ...] = ()) -> MySQLSlowReport:
    results = asset_samples(instance, results)
    by_name = {result.collector_name: result for result in results}

    def rows(name: str) -> list[dict[str, Any]]:
        result = by_name.get(name)
        return [dict(row) for row in result.rows] if result and result.success else []

    sessions = rows("active_sessions")
    requests = [{**row, "request_kind": "ACTIVE_WAIT",
                 "request_interpretation": "明确的独立 SELECT SLEEP 主动等待；耗时不代表数据库资源瓶颈"}
                if _standalone_sleep(row) else row for row in rows("active_requests")]
    transactions = rows("transactions")
    blocking = rows("blocking")
    session_id_counts = Counter(_pid(row.get("processlist_id")) for row in sessions)
    thread_counts = Counter(_pid(row.get("thread_id")) for row in sessions)
    transaction_pid_counts = Counter(_pid(row.get("trx_mysql_thread_id")) for row in transactions)
    session_map = {pid: row for row in sessions
                   if (pid := _pid(row.get("processlist_id"))) is not None and session_id_counts[pid] == 1}
    requests_by_pid: dict[int, list[dict[str, Any]]] = {}
    for request in requests:
        record_sql_text_evidence(request, "sql_text_truncated")
        pid = _pid(request.get("processlist_id"))
        session_thread = _pid(session_map.get(pid or 0, {}).get("thread_id"))
        request_thread = _pid(request.get("thread_id"))
        status = ("IDENTITY_INCOMPLETE" if session_thread is None or request_thread is None else
                  "IDENTITY_CONFLICT" if session_thread != request_thread else "MATCHED")
        request["request_session_identity"] = status
        if pid is not None and status == "MATCHED":
            requests_by_pid.setdefault(pid, []).append(request)
    transaction_map: dict[int, dict[str, Any]] = {}
    transaction_reasons: dict[str, str] = {}
    for tx in transactions:
        pid = _pid(tx.get("trx_mysql_thread_id"))
        if pid is None:
            continue
        session_identity = session_map.get(pid, {})
        thread = _pid(session_identity.get("thread_id"))
        session_trx = _trx_identity(session_identity.get("transaction_id"))
        tx_id = _trx_identity(tx.get("trx_id"))
        session_started = session_identity.get("transaction_started_at")
        if (transaction_pid_counts[pid] != 1 or thread is None or thread_counts[thread] != 1
                or tx.get("thread_id") != thread or tx_id is None or
                (session_trx is not None and session_trx != tx_id)
                or (session_started is not None and session_started != tx.get("trx_started"))):
            transaction_reasons[str(pid)] = "Conflicting or incomplete connection, thread or transaction identity."
            continue
        transaction_map[pid] = tx

    conflicting_sessions: set[int] = set()
    unverified_sessions: set[int] = set()
    verified_sessions: set[int] = set()
    lock_edges: list[dict[str, Any]] = []
    for row in blocking:
        blocked, blocker = _pid(row.get("blocked_pid")), _pid(row.get("blocker_pid"))
        conflict = False
        incomplete_identity = False
        for pid, prefix in ((blocked, "blocked"), (blocker, "blocker")):
            if pid is None:
                continue
            native_thread = _pid(row.get(f"{prefix}_thread_id"))
            native_tx = _trx_identity(row.get(f"{prefix}_transaction_id"))
            session_identity = session_map.get(pid, {})
            tx_id = _trx_identity(transaction_map.get(pid, {}).get("trx_id"))
            session_tx = _trx_identity(session_identity.get("transaction_id"))
            if (session_id_counts[pid] > 1
                    or (native_thread is not None and session_identity
                        and (sampled_thread := _pid(session_identity.get("thread_id"))) is not None
                        and sampled_thread != native_thread)
                    or (native_tx is not None and any(value is not None and value != native_tx
                                                       for value in (tx_id, session_tx)))):
                conflict = True
                conflicting_sessions.add(pid)
            elif native_thread is None or not _pid(session_identity.get("thread_id")):
                incomplete_identity = True
                unverified_sessions.add(pid)
            else:
                verified_sessions.add(pid)
        lock_edges.append({
            "blocked_pid": blocked, "blocker_pid": blocker, "engine": row.get("lock_engine"),
            **{key: row.get(key) for key in ("blocked_thread_id", "blocker_thread_id",
                                            "blocked_transaction_id", "blocker_transaction_id")},
            "requested": _lock_side(row, "requested"), "held": _lock_side(row, "held"),
            "edge_evidence_status": ("AMBIGUOUS" if conflict else
                                     "IDENTITY_INCOMPLETE" if incomplete_identity else
                                     "AVAILABLE" if blocked and blocker and blocked != blocker else "UNKNOWN"),
        })
    # Recheck all edges after examining the entire sample. A reused connection
    # cannot become valid again merely because its later row matched the ID.
    for pid in conflicting_sessions:
        transaction_map.pop(pid, None)
        transaction_reasons[str(pid)] = "Conflicting transaction or thread identity across lock and session samples."
    for edge in lock_edges:
        if edge["blocked_pid"] in conflicting_sessions or edge["blocker_pid"] in conflicting_sessions:
            edge["edge_evidence_status"] = "AMBIGUOUS"
    graph = numeric_blocking_graph([edge for edge in lock_edges if edge["edge_evidence_status"] != "AMBIGUOUS"])
    if conflicting_sessions:
        graph["identity_conflicts"] = sorted(conflicting_sessions)
        graph["anomalies"].append({"reason": "Lock edge identity conflicts with the session or transaction sample."})
    blocking_sample = by_name.get("blocking")
    session_sample = by_name.get("active_sessions")
    blocking_error = blocking_sample.database_error if blocking_sample else None
    blocking_status = ("NOT_COLLECTED" if blocking_sample is None else
                       "PERMISSION_DENIED" if (blocking_error or {}).get("error_category") == "PERMISSION_DENIED" else
                       "QUERY_FAILED" if not blocking_sample.success else
                       "TRUNCATED" if blocking_sample.truncated else
                       "AMBIGUOUS" if graph["anomalies"] else
                       "PARTIAL" if session_sample is None or not session_sample.success
                       or session_sample.truncated else "AVAILABLE")
    shared = shared_graph(
        instance, results,
        ((str(pid), row) for row in sessions if (pid := _pid(row.get("processlist_id"))) is not None),
        (NativeEdge(str(blocker) if (blocker := _pid(edge.get("blocker_pid"))) else None,
                    str(waiter) if (waiter := _pid(edge.get("blocked_pid"))) else None,
                    "blocking", {**native, "lock_evidence": edge},
                    {"AMBIGUOUS": "IDENTITY_CONFLICT", "IDENTITY_INCOMPLETE": "IDENTITY_INCOMPLETE"}
                    .get(edge["edge_evidence_status"], "OBSERVED"))
         for native, edge in zip(blocking, lock_edges, strict=True)),
        conflicted=map(str, conflicting_sessions),
        identity_unverified=map(str, unverified_sessions - verified_sessions),
        limited=blocking_status != "AVAILABLE",
        limits=graph["anomalies"],
    )
    project_topology(graph, shared)
    if blocking_status == "AVAILABLE" and shared["completeness"] != "COMPLETE":
        blocking_status = "PARTIAL"
    children = {int(pid): set(links) for pid, links in graph["children"].items()}
    blocked_pids = {pid for links in children.values() for pid in links if type(pid) is int}
    innodb_wait_pids = {pid for pid, row in transaction_map.items() if row.get("trx_state") == "LOCK WAIT"}
    waiting = [row for row in requests if row.get("current_wait") or
               (row["request_session_identity"] == "MATCHED"
                and row.get("processlist_id") in blocked_pids | innodb_wait_pids)]
    active_waits = [row for row in requests if row.get("request_kind") == "ACTIVE_WAIT"]
    idle = [row for row in sessions if row.get("command_name") == "Sleep"
            and _pid(row.get("processlist_id")) in transaction_map]
    limited = statement_script != "active_requests"
    quality = [f"{r.collector_name}: {'failed' if not r.success else 'truncated' if r.truncated else 'ok'}"
               for r in results]
    if limited:
        quality.append("active_requests: events_waits_current consumer is disabled; reviewed fallback returns NULL current_wait" if
                       statement_script == "active_requests_no_waits" else
                       "active_requests: statement consumer unavailable; fallback lacks statement timer, rows and wait detail")
    incomplete, visibility = collection_completeness(results, required_collectors, optional_collectors)
    if limited and visibility == "FULL":
        # The compatibility statement remains usable, but it omits wait detail;
        # expose reduced visibility without treating successful core queries as
        # a failed diagnosis.
        visibility = "PARTIAL"
    concurrency = {"total_connections": len(sessions), "active_statements": len(requests),
                   "running_statements": len(requests) - len(waiting),
                   "waiting_statements": len(waiting),
                   "blocked_sessions": len(blocked_pids) if blocked_pids or blocking_status == "AVAILABLE" else None,
                   "innodb_lock_wait_sessions": len(innodb_wait_pids) if innodb_wait_pids else None,
                   "active_transactions": len(transactions), "idle_transactions": len(idle)}
    findings: list[Finding] = []
    if blocked_pids:
        findings.append(Finding("BLOCKING", Severity.CRITICAL,
            {"blocked_count": len(blocked_pids), "edges": graph["children"],
             "blocking_evidence_status": blocking_status},
            "核对锁等待链和事务状态；顺序采样可能发生变化。"))
    if graph["anomalies"]:
        findings.append(Finding("BLOCKING_GRAPH_ANOMALY", Severity.WARNING,
            {"anomalies": graph["anomalies"]}, "阻塞图有无效边或循环；重新采样。"))
    roots: list[dict[str, Any]] = []
    impact_by_node = {row["node"]: row for row in shared["impact"]}
    for root_pid in graph["roots"]:
        impact = impact_by_node[str(root_pid)]
        session = session_map.get(root_pid)
        tx = transaction_map.get(root_pid, {})
        affected = sorted(_descendants(root_pid, children))
        current_sql = None
        historical_sql = None
        historical_reason = "MySQL current snapshots do not prove the last completed SQL"
        matching = requests_by_pid.get(root_pid, [])
        if session and session.get("command_name") != "Sleep":
            current_sql = session.get("sql_text")
            if not current_sql and len(matching) == 1:
                current_sql = matching[0].get("sql_text")
        elif session and session.get("command_name") == "Sleep" and len(matching) == 1:
            text = matching[0].get("sql_text")
            if isinstance(text, str) and text:
                historical_sql = text
                historical_reason = (
                    "上一条 SQL（历史记录，不是当前执行语句）。事务归属未证实，不能据此认定持锁语句。"
                )
        root = {"processlist_id": root_pid, "thread_id": session.get("thread_id") if session else None,
                "user_name": session.get("user_name") if session else None,
                "host_raw": session.get("host_raw") if session else None,
                "host_ip": session.get("host_ip") if session else None,
                "database_name": session.get("database_name") if session else None,
                "command_name": session.get("command_name") if session else None,
                "state_name": session.get("state_name") if session else None,
                "current_sql": current_sql, "last_sql": historical_sql,
                "last_sql_reason": historical_reason,
                "last_sql_source": "matched_request" if historical_sql else None,
                "last_sql_thread_id": session.get("thread_id") if historical_sql and session else None,
                "last_sql_event_id": None,
                "last_sql_identity_status": "MATCHED" if historical_sql else None,
                "trx_id": tx.get("trx_id"), "transaction_id": tx.get("trx_id"),
                "transaction_identity_quality": "UNKNOWN",
                "transaction_age_seconds": tx.get("transaction_age_seconds"),
                "trx_state": tx.get("trx_state"), "trx_started": tx.get("trx_started"),
                "trx_tables_locked": tx.get("trx_tables_locked"),
                "trx_rows_locked": tx.get("trx_rows_locked"),
                "trx_rows_modified": tx.get("trx_rows_modified"),
                "blocked_count": impact["total"], "direct_blocked_count": impact["direct"],
                "indirect_blocked_count": impact["indirect"],
                "blocked_pids": affected,
                "session_available": session is not None}
        root["root_evidence_status"] = "ROOT_BLOCKER_CANDIDATE" if blocking_status != "AVAILABLE" else "OBSERVED"
        roots.append(root)
        # KILL targets PROCESSLIST_ID (the connection ID), never THREAD_ID or trx_id.
        # Wait-event / full-profile visibility is optional context and does not
        # invalidate an independently confirmed data_lock_waits root.
        core_names = ("active_sessions", "transactions", "blocking")
        core_evidence_complete = all(
            by_name.get(name) is not None and by_name[name].success and not by_name[name].truncated
            for name in core_names
        )
        transaction = transaction_map.get(root_pid, {})
        transaction_available = bool(transaction)
        transaction_id = transaction.get("trx_id")
        transaction_id_valid = transaction_id not in (None, "", 0, "0", "UNKNOWN", "N/A")
        tx_identity_conflict = (
            str(root_pid) in transaction_reasons
            or transaction_pid_counts.get(root_pid, 0) > 1
            or session_id_counts.get(root_pid, 0) != 1
            or transaction_available and session
            and transaction.get("thread_id") is not None and session.get("thread_id") is not None
            and transaction.get("thread_id") != session.get("thread_id")
        )
        if transaction_available and transaction_id_valid and not tx_identity_conflict \
                and _pid(transaction.get("trx_mysql_thread_id")) == root_pid:
            root["transaction_identity_quality"] = "VERIFIED"
        elif tx_identity_conflict:
            root["transaction_identity_quality"] = "AMBIGUOUS"
        elif transaction_available:
            root["transaction_identity_quality"] = "IDENTITY_INCOMPLETE"
        identity_fields_present = bool(
            session and session.get("user_name") not in (None, "")
            and "host_raw" in session and transaction_available
            and transaction_id_valid
            and _pid(transaction.get("trx_mysql_thread_id")) == root_pid
        )
        missing_core = [name for name in core_names if by_name.get(name) is None
                        or not by_name[name].success or by_name[name].truncated]
        suppression_reason: str | None = None
        if graph["anomalies"]:
            suppression_reason = "Blocking graph contains anomalies."
        elif not core_evidence_complete:
            suppression_reason = "Required evidence unavailable or truncated: " + ", ".join(missing_core)
        elif tx_identity_conflict:
            suppression_reason = "Conflicting or duplicate connection/transaction identity."
        elif session is None:
            suppression_reason = "Missing active_sessions row for PROCESSLIST_ID."
        elif session.get("user_name") in (None, ""):
            suppression_reason = "Missing session identity field: user_name."
        elif "host_raw" not in session:
            suppression_reason = "Missing session identity field: host_raw."
        elif not transaction_available:
            suppression_reason = "Missing InnoDB transaction for trx_mysql_thread_id."
        elif _pid(transaction.get("trx_mysql_thread_id")) != root_pid:
            suppression_reason = "trx_mysql_thread_id does not match PROCESSLIST_ID."
        elif not transaction_id_valid:
            suppression_reason = "Missing or invalid transaction identity field: trx_id."
        elif not identity_fields_present:
            suppression_reason = "Root connection and its open InnoDB transaction could not be matched."
        elif not shared_root_eligible(shared, str(root_pid)):
            suppression_reason = "Shared blocking graph lacks complete core root evidence."
        references = ((ReferenceCommand(
            f"KILL CONNECTION {root_pid};",
            "仅供 DBA 人工审核；终止整个连接并释放其事务锁；Toolkit 未执行。",
        ),) if suppression_reason is None else ())
        root["manual_action"] = {
            "status": "AVAILABLE" if references else "SUPPRESSED",
            "target_type": "PROCESSLIST_ID",
            "target": root_pid if references else None,
            "reason": suppression_reason,
            "identity_evidence": {
                "processlist_id": root_pid,
                "thread_id": session.get("thread_id") if session else None,
                "trx_id": transaction_id if transaction_available else None,
                "trx_mysql_thread_id": (transaction.get("trx_mysql_thread_id")
                                        if transaction_available else None),
                "trx_started": transaction.get("trx_started") if transaction_available else None,
            },
            "identity_rule": (
                "Recheck PROCESSLIST_ID, THREAD_ID, trx_id, any available trx_started, and direct lock evidence."
            ),
            "recheck_required": True,
            "toolkit_executed": False,
            "read_only_checks": (
                "核对 performance_schema.threads 中的连接号与线程号及会话状态。",
                "重新查看 information_schema.innodb_trx 的事务 ID、起点和状态。",
                "用当前版本的 InnoDB 锁等待视图复核直接边及双方原生锁 ID。",
            ),
            "transaction_risk": "事务回滚可能耗时并增加 I/O，业务请求可能失败或重试。",
        }
        findings.append(Finding("ROOT_BLOCKER", Severity.WARNING, root,
            "重新核对连接身份及回滚影响；本参考使用 PROCESSLIST_ID 终止整个连接。",
            references, session=str(root_pid)))
    idle_details: list[dict[str, Any]] = []
    for session in idle:
        pid = _pid(session.get("processlist_id"))
        if pid is None:
            continue
        tx = transaction_map[pid]
        age = tx.get("transaction_age_seconds")
        if type(age) is not int or not tx.get("trx_started"):
            continue
        affected = sorted(_descendants(pid, children))
        detail = {"processlist_id": pid, "transaction_age_seconds": age,
                  "thread_id": session.get("thread_id"),
                  "user_name": session.get("user_name"), "host_raw": session.get("host_raw"),
                  "host_ip": session.get("host_ip"), "database_name": session.get("database_name"),
                  "current_sql": None, "last_sql": None,
                  "last_sql_reason": "unavailable from current monitoring snapshots",
                  "blocked_pids": affected, "trx_rows_locked": tx.get("trx_rows_locked"),
                  "trx_rows_modified": tx.get("trx_rows_modified")}
        idle_details.append(detail)
        if pid in graph["roots"] or age >= settings.idle_transaction_seconds:
            findings.append(Finding("IDLE_TRANSACTION",
                Severity.CRITICAL if affected else Severity.WARNING, detail,
                "Sleep 且 InnoDB 事务未结束；KILL QUERY 通常无当前语句可取消，请联系应用确认提交或回滚。"))

    def duration(row: dict[str, Any]) -> int:
        value = row.get("duration_ms")
        return value if type(value) is int else 0

    ranked = sorted(requests, key=duration, reverse=True)
    top_queries = []
    for row in ranked[:settings.slow_top_n]:
        pid = _pid(row.get("processlist_id"))
        sql_text = row.get("sql_text")
        top_queries.append({**row,
                            "blocking_pids": graph["parents"].get(str(pid), [])
                            if pid and row["request_session_identity"] == "MATCHED" else [],
                            "sql_summary": sql_text[:500] if isinstance(sql_text, str) else None})
    long = [row for row in ranked if duration(row) >= settings.long_running_seconds * 1000]
    if long:
        findings.append(Finding("LONG_RUNNING_SQL", Severity.WARNING,
            {"threshold_seconds": settings.long_running_seconds, "queries": long[:settings.slow_top_n]},
            "核对业务预期耗时及等待，不单凭耗时推断 CPU/IO 根因。"))
    if len(requests) >= settings.high_concurrency_threshold:
        findings.append(Finding("HIGH_CONCURRENCY", Severity.WARNING,
            {"active_statements": len(requests), "threshold": settings.high_concurrency_threshold},
            "核对应用并发基线；连接数不等于正在执行的 SQL 数。"))
    if waiting:
        findings.append(Finding("WAITING_SQL", Severity.WARNING,
            {"count": len(waiting), "queries": waiting[:settings.slow_top_n]},
            "结合当前等待和锁链核对；等待事件并非完整根因。"))
    if incomplete:
        findings.append(Finding("INCOMPLETE_SNAPSHOT", Severity.WARNING,
            {"quality": quality}, "采集失败、截断或降级，不能将未发现的问题视为完整结论。"))
    blocked_victims: list[dict[str, Any]] = []
    request_by_pid = {pid: matches[0] for pid, matches in requests_by_pid.items() if len(matches) == 1}
    parent_map = {int(pid): {int(value) for value in values}
                  for pid, values in graph["parents"].items()}
    root_ids = set(graph["roots"])
    victim_pids = sorted(blocked_pids)
    for pid in victim_pids:
        direct = sorted(parent_map.get(pid, ()))
        ancestors = set(direct)
        pending = list(direct)
        while pending:
            current = pending.pop()
            if current in ancestors and current not in root_ids:
                parents = parent_map.get(current, set())
                fresh = parents - ancestors
                ancestors.update(fresh)
                pending.extend(fresh)
        root_candidates = sorted(root_ids & ancestors)
        root_blocker_id = root_candidates[0] if len(root_candidates) == 1 else None
        request = request_by_pid.get(pid, {})
        blocked_victims.append({
            "processlist_id": pid,
            "direct_blocker_id": direct[0] if len(direct) == 1 else None,
            "direct_blocker_ids": direct,
            "root_blocker_id": root_blocker_id if blocking_status == "AVAILABLE" else None,
            "root_candidate_ids": root_candidates,
            "innodb_lock_wait_ms": transaction_map.get(pid, {}).get("innodb_lock_wait_ms"),
            "duration_ms": duration(request),
            "wait_detail_available": bool(request.get("current_wait")),
            "request_kind": "BLOCKED_VICTIM",
        })
    return MySQLSlowReport(instance, datetime.now(timezone.utc), "slow", tuple(findings),
        redact({"version": version, "concurrency": concurrency,
                "session_capacity": sampled_session_capacity(
                    results, len(sessions), "服务器内可见前台连接，排除采集连接", "@@GLOBAL.max_connections"),
                "top_queries": top_queries, "long_running": long[:settings.slow_top_n],
                "blocking_graph": graph, "shared_blocking_graph": shared, "roots": roots, "transactions": transactions,
                "mysql_blocking_evidence": {"status": blocking_status, "edges": lock_edges,
                                            "reason": blocking_sample.error_message if blocking_sample else None,
                                            "sample_started_at": blocking_sample.started_at if blocking_sample else None,
                                            "sample_finished_at": blocking_sample.finished_at if blocking_sample else None},
                "mysql_session_transactions": {str(pid): tx for pid, tx in transaction_map.items()},
                "mysql_transaction_reasons": transaction_reasons,
                "idle_transactions": idle_details, "sessions": sessions,
                "active_requests": requests, "blocked_victims": blocked_victims,
                "active_waits": active_waits,
                "quality": quality, "incomplete": incomplete, "data_visibility": visibility,
                "wait_detail_status": "UNAVAILABLE" if limited else "AVAILABLE",
                "wait_detail_reason": ("Performance Schema events_waits_current consumer is disabled; the approved active_requests_no_waits Registry query intentionally projects NULL AS current_wait. No consumer or server setting was changed."
                                       if statement_script == "active_requests_no_waits" else
                                       "Statement instrumentation is unavailable in the selected compatibility query."
                                       if statement_script == "active_requests_basic" else None),
                "samples": [{"collector": r.collector_name, "started_at": r.started_at,
                             "finished_at": r.finished_at, "row_count": r.row_count,
                             "truncated": r.truncated, "success": r.success,
                             "error_type": r.error_type, "error_message": r.error_message,
                             "database_error": r.database_error} for r in results]}))


def publish_mysql_recent_history(report: MySQLSlowReport, rows: list[Any] | tuple[Any, ...],
                                 elapsed_ms: float | None = None) -> None:
    """Attach recent SQL evidence and bind it before any report consumer runs."""
    report.details["recent_statements"] = copy.deepcopy(list(rows))
    if elapsed_ms is not None:
        report.details["recent_statements_elapsed_ms"] = elapsed_ms
    bind_mysql_recent_history(report.details)


def _withhold_ambiguous_history(samples: list[Any], processlist_id: Any, thread_id: int,
                                event_id: int) -> None:
    """Remove SQL text when one event id has more than one statement."""
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            continue
        statements = sample.get("statements")
        if not isinstance(statements, list):
            continue
        replaced: list[Any] = []
        changed = False
        for statement in statements:
            if (isinstance(statement, dict)
                    and str(statement.get("session_id", processlist_id)) == str(processlist_id)
                    and statement.get("thread_id") == thread_id
                    and statement.get("event_id") == event_id):
                statement = dict(statement)
                statement.pop("sql_text", None)
                statement.pop("sql_text_redacted", None)
                statement["sql_withheld_reason"] = "AMBIGUOUS_EVENT_ID"
                changed = True
            replaced.append(statement)
        if changed:
            sample = dict(sample)
            sample["statements"] = replaced
            samples[index] = sample


def bind_mysql_recent_history(details: dict[str, Any]) -> None:
    """Copy one verified recent statement onto each root.

    HTML, CLI, JSON and Incident then read the same root fields. The newest
    event is the greatest EVENT_ID. Equal EVENT_ID values are ambiguous and
    do not select a SQL text. Another THREAD_ID cannot qualify.
    """
    roots = details.get("roots")
    if not isinstance(roots, list):
        return
    samples = details.get("recent_statements")
    samples = samples if isinstance(samples, list) else []
    for root in roots:
        if not isinstance(root, dict):
            continue
        preserved = root.get("last_sql") if root.get("last_sql_source") == "matched_request" else None
        thread_id = root.get("thread_id")
        processlist_id = root.get("processlist_id")
        if type(thread_id) is not int or processlist_id is None:
            root["last_sql_identity_status"] = "IDENTITY_INCOMPLETE"
            root["last_sql_reason"] = "缺少可核验的连接或线程"
            continue
        matched: list[tuple[int, str]] = []
        blocked_reason = None
        status_reasons = {
            "CONSUMER_DISABLED": "语句历史 consumer 未启用",
            "NO_HISTORY_ROWS": "当前线程没有可见历史记录",
            "THREAD_NOT_CURRENT": "采样线程已变化",
            "IDENTITY_AMBIGUOUS": "历史证据身份不匹配",
            "IDENTITY_INCOMPLETE": "缺少可核验的连接或线程",
        }
        for sample in samples:
            if not isinstance(sample, dict):
                continue
            status = sample.get("evidence_status")
            if status not in (None, "AVAILABLE"):
                blocked_reason = status_reasons.get(str(status), str(status))
                continue
            if sample.get("session_id") is not None and str(sample.get("session_id")) != str(processlist_id):
                continue
            sample_thread = sample.get("thread_id")
            if type(sample_thread) is int and sample_thread != thread_id:
                continue
            statements = sample.get("statements")
            if not isinstance(statements, list):
                continue
            for statement in statements:
                if not isinstance(statement, dict):
                    continue
                if str(statement.get("session_id", processlist_id)) != str(processlist_id):
                    continue
                if statement.get("thread_id") != thread_id:
                    continue
                if statement.get("evidence_status") not in (None, "AVAILABLE"):
                    continue
                event_id = statement.get("event_id")
                text = statement.get("sql_text_redacted")
                if not isinstance(text, str) or not text:
                    text = statement.get("sql_text")
                if type(event_id) is not int or event_id <= 0 or not isinstance(text, str) or not text:
                    continue
                matched.append((event_id, text))
        if not matched:
            if isinstance(preserved, str) and preserved:
                root["last_sql"] = preserved
                root["last_sql_source"] = "matched_request"
                root["last_sql_thread_id"] = thread_id
                root["last_sql_identity_status"] = "MATCHED"
                root["last_sql_reason"] = (
                    "上一条 SQL（历史记录，不是当前执行语句）。事务归属未证实，不能据此认定持锁语句。"
                )
                continue
            root["last_sql"] = None
            root["last_sql_source"] = None
            root["last_sql_event_id"] = None
            root["last_sql_identity_status"] = "NO_HISTORY"
            root["last_sql_reason"] = blocked_reason or "未采集历史记录"
            continue
        by_event: dict[int, set[str]] = {}
        for event_id, text in matched:
            by_event.setdefault(event_id, set()).add(text)
        event_id = max(by_event)
        texts = by_event[event_id]
        if len(texts) != 1:
            root["last_sql"] = None
            root["last_sql_source"] = "recent_statements"
            root["last_sql_thread_id"] = thread_id
            root["last_sql_event_id"] = event_id
            root["last_sql_identity_status"] = "AMBIGUOUS_EVENT_ID"
            root["last_sql_reason"] = (
                "AMBIGUOUS_EVENT_ID：同一 THREAD_ID 的最大 EVENT_ID 对应多条无法区分的历史 SQL"
            )
            _withhold_ambiguous_history(samples, processlist_id, thread_id, event_id)
            continue
        root["last_sql"] = next(iter(texts))
        root["last_sql_source"] = "recent_statements"
        root["last_sql_thread_id"] = thread_id
        root["last_sql_event_id"] = event_id
        root["last_sql_identity_status"] = "MATCHED"
        root["last_sql_reason"] = (
            "上一条 SQL（历史记录，不是当前执行语句）。事务归属未证实，不能据此认定持锁语句。"
        )


def diagnose_slow(adapter: MySQLAdapter) -> MySQLSlowReport:
    version = adapter.get_server_version()
    results: list[CollectorResult] = []
    routed = profile_for_adapter(adapter) is not None
    required = set(required_collectors_for_adapter(
        adapter, ("active_sessions", "active_requests", "transactions", "blocking")
    ))
    fatal = required if routed else {"active_sessions", "blocking"}
    for collector in (ActiveSessionsCollector, ActiveRequestsCollector,
                      TransactionsCollector, BlockingCollector):
        result = collector(adapter).collect(adapter.instance)
        results.append(result)
        if not result.success and result.collector_name in fatal:
            raise ToolkitError(result.error_type or "QueryFailed",
                               result.error_message or "Required sample unavailable.",
                               database_error=result.database_error)
        if not result.success:
            break
    report = build_slow_report(adapter.instance, tuple(results), adapter.settings,
                               version, adapter.statement_script, tuple(required),
                               optional_collectors_for_adapter(adapter))
    by_name = {item.collector_name: item for item in results}
    core_complete = all(name in by_name and by_name[name].success and not by_name[name].truncated
                        for name in emergency_collectors_for_adapter(adapter))
    if core_complete:
        recent = collect_recent_statements(adapter, report)
        results.append(recent)
        report = build_slow_report(adapter.instance, tuple(results), adapter.settings,
                                   version, adapter.statement_script, tuple(required),
                                   optional_collectors_for_adapter(adapter))
        publish_mysql_recent_history(report, recent.rows, recent.elapsed_ms)
    else:
        report.details["recent_statements"] = [{
            "evidence_status": "NOT_COLLECTED_CORE_INCOMPLETE",
            "reason": "Required emergency evidence was incomplete; recent SQL was not queried.",
            "statements": [],
        }]
    return report


_STAGED_COLLECTORS = {
    "active_sessions": ActiveSessionsCollector,
    "active_requests": ActiveRequestsCollector,
    "transactions": TransactionsCollector,
    "blocking": BlockingCollector,
}


def collect_slow_phase(adapter: MySQLAdapter, names: tuple[str, ...],
                       existing: tuple[CollectorResult, ...] = ()) -> tuple[CollectorResult, ...]:
    results = list(existing)
    have = {item.collector_name for item in results}
    supplemental = bool(existing)
    reconnect_pending = False
    for name in names:
        if name in have or name not in _STAGED_COLLECTORS:
            continue
        if reconnect_pending:
            started_at = datetime.now(timezone.utc)
            try:
                adapter.connect()
            except ToolkitError as exc:
                results.append(slow_reconnect_failure(adapter.instance.id, started_at, exc))
                break
            reconnect_pending = False
        result = _STAGED_COLLECTORS[name](adapter).collect(adapter.instance)
        results.append(result)
        have.add(name)
        if not result.success:
            if supplemental and name != names[-1]:
                reconnect_pending = True
            else:
                break
    return tuple(results)


def build_slow_phase_report(adapter: MySQLAdapter, results: tuple[CollectorResult, ...],
                            *, emergency: bool, version: str) -> MySQLSlowReport:
    results = asset_samples(adapter.instance, results)
    required = (emergency_collectors_for_adapter(adapter) if emergency else
                required_collectors_for_adapter(
                    adapter, ("active_sessions", "active_requests", "transactions", "blocking")))
    optional = () if emergency else optional_collectors_for_adapter(adapter)
    report = build_slow_report(adapter.instance, results, adapter.settings, version,
                               adapter.statement_script, required, optional)
    core = emergency_collectors_for_adapter(adapter)
    by_name = {item.collector_name: item for item in results}
    complete = all(name in by_name and by_name[name].success and not by_name[name].truncated
                   for name in core)
    full_complete = (all(name in by_name and by_name[name].success and not by_name[name].truncated
                         for name in required + optional)
                     and adapter.statement_script == "active_requests")
    report.details.update({"diagnostic_phase": "EMERGENCY" if emergency else "FINAL",
                           "emergency_evidence_complete": complete,
                           "emergency_evidence_status": "COMPLETE" if complete else "INCOMPLETE",
                           "full_profile_evidence_complete": full_complete if not emergency else False,
                           "full_profile_evidence_status": "PENDING" if emergency else
                           "COMPLETE" if full_complete else "PARTIAL",
                           "supplemental_not_collected": tuple(
                               name for name in required + optional if name not in by_name) if emergency else ()})
    recent = by_name.get("recent_statements")
    if recent is not None:
        publish_mysql_recent_history(report, recent.rows, recent.elapsed_ms)
    return report
