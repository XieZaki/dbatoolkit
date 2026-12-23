"""Evidence-only Oracle slow diagnosis with instance-qualified blocking identities."""

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from dba.blocking import (
    NativeEdge,
    analyze_edges,
    asset_samples,
    project_topology,
    reachable,
    shared_graph,
    shared_root_eligible,
)
from dba.collectors import CollectorResult
from dba.core import DatabaseInstance, DiagnosticReport, Finding, ReferenceCommand, Severity
from dba.errors import ToolkitError
from dba.logging import redact
from dba.oracle import OracleAdapter
from dba.oracle_collectors import (
    ActiveRequestsCollector,
    ActiveSessionsCollector,
    BlockingCollector,
    BlockingLocksCollector,
    PdbSessionLimitCollector,
    PreviousSQLCollector,
    SessionCapacityCollector,
    SessionMetricsCollector,
    TransactionsCollector,
)
from dba.settings import OracleSettings
from dba.slow_profiles import (
    collect_slow_slots,
    collection_completeness,
    emergency_collectors_for_adapter,
    optional_collectors_for_adapter,
    profile_for_adapter,
    record_slow_gaps,
    required_collectors_for_adapter,
)
from dba.versioning import normalize_version


@dataclass(frozen=True)
class OracleSlowReport(DiagnosticReport):
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class _SlowReportContext:
    version: str
    rac_global_snapshot: bool
    rac_enabled: bool
    lock_evidence: bool


_SLOW_REPORT_CONTEXT_ATTRIBUTE = "_oracle_slow_report_context"


def _slow_report_context(adapter: OracleAdapter, *, refresh: bool = False) -> _SlowReportContext:
    cached = getattr(adapter, _SLOW_REPORT_CONTEXT_ATTRIBUTE, None)
    if not refresh and isinstance(cached, _SlowReportContext):
        return cached
    context = _SlowReportContext(
        adapter.get_server_version(),
        adapter.capabilities["rac_global_snapshot"],
        adapter.rac_enabled,
        adapter.capabilities["lock_evidence"],
    )
    setattr(adapter, _SLOW_REPORT_CONTEXT_ATTRIBUTE, context)
    return context


def _positive(value: Any) -> int | None:
    return value if type(value) is int and value > 0 else None


def _key(instance: Any, sid: Any) -> str | None:
    first, second = _positive(instance), _positive(sid)
    return f"{first}:{second}" if first is not None and second is not None else None


def _is_present(value: Any) -> bool:
    return value not in (None, "", b"")


def _address(value: Any) -> str | None:
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex().upper() or None
    if isinstance(value, str) and value.strip() and value != "[REDACTED OBJECT]":
        return value.strip().upper()
    return None


def _hide_addresses(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    address_fields = {"saddr", "taddr", "transaction_addr", "session_address",
                      "session_transaction_address"}
    return [{key: "[REDACTED OBJECT]" if key in address_fields and value is not None else value
             for key, value in row.items()} for row in rows]


def _matches_session_transaction(session: dict[str, Any], tx: dict[str, Any]) -> bool:
    """Confirm the V$SESSION/V$TRANSACTION row join still identifies this session."""
    return (_positive(session.get("serial_number")) is not None
            and _positive(tx.get("serial_number")) is not None
            and _session_identity(session) == _session_identity(tx)
            and _is_present(session.get("logon_time"))
            and session.get("logon_time") == tx.get("logon_time")
            and _address(session.get("saddr")) is not None
            and _address(session.get("saddr")) == _address(tx.get("saddr"))
            and _address(session.get("taddr")) is not None
            and _address(session.get("taddr")) == _address(tx.get("taddr"))
            and _address(tx.get("taddr")) == _address(tx.get("transaction_addr")))


def _verified_oracle_transactions(
    session_map: dict[str | None, dict[str, Any]],
    transaction_candidates: dict[str, list[dict[str, Any]]],
    unbound_keys: set[str],
) -> dict[str, dict[str, Any]]:
    """Publish only transactions whose full session identity matches one row.

    An unbound blocker keeps the native INST_ID and SID, so a same-SID sample
    must not become that session's verified transaction.
    """
    verified: dict[str, dict[str, Any]] = {}
    for key, session in session_map.items():
        if key is None or key in unbound_keys:
            continue
        matches = [row for row in transaction_candidates.get(key, [])
                   if _matches_session_transaction(session, row) and row["transaction_id"] is not None]
        if len(matches) == 1:
            # Preserve row identity until every projection has been built. Even
            # two distinct observations with identical fields are ambiguous.
            verified[key] = matches[0]
    return verified


def _oracle_xid(tx: dict[str, Any]) -> str | None:
    values = (tx.get("xidusn"), tx.get("xidslot"), tx.get("xidsqn"))
    if all(type(value) is int and value >= 0 for value in values):
        return ":".join(str(value) for value in values)
    return None


def _session_identity(row: dict[str, Any]) -> tuple[Any, ...]:
    return tuple(row.get(field) for field in ("inst_id", "sid", "serial_number", "logon_time"))


def _matched_sql(session: dict[str, Any], samples: list[dict[str, Any]],
                 *, previous: bool = False) -> dict[str, Any]:
    identity = _session_identity(session)
    if any(value is None or value == "" for value in identity):
        return {}
    sql_field = "prev_sql_id" if previous else "sql_id"
    child_field = "prev_child_number" if previous else "child_number"
    session_child = session.get("prev_child_number" if previous else "sql_child_number")
    if not session.get(sql_field) or type(session_child) is not int or session_child < 0:
        return {}
    matches = [row for row in samples if _session_identity(row) == identity
               and row.get(sql_field) == session.get(sql_field)
               and row.get(child_field) == session_child]
    return matches[0] if len(matches) == 1 else {}


def _edge_identity(edge: dict[str, Any]) -> tuple[Any, ...]:
    return tuple(edge.get(key) for key in (
        "inst_id", "blocked_sid", "blocked_serial_number", "blocked_logon_time",
        "blocker_sid", "blocker_serial_number", "blocker_logon_time", "wait_sequence"))


def _current_wait_us(row: dict[str, Any]) -> int | None:
    value = row.get("current_wait_us")
    return value if row.get("state") == "WAITING" and type(value) is int and value >= 0 else None


_ENQUEUE_CONFLICTS = {
    2: {6}, 3: {4, 5, 6}, 4: {3, 5, 6}, 5: {3, 4, 5, 6}, 6: {2, 3, 4, 5, 6},
}


def _lock_resources(edges: list[dict[str, Any]], native: list[dict[str, Any]]) -> list[dict[str, Any]]:
    observed = {_edge_identity(edge) for edge in edges if edge.get("state") == "WAITING"
                and edge.get("inst_id") == edge.get("blocker_inst_id")}
    durations: dict[tuple[Any, ...], int | None] = {}
    for edge in edges:
        key = _edge_identity(edge)
        if key in observed:
            durations[key] = None if key in durations else _current_wait_us(edge)
    resources: list[dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()
    for row in native:
        identity = _edge_identity(row)
        requested = row.get("request_mode")
        resource = identity + tuple(row.get(key) for key in (
            "con_id", "lock_type", "lock_id1", "lock_id2", "held_mode", "request_mode"))
        if (None in resource or identity not in observed or resource in seen
                or type(requested) is not int
                or row.get("held_mode") not in _ENQUEUE_CONFLICTS.get(requested, set())):
            continue
        seen.add(resource)
        resources.append({**row, "current_wait_us": durations[identity],
                          "object_resolution": "RESOLVED" if row.get("object_name")
                          else "NOT_VISIBLE_OR_UNRESOLVED" if row.get("object_id") is not None
                          else "NO_RELIABLE_TABLE_ID"})
    return resources


_IDENTIFIER = r"[A-Za-z][A-Za-z0-9_$#]{0,127}"
_TARGET = rf"(?P<owner>{_IDENTIFIER})\s*\.\s*(?P<table>{_IDENTIFIER})"
# Only a single, schema-qualified target. Never infer an owner from the login.
_WAIT_TARGET = re.compile(
    rf"(?:select\s+(?:\*|{_IDENTIFIER}(?:\s*,\s*{_IDENTIFIER})*)\s+from|update|delete\s+from)"
    rf"\s+{_TARGET}(?P<tail>\s+.*)?", re.ASCII | re.IGNORECASE | re.DOTALL,
)


def _waiting_target(lock: dict[str, Any], request: dict[str, Any]) -> None:
    if (lock.get("object_name") or lock.get("object_schema") or lock.get("lock_type") != "TX"
            or lock.get("object_id_source") != "V$SESSION.ROW_WAIT_OBJ#"
            or not _positive(lock.get("object_id")) or lock["object_id"] != lock.get("row_wait_obj")
            or request.get("sql_text_truncated") != 0 or request.get("state") != "WAITING"
            or request.get("event") != "enq: TX - row lock contention"
            or request.get("blocking_session_status") != "VALID"
            or request.get("blocking_session") != lock["blocker_sid"]
            or request.get("blocking_instance") != lock["inst_id"]):
        return
    sql = (request.get("sql_text") or "").strip()
    if sql.startswith("/*"):
        sql = sql.partition("*/")[2].strip()
    match = _WAIT_TARGET.fullmatch(sql)
    if not match:
        return
    tail = (match["tail"] or "").strip().upper()
    if (re.search(r"""['";@/]|--|\b(?:SELECT|JOIN|UNION|MERGE|RETURNING)\b""", tail)
            or not re.fullmatch(r"[A-Z0-9_.$#:=<>!(),*+ \t\r\n-]*", tail)):
        return
    if sql[:6].upper() == "SELECT":
        if not re.fullmatch(r"(?:WHERE\s+.+\s+)?FOR\s+UPDATE(?:\s+(?:NOWAIT|WAIT\s+\d+))?", tail, re.S):
            return
    elif not re.match(r"SET\s+" if sql[:6].upper() == "UPDATE" else r"WHERE\s+", tail):
        return
    lock.update(candidate_schema=match["owner"].upper(), candidate_table=match["table"].upper(),
                candidate_source="WAITING_SQL", object_resolution="SQL_CANDIDATE_UNVERIFIED")


def _exact_oracle_sleep(sql: Any, event: Any, truncated: Any) -> bool:
    if not isinstance(sql, str) or bool(truncated) or event != "PL/SQL lock timer":
        return False
    normalized = " ".join(sql.strip().rstrip(";").split())
    return re.fullmatch(r"(?i)BEGIN\s+DBMS_SESSION\.SLEEP\s*\(\s*:1\s*\)\s*;?\s*END", normalized) is not None


def blocking_graph(rows: list[dict[str, Any]], sessions: list[dict[str, Any]]) -> dict[str, Any]:
    known = {_key(s.get("inst_id"), s.get("sid")) for s in sessions}
    known.discard(None)
    pairs: list[tuple[str, str]] = []
    anomalies: list[str] = []
    for row in rows:
        blocked = _key(row.get("inst_id"), row.get("blocked_sid"))
        blocker = _key(row.get("blocker_inst_id"), row.get("blocker_sid"))
        if blocked is None or blocker is None or blocked == blocker:
            anomalies.append("invalid or self-referential blocking edge")
        else:
            pairs.append((blocker, blocked))
    graph = analyze_edges(pairs)
    unresolved = sorted((graph.parents.keys() | graph.children.keys()) - known | set(graph.unresolved))
    if graph.cycles:
        anomalies.append("blocking cycle detected")
    if unresolved:
        anomalies.append("missing session, remote RAC instance or unresolved root attribution")
    if any(len(owners) > 1 for owners in graph.parents.values()):
        anomalies.append("multiple blockers observed; a unique Oracle root requires recheck")
    first_parent: dict[str, str] = {}
    for parent, child in pairs:
        first_parent.setdefault(child, parent)
    return {"parents": first_parent, "direct_parents": graph.parents,
            "children": graph.children, "roots": graph.roots, "unresolved": unresolved,
            "cycles": graph.cycles, "anomalies": anomalies}


def _descendants(root: str, children: dict[str, list[str]]) -> list[str]:
    return sorted(reachable(root, children))


def _needs_pdb_limit(capacity: dict[str, Any]) -> bool:
    current = _positive(capacity.get("current_con_id"))
    return (current is not None and current > 1
            and all(row.get("resource_name") == "sessions" for row in capacity["rows"])
            and (capacity["status"] == "EMPTY" or capacity["con_id"] == 0 or capacity["maximum"] is None))


def _pdb_limit(capacity: dict[str, Any], parameter: CollectorResult | None, direct: bool | None) -> None:
    if not _needs_pdb_limit(capacity):
        return
    con = capacity["current_con_id"]
    capacity["pdb_parameter_direct"] = direct
    if parameter is None:
        if direct is False:
            capacity.update(pdb_limit_status="NOT_COLLECTED", pdb_limit_reason="DIRECT_GRANT_NOT_OBSERVED",
                            guidance="未取得 PDB 上限。预检未见 SYS.V_$PARAMETER 的 READ 或 SELECT 直授，已跳过补采。"
                                     "请 DBA 在同一 PDB 核对授权，确认后重新连接并运行 Slow。")
        else:
            capacity.update(pdb_limit_status="NOT_COLLECTED", pdb_limit_reason="NO_SAMPLE",
                            guidance="未取得 PDB 上限。未执行参数补采，请核对连接状态和预检结果。")
        return
    if not parameter.success:
        category = (parameter.database_error or {}).get("error_category")
        advice = {
            "PERMISSION_DENIED": "请在同一 PDB 核对 SYS.V_$PARAMETER 的实际读取权限。",
            "TIMEOUT": "查询超时，请核对采集明细中的耗时与取消状态。",
        }.get(str(category), "请核对采集明细中的数据库错误。")
        capacity.update(pdb_limit_status="FAILED", pdb_limit_reason=category or "QUERY_FAILED",
                        guidance="PDB 参数查询失败。" + advice)
        return
    if parameter.truncated or len(parameter.rows) != 1:
        capacity.update(pdb_limit_status="UNVERIFIED", guidance="PDB 参数记录缺失、重复或截断，无法确认上限。")
        return
    row = parameter.rows[0]
    value = str(row.get("session_limit")).strip()
    if (_positive(row.get("inst_id")) != capacity["inst_id"] or _positive(row.get("current_con_id")) != con
            or type(row.get("con_id")) is not int
            or row.get("con_id") not in (0, con) or not re.fullmatch("[0-9]{1,10}", value) or int(value) <= 0):
        capacity.update(pdb_limit_status="UNVERIFIED", guidance="PDB 参数值或实例、容器身份未通过核验。")
        return
    capacity.update(pdb_limit_status="AVAILABLE", pdb_maximum=value, pdb_limit_source="V$PARAMETER.sessions",
                    parameter_con_id=row["con_id"])
    if capacity["con_id"] != 0:
        capacity.update(maximum=value, maximum_source="V$PARAMETER.sessions",
                        status="PARTIAL" if capacity["total"] is None else "AVAILABLE")


def _session_capacity(sample: CollectorResult | None, sessions: list[dict[str, Any]],
                      *, legacy: bool) -> dict[str, Any]:
    """Select one native SESSIONS scope without combining instance or container limits."""
    rows = [{k: v for k, v in row.items() if k != "normalized"} for row in sample.rows] if sample else []
    result: dict[str, Any] = {
        "source": "V$RESOURCE_LIMIT", "rows": rows,
        "inst_id": None, "con_id": None, "total": None, "maximum": None,
        "scope": "非 CDB" if legacy else "实例与容器未核验",
    }
    if not sample:
        return {**result, "status": "NOT_COLLECTED"}
    if not sample.success:
        error = sample.database_error or {}
        if error.get("classification") == "MONITORING_OBJECT_UNAVAILABLE":
            return {**result, "status": "MONITORING_OBJECT_UNAVAILABLE"}
        category = error.get("error_category")
        return {**result, "status": category or "FAILED"}
    if not legacy and len(rows) == 1 and rows[0].get("resource_visible") == 0:
        context = rows[0]
        result["rows"] = []
        inst = _positive(context.get("inst_id"))
        current = context.get("current_con_id")
        if sample.truncated:
            return {**result, "status": "TRUNCATED"}
        if (not inst or type(current) is not int or current < 0
                or context.get("resource_name") is not None or context.get("con_id") is not None):
            return {**result, "status": "UNVERIFIED"}
        if any(row.get("inst_id") != inst for row in sessions):
            return {**result, "status": "INSTANCE_CONFLICT"}
        scope = "PDB" if current > 1 else "CDB 根" if current == 1 else "非 CDB"
        result.update(inst_id=inst, current_con_id=current,
                      scope=f"INST_ID={inst} · {scope} CON_ID={current} · {context.get('current_con_name') or ''}")
        rows = []
    if not rows:
        return {**result, "status": "TRUNCATED" if sample.truncated else "EMPTY",
                "guidance": "V$RESOURCE_LIMIT 未返回匹配的 sessions 记录，请核对连接容器和资源可见范围。"}

    def identity(row: dict[str, Any]) -> str:
        inst = f"INST_ID={_positive(row.get('inst_id')) or '未知'}"
        if legacy:
            return f"{inst} · 非 CDB"
        con = row.get("con_id")
        if type(con) is not int or con < 0:
            return f"{inst} · CON_ID=未知"
        current = row.get("current_con_id")
        name = row.get("current_con_name") if con == current else None
        scope = ("PDB" if con > 1 else "CDB 根" if con == 1 else
                 "非 CDB" if current == 0 else "CDB 全库" if current is not None else "CDB 全库或非 CDB")
        label = f"{inst} · {scope} CON_ID={con}"
        if con == 0 and current:
            return f"{label}（连接 CON_ID={current}）"
        return f"{label} · {name}" if name else label

    result["scope"] = " / ".join(dict.fromkeys(identity(row) for row in rows))
    if sample.truncated:
        return {**result, "status": "TRUNCATED"}
    instances = {_positive(row.get("inst_id")) for row in rows}
    if None in instances or any(row.get("resource_name", "sessions") != "sessions" for row in rows):
        return {**result, "status": "UNVERIFIED"}
    if len(instances) != 1 or any(row.get("inst_id") not in instances for row in sessions):
        return {**result, "status": "INSTANCE_CONFLICT"}
    if legacy:
        matches = rows
    else:
        contexts = {row.get("current_con_id") for row in rows}
        containers = {row.get("con_id") for row in rows}
        if (len(contexts) != 1 or any(type(con) is not int or con < 0 for con in containers)
                or len(containers) != len(rows)):
            return {**result, "status": "UNVERIFIED"}
        current = next(iter(contexts))
        if current is None:
            return {**result, "status": "AMBIGUOUS"}
        if type(current) is not int or current < 0 or not containers <= {0, current}:
            return {**result, "status": "CONTAINER_CONFLICT"}
        matches = rows if len(rows) == 1 else [row for row in rows if row["con_id"] == current]
    if len(matches) != 1:
        return {**result, "status": "AMBIGUOUS"}
    selected = matches[0]
    total = selected.get("current_utilization")
    maximum = selected.get("limit_value")
    if type(total) is not int or total < 0:
        total = None
    if not re.fullmatch(r"[0-9]+|UNLIMITED", str(maximum).strip(), re.IGNORECASE):
        maximum = None
    result.update(inst_id=selected["inst_id"], con_id=selected.get("con_id"),
                  current_con_id=selected.get("current_con_id"), scope=identity(selected),
                  total=total, maximum=maximum, selected_row=rows.index(selected))
    return {**result, "status": "AVAILABLE" if total is not None and maximum is not None else "PARTIAL"}


def _pdb_overview(capacity: dict[str, Any], sessions: list[dict[str, Any]]) -> None:
    """Keep instance-wide resources separate from the observed PDB user sample."""
    current = capacity.get("current_con_id")
    if current is None or current <= 1:
        return
    local = capacity["con_id"] == current
    maximum = capacity["maximum"] if local else capacity.get("pdb_maximum")
    source = capacity.get("maximum_source", capacity["source"]) if local else capacity.get("pdb_limit_source")
    users = capacity["sampled_user_sessions"]
    active = inactive = other = None
    reasons = []
    if users is None:
        reasons.append("用户会话样本不可用")
    else:
        active = sum(row.get("status") == "ACTIVE" for row in sessions)
        inactive = sum(row.get("status") == "INACTIVE" for row in sessions)
        other = users - active - inactive
        if capacity["sampled_user_sessions_partial"]:
            reasons.append("用户会话采样截断，数量为下界")
    if capacity["con_id"] == 0:
        reasons.append("V$RESOURCE_LIMIT 仅返回 CDB 全库记录，当前 PDB 用量不可见")
    elif not capacity["rows"]:
        reasons.append("V$RESOURCE_LIMIT 查询成功，未返回当前 PDB 的 sessions 记录，用量不可见")
    elif capacity["total"] is None:
        reasons.append("当前 PDB 的 CURRENT_UTILIZATION 为空或无效")
    if maximum is None:
        reasons.append(capacity.get("guidance", "当前 PDB 配置上限无法确认"))
    capacity["pdb_overview"] = {
        "user_sessions": users, "active_sessions": active, "inactive_sessions": inactive,
        "other_sessions": other, "truncated": capacity["sampled_user_sessions_partial"],
        "maximum": maximum, "maximum_source": source if maximum is not None else None,
        "partial_reasons": reasons,
    }


def build_slow_report(instance: DatabaseInstance, results: tuple[CollectorResult, ...],
                      settings: OracleSettings, version: str,
                      *, rac_global_snapshot: bool = False,
                      rac_enabled: bool = False,
                      lock_evidence: bool = True,
                      pdb_parameter_direct: bool | None = None,
                      required_collectors: tuple[str, ...] =
                      ("active_sessions", "active_requests", "transactions", "blocking"),
                      optional_collectors: tuple[str, ...] = ()) -> OracleSlowReport:
    results = asset_samples(instance, results)
    by_name = {result.collector_name: result for result in results}

    def rows(name: str) -> list[dict[str, Any]]:
        result = by_name.get(name)
        return [dict(row) for row in result.rows] if result and result.success else []

    sessions = rows("active_sessions")
    requests = rows("active_requests")
    metric_fields = ("session_cpu_ms", "session_pga_bytes", "session_physical_reads", "session_logical_reads")
    metrics_by_identity: dict[tuple[Any, ...], dict[str, Any]] = {}
    for metric in rows("session_metrics"):
        identity = _session_identity(metric)
        if not identity[3] or not all(_positive(value) for value in identity[:3]):
            continue
        # A repeated identity cannot be attributed to one observation.
        metrics_by_identity[identity] = {} if identity in metrics_by_identity else metric
    requests = [
        {**row, **{key: metrics[key] for key in metric_fields}}
        if (metrics := metrics_by_identity.get(_session_identity(row))) else row
        for row in requests
    ]
    session_capacity = _session_capacity(
        by_name.get("session_capacity"), sessions,
        legacy=normalize_version(instance.db_type, version).normalized_family == "11gr2",
    )
    session_sample = by_name.get("active_sessions")
    session_capacity["sampled_user_sessions"] = (len(sessions) if session_sample and session_sample.success
                                                  else None)
    session_capacity["sampled_user_sessions_partial"] = bool(session_sample and session_sample.truncated)
    if "session_capacity" in by_name:
        _pdb_limit(session_capacity, by_name.get("pdb_session_limit"), pdb_parameter_direct)
        _pdb_overview(session_capacity, sessions)
    transactions = rows("transactions")
    transactions = [{**row, "transaction_id": _oracle_xid(row),
                     "transaction_start_time_source": "V$TRANSACTION.START_DATE"} for row in transactions]
    edges = rows("blocking")
    previous = rows("previous_sql")
    native_locks = rows("blocking_locks")
    session_counts: dict[str, int] = {}
    for row in sessions:
        key = _key(row.get("inst_id"), row.get("sid"))
        if key is not None:
            session_counts[key] = session_counts.get(key, 0) + 1
    session_map = {_key(row.get("inst_id"), row.get("sid")): row for row in sessions
                   if session_counts.get(_key(row.get("inst_id"), row.get("sid")) or "") == 1}
    transaction_candidates: dict[str, list[dict[str, Any]]] = {}
    for row in transactions:
        tx_key = _key(row.get("inst_id"), row.get("sid"))
        if tx_key is not None:
            transaction_candidates.setdefault(tx_key, []).append(row)
    previous_map = {_key(row.get("inst_id"), row.get("sid")): row for row in previous}
    request_map = {_key(row.get("inst_id"), row.get("sid")): row for row in requests}
    graph = blocking_graph(edges, sessions)
    edge_identity_conflicts: list[str] = []
    edge_statuses: list[str] = []
    changed_sessions: set[str] = set()
    for edge in edges:
        blocked_key = _key(edge.get("inst_id"), edge.get("blocked_sid"))
        blocker_key = _key(edge.get("blocker_inst_id"), edge.get("blocker_sid"))
        blocked_session = session_map.get(blocked_key or "")
        blocker_session = session_map.get(blocker_key or "")
        conflict = False
        incomplete_identity = False
        for key, prefix, session in ((blocked_key, "blocked", blocked_session),
                                     (blocker_key, "blocker", blocker_session)):
            for identity_field in ("serial_number", "logon_time"):
                native = edge.get(f"{prefix}_{identity_field}")
                observed = (session or {}).get(identity_field)
                if native in (None, "") or observed in (None, ""):
                    incomplete_identity = True
                elif native != observed:
                    conflict = True
                    edge_identity_conflicts.append(f"{prefix} session {identity_field} changed: {key}")
                    if key is not None:
                        changed_sessions.add(key)
        edge_statuses.append("IDENTITY_CONFLICT" if conflict else
                             "IDENTITY_INCOMPLETE" if incomplete_identity else "OBSERVED")
    incomplete_blocker_keys = {
        key for edge in edges
        if (key := _key(edge.get("blocker_inst_id"), edge.get("blocker_sid"))) is not None
        and any(edge.get(f"blocker_{field}") in (None, "") for field in ("serial_number", "logon_time"))
    }
    unbound_keys = incomplete_blocker_keys | changed_sessions
    transaction_sample = by_name.get("transactions")
    transaction_sample_complete = bool(transaction_sample and transaction_sample.success
                                       and not transaction_sample.truncated)
    verified_transactions = (_verified_oracle_transactions(
        session_map, transaction_candidates, unbound_keys)
        if transaction_sample_complete else {})
    for row in transactions:
        key = _key(row.get("inst_id"), row.get("sid"))
        verified = key is not None and verified_transactions.get(key) is row
        row["transaction_identity_verified"] = verified
        row["transaction_identity_quality"] = ("VERIFIED" if verified else "UNVERIFIED"
                                               if row["transaction_id"] is not None else "IDENTITY_INCOMPLETE")
    if edge_identity_conflicts:
        graph["anomalies"].extend(edge_identity_conflicts)
        graph["identity_conflicts"] = edge_identity_conflicts
    trusted_edges = [edge for edge, status in zip(edges, edge_statuses, strict=True) if status == "OBSERVED"
                     and _key(edge.get("inst_id"), edge.get("blocked_sid")) not in unbound_keys
                     and _key(edge.get("blocker_inst_id"), edge.get("blocker_sid")) not in unbound_keys]
    lock_resources = _lock_resources(trusted_edges, native_locks)
    requests_by_session: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for request in requests:
        requests_by_session.setdefault(_session_identity(request), []).append(request)
    for lock in lock_resources:
        waiter = session_map.get(_key(lock["inst_id"], lock["blocked_sid"]))
        if waiter and _session_identity(waiter) == (
                lock["inst_id"], lock["blocked_sid"], lock["blocked_serial_number"], lock["blocked_logon_time"]):
            _waiting_target(lock, _matched_sql(waiter, requests_by_session.get(_session_identity(waiter), [])))
    wait_by_edge = {(_key(edge.get("inst_id"), edge.get("blocked_sid")),
                     _key(edge.get("blocker_inst_id"), edge.get("blocker_sid"))): _current_wait_us(edge)
                    for edge in trusted_edges if str(edge.get("event") or "").startswith("enq:")}
    lock_sample = by_name.get("blocking_locks")
    matched_edges = {_edge_identity(row) for row in lock_resources}
    lock_reason = ("optional lock query failed" if lock_sample and not lock_sample.success else
                   "optional lock sample truncated" if lock_sample and lock_sample.truncated else
                   "optional lock query not executed" if lock_sample is None and edges else
                   "some observed edges have no matching native lock pair"
                   if any(_edge_identity(edge) not in matched_edges for edge in edges) else None)
    quality = [f"{r.collector_name}: {'failed' if not r.success else 'truncated' if r.truncated else 'ok'}"
               for r in results]
    expected_optional = tuple(name for name in optional_collectors if name != "blocking_locks" or edges)
    incomplete, visibility = collection_completeness(results, required_collectors, expected_optional)
    if ("session_capacity" in by_name and session_capacity["status"] != "AVAILABLE"
            or session_capacity.get("pdb_overview", {}).get("partial_reasons")):
        visibility = "PARTIAL"
    graph_sample = by_name.get("blocking")
    graph["native_edges_complete"] = bool(graph_sample and graph_sample.success and not graph_sample.truncated
                                           and not graph["anomalies"] and not (rac_enabled and not rac_global_snapshot))
    if lock_reason and edges:
        visibility = "PARTIAL"
    command_evidence_complete = all(
        name in by_name and by_name[name].success and not by_name[name].truncated
        for name in ("active_sessions", "active_requests", "transactions", "blocking")
    )
    if not lock_evidence:
        visibility = "PARTIAL"
    incomplete = incomplete or (rac_enabled and not rac_global_snapshot)
    if rac_enabled and not rac_global_snapshot:
        quality.append("RAC global snapshot unavailable; remote blockers may be missing")
    if not lock_evidence or (lock_sample is not None and not lock_sample.success):
        quality.append("V$LOCK 锁明细不可用，阻塞关系以 V$SESSION 已采集记录为准。")
    shared = shared_graph(
        instance, results,
        ((key, row) for row in sessions if (key := _key(row.get("inst_id"), row.get("sid"))) is not None),
        [*(NativeEdge(_key(edge.get("blocker_inst_id"), edge.get("blocker_sid")),
                      _key(edge.get("inst_id"), edge.get("blocked_sid")), "V$SESSION", edge, status,
                      retain_unverified=True)
           for edge, status in zip(edges, edge_statuses, strict=True)),
         *(NativeEdge(_key(lock.get("inst_id"), lock.get("blocker_sid")),
                      _key(lock.get("inst_id"), lock.get("blocked_sid")), "V$LOCK", lock, collector="blocking_locks")
           for lock in lock_resources)],
        conflicted=changed_sessions, identity_unverified=incomplete_blocker_keys,
        limited=not graph["native_edges_complete"], limits=graph["anomalies"],
        supplementary_evidence={"oracle_native_locks": native_locks}, supplementary_collector="blocking_locks",
    )
    project_topology(graph, shared, oracle=True)
    verified_children: dict[str, list[str]] = {}
    for observation in shared["edges"]:
        if observation["status"] in {"OBSERVED", "CYCLE"}:
            verified_children.setdefault(observation["blocker"], []).append(observation["blocked"])
    blocked = {child for children in verified_children.values() for child in children}
    waiting = [row for row in sessions if row.get("status") == "ACTIVE"
               and ((row.get("state") == "WAITING" and row.get("wait_class") != "Idle")
                    or _key(row.get("inst_id"), row.get("sid")) in blocked)]
    idle: list[dict[str, Any]] = []
    for candidate in sessions:
        key = _key(candidate.get("inst_id"), candidate.get("sid"))
        if candidate.get("status") != "INACTIVE" or key is None or key not in verified_transactions:
            continue
        tx = verified_transactions[key]
        affected = _descendants(key, graph["children"])
        prior = _matched_sql(candidate, previous, previous=True)
        idle.append({**candidate, **tx, "previous_sql_text": prior.get("previous_sql_text"),
                     "previous_sql_reason": None if prior.get("previous_sql_text")
                     else "unavailable: cursor aged out, capability missing or query failed",
                     "blocked_sessions": affected, "client_ip": None,
                     "client_ip_reason": "Oracle session source exposes machine/program, not a reliable client IP"})
    active = [row for row in sessions if row.get("status") == "ACTIVE"]
    concurrency = {"total_sessions": len(sessions), "active_sessions": len(active),
                   "active_sql_sessions": len({_session_identity(row) for row in requests}),
                   "waiting_sessions": len(waiting),
                   "blocked_sessions": len(blocked), "open_transactions": len(transactions),
                   "idle_transaction_sessions": len(idle)}
    findings: list[Finding] = []
    if blocked:
        findings.append(Finding("BLOCKING", Severity.CRITICAL,
                                {"blocked_count": len(blocked), "edges": verified_children},
                                "核对会话身份、锁等待和事务；顺序采样可能变化。"))
    if graph["anomalies"]:
        findings.append(Finding("BLOCKING_GRAPH_ANOMALY", Severity.WARNING,
                                {"anomalies": graph["anomalies"]}, "重新采样并检查 RAC 可见性。"))
    roots: list[dict[str, Any]] = []
    impact_by_node = {row["node"]: row for row in shared["impact"]}
    for root_key in graph["roots"]:
        impact = impact_by_node[str(root_key)]
        native_identity_unbound = root_key in unbound_keys
        # Keep the native INST_ID/SID. Do not copy SERIAL#, LOGON_TIME or user from another sample.
        if native_identity_unbound:
            native_inst, _, native_sid = root_key.partition(":")
            session = {"inst_id": int(native_inst), "sid": int(native_sid)} if (
                native_inst.isdigit() and native_sid.isdigit()) else None
        else:
            session = session_map.get(root_key)
        candidates = [] if native_identity_unbound else transaction_candidates.get(root_key, [])
        tx = verified_transactions.get(root_key, {})
        tx_associated = root_key in verified_transactions
        # A single unverified row is raw evidence for the existing manual checks only.
        tx_candidate = tx or (candidates[0] if len(candidates) == 1 else {})
        has_current_sql = bool(session and session.get("status") == "ACTIVE" and session.get("sql_id"))
        current = _matched_sql(session, requests) if session and has_current_sql else {}
        prior = _matched_sql(session, previous, previous=True) if session and not has_current_sql else {}
        affected = _descendants(root_key, graph["children"])
        root = {"session_key": root_key, "inst_id": session.get("inst_id") if session else None,
                "sid": session.get("sid") if session else None,
                "serial_number": session.get("serial_number") if session else None,
                "username": session.get("username") if session else None,
                "status": session.get("status") if session else None,
                "machine": session.get("machine") if session else None,
                "osuser": session.get("osuser") if session else None,
                "program": session.get("program") if session else None,
                "module": session.get("module") if session else None,
                "action": session.get("action") if session else None,
                "client_port": session.get("client_port") if session else None,
                "client_process": session.get("client_process") if session else None,
                "client_identifier": session.get("client_identifier") if session else None,
                "service_name": session.get("service_name") if session else None,
                "logon_time": session.get("logon_time") if session else None,
                "session_address": session.get("saddr") if session else None,
                "session_transaction_address": session.get("taddr") if session else None,
                "sql_id": session.get("sql_id") if session else None,
                "current_sql_id": current.get("sql_id") or (session.get("sql_id") if session else None),
                "current_sql": current.get("sql_text"),
                "current_sql_truncated": current.get("sql_text_truncated"),
                "previous_sql_truncated": prior.get("previous_sql_truncated"),
                "current_sql_reason": None if current.get("sql_text") else
                "SQL text not obtained; session inactive, identity unverified or cursor unavailable",
                "prev_sql_id": prior.get("prev_sql_id") or (session.get("prev_sql_id") if session else None),
                "previous_sql": prior.get("previous_sql_text"),
                "previous_sql_reason": None if prior.get("previous_sql_text")
                else "previous SQL not used because a current SQL_ID was observed" if has_current_sql
                else ("previous_sql collector failed: " + str(by_name["previous_sql"].error_type)
                      if by_name.get("previous_sql") and not by_name["previous_sql"].success else
                      "SQL text not obtained; cursor unavailable or permission-limited, cause unconfirmed"),
                "previous_sql_cause_note": "说明：上一条 SQL 不等于一定是持锁 SQL。",
                "event": session.get("event") if session and session.get("state") == "WAITING" else None,
                "state": session.get("state") if session else None,
                "wait_class": session.get("wait_class") if session else None,
                "transaction_observed": (bool(candidates) if by_name.get("transactions")
                                          and by_name["transactions"].success
                                          and (candidates or not by_name["transactions"].truncated)
                                          else None),
                "transaction_identity_verified": bool(tx_associated) if candidates else None,
                "transaction_age_seconds": tx.get("transaction_age_seconds"),
                "transaction_start_time": tx_candidate.get("transaction_start_time") if candidates else None,
                "transaction_start_time_source": "V$TRANSACTION.START_DATE" if candidates else None,
                "transaction_id": _oracle_xid(tx_candidate) if candidates else None,
                "transaction_identity_quality": "VERIFIED" if tx_associated else
                "UNVERIFIED" if candidates else "UNCONFIRMED",
                "unfinished_transaction_confirmed": True if tx_associated else None,
                "transaction_start_time_text": tx_candidate.get("transaction_start_time_text")
                if candidates else None,
                "used_ublk": tx_candidate.get("used_ublk") if candidates else None,
                "used_urec": tx_candidate.get("used_urec") if candidates else None,
                "blocked_count": impact["total"], "blocked_sessions": affected,
                "root_status": impact["root_status"],
                "direct_blocked_count": impact["direct"],
                "indirect_blocked_count": impact["indirect"],
                "client_ip": None, "client_ip_reason": "not available from V$SESSION",
                "session_available": session is not None}
        roots.append(root)
        references: tuple[ReferenceCommand, ...] = ()
        sid = _positive(root["sid"])
        serial = _positive(root["serial_number"])
        inst_id = _positive(root["inst_id"])
        identity_conflict = False
        for sampled_identity in (request_map.get(root_key), previous_map.get(root_key),
                                 tx_candidate if tx_candidate else None):
            if sampled_identity and session is not None:
                identity_conflict = identity_conflict or any(
                    sampled_identity.get(field) is not None and session.get(field) is not None
                    and sampled_identity.get(field) != session.get(field)
                    for field in ("serial_number", "logon_time", "username", "machine", "program"))
        tx_verified = tx_associated
        identity_checks = {
            "INST_ID": inst_id is not None, "SID": sid is not None,
            "SERIAL#": serial is not None, "LOGON_TIME": _is_present(root.get("logon_time")),
            "USERNAME": bool(root.get("username")), "MACHINE": bool(root.get("machine")),
            "PROGRAM": bool(root.get("program")),
        }
        tx_checks = {
            "transaction row observed": bool(candidates),
            "unique transaction row": len(candidates) == 1,
            "transaction sample complete": transaction_sample_complete,
            "serial number matches": bool(candidates) and
            tx_candidate.get("serial_number") == root.get("serial_number"),
            "logon time matches": bool(candidates) and _is_present(root.get("logon_time"))
            and tx_candidate.get("logon_time") == root.get("logon_time"),
            "SADDR matches": bool(candidates) and _address(root.get("session_address")) is not None
            and _address(root.get("session_address")) == _address(tx_candidate.get("saddr")),
            "TADDR matches transaction ADDR": bool(candidates)
            and _address(root.get("session_transaction_address")) is not None
            and _address(root.get("session_transaction_address")) == _address(tx_candidate.get("taddr"))
            and _address(tx_candidate.get("taddr")) == _address(tx_candidate.get("transaction_addr")),
            "XID complete": bool(candidates) and _oracle_xid(tx_candidate) is not None,
        }
        instance_semantics_known = (not rac_enabled or rac_global_snapshot)
        safe = (all(identity_checks.values()) and tx_verified and not identity_conflict
                and session_counts.get(root_key) == 1 and len(candidates) == 1
                and not graph["anomalies"] and root_key not in graph["unresolved"]
                and instance_semantics_known and command_evidence_complete
                and shared_root_eligible(shared, root_key))
        if not safe:
            failed_identity = [name for name, passed in identity_checks.items() if not passed]
            failed_transaction = [name for name, passed in tx_checks.items() if not passed]
            failures = ([f"会话身份字段缺失：{', '.join(failed_identity)}"] if failed_identity else [])
            if failed_transaction:
                failures.append(f"事务证据未通过：{', '.join(failed_transaction)}")
            if identity_conflict:
                failures.append("采样间会话身份冲突")
            if not instance_semantics_known:
                failures.append("RAC 全局实例范围未确认")
            if graph["anomalies"]:
                failures.append("阻塞图存在异常")
            if root_key in graph["unresolved"]:
                failures.append("阻塞图根会话未解析")
            if not command_evidence_complete:
                failures.append("必需采集失败或被截断")
            if native_identity_unbound:
                failures.append("原生阻塞边缺少 SERIAL# 或 LOGON_TIME，未使用同 SID 的其他样本补齐")
            if not shared_root_eligible(shared, root_key):
                failures.append("共享阻塞图不是完整确认图")
            if not failures:
                failures.append("会话或事务存在重复采样行")
            reason = "；".join(failures)
        else:
            reason = None
        if safe:
            suffix = f",@{inst_id}" if rac_global_snapshot else ""
            references = (ReferenceCommand(
                f"ALTER SYSTEM KILL SESSION '{sid},{serial}{suffix}' IMMEDIATE;",
                "仅供 DBA 人工核对 INST_ID/SID/SERIAL#/LOGON_TIME、USERNAME、MACHINE、PROGRAM、事务 XID/开始时间及 SQL 上下文；会话可能已变化，执行可能引发回滚且不保证立即结束。Toolkit did NOT execute this command."),)
        root["manual_action"] = {
            "status": "AVAILABLE" if safe else "SUPPRESSED",
            "reason": reason,
            "target_type": "ORACLE_RAC_SESSION" if rac_enabled else "ORACLE_SESSION",
            "identity_evidence": {
                "inst_id": inst_id, "sid": sid, "serial_number": serial,
                "logon_time": root.get("logon_time"), "username": root.get("username"),
                "machine": root.get("machine"), "program": root.get("program"),
                "transaction_confirmed": tx_verified,
                "transaction_id": root.get("transaction_id"),
                "transaction_start_time": root.get("transaction_start_time"),
                "session_checks": identity_checks,
                "transaction_checks": tx_checks,
                "blocking_graph_reliable": not graph["anomalies"],
                "required_samples_complete": command_evidence_complete,
                "rac_enabled": rac_enabled, "rac_global_snapshot": rac_global_snapshot,
            },
        }
        findings.append(Finding("ROOT_BLOCKER", Severity.WARNING, root,
                                "重新核对会话身份与事务，必要时由 DBA 在原生客户端处理。",
                                references, session=root_key))
    for detail in idle:
        age = detail.get("transaction_age_seconds")
        affected = detail["blocked_sessions"]
        if affected or type(age) is int and age >= settings.idle_transaction_seconds:
            findings.append(Finding("IDLE_TRANSACTION",
                                    Severity.CRITICAL if affected else Severity.WARNING,
                                    detail, "INACTIVE 会话仍有关联事务；联系应用核对提交或回滚。"))
    def duration(row: dict[str, Any]) -> int:
        value = row.get("duration_seconds")
        return value if type(value) is int else -1

    blocked_victims: list[dict[str, Any]] = []
    root_descendants = {root: reachable(root, graph["children"]) for root in graph["roots"]}
    for victim_key, direct_keys in sorted(graph["direct_parents"].items()):
        victim_session = session_map.get(victim_key, {}) if victim_key not in changed_sessions else {}
        victim_request = _matched_sql(victim_session, requests)
        root_candidates = [root for root, victims in root_descendants.items() if victim_key in victims]
        waits = [wait for parent in direct_keys if (wait := wait_by_edge.get((victim_key, parent))) is not None]
        blocked_victims.append({
            "session_key": victim_key,
            "inst_id": victim_session.get("inst_id"), "sid": victim_session.get("sid"),
            "serial_number": victim_session.get("serial_number"),
            "direct_blocker_id": direct_keys[0] if len(direct_keys) == 1 else None,
            "direct_blocker_ids": direct_keys,
            "root_blocker_id": root_candidates[0] if len(root_candidates) == 1 else None,
            "root_candidate_ids": root_candidates,
            "status": victim_session.get("status"),
            "event": victim_session.get("event") if victim_session.get("state") == "WAITING" else None,
            "duration_seconds": victim_request.get("duration_seconds"),
            "lock_wait_us": max(waits, default=None),
            **{key: victim_session.get(key) for key in (
                "logon_time", "username", "osuser", "machine", "program", "module", "action",
                "client_identifier", "client_port", "client_process", "service_name")},
        })
    blocked_keys = set(graph["parents"])
    active_waits = [
        {"inst_id": row.get("inst_id"), "sid": row.get("sid"),
         "serial_number": row.get("serial_number"), "status": row.get("state"),
         "state": row.get("state"), "wait_event": row.get("event"),
         "duration_seconds": row.get("duration_seconds"),
         "sql": row.get("sql_text"), "sql_text_truncated": row.get("sql_text_truncated", False),
         "request_interpretation": "明确主动等待，不作为异常慢 SQL 优先候选"}
        for row in requests
        if _key(row.get("inst_id"), row.get("sid")) not in blocked_keys
        and row.get("state") == "WAITING"
        and _exact_oracle_sleep(row.get("sql_text"), row.get("event"), row.get("sql_text_truncated"))
    ]
    ranked = sorted((row for row in requests if _key(row.get("inst_id"), row.get("sid"))
                     not in blocked_keys and not (row.get("state") == "WAITING" and _exact_oracle_sleep(
                         row.get("sql_text"), row.get("event"), row.get("sql_text_truncated")))),
                    key=duration, reverse=True)
    top = [{**row, "sql_summary": row["sql_text"][:500]
            if isinstance(row.get("sql_text"), str) else None}
           for row in ranked[:settings.slow_top_n]]
    long = [row for row in ranked if type(row.get("duration_seconds")) is int
            and row["duration_seconds"] >= settings.long_running_seconds]
    if long:
        findings.append(Finding("LONG_RUNNING_SQL", Severity.WARNING,
                                {"threshold_seconds": settings.long_running_seconds,
                                 "queries": long[:settings.slow_top_n]},
                                "核对当前执行时长；V$SQL 统计是累计值。"))
    if len(requests) >= settings.high_concurrency_threshold:
        findings.append(Finding("HIGH_CONCURRENCY", Severity.WARNING,
                                {"active_sql_sessions": len(requests),
                                 "threshold": settings.high_concurrency_threshold},
                                "对照业务并发基线。"))
    if waiting:
        findings.append(Finding("WAITING_SQL", Severity.WARNING,
                                {"waiting_sessions": len(waiting)},
                                "核对当前等待事件及阻塞关系。"))
    if incomplete:
        findings.append(Finding("INCOMPLETE_SNAPSHOT", Severity.WARNING,
                                {"quality": quality}, "采集失败或截断，结论不完整。"))
    details = {"version": version,
               "version_identity": {"profile_route_version": version,
                                    "profile_route_source": "V$INSTANCE.VERSION",
                                    "product_release_name": None,
                                    "product_release_source": "not independently verified in slow snapshot"},
               "concurrency": concurrency, "session_capacity": session_capacity, "top_queries": top,
               "long_running": long[:settings.slow_top_n], "blocking_graph": graph,
               "blocking_evidence": edges,
               "shared_blocking_graph": shared,
               "oracle_lock_resources": lock_resources,
               "oracle_lock_evidence_reason": lock_reason,
               "oracle_longest_lock_wait_us": max(
                   (value for value in wait_by_edge.values() if value is not None), default=None),
               "lock_evidence_reason": None if lock_evidence
               else "unavailable: blocking evidence source is not available in this profile",
               "roots": _hide_addresses(roots), "transactions": _hide_addresses(transactions),
               "idle_transactions": _hide_addresses(idle),
               "blocked_victims": blocked_victims, "active_waits": active_waits,
               "sessions": _hide_addresses(sessions), "active_requests": requests,
               "oracle_verified_transactions": {
                   key: {field: tx.get(field) for field in (
                       "transaction_id", "transaction_age_seconds", "transaction_start_time",
                       "transaction_identity_verified")}
                   for key, tx in verified_transactions.items()
               },
               "oracle_unbound_blocker_keys": sorted(unbound_keys),
               "oracle_unbound_session_observations": [
                   {"session_key": key,
                    "inst_id": (session_map.get(key) or {}).get("inst_id"),
                    "sid": (session_map.get(key) or {}).get("sid"),
                    "serial_number": (session_map.get(key) or {}).get("serial_number"),
                    "logon_time": (session_map.get(key) or {}).get("logon_time"),
                    "username": (session_map.get(key) or {}).get("username"),
                    "note": "同 SID 会话样本，未用于补齐原生阻塞身份"}
                   for key in sorted(unbound_keys) if key in session_map
               ],
               "quality": quality, "incomplete": incomplete, "data_visibility": visibility,
               "rac_global_snapshot": rac_global_snapshot,
               "rac_enabled": rac_enabled,
               "samples": [{"collector": r.collector_name, "started_at": r.started_at,
                            "finished_at": r.finished_at, "row_count": r.row_count,
                            "truncated": r.truncated, "success": r.success,
                            "error_type": r.error_type, "error_message": r.error_message,
                            "database_error": r.database_error} for r in results]}
    return OracleSlowReport(instance, datetime.now(timezone.utc), "slow",
                            tuple(findings), redact(details))


def diagnose_slow(adapter: OracleAdapter) -> OracleSlowReport:
    # Snapshot report metadata before the first Collector can close the adapter
    # after an error. get_server_version() deliberately requires a ready adapter.
    context = _slow_report_context(adapter, refresh=True)
    collectors = (ActiveSessionsCollector, ActiveRequestsCollector, TransactionsCollector,
                  BlockingCollector, PreviousSQLCollector)
    results: list[CollectorResult] = []
    routed = profile_for_adapter(adapter) is not None
    required = set(required_collectors_for_adapter(
        adapter, ("active_sessions", "active_requests", "transactions", "blocking")
    ))
    fatal = required if routed else set()
    for collector in collectors:
        result = collector(adapter).collect(adapter.instance)
        results.append(result)
        if not result.success and result.collector_name in fatal:
            raise ToolkitError(result.error_type or "QueryFailed",
                               result.error_message or "Required sample unavailable.",
                               database_error=result.database_error)
        if not result.success:
            break
    optional = optional_collectors_for_adapter(adapter)
    if ("blocking_locks" in optional and all(result.success for result in results)
            and any(result.collector_name == "blocking" and result.rows for result in results)):
        results.append(BlockingLocksCollector(adapter).collect(adapter.instance))
    if all(result.success for result in results):
        results = list(collect_slow_phase(adapter, tuple(name for name in ("session_capacity", "session_metrics")
                                                        if name in optional), tuple(results)))
    return build_slow_report(adapter.instance, tuple(results), adapter.settings,
                             context.version,
                             rac_global_snapshot=context.rac_global_snapshot,
                             rac_enabled=context.rac_enabled,
                             lock_evidence=context.lock_evidence,
                             pdb_parameter_direct=adapter.capabilities.get("pdb_parameter_direct"),
                             required_collectors=tuple(required),
                             optional_collectors=optional)


_STAGED_COLLECTORS = {
    "active_sessions": ActiveSessionsCollector,
    "active_requests": ActiveRequestsCollector,
    "transactions": TransactionsCollector,
    "blocking": BlockingCollector,
    "previous_sql": PreviousSQLCollector,
    "blocking_locks": BlockingLocksCollector,
    "session_capacity": SessionCapacityCollector,
    "session_metrics": SessionMetricsCollector,
}


def collect_slow_phase(adapter: OracleAdapter, names: tuple[str, ...],
                       existing: tuple[CollectorResult, ...] = ()) -> tuple[CollectorResult, ...]:
    # The first stage starts a new report; subsequent stages reuse its context
    # if an earlier Collector closed the connection. A live reconnect refreshes
    # the context while preflight is available again.
    _slow_report_context(adapter, refresh=not existing or adapter._ready)

    def refresh() -> None:
        _slow_report_context(adapter, refresh=True)

    results = collect_slow_slots(adapter, names, existing, _STAGED_COLLECTORS, refresh=refresh)
    if "session_capacity" not in names:
        return results
    samples = {r.collector_name: r for r in results}
    native = samples.get("session_capacity")
    if not native or "pdb_session_limit" in samples or not adapter.capabilities.get("pdb_parameter_direct"):
        return results
    active = samples.get("active_sessions")
    sessions = list(active.rows) if active and active.success else []
    if not _needs_pdb_limit(_session_capacity(native, sessions, legacy=False)):
        return results
    return collect_slow_slots(adapter, ("pdb_session_limit",), results,
                              {"pdb_session_limit": PdbSessionLimitCollector}, refresh=refresh)


def build_slow_phase_report(adapter: OracleAdapter, results: tuple[CollectorResult, ...],
                            *, emergency: bool) -> OracleSlowReport:
    results = asset_samples(adapter.instance, results)
    context = _slow_report_context(adapter)
    required = (emergency_collectors_for_adapter(adapter) if emergency else
                required_collectors_for_adapter(
                    adapter, ("active_sessions", "active_requests", "transactions", "blocking")))
    optional = optional_collectors_for_adapter(adapter)
    report = build_slow_report(
        adapter.instance, results, adapter.settings, context.version,
        rac_global_snapshot=context.rac_global_snapshot,
        rac_enabled=context.rac_enabled, lock_evidence=context.lock_evidence,
        pdb_parameter_direct=adapter.capabilities.get("pdb_parameter_direct"),
        required_collectors=required, optional_collectors=() if emergency else optional)
    core = emergency_collectors_for_adapter(adapter)
    by_name = {item.collector_name: item for item in results}
    if not report.details["blocking_evidence"]:
        optional = tuple(name for name in optional if name != "blocking_locks")
    complete = all(name in by_name and by_name[name].success and not by_name[name].truncated
                   for name in core) and not (context.rac_enabled and not context.rac_global_snapshot)
    full_complete = all(name in by_name and by_name[name].success and not by_name[name].truncated
                        for name in required + optional) and context.lock_evidence \
        and not report.details["oracle_lock_evidence_reason"] \
        and ("session_capacity" not in optional or report.details["session_capacity"]["status"] == "AVAILABLE") \
        and not report.details["session_capacity"].get("pdb_overview", {}).get("partial_reasons")
    report.details.update({"diagnostic_phase": "EMERGENCY" if emergency else "FINAL",
                           "emergency_evidence_complete": complete,
                           "emergency_evidence_status": "COMPLETE" if complete else "INCOMPLETE",
                           "full_profile_evidence_complete": full_complete if not emergency else False,
                           "full_profile_evidence_status": "PENDING" if emergency else
                           "COMPLETE" if full_complete else "PARTIAL",
                           "supplemental_not_collected": tuple(
                               name for name in required + optional if name not in by_name)
                           if emergency and complete else ()})
    record_slow_gaps(report.details, adapter, emergency)
    return report
