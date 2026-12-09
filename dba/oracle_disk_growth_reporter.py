"""Oracle Disk-Growth sections shared by HTML and the human CLI."""

from datetime import timezone
from decimal import Decimal
from typing import Any

from dba.core import DiagnosticReport, Finding
from dba.reporters import _safe
from dba.reporting.disk_quality import disk_sample_status
from dba.reporting.disk_sections import DISK_FILE_STATES, DISK_STATES, format_disk_duration
from dba.reporting.formatting import format_bytes, format_percent, format_time
from dba.reporting.model import ReportCodeBlock, ReportSection, ReportTable

_LABELS = {
    "ORACLE_ARCHIVE_DEST_FAILURE": "归档目标异常", "ORACLE_FRA_HIGH_USAGE": "FRA 配额使用率达到阈值",
    "ORACLE_TABLESPACE_HIGH_USAGE": "表空间有效上限使用率达到阈值",
    "ORACLE_TEMP_HIGH_USAGE": "TEMP 使用率达到阈值", "ORACLE_UNDO_ERRORS": "UNDO 统计区间记录错误",
    "ORACLE_LONG_TRANSACTION": "已观察到长事务",
}


def _display(value: Any, unit: str) -> str:
    if unit == "file-state":
        return _safe(DISK_FILE_STATES.get(value, value)) if value else "—"
    if unit == "bytes":
        return format_bytes(value if type(value) is int else None)
    if unit == "seconds":
        return format_disk_duration(value)
    if value is None or value == "":
        return "—"
    if unit == "time":
        return format_time(value, target=timezone.utc)
    if unit == "%":
        return format_percent(value)
    return _safe(value)


def _table(rows: list[dict[str, Any]], columns: tuple[tuple[str, str, str], ...], *, limit: int | None = None) -> tuple[ReportTable, ...]:
    return (ReportTable(tuple(label for label, _, _ in columns), tuple(
        tuple(_display(row.get(key), unit) for _, key, unit in columns) for row in rows[:limit])),) if rows else ()


def _observation(finding: Finding) -> str:
    row = finding.evidence
    if "dest_id" in row:
        return f"INST_ID {_display(row['inst_id'], '')} / DEST_ID {row['dest_id']} · {row['status']}"
    if "oldest" in row:
        tx = row["oldest"]
        return (f"{row['observed_count']} 条 · 最早 INST_ID {tx['inst_id']} / SID {tx['sid']} / "
                f"SERIAL# {tx['serial_number']} · {format_disk_duration(tx['transaction_age_seconds'])}")
    if "space_limit" in row:
        return (f"{format_bytes(row['space_used'])} / {format_bytes(row['space_limit'])} · "
                f"余 {format_bytes(max(0, row['space_limit'] - row['space_used']))}")
    if "used_percent" in row:
        inst = f" / INST_ID {row['inst_id']}" if row.get("inst_id") is not None else ""
        return f"{row['tablespace_name']}{inst} · {format_percent(row['used_percent'])}"
    return f"UNDOTSN {row['undotsn']} · ORA-01555 {row['ssolderrcnt']} · 空间不足 {row['nospaceerrcnt']}"


def oracle_disk_sections(report: DiagnosticReport, *,
                         transaction_sql: tuple[ReportCodeBlock, ...] = ()) -> list[ReportSection]:
    details: dict[str, Any] = getattr(report, "details")
    other, fra = details["other"], details["log"]
    identity, container = other["identity"], other["container"]
    samples = {sample["source"]: sample for sample in details["samples"]}

    def evidence_fields(*sources: str) -> tuple[tuple[str, str], ...]:
        for source in sources:
            if source in samples:
                status = disk_sample_status(samples[source])
                if status == "AVAILABLE":
                    return ()
                error = samples[source]["database_error"] or {}
                code = error.get("vendor_code")
                return (("采集状态", DISK_STATES[status] + (f" · {code}" if code else "")),)
        status = "NOT_APPLICABLE" if any(source in details["not_applicable"] for source in sources) else "NOT_COLLECTED"
        return (("采集状态", DISK_STATES[status]),)

    tablespaces = []
    for row in details["space"]:
        if row["category"] == "TEMP":
            continue
        used, allocated = row.get("used_bytes"), row.get("allocated_bytes")
        within_allocated = Decimal(used) * 100 / allocated if type(used) is int and type(allocated) is int and allocated > 0 else None
        tablespaces.append({**row, "allocated_used_percent": within_allocated})
    scope = {"CDB_ROOT": "CDB 根容器", "PDB": "当前 PDB", "NON_CDB": "非 CDB", "UNKNOWN": "容器范围未知"}
    role = identity.get("database_role")
    role_display = {"PRIMARY": "PRIMARY（主库）", "PHYSICAL STANDBY": "PHYSICAL STANDBY（物理备库）",
                    "LOGICAL STANDBY": "LOGICAL STANDBY（逻辑备库）"}
    failures = [item for item in report.findings if item.title == "ORACLE_ARCHIVE_DEST_FAILURE"]
    failed_targets = {(item.evidence["inst_id"], item.evidence["dest_id"]) for item in failures}
    destinations = sorted(other["archive_destinations"],
                          key=lambda row: (row.get("inst_id"), row.get("dest_id")) not in failed_targets)
    observations = tuple((_LABELS[item.title], _observation(item),
                          item.recommendation if item.title == "ORACLE_UNDO_ERRORS" else "")
                         for item in report.findings if item.title != "ORACLE_ARCHIVE_DEST_FAILURE")[:20]
    if failures:
        targets = "；".join(_observation(item) for item in failures[:2])
        observations = (("归档目标异常", f"{len(failures)} 个 · {targets}", "见归档目标明细"), *observations)
    archive = other["archive_24h"] or {}
    largest_data: dict[str, Any] = max((row for row in details["space"] if row["category"] == "DATA"
                        and row.get("allocated_bytes") is not None), key=lambda row: row["allocated_bytes"], default={})
    sections = [
        ReportSection("oracle-disk-overview", "当前空间与日志", summary=(
            "本次为顺序采样。空间数据按各视图可见范围显示，文件系统余量和磁盘增长速率未知。"
            ""),
            fields=(("DB_UNIQUE_NAME", _display(identity.get("db_unique_name"), "")),
                    ("数据库角色", role_display.get(role, _display(role, ""))),
                    ("容器", f"{scope[other['container_scope']]} · {_display(container.get('con_name'), '')}"
                     f" / CON_ID {_display(container.get('con_id'), '')}"),
                    ("标识采样实例", f"{_display(identity.get('instance_name'), '')} / "
                     f"INST_ID {_display(identity.get('inst_id'), '')}"),
                    ("RAC 并行模式（PARALLEL）", _display(identity.get("cluster_mode"), "")),
                    *([("已采集最大数据表空间",
                        f"{_display(largest_data['tablespace_name'], '')} · {_display(largest_data['allocated_bytes'], 'bytes')}")]
                      if largest_data else [])),
            tables=(ReportTable(("观察项", "对象及证据", "复核建议"), observations),) if observations else ()),
        ReportSection("oracle-tablespaces", "表空间使用情况",
            summary="当前容器字典。有效上限由 Oracle 估算，自动扩展设置按文件汇总。UNDO 已使用量含过期与未过期区段。",
            tables=(*_table(tablespaces, (
                ("表空间", "tablespace_name", ""), ("类型", "contents", ""), ("状态", "tablespace_status", "file-state"),
                ("已分配", "allocated_bytes", "bytes"), ("已使用", "used_bytes", "bytes"),
                ("文件配置上限合计", "file_limit_bytes", "bytes"), ("Oracle 有效上限", "effective_limit_bytes", "bytes"),
                ("已分配内剩余", "allocated_free_bytes", "bytes"),
                ("有效剩余", "effective_free_bytes", "bytes"), ("估算可扩展", "effective_extendable_bytes", "bytes"),
                ("已分配内使用率", "allocated_used_percent", "%"),
                ("有效上限使用率", "used_percent", "%"), ("UNDO 保留", "retention", ""))),
                *(() if "space_reclaim" in details else _table(other["datafiles"], (
                    ("表空间", "tablespace_name", ""), ("FILE_ID", "file_id", ""), ("数据文件", "file_name", ""),
                    ("已分配", "size_bytes", "bytes"), ("可存放用户数据", "user_bytes", "bytes"),
                    ("自动扩展", "autoextensible", ""), ("MAXBYTES（配置）", "maxbytes", "bytes"),
                    ("配置可扩展", "configured_extendable_bytes", "bytes"), ("联机状态", "online_status", "file-state")))))),
        ReportSection("oracle-temp", "TEMP",
            summary="当前容器可见的临时表空间。可用容量包含已分配可复用和未分配空间。实例字段随视图版本提供。",
            tables=_table([row for row in details["space"] if row["category"] == "TEMP"], (
                ("表空间", "tablespace_name", ""), ("共享类型", "shared", ""), ("INST_ID", "inst_id", ""),
                ("总容量", "size_bytes", "bytes"), ("已分配", "allocated_bytes", "bytes"),
                ("已使用", "used_bytes", "bytes"), ("可用", "free_bytes", "bytes")))),
        ReportSection("oracle-temp-sessions", "TEMP 会话占用",
            summary="连接实例及当前容器中可关联用户会话的临时段分配容量。段 SQL_ID 仅在各段标识一致时提供。",
            fields=evidence_fields("disk_temp_sessions_container", "disk_temp_sessions"),
            tables=_table(other["temp_sessions"], (("INST_ID", "inst_id", ""), ("CON_ID", "con_id", ""),
                ("SID", "sid", ""), ("SERIAL#", "serial_number", ""), ("账号", "username", ""), ("客户端", "machine", ""),
                ("应用模块", "module", ""), ("表空间", "tablespace_name", ""), ("段类型", "segment_type", ""),
                ("分组分配", "allocated_bytes", "bytes"), ("段数", "segment_count", ""),
                ("段 SQL_ID", "segment_sql_id", ""), ("当前 SQL_ID", "current_sql_id", "")))),
        ReportSection("oracle-segments", "大段对象", summary="当前容器段分配容量排行，分区单列。",
            fields=evidence_fields("disk_segments"),
            tables=_table(other["large_segments"], (("属主", "owner", ""), ("段", "segment_name", ""),
                ("分区", "partition_name", ""), ("类型", "segment_type", ""),
                ("表空间", "tablespace_name", ""), ("已分配", "allocated_bytes", "bytes")))),
        ReportSection("oracle-fra", "快速恢复区（FRA）",
            summary="数据库级视图。可回收为 Oracle 估算，使用量可能包含以前的 FRA 位置。",
            fields=(("配置状态", {"CONFIGURED": "已配置", "NOT_CONFIGURED": "未配置",
                               "UNAVAILABLE": "不可见", "PARTIAL": "已配置，容量证据不完整"}[
                        other["fra_status"]]),
                    ("位置", _display(fra.get("recovery_dest"), "")),
                    ("配额", _display(fra.get("space_limit"), "bytes")),
                    ("已使用", _display(fra.get("space_used"), "bytes")),
                    ("实际配额使用率", _display(fra.get("used_percent"), "%")),
                    ("剩余配额", _display(fra.get("remaining_quota_bytes"), "bytes")),
                    ("估算可回收", _display(fra.get("space_reclaimable"), "bytes"))),
            tables=_table(other["fra_usage"], (("文件类型", "file_type", ""), ("已使用（占配额）", "percent_space_used", "%"),
                ("可回收（占配额）", "percent_space_reclaimable", "%"), ("文件数", "number_of_files", "")))),
        ReportSection("oracle-archive", "归档与 Data Guard",
            summary="按日志身份统计控制文件可见的首条非 RMAN 归档完成记录，窗口 24 小时。"
                    "统计不代表 Redo 生成量或文件系统占用。"
                    "归档目标状态按该查询的 INST_ID 标识，序列只在相同 redo 线程内对照。备库延迟附 Oracle 原生观测时间。",
            fields=(("归档模式", _display(other["log_mode"], "")),
                    ("归档目标", {"CONFIGURED": "已观察到", "NOT_CONFIGURED": "NOARCHIVELOG",
                                  "NOT_OBSERVED": "本次无返回记录", "UNKNOWN": "未知"}[other["archive_status"]]),
                    ("Flashback", _display(identity.get("flashback_on"), "")),
                    ("连接实例 redo 线程", _display(identity.get("redo_thread"), "")),
                    ("24 小时切换记录", _display(archive.get("redo_switches_24h"), "")),
                    ("24 小时归档日志数", _display(archive.get("archived_count_24h"), "")),
                    ("24 小时归档日志字节", _display(archive.get("archived_bytes_24h"), "bytes")),
                    ("备库延迟", {"AVAILABLE": "见下表", "NOT_APPLICABLE": "主库不适用",
                                  "EMPTY": "本次无返回记录", "PARTIAL": "延迟指标不完整", "UNAVAILABLE": "未知"}[other["data_guard_status"]])),
            tables=(*_table(destinations, (
                ("INST_ID", "inst_id", ""), ("DEST_ID", "dest_id", ""), ("目标", "destination", ""), ("类型", "type", ""), ("状态", "status", ""),
                ("应用模式", "recovery_mode", ""), ("原生错误", "error", ""),
                ("归档线程", "archived_thread", ""), ("归档序列", "archived_sequence", ""),
                ("应用线程", "applied_thread", ""), ("应用序列", "applied_sequence", "")), limit=None),
                *_table(other["data_guard_metrics"], (("指标", "name", ""), ("值", "value", ""),
                    ("单位", "unit", ""), ("计算时间（数据库本地）", "time_computed", ""),
                    ("源数据接收时间（数据库本地）", "datum_time", ""))))),
        ReportSection("oracle-undo", "UNDO 区间统计",
            summary="连接实例可见的最近一小时统计区间。CON_ID 0 表示整个 CDB 或非 CDB。",
            fields=evidence_fields("disk_undo_container", "disk_undo"),
            tables=_table(other["undo_intervals"], (("开始", "begin_time", "time"), ("结束", "end_time", "time"),
                ("INST_ID", "inst_id", ""), ("CON_ID", "con_id", ""),
                ("UNDOTSN", "undotsn", ""), ("UNDO 块数", "undoblks", ""), ("事务数", "txncount", ""),
                ("最长查询", "maxquerylen", "seconds"), ("ORA-01555", "ssolderrcnt", ""),
                ("无空间次数", "nospaceerrcnt", ""), ("调优保留时间", "tuned_undoretention", "seconds")))),
        ReportSection("oracle-transactions", "未结束事务",
            summary="连接实例及当前容器中的用户事务。SQL 对应采样时的活动会话，事务起始语句未知。",
            fields=(("完整事务数", _display(other["active_transaction_count"], "")),
                    *(() if other["active_transaction_count"] is not None else
                      (("已观察事务数", _display(other["transaction_observed_count"], "")),)),
                    ("已观察长事务数", _display(other["long_transaction_observed_count"], ""))),
            tables=_table([{**row, "event": row.get("event") if row.get("state") == "WAITING" else None}
                           for row in other["transactions"]], (("INST_ID", "inst_id", ""), ("CON_ID", "con_id", ""),
                ("SID", "sid", ""), ("SERIAL#", "serial_number", ""), ("XID", "xid", ""), ("状态", "transaction_status", ""),
                ("账号", "username", ""), ("客户端", "machine", ""), ("应用", "program", ""),
                ("事务开始", "transaction_start_time", "time"), ("已持续", "transaction_age_seconds", "seconds"),
                ("UNDO 块", "used_ublk", ""), ("UNDO 记录", "used_urec", ""),
                ("当前等待", "event", ""), ("SQL_ID", "sql_id", ""))),
            code_blocks=transaction_sql),
    ]
    return [section for section in sections if section.fields or section.tables or section.code_blocks]
