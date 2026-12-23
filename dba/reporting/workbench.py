"""Slow-report workbench sections. Reads the shared graph; does not rebuild it."""

from __future__ import annotations

import re
from typing import Any

from dba.blocking import sqlserver_request_identity
from dba.core import DiagnosticReport
from dba.reporting.model import ReportSection, ReportTable

_LOCK_RESOURCE_PREFIXES = (
    "KEY:", "PAGE:", "RID:", "OBJECT:", "HOBT:", "FILE:", "EXTENT:",
    "APPLICATION:", "METADATA:", "ALLOCUNIT:", "DATABASE:", "ROWGROUP:",
)

_VISIBLE_CHILDREN = 3
_LOCK_COLUMNS = ("阻塞者", "等待者", "数据库", "Schema", "表名", "持有锁模式", "请求锁模式",
                 "锁类型", "等待时长", "锁信息", "授予状态", "证据状态", "对象解析状态")
_SQLSERVER_KEY = re.compile(r"KEY:\s*(\d+):(\d+)\s*(\([^)]*\))", re.IGNORECASE)


def sqlserver_root_transaction_label(root: dict[str, Any]) -> str:
    if root.get("unfinished_transaction_confirmed") is False:
        return "未观测到未结束事务"
    if (root.get("unfinished_transaction_confirmed") is True and root.get("transaction_observed") is True
            and root.get("transaction_identity_verified") is True):
        return "未结束事务已核验"
    if root.get("transaction_observed") is True:
        return "已观测到事务，归属未核验"
    return "事务归属未核验"


def workbench_sections(report: DiagnosticReport, details: dict[str, Any]) -> list[ReportSection]:
    """Add the shared blocking tree and a lock board for the HTML workbench."""
    sections: list[ReportSection] = []
    tree = _shared_tree(details)
    if tree is not None:
        sections.append(tree)
    locks = _lock_board(report, details)
    if locks is not None:
        sections.append(locks)
    return sections


def _shared_tree(details: dict[str, Any]) -> ReportSection | None:
    graph = details.get("shared_blocking_graph")
    if not isinstance(graph, dict):
        return None
    children = {str(key): [str(child) for child in value] for key, value in (graph.get("children") or {}).items()}
    parents = {str(key): [str(parent) for parent in value] for key, value in (graph.get("parents") or {}).items()}
    impact = {str(row.get("node")): row for row in graph.get("impact") or [] if isinstance(row, dict)}
    for children_of_node in children.values():
        children_of_node.sort(key=lambda child: -impact.get(child, {}).get("total", 0))
    nodes = graph.get("nodes") if isinstance(graph.get("nodes"), dict) else {}
    roots = [str(root) for root in graph.get("roots") or []]
    complete = graph.get("completeness") == "COMPLETE"
    rows: list[tuple[str, ...]] = []

    def role(node: str) -> str:
        named = shared_root_role(details, node)
        if named:
            return named
        if node in children:
            return "中间阻塞"
        return "下游会话"

    def user_and_state(node: str) -> tuple[str, str]:
        record = nodes.get(node) if isinstance(nodes, dict) else None
        if not isinstance(record, dict) or record.get("identity_status") != "MATCHED":
            return "", ""
        state = record.get("state")
        identity = _mapping(record.get("identity"))
        user = _verified_user(details, node, identity)
        return user, "" if state in (None, "") else str(state)

    def row_for(node: str, primary: str) -> tuple[str, ...]:
        counts = impact.get(node) or {}
        user, state = user_and_state(node)
        others = [parent for parent in parents.get(node, []) if parent != primary]
        child_ids = children.get(node, [])
        return (
            node, role(node), user, state, primary,
            "、".join(others),
            str(counts.get("direct", "—")),
            str(counts.get("indirect", "—")),
            str(counts.get("total", "—")),
            ",".join(child_ids),
        )

    seen: set[str] = set()

    def walk(node: str, primary: str) -> None:
        pending = [(node, primary)]
        while pending:
            current, parent = pending.pop()
            if current in seen:
                continue
            seen.add(current)
            rows.append(row_for(current, parent))
            pending.extend((child, current) for child in reversed(children.get(current, [])))

    for root in roots:
        walk(root, "")
    for node in sorted(set(children) | set(parents)):
        if node not in seen:
            primary = _primary_parent(node, parents.get(node, []), roots)
            walk(node, primary)
    if not rows:
        return None
    summary = ""
    if not complete:
        summary = "阻塞关系不完整，还有部分链路未采全。"
    if graph.get("truncated"):
        summary += " 采样已截断，候选根会话不一定是全库真正的根因。"
    unbound = set(details.get("oracle_unbound_blocker_keys") or [])
    if graph.get("engine") == "oracle":
        unbound.update(graph.get("unresolved_nodes") or [])
    return ReportSection(
        "wb-shared-tree", "阻塞关系树", summary=summary,
        fields=(("完整性", str(graph.get("completeness") or "UNKNOWN")),
                ("可见子节点", str(_VISIBLE_CHILDREN))),
        tables=(ReportTable(
            ("会话", "角色", "用户", "状态", "主阻塞者", "其他阻塞者", "直接阻塞", "间接影响", "总影响", "子节点"),
            tuple(rows),
            row_states=tuple("unverified" if row[0] in unbound else "" for row in rows) if unbound else (),
        ),),
    )


def _primary_parent(node: str, parents: list[str], roots: list[str]) -> str:
    root_parents = [parent for parent in parents if parent in roots]
    ordered = sorted(root_parents or parents)
    return ordered[0] if ordered else ""


def _verified_user(details: dict[str, Any], node: str, identity: dict[str, Any]) -> str:
    """Show a user only from an analyzer result that already kept that field."""
    for root in details.get("roots") or []:
        if isinstance(root, dict) and _same_root(root, node):
            for key in ("login_name", "usename", "user_name", "username"):
                value = root.get(key)
                if isinstance(value, str) and value:
                    return value
            return ""
    if not identity or not all(identity.values()):
        return ""
    sessions = [row for row in details.get("sessions") or details.get("all_sessions") or []
                if isinstance(row, dict) and _same_session(row, node)]
    if len(sessions) != 1:
        return ""
    session = sessions[0]
    for key in ("login_name", "usename", "user_name", "username"):
        value = session.get(key)
        if isinstance(value, str) and value:
            return value
    return ""


def _same_root(root: dict[str, Any], node: str) -> bool:
    if str(root.get("session_key") or "") == node:
        return True
    if ":" in node:
        inst, _, sid = node.partition(":")
        return str(root.get("inst_id")) == inst and str(root.get("sid")) == sid
    for key in ("processlist_id", "pid", "session_id", "sid"):
        if str(root.get(key) or "") == node:
            return True
    return False


def _same_session(row: dict[str, Any], node: str) -> bool:
    if ":" in node:
        inst, _, sid = node.partition(":")
        return str(row.get("inst_id")) == inst and str(row.get("sid")) == sid
    for key in ("processlist_id", "pid", "session_id", "sid"):
        if str(row.get(key)) == node:
            return True
    return False


def shared_root_role(details: dict[str, Any], node: str) -> str | None:
    """Role of a shared-graph root. Other modules must not invent a second rule."""
    graph = details.get("shared_blocking_graph")
    if not isinstance(graph, dict):
        return None
    impact = {str(row.get("node")): row for row in graph.get("impact") or [] if isinstance(row, dict)}
    row = impact.get(str(node))
    if not isinstance(row, dict) or not row.get("root_status"):
        return None
    nodes = graph.get("nodes") if isinstance(graph.get("nodes"), dict) else {}
    identity = nodes.get(str(node), {}) if isinstance(nodes, dict) else {}
    identity_status = identity.get("identity_status") if isinstance(identity, dict) else None
    if (identity_status == "CONFLICT" or graph.get("truncated")
            or graph.get("completeness") != "COMPLETE"
            or row.get("root_status") != "OBSERVED_ROOT"):
        return "根阻塞候选"
    return "根阻塞"


def _lock_board(report: DiagnosticReport, details: dict[str, Any]) -> ReportSection | None:
    engine = report.instance.db_type.value
    rows = (_mysql_locks(details) if engine == "mysql" else
            _postgres_locks(details) if engine == "postgresql" else
            _oracle_locks(details) if engine == "oracle" else
            _sqlserver_locks(details))
    locks = _mapping(details.get("lock_resources")) if engine == "sqlserver" else {}
    unmatched = locks.get("unmatched_lock_waits") or []
    limits = [f"锁 DMV 未匹配会话：{'、'.join(map(str, unmatched))}。"] if unmatched else []
    if locks.get("association_status") == "PARTIAL" or (
            locks.get("association_status") == "UNKNOWN" and (rows or unmatched)):
        limits.append("请求与锁 DMV 的关联不完整。")
    if engine == "oracle" and details.get("oracle_lock_evidence_reason"):
        reason = str(details["oracle_lock_evidence_reason"])
        labels = {
            "optional lock query failed": "锁明细采集失败，原生错误见采集记录。",
            "optional lock sample truncated": "锁明细采样截断。",
            "optional lock query not executed": "锁明细未执行，仍保留会话阻塞关系。",
            "some observed edges have no matching native lock pair": "部分阻塞关系未关联到原生锁对。",
        }
        limits.append(labels.get(reason, reason))
    if not rows and not limits:
        return None
    hidden = {"postgresql": {"授予状态"}, "sqlserver": set()}.get(engine, {"证据状态", "授予状态"})
    columns = tuple(index for index, label in enumerate(_LOCK_COLUMNS) if label not in hidden)
    headers = tuple("阻塞关系" if engine == "postgresql" and _LOCK_COLUMNS[i] == "证据状态"
                    else _LOCK_COLUMNS[i] for i in columns)
    return ReportSection(
        "wb-lock-board", "锁信息", summary=" ".join(limits),
        tables=(ReportTable(headers,
                            tuple(tuple(row[index] for index in columns) for row in rows)),) if rows else (),
    )


def _cell(value: object) -> str:
    return "" if value in (None, "") else str(value)


def _mapping(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _items(value: object) -> list[Any]:
    return value if isinstance(value, list) else []


def _mysql_locks(details: dict[str, Any]) -> list[tuple[str, ...]]:
    evidence = details.get("mysql_blocking_evidence")
    edges = evidence.get("edges") if isinstance(evidence, dict) else None
    if not isinstance(edges, list):
        return []
    rows: list[tuple[str, ...]] = []
    for edge in edges:
        if not isinstance(edge, dict):
            continue
        requested = _mapping(edge.get("requested"))
        held = _mapping(edge.get("held"))
        table = requested.get("object_name") or held.get("object_name") or ""
        native = requested.get("lock_id") or held.get("lock_id") or ""
        rows.append((
            _cell(edge.get("blocker_pid")), _cell(edge.get("blocked_pid")),
            "", _cell(requested.get("object_schema") or held.get("object_schema")),
            _cell(table), _cell(held.get("lock_mode")), _cell(requested.get("lock_mode")),
            _cell(requested.get("lock_type") or held.get("lock_type")), "",
            "" if table else _cell(native),
            _lock_statuses(held.get("lock_status"), requested.get("lock_status")),
            _cell(edge.get("edge_evidence_status")),
            _cell(requested.get("resolution_status") or held.get("resolution_status")),
        ))
    return rows


def _postgres_lock_evidence(lock: dict[str, Any]) -> bool:
    return any(lock.get(key) not in (None, "") for key in (
        "object_name", "object_schema", "relation", "transactionid", "locktype",
        "mode", "granted_mode", "request_mode",
    ))


def _postgres_locks(details: dict[str, Any]) -> list[tuple[str, ...]]:
    evidence = details.get("pg_blocking_evidence")
    edges = evidence.get("edges") if isinstance(evidence, dict) else None
    if not isinstance(edges, list):
        return []
    rows: list[tuple[str, ...]] = []
    for edge in edges:
        if not isinstance(edge, dict):
            continue
        lock = _mapping(edge.get("waiting_lock"))
        if not _postgres_lock_evidence(lock):
            continue
        table = lock.get("object_name") or ""
        native = ""
        if not table and lock.get("relation") is not None:
            native = f"relation={lock.get('relation')}"
        elif not table and lock.get("transactionid") is not None:
            native = f"transactionid={lock.get('transactionid')}"
        elif not table and lock.get("locktype"):
            native = str(lock.get("locktype"))
        held = _mapping(edge.get("blocking_lock"))
        held_mode = (held.get("mode") if edge.get("relation_type") == "HARD" and held.get("granted") is True
                     else None)
        wait = lock.get("wait_ms", lock.get("lock_wait_ms"))
        rows.append((
            _cell(edge.get("blocker_pid")), _cell(edge.get("blocked_pid")),
            _cell(lock.get("lock_database_name") or lock.get("datname") or lock.get("database")),
            _cell(lock.get("object_schema")),
            _cell(table), _cell(held_mode) or "未核验",
            _cell(lock.get("request_mode") or lock.get("mode")),
            _cell(lock.get("locktype")),
            f"{wait:,} ms" if type(wait) is int else "", native,
            _lock_statuses("已授予" if held_mode else None, "等待授予" if lock.get("granted") is False else None),
            {"HARD": "硬阻塞（HARD · 已授予冲突锁）",
             "SOFT": "软阻塞（SOFT · 等待队列前序）"}.get(str(edge.get("relation_type")), "未核验"),
            _cell(lock.get("object_resolution")) or ("已解析" if table else ""),
        ))
    return rows


def _oracle_locks(details: dict[str, Any]) -> list[tuple[str, ...]]:
    locks = details.get("oracle_lock_resources")
    if not isinstance(locks, list):
        return []
    rows: list[tuple[str, ...]] = []
    for lock in locks:
        if not isinstance(lock, dict):
            continue
        candidate = lock.get("object_resolution") == "SQL_CANDIDATE_UNVERIFIED"
        schema = lock.get("candidate_schema") if candidate else lock.get("object_schema")
        table = lock.get("candidate_table") if candidate else lock.get("object_name")
        resolution = "等待 SQL 候选（未核验）" if candidate else (
            "对象不可见或未匹配" if lock.get("object_resolution") == "NOT_VISIBLE_OR_UNRESOLVED"
            else _cell(lock.get("object_resolution")))
        native = f"{lock.get('lock_type')} ({lock.get('lock_id1')}, {lock.get('lock_id2')})"
        if lock.get("object_id_source"):
            native += f" · {lock['object_id_source']}={lock['object_id']}"
        inst = lock.get("inst_id")
        blocker = ":".join(str(lock[field]) for field in ("blocker_sid", "blocker_serial_number")
                           if lock.get(field) is not None)
        blocked = ":".join(str(lock[field]) for field in ("blocked_sid", "blocked_serial_number")
                           if lock.get(field) is not None)
        rows.append((
            f"{inst}:{blocker}", f"{inst}:{blocked}",
            _cell(lock.get("database_name")), _cell(schema) or "未解析",
            f"{table}（候选）" if candidate else _cell(table) or "未解析",
            _cell(lock.get("held_mode")), _cell(lock.get("request_mode")), _cell(lock.get("lock_type")),
            f"{lock['current_wait_us'] / 1000:,.3f} ms" if type(lock.get("current_wait_us")) is int else "未核验", native,
            _lock_statuses("已授予" if lock.get("held_mode") else None,
                           "等待授予" if lock.get("request_mode") and lock.get("state") == "WAITING" else None),
            "原生锁对已关联", resolution,
        ))
    return rows


def _lock_resource_text(value: object) -> str:
    text = str(value or "").strip()
    upper = text.upper()
    return text if upper.startswith(_LOCK_RESOURCE_PREFIXES) else ""


def _lock_statuses(held: object, requested: object) -> str:
    return "；".join(f"{label} {value}" for label, value in (("持有", held), ("请求", requested)) if value) or "未采集"


def _sqlserver_locks(details: dict[str, Any]) -> list[tuple[str, ...]]:
    rows: list[tuple[str, ...]] = []
    locks = _mapping(details.get("lock_resources"))
    waiters_by_key: dict[tuple[int, int, str], list[tuple[int, dict[str, Any], set[int]]]] = {}
    for resource in _items(locks.get("resources")):
        if not isinstance(resource, dict):
            continue
        native = _mapping(resource.get("resource"))
        obj = _mapping(resource.get("object"))
        entries = [item for item in _items(resource.get("requests")) if isinstance(item, dict)]
        held = [item for item in entries if item.get("role") == "HOLDER"]
        waiting = [item for item in entries if item.get("role") in {"WAITER", "CONVERTING"}]
        holders = {item["session_id"] for item in held if type(item.get("session_id")) is int}
        database = native.get("database_id")
        entity = native.get("associated_entity_id")
        description = native.get("description")
        resource_id = _cell(resource.get("resource_id"))
        if (native.get("type") == "KEY" and type(database) is int and type(entity) is int
                and isinstance(description, str) and description):
            resource_id = f"KEY: {database}:{entity} {description}"
            waiters_by_key.setdefault((database, entity, description.casefold()), []).extend(
                (len(rows), waiter, holders) for waiter in waiting)
        rows.append((
            "、".join(map(str, sorted(holders))),
            "、".join(dict.fromkeys(_cell(item.get("session_id")) for item in waiting if item.get("session_id") is not None)),
            _cell(native.get("database_name")), _cell(obj.get("schema_name")), _cell(obj.get("object_name")),
            "、".join(dict.fromkeys(item["mode"] for item in held if item.get("mode"))),
            "、".join(dict.fromkeys(item["mode"] for item in waiting if item.get("mode"))),
            _cell(native.get("type")), "", resource_id,
            _lock_statuses("、".join(dict.fromkeys(item["status"] for item in held if item.get("status"))),
                           "、".join(dict.fromkeys(item["status"] for item in waiting if item.get("status")))),
            "锁 DMV 记录", _cell(resource.get("resolution")),
        ))
    sessions: dict[str, list[dict[str, Any]]] = {}
    for row in _items(details.get("all_sessions", details.get("sessions"))):
        if isinstance(row, dict):
            sessions.setdefault(str(row.get("session_id")), []).append(row)
    requests = _items(details.get("all_requests")) or _items(details.get("active_requests"))
    merged_waits: dict[int, list[str]] = {}
    unmatched_sessions = set(locks.get("unmatched_lock_waits") or [])
    for request in requests:
        if not isinstance(request, dict) or not str(request.get("wait_type") or "").upper().startswith("LCK_M_"):
            continue
        resource = _lock_resource_text(request.get("wait_resource"))
        if not resource:
            continue
        sid = request.get("session_id")
        peers = sessions.get(str(sid), [])
        verified = (request.get("request_session_identity") == "MATCHED" and len(peers) == 1
                    and sqlserver_request_identity(request.get("start_time"), peers[0].get("login_time")) == "MATCHED")
        observed_edge = request.get("blocking_attribution_status") in {"OBSERVED", "CYCLE"}
        blocker = request.get("blocking_session_id")
        wait_ms = request.get("wait_ms")
        wait = f"{wait_ms:,} ms" if type(wait_ms) is int and wait_ms >= 0 else ""
        matched = []
        if (verified and observed_edge and type(request.get("request_id")) is int and sid not in unmatched_sessions
                and (key := _SQLSERVER_KEY.fullmatch(resource))):
            matched = [index for index, entry, holders in waiters_by_key.get(
                (int(key[1]), int(key[2]), key[3].casefold()), [])
                if entry.get("session_id") == sid and entry.get("request_id") == request["request_id"]
                and entry.get("blocker_holds_resource") is True and blocker in holders
                and blocker in (entry.get("direct_blockers") or ())]
        if len(matched) == 1:
            merged_waits.setdefault(matched[0], []).append(f"{sid} / {request['request_id']}：{wait}" if wait else "")
            continue
        if not verified:
            # Keep the raw observation in the collector appendix and JSON.
            continue
        rows.append((_cell(blocker) if observed_edge else "", _cell(sid), "", "", "", "未核验", "未采集",
                     resource.partition(":")[0], wait, resource, "未采集",
                     "请求等待资源，锁 DMV 关联未核验", "未核验"))
    for index, waits in merged_waits.items():
        row = rows[index]
        rows[index] = (*row[:8], "；".join(dict.fromkeys(filter(None, waits))), *row[9:11],
                       "请求与锁 DMV 已关联", row[12])
    return rows
