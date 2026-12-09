"""Present the PostgreSQL storage snapshot through the standard report model."""

import re
from collections import Counter
from collections.abc import Callable
from datetime import timezone
from typing import Any

from dba.core import DiagnosticReport
from dba.postgresql_disk_growth import pg_storage_integer
from dba.reporters import _safe
from dba.reporting.disk_sections import DISK_STATES
from dba.reporting.disk_sections import format_disk_duration as _seconds
from dba.reporting.formatting import format_bytes, format_time
from dba.reporting.model import ReportCodeBlock, ReportSection, ReportTable
from dba.sql_text_evidence import sql_text_evidence_label

_FINDINGS = {
    "PG_SLOT_WAL_UNAVAILABLE": "复制槽所需 WAL 或槽状态异常",
    "PG_WAL_RETENTION_SLOT": "非活动复制槽存在 WAL 保留线索",
    "PG_ARCHIVE_FAILURE": "最近归档失败晚于成功记录",
    "PG_LONG_TRANSACTION": "已观察到长事务",
}
_TRANSACTION_STATES = {
    "active": "active（执行中）",
    "idle in transaction": "idle in transaction（事务中空闲）",
    "idle in transaction (aborted)": "idle in transaction (aborted)（事务已失败，连接空闲）",
}


def _text(value: Any) -> str:
    if type(value) is bool:
        return "是" if value else "否"
    return "—" if value is None else _safe(value)


def _bytes(value: Any) -> str:
    return format_bytes(pg_storage_integer(value))


def _configuration_capacity(value: Any) -> str:
    if str(value) == "-1":
        return "无限制（-1）"
    match = re.fullmatch(r"(\d+)\s*(B|kB|MB|GB|TB)?", str(value))
    if match is None:
        return _text(value)
    units = {None: 1, "B": 1, "kB": 1024, "MB": 1024**2, "GB": 1024**3, "TB": 1024**4}
    return format_bytes(int(match[1]) * units[match[2]])


def _time(value: Any) -> str:
    return format_time(value, target=timezone.utc) if value is not None else "—"


def _replication_source(evidence: dict[str, Any], empty_label: str) -> str:
    return empty_label if evidence["status"] == "EMPTY" else _source(evidence)


Column = tuple[str, str, Callable[[Any], str]]


def _table(rows: list[dict[str, Any]], columns: tuple[Column, ...], limit: int | None = None) -> tuple[ReportTable, ...]:
    if not rows:
        return ()
    return (ReportTable(tuple(title for title, _, _ in columns), tuple(
        tuple(display(row.get(key)) for _, key, display in columns) for row in rows[:limit])),)


def _source(evidence: dict[str, Any]) -> str:
    return DISK_STATES[evidence["status"]]


def _filestat(value: dict[str, Any]) -> str:
    size = _bytes(value["size_bytes"])
    lower = value["size_lower_bound_bytes"]
    if lower is not None:
        size += f"（下界 {_bytes(lower)}）"
    count = value["file_count"]
    if count is not None:
        return f"{size} · {count:,} 个文件"
    if value["files_observed"] is not None:
        return f"{size} · 已观察 {value['files_observed']:,} 个文件"
    return _source(value["evidence"])


def postgresql_disk_sections(report: DiagnosticReport, *,
                             transaction_sql: tuple[ReportCodeBlock, ...] = ()) -> list[ReportSection]:
    details: dict[str, Any] = getattr(report, "details")
    other = details["other"]
    wal, current, generation = other["wal_retention"], other["wal_current"], other["wal_generation"]
    database: dict[str, Any] = next(iter(details["space"]), {})
    temp = other["temp_cumulative"]
    transactions = other["transactions"]
    transaction_source = other["transaction_evidence"]
    transaction_summary = _source(transaction_source)
    if transaction_source["status"] in {"AVAILABLE", "EMPTY", "TRUNCATED"}:
        transaction_summary += f" · 已观察 {transaction_source['row_count']:,} 条"
        counts = Counter(row.get("state") for row in transactions)
        if counts:
            transaction_summary += " · " + "、".join(
                f"{_TRANSACTION_STATES.get(state, _text(state))} {count:,}"
                for state, count in counts.most_common())
    observed = []
    for finding in report.findings[:20]:
        row = finding.evidence
        target = _text(row.get("slot_name", row.get("pid", row.get("last_failed_wal"))))
        if finding.title == "PG_LONG_TRANSACTION":
            target = f"PID {target} · {_seconds(row.get('age_seconds'))}"
        advice = finding.recommendation if finding.title == "PG_ARCHIVE_FAILURE" else ""
        observed.append((_FINDINGS[finding.title], target, advice))
    role = {"PRIMARY": "主库模式（非恢复）", "STANDBY": "备库／恢复模式", "UNKNOWN": "未知"}
    sections = [ReportSection("pg-disk-overview", "当前空间与 WAL",
        summary="顺序采样。文件大小来自数据库目录条目。增长速率、文件系统实际分配和磁盘余量未采集。",
        fields=(("本机角色", role[other["replication_role"]]),
                ("采样数据库", _text(database.get("database_name"))),
                ("当前数据库容量", _bytes(database.get("size_bytes"))),
                ("本机 pg_wal 普通文件", _filestat(current)),
                ("WAL 自重置累计生成量", _bytes(generation["wal_bytes"]) if generation["evidence"]["status"] == "AVAILABLE"
                 else _source(generation["evidence"])),
                ("当前事务采集", transaction_summary)),
        tables=(ReportTable(("观察项", "复制槽、PID 或 WAL", "复核建议"), tuple(observed)),) if observed else ())]
    sections.append(ReportSection("pg-wal-generation", "WAL 生成统计",
        summary="本机集群计数。统计重置后累计值受采样时点影响。",
        fields=(("重置时间", _time(generation["stats_reset"])),
                ("WAL 记录数", _text(generation["wal_records"])), ("全页映像数", _text(generation["wal_fpi"])))))
    slots = wal["slots"]
    sections.append(ReportSection("wal-retention", "WAL 保留与复制槽",
        summary=("每个槽的 LSN 距离是本机 WAL 位置至 restart_lsn 的字节距离。复制槽可能覆盖同一段 WAL，"
                 "这些距离不可相加为物理占用。max_slot_wal_keep_size 的 -1 表示无限制。"
                 " safe_wal_size 为空时按原生状态判断。"
                 + (" 采集截断，槽总数未知。" if wal["slots_evidence"]["status"] == "TRUNCATED" else "")),
        fields=(("槽采集状态", _source(wal["slots_evidence"])), ("已观察槽数", _text(wal["slot_count_observed"])),
                ("本机 WAL 位置", _text(wal["current_lsn"])), ("位置来源", _text(wal["lsn_source"])),
                ("wal_keep_size", _configuration_capacity(wal["wal_keep_size"])),
                ("max_slot_wal_keep_size", _configuration_capacity(wal["max_slot_wal_keep_size"])),
                ("max_wal_size（检查点软限制）", _configuration_capacity(wal["max_wal_size"]))),
        tables=_table(slots, (("槽名", "slot_name", _text), ("类型", "slot_type", _text),
            ("活动", "active", _text), ("PID", "active_pid", _text), ("数据库", "database", _text),
            ("插件", "plugin", _text), ("restart_lsn", "restart_lsn", _text),
            ("confirmed_flush_lsn", "confirmed_flush_lsn", _text), ("LSN 距离", "retained_wal_estimate_bytes", _bytes),
            ("WAL 状态", "wal_status", _text), ("槽失效前可写 WAL 量", "safe_wal_size", _bytes),
            ("失效原因", "invalidation_reason", _text)))))
    archive = wal["archive"] or {}
    sections.append(ReportSection("pg-disk-archive", "WAL 归档",
        summary="成功和失败次数自统计重置时累计。",
        fields=(("采集状态", _source(wal["archive_evidence"])),
                *((label, (_time if key.endswith("_time") or key == "stats_reset" else _text)(archive.get(key))) for label, key in (
                    ("archive_mode", "archive_mode"), ("累计成功", "archived_count"),
                    ("累计失败", "failed_count"), ("最近成功 WAL", "last_archived_wal"),
                    ("最近成功时间", "last_archived_time"), ("最近失败 WAL", "last_failed_wal"),
                    ("最近失败时间", "last_failed_time"), ("重置时间", "stats_reset"))))))
    replicas = other["replicas"]
    standby_fields = (("本机流复制接收并同步 LSN", _text(wal["current_lsn"])),
                      ("本机已回放 LSN", _text(wal["local_replay_lsn"])),
                      ("本机接收到回放距离", _bytes(wal["receive_replay_distance_bytes"]))) if wal["in_recovery"] is True else ()
    sections.append(ReportSection("pg-disk-replication", "流复制进度",
        summary=("发送端延迟是近期 WAL 的写入、刷盘与回放响应时间。NULL 保留为未知。"
                 " sent_lsn 与 replay_lsn 的字节距离用于观察待回放进度。"),
        fields=(("本机发送进程", _replication_source(other["replica_evidence"], "本次无 WAL 发送进程")),
                ("本机接收进程", _replication_source(other["receiver_evidence"], "本次无 WAL 接收进程")),
                *standby_fields),
        tables=(*_table(replicas, (("发送 PID", "pid", _text), ("发送进程启动", "backend_start", _time),
            ("对端应用", "application_name", _text), ("对端地址", "client_addr", _text), ("发送状态", "state", _text),
            ("同步状态", "sync_state", _text), ("已发送 LSN", "sent_lsn", _text), ("对端已写入 LSN", "write_lsn", _text),
            ("对端已刷盘 LSN", "flush_lsn", _text), ("对端已回放 LSN", "replay_lsn", _text),
            ("发送至回放距离", "sent_replay_distance_bytes", _bytes), ("写入延迟", "write_lag_seconds", _seconds),
            ("刷盘延迟", "flush_lag_seconds", _seconds), ("回放延迟", "replay_lag_seconds", _seconds))),
            *_table(other["wal_receiver"], (("接收状态", "status", _text), ("槽名", "slot_name", _text),
                   ("上游主机", "sender_host", _text), ("上游端口", "sender_port", _text),
                   ("本机已写入 LSN", "written_lsn", _text), ("本机已刷盘 LSN", "flushed_lsn", _text),
                   ("最近上报上游的 LSN", "latest_end_lsn", _text), ("最近上报时间", "latest_end_time", _time))))))
    relations = other["largest_relations"]
    sections.append(ReportSection("pg-disk-relations", "表与索引容量",
        summary=("当前库可见对象按总容量取前 200 项。表容量含 TOAST 等辅助存储，索引容量为表的索引合计。"
                 " 分区子表单独显示。"),
        fields=(("采集状态", _source(other["relation_evidence"])),),
        tables=_table(relations, (("模式", "schema_name", _text), ("对象", "relation_name", _text),
            ("原生类型", "relation_kind", _text), ("表容量", "table_bytes", _bytes),
            ("索引容量", "index_bytes", _bytes), ("合计", "total_bytes", _bytes)))))
    sections.append(ReportSection("pg-disk-temp", "临时文件",
        summary="当前文件限本机 pg_default 普通临时文件。累计计数限当前数据库，自统计重置开始。",
        fields=(("pg_default 当前文件", _filestat(other["temp_current"])),
                ("当前库累计写入", _bytes(temp["temp_bytes"])), ("当前库累计文件数", _text(temp["temp_files"])),
                ("重置时间", _time(temp["stats_reset"])))))
    sections.append(ReportSection("pg-disk-transactions", "当前事务",
        summary="等待事件和会话状态独立。空闲时显示最近采样语句。",
        tables=_table([{**row, "sql_evidence_display": sql_text_evidence_label(row) if row.get("query") else None}
                       for row in transactions], (
            ("PID", "pid", _text), ("数据库 OID", "datid", _text), ("数据库", "datname", _text),
            ("用户", "usename", _text), ("应用", "application_name", _text),
            ("客户端 IP", "client_addr", _text), ("客户端主机", "client_hostname", _text),
            ("客户端端口", "client_port", _text), ("会话启动", "backend_start", _time),
            ("原生状态", "state", _text), ("事务开始", "xact_start", _time),
            ("采样时间", "transaction_sampled_at", _time), ("持续时间", "transaction_age_seconds", _seconds),
            ("backend_xid", "backend_xid", _text), ("backend_xmin", "backend_xmin", _text),
            ("等待类型", "wait_event_type", _text), ("等待事件", "wait_event", _text),
            ("SQL 文本证据", "sql_evidence_display", _text))), code_blocks=transaction_sql))
    return sections
