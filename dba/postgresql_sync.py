"""One bounded, non-atomic replication observation for Slow."""
import re
from datetime import datetime, timezone
from typing import Any

from dba.blocking import reachable
from dba.collectors import CollectorResult, reconnect_once
from dba.errors import ToolkitError
from dba.inventory import ValidationError
from dba.postgresql import PostgreSQLAdapter
from dba.slow_profiles import script_for_slow


def waiting(row: dict[str, Any]) -> bool:
    return row.get("wait_event_type") == "IPC" and row.get("wait_event") == "SyncRep"


def collect_sync(adapter: PostgreSQLAdapter, results: list[CollectorResult]) -> None:
    samples = {item.collector_name: item for item in results}
    sessions = samples.get("active_sessions")
    if not sessions or not sessions.success or "sync_rep" in samples or not any(map(waiting, sessions.rows)):
        return
    if "reconnect" in samples:
        return
    if not adapter._ready and not reconnect_once(adapter.connect, adapter.instance.id, results):
        return
    start = datetime.now(timezone.utc)
    try:
        script = adapter.registry.get(script_for_slow(adapter, "sync_rep", "sync_rep"), adapter.instance.db_type)
        if str(int(adapter.get_server_version()) // 10000) not in script.metadata.version_families:
            raise ToolkitError("UnsupportedVersion", "当前版本未审核同步复制专项查询。")
        result = adapter.execute_readonly(script)
    except (ToolkitError, ValidationError, OSError) as exc:
        result = CollectorResult(adapter.instance.id, "sync_rep", start, datetime.now(timezone.utc),
                                 0.0, (), 0, False, False,
                                 exc.error_type if isinstance(exc, ToolkitError) else "RegistryRejected",
                                 str(exc) if isinstance(exc, ToolkitError) else "同步复制脚本缺失或校验失败",
                                 exc.database_error_payload() if isinstance(exc, ToolkitError) else None)
    results.append(result)


def policy(value: str) -> tuple[str, int | None]:
    # Only extract a count from an unambiguous list. Membership belongs to the server.
    member = r'(?:"(?:[^"]|"")+"|\*|[a-z_][a-z_0-9$]*|[0-9]+)'
    names = rf"{member}(?:\s*,\s*{member})*"
    if not value.strip():
        return "未配置", None
    if re.fullmatch(names, value.strip(), re.I):
        return "FIRST", 1
    match = re.fullmatch(rf"(?:(FIRST|ANY)\s+)?([1-9][0-9]{{0,8}})\s*\(\s*{names}\s*\)", value.strip(), re.I)
    if not match:
        return "未解析", None
    return (match[1] or "FIRST").upper(), int(match[2])


def analyze(sessions: dict[int, dict[str, Any]], graph: dict[str, Any], children: dict[int, set[int]],
            sample: CollectorResult | None, threshold: int) -> dict[str, Any]:
    waits = []
    impact: set[int] = set()
    for pid, row in sessions.items():
        if not waiting(row):
            continue
        affected = reachable(pid, children)
        direct = children.get(pid, set()) & affected
        impact.update(affected)
        waits.append({"pid": pid, "datname": row.get("datname"), "duration_ms": row.get("duration_ms"),
                      "wait_ms": None, "is_root": pid in graph["roots"] if graph["native_edges_complete"] else None,
                      "direct_count": len(direct), "indirect_count": len(affected - direct)})
    if not waits:
        return {}
    maximum = max((w["duration_ms"] for w in waits if isinstance(w["duration_ms"], int)), default=None)
    rows = sample.rows if sample and sample.success else ()
    first = rows[0] if rows else {}
    settings = {k: first.get(k) for k in ("synchronous_commit", "commit_source", "commit_unit",
                "synchronous_standby_names", "standby_source", "standby_unit", "in_recovery", "current_lsn")}
    peers = [{k: v for k, v in row.items() if k not in settings} for row in rows if row.get("pid") is not None]
    strategy, required = policy(settings["synchronous_standby_names"] or "")
    visible = all(p.get("state") and p.get("sync_state") for p in peers)
    complete = bool(sample and rows and not sample.truncated and visible
                    and settings["synchronous_standby_names"] is not None and settings["synchronous_commit"] is not None)
    count = sum(p.get("sync_state") == ("quorum" if strategy == "ANY" else "sync")
                and p.get("state") == "streaming" for p in peers)
    reason = "具体原因待查。"
    if not complete:
        reason += "复制信息不完整，请检查采集记录、监控权限和是否被截断。"
    elif settings["in_recovery"] is True:
        reason += "当前是备库（恢复中），看不到主库的同步确认条件。"
    elif settings["in_recovery"] is False:
        if not peers:
            reason += "主库上没看到已连接的 WAL sender，请检查同步备库连接和同步配置。"
        elif required and count < required and all(p["sync_state"] in {"async", "potential",
                                                  "quorum" if strategy == "ANY" else "sync"} for p in peers):
            reason += f"当前处于 streaming 的同步候选节点只有 {count} 个，但策略要求 {required} 个，可能满足不了确认条件。"
    for peer in peers:
        for stage in ("send", "write", "flush", "replay"):
            key = stage + "_bytes"
            value = peer.get(key)
            if settings["in_recovery"] is not False or value is None:
                peer[key] = None
            elif int(value) < 0:
                peer[key] = None
                peer["inconsistent"] = True
            else:
                peer[key] = int(value)
    if any(p[k] for p in peers if p.get("sync_state") in {"sync", "quorum"}
           for k in ("send_bytes", "write_bytes", "flush_bytes", "replay_bytes")):
        reason += "同步节点有 WAL 落后，请按发送、写入、刷盘、回放分段核对。"
    if impact:
        reason += "等待同步确认可能拉长锁阻塞时间，请结合会话和锁一起看。"
    status = "完整" if complete else "受限"
    if not sample:
        status = "未执行"
    elif not sample.success:
        category = (sample.database_error or {}).get("error_category")
        status = {"PERMISSION_DENIED": "功能受限", "TIMEOUT": "执行超时"}.get(
            str(category), "版本不支持" if sample.error_type == "UnsupportedVersion" else "采集失败")
    return {"waiters": waits, "affected_pids": sorted(impact), "lock_complete": graph["native_edges_complete"],
            "max_sql_ms": maximum, "attention": bool(impact or maximum is not None and maximum >= threshold * 1000),
            "settings": settings, "target_synchronous_commit": None, "strategy": strategy if complete else "未确认",
            "required": required if complete else None, "senders": peers, "complete": complete,
            "observation": "当前事务正在等同步备库确认。" + reason,
            "status": status,
            "caution": "各项数据依次采集，等待可能已经结束，且看不到精确等待时长和该事务自己的同步设置。主库可能已经提交，不要直接取消或重试。"}
