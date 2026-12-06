"""Classify native PostgreSQL blocking edges using a separately sampled lock snapshot."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from enum import StrEnum
from typing import Any

from dba.collectors import CollectorResult


def compact_postgresql_evidence(details: dict[str, Any]) -> None:
    """Keep one lossless copy of repeated lock rows and paired native edge evidence."""
    evidence = details.get("pg_blocking_evidence")
    shared = details.get("shared_blocking_graph")
    if not evidence or not shared or not evidence["edges"] or evidence.get("reference_encoding"):
        return
    locks = evidence["locks"]
    def key(row: dict[str, Any]) -> str:
        return json.dumps(row, sort_keys=True, default=str)

    indexes = {key(row): index for index, row in enumerate(locks)}
    classified = evidence["edges"]
    native = evidence["native_edges"]
    for index, shared_row in enumerate(shared["native_edges"]):
        row = shared_row["native"]
        if index < len(native) and index < len(classified) and row == {**native[index], "lock_evidence": classified[index]}:
            shared_row["native"] = {"pg_edge_ref": index}
    for edge in classified:
        for item in (edge, *edge.get("lock_matches", ())):
            for name in ("waiting_lock", "blocking_lock"):
                lock = item.get(name)
                if isinstance(lock, dict) and (lock_index := indexes.get(key(lock))) is not None and locks[lock_index] == lock:
                    item[name] = {"pg_lock_ref": lock_index}
    evidence["reference_encoding"] = "pg-evidence-index-v1"


def expand_postgresql_evidence(details: dict[str, Any]) -> None:
    """Restore the report view for consumers that need embedded native evidence."""
    evidence = details.get("pg_blocking_evidence", {})
    if evidence.get("reference_encoding") != "pg-evidence-index-v1":
        return
    locks = evidence["locks"]
    edges = evidence["edges"]
    for edge in edges:
        for item in (edge, *edge.get("lock_matches", ())):
            for name in ("waiting_lock", "blocking_lock"):
                lock = item.get(name)
                if isinstance(lock, dict) and "pg_lock_ref" in lock:
                    item[name] = locks[lock["pg_lock_ref"]]
    for shared_row in details["shared_blocking_graph"]["native_edges"]:
        if "pg_edge_ref" in shared_row["native"]:
            index = shared_row["native"]["pg_edge_ref"]
            shared_row["native"] = {**evidence["native_edges"][index], "lock_evidence": edges[index]}
    evidence.pop("reference_encoding")


_LOCK_TAG = ("locktype", "database", "relation", "page", "tuple", "virtualxid",
             "transactionid", "classid", "objid", "objsubid")
_MODES = {
    "AccessShareLock": {"AccessExclusiveLock"},
    "RowShareLock": {"ExclusiveLock", "AccessExclusiveLock"},
    "RowExclusiveLock": {"ShareLock", "ShareRowExclusiveLock", "ExclusiveLock", "AccessExclusiveLock"},
    "ShareUpdateExclusiveLock": {"ShareUpdateExclusiveLock", "ShareLock", "ShareRowExclusiveLock",
                                 "ExclusiveLock", "AccessExclusiveLock"},
    "ShareLock": {"RowExclusiveLock", "ShareUpdateExclusiveLock", "ShareRowExclusiveLock",
                  "ExclusiveLock", "AccessExclusiveLock"},
    "ShareRowExclusiveLock": {"RowExclusiveLock", "ShareUpdateExclusiveLock", "ShareLock",
                              "ShareRowExclusiveLock", "ExclusiveLock", "AccessExclusiveLock"},
    "ExclusiveLock": {"RowShareLock", "RowExclusiveLock", "ShareUpdateExclusiveLock", "ShareLock",
                      "ShareRowExclusiveLock", "ExclusiveLock", "AccessExclusiveLock"},
    "AccessExclusiveLock": {"AccessShareLock", "RowShareLock", "RowExclusiveLock", "ShareUpdateExclusiveLock",
                            "ShareLock", "ShareRowExclusiveLock", "ExclusiveLock", "AccessExclusiveLock"},
}
_RESOURCE_KEYS = {
    "relation": ("database", "relation"),
    "extend": ("database", "relation"),
    "page": ("database", "relation", "page"),
    "tuple": ("database", "relation", "page", "tuple"),
    "transactionid": ("transactionid",),
    "virtualxid": ("virtualxid",),
    "object": ("database", "classid", "objid", "objsubid"),
    "advisory": ("database", "classid", "objid", "objsubid"),
}


def _time(value: Any) -> datetime | None:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return None
    return value if isinstance(value, datetime) and value.tzinfo is not None else None


def _tag(row: dict[str, Any]) -> tuple[Any, ...] | None:
    required = _RESOURCE_KEYS.get(str(row.get("locktype")))
    if required is None or any(row.get(key) is None for key in required):
        return None
    return tuple(row.get(key) for key in _LOCK_TAG)


class IdentityStatus(StrEnum):
    MATCHED = "MATCHED"
    INCOMPLETE = "IDENTITY_INCOMPLETE"
    CONFLICT = "IDENTITY_CONFLICT"
    NOT_OBSERVED = "NOT_OBSERVED"
    AMBIGUOUS = "AMBIGUOUS"


def backend_identity(expected: dict[str, Any], observed: dict[str, Any]) -> IdentityStatus:
    if not observed:
        return IdentityStatus.NOT_OBSERVED
    required = ("pid", "backend_start", "datid")
    if any(expected.get(key) not in (None, "") and observed.get(key) not in (None, "")
           and expected[key] != observed[key] for key in (*required, "datname")):
        return IdentityStatus.CONFLICT
    if any(expected.get(key) in (None, "") or observed.get(key) in (None, "") for key in required):
        return IdentityStatus.INCOMPLETE
    return IdentityStatus.MATCHED


def edge_identity(edge: dict[str, Any], prefix: str, session: dict[str, Any]) -> IdentityStatus:
    return backend_identity(
        {field: edge.get(f"{prefix}_{field}") for field in ("pid", "backend_start", "datid", "datname")}, session)


def _lock_status(result: CollectorResult | None, has_edges: bool) -> str:
    if result is None:
        return "NOT_COLLECTED" if has_edges else "NOT_APPLICABLE"
    if result.success:
        return "TRUNCATED" if result.truncated else "AVAILABLE"
    category = (result.database_error or {}).get("error_category")
    if category == "PERMISSION_DENIED":
        return "PERMISSION_DENIED"
    if category == "TIMEOUT":
        return "TIMEOUT"
    if result.error_type in ("RegistryRejected", "REGISTRY_INVALID"):
        return "REGISTRY_INVALID"
    if result.error_type in ("REGISTRY_MISSING", "UNSUPPORTED_VERSION"):
        return result.error_type
    return "QUERY_FAILED"


def lock_evidence(edges: list[dict[str, Any]], sessions: dict[int, dict[str, Any]],
                  result: CollectorResult | None, blocking_complete: bool,
                  waitstart_supported: bool) -> dict[str, Any]:
    rows = list(result.rows) if result is not None and result.success else []
    state = _lock_status(result, bool(edges))
    by_pid: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if type(row.get("pid")) is int:
            by_pid[row["pid"]].append(row)
    classified = []
    for edge in edges:
        raw_waiter, raw_blocker = edge.get("blocked_pid"), edge.get("blocker_pid")
        waiter = raw_waiter if type(raw_waiter) is int else -1
        blocker = raw_blocker if type(raw_blocker) is int else -1
        waiter_identity = sessions.get(waiter, {})
        blocker_identity = sessions.get(blocker, {})
        waiter_status = edge_identity(edge, "blocked", waiter_identity)
        blocker_status = edge_identity(edge, "blocker", blocker_identity)
        item = {"blocked_pid": raw_waiter, "blocker_pid": raw_blocker, "native_order": edge.get("native_order"),
                "edge_sampled_at": edge.get("edge_sampled_at"),
                "blocked_backend_start": edge.get("blocked_backend_start"),
                "blocker_backend_start": edge.get("blocker_backend_start"),
                "blocked_datid": edge.get("blocked_datid"), "blocker_datid": edge.get("blocker_datid"),
                "blocked_datname": edge.get("blocked_datname"), "blocker_datname": edge.get("blocker_datname"),
                "wait_event_type": edge.get("wait_event_type"), "wait_event": edge.get("wait_event"),
                "relation_type": "UNKNOWN", "prepared_transaction": blocker == 0,
                "blocked_identity_status": waiter_status, "blocker_identity_status": blocker_status,
                "reason": None, "waiting_lock": None, "blocking_lock": None}
        if blocker == 0:
            waits = [row for row in by_pid.get(waiter, []) if row.get("granted") is False
                     and waiter_status == IdentityStatus.MATCHED
                     and row.get("backend_start") == waiter_identity.get("backend_start")
                     and row.get("datid") == waiter_identity.get("datid")]
            if len(waits) == 1:
                observed_at = _time(edge.get("edge_sampled_at"))
                waitstart = _time(waits[0].get("waitstart"))
                if observed_at is not None and (waitstart is None or waitstart <= observed_at):
                    item["waiting_lock"] = waits[0]
            item["reason"] = "原生 PID 0 表示预备事务，持有者身份尚未解析"
        elif waiter_status != IdentityStatus.MATCHED or blocker_status != IdentityStatus.MATCHED:
            item["reason"] = f"会话身份未核验：等待者 {waiter_status}，阻塞者 {blocker_status}"
        else:
            observed_at = _time(edge.get("edge_sampled_at"))
            waits = [row for row in by_pid.get(waiter, []) if row.get("granted") is False
                     and row.get("backend_start") == waiter_identity.get("backend_start")
                     and row.get("datid") == waiter_identity.get("datid")]
            if len(waits) == 1:
                start = _time(waits[0].get("waitstart"))
                if observed_at is None or start is None or start <= observed_at:
                    item["waiting_lock"] = waits[0]
            matches = []
            for requested in waits:
                resource = _tag(requested)
                waitstart = _time(requested.get("waitstart"))
                sampled_at = _time(requested.get("lock_sampled_at"))
                if (resource is None or observed_at is None or sampled_at is None or sampled_at < observed_at
                        or (waitstart is not None and waitstart > observed_at)):
                    continue
                for held in by_pid.get(blocker, []):
                    if (held.get("backend_start") != blocker_identity.get("backend_start")
                            or held.get("datid") != blocker_identity.get("datid")
                            or _time(held.get("lock_sampled_at")) != sampled_at
                            or _tag(held) != resource
                            or held.get("mode") not in _MODES.get(str(requested.get("mode")), set())):
                        continue
                    if held.get("granted") is True:
                        matches.append(("HARD", requested, held))
                    elif held.get("granted") is False:
                        predecessor = _time(held.get("waitstart"))
                        if observed_at and predecessor and waitstart and predecessor < waitstart <= observed_at:
                            matches.append(("SOFT", requested, held))
            item["lock_matches"] = [{"relation_type": relation, "waiting_lock": requested, "blocking_lock": held}
                                    for relation, requested, held in matches]
            if state != "AVAILABLE" or not blocking_complete:
                item["reason"] = "锁证据或原生阻塞采样不完整"
            elif observed_at is None or edge.get("wait_event_type") != "Lock":
                item["reason"] = "原生边未关联至可核验时间的 Lock 等待"
            elif len(matches) == 1:
                item["relation_type"], item["waiting_lock"], item["blocking_lock"] = matches[0]
            else:
                item["reason"] = "锁状态已变化，或无法唯一匹配冲突锁与队列顺序"
        classified.append(item)
    return {"status": state, "reason": result.error_message if result else None, "blocking_complete": blocking_complete,
            "waitstart_supported": waitstart_supported, "native_edges": edges,
            "edges": classified, "locks": rows}


def verified_lock_wait(edge: dict[str, Any], identity: dict[str, Any]) -> tuple[tuple[Any, ...], int] | None:
    lock = edge.get("waiting_lock")
    if not isinstance(lock, dict) or edge_identity(edge, "blocked", identity) != IdentityStatus.MATCHED:
        return None
    tag = _tag(lock)
    start, sampled = _time(lock.get("waitstart")), _time(lock.get("lock_sampled_at"))
    observed = _time(edge.get("edge_sampled_at"))
    milliseconds = lock.get("lock_wait_ms")
    if (tag is None or not (start and observed and sampled and start <= observed <= sampled)
            or lock.get("granted") is not False or edge.get("wait_event_type") != "Lock"
            or backend_identity(identity, lock) != IdentityStatus.MATCHED
            or type(milliseconds) is not int or milliseconds < 0):
        return None
    return (identity["pid"], identity["backend_start"], identity["datid"], tag), milliseconds


def lock_wait_summary(evidence: dict[str, Any]) -> dict[str, Any]:
    """Count verified waits by backend and native lock tag, independent of blocker fanout."""
    values: dict[tuple[Any, ...], int] = {}
    if evidence.get("waitstart_supported") is False:
        return {"status": "UNSUPPORTED", "longest_ms": None, "wait_count": 0}
    status = evidence.get("status", "NOT_COLLECTED")
    identities = evidence.get("session_identities", {})
    observed_waiters: set[Any] = set()
    sampled_waiters: set[Any] = set()
    for edge in evidence.get("edges", []):
        pid = edge.get("blocked_pid")
        sampled_waiters.add(pid)
        wait = verified_lock_wait(edge, identities.get(str(pid), {}))
        if wait is not None:
            key, milliseconds = wait
            values[key] = max(milliseconds, values.get(key, 0))
            observed_waiters.add(pid)
    covered = status == "AVAILABLE" and evidence.get("blocking_complete") and observed_waiters == sampled_waiters
    return {"status": ("OBSERVED" if covered else "PARTIAL") if values else
            "UNKNOWN" if status == "AVAILABLE" else status,
            "source_status": status, "reason": evidence.get("reason"),
            "longest_ms": max(values.values(), default=None), "wait_count": len(values)}
