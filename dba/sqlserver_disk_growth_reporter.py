"""SQL Server storage views shared by the human CLI and HTML."""

from datetime import timezone
from decimal import Decimal
from typing import Any

from dba.core import DiagnosticReport, Finding
from dba.reporters import _safe
from dba.reporting.disk_sections import (
    DISK_FILE_STATES,
    DISK_FILE_TYPES,
    DISK_STATES,
    format_disk_duration,
)
from dba.reporting.formatting import format_bytes, format_percent, format_time
from dba.reporting.model import ReportCodeBlock, ReportSection, ReportTable

_LABELS = {
    "SQLSERVER_LOG_HIGH_USAGE": ("日志已用达到阈值", "log_used_percent"),
    "SQLSERVER_LOG_REUSE_BLOCKED": ("日志复用等待", "log_reuse_wait_desc"),
    "SQLSERVER_DATAFILE_NEAR_LIMIT": ("数据文件接近配置上限", "file_name"),
    "SQLSERVER_TEMPDB_HIGH_USAGE": ("TempDB 文件已分配比例达到阈值", "file_id"),
    "SQLSERVER_OLD_ACTIVE_TRANSACTION": ("目标库长事务", "transaction_id"),
    "SQLSERVER_AG_REPLICA_UNHEALTHY": ("可用性副本同步异常", "replica_server_name"),
}
_REUSE_STATUS = {"NOTHING": "NOTHING（无复用等待）", "LOG_BACKUP": "LOG_BACKUP（等待日志备份）",
                 "ACTIVE_TRANSACTION": "ACTIVE_TRANSACTION（存在活动事务）"}


def _show(value: Any, unit: str = "") -> str:
    if value is None or value == "":
        return "—"
    if unit == "bytes":
        return format_bytes(value) if value >= 0 else "-" + format_bytes(-value)
    if unit == "kilobytes":
        return format_bytes(value * 1024)
    if unit == "megabytes":
        return format_bytes(round(Decimal(str(value)) * 1024**2))
    if unit == "time":
        return format_time(value, target=timezone.utc)
    if unit == "seconds":
        return format_disk_duration(value)
    if unit == "%":
        return format_percent(value)
    if unit == "bool":
        return "是" if value in (True, 1) else "否"
    return _safe(value)


def _table(rows: list[dict[str, Any]], columns: tuple[tuple[str, str, str], ...]) -> tuple[ReportTable, ...]:
    return (ReportTable(tuple(label for label, _, _ in columns), tuple(
        tuple(_show(row.get(key), unit) for _, key, unit in columns) for row in rows)),) if rows else ()


def _finding(finding: Finding) -> tuple[str, str, str]:
    label, field = _LABELS[finding.title]
    value = finding.evidence[field]
    fact = (_REUSE_STATUS.get(value, _show(value)) if field == "log_reuse_wait_desc"
            else _show(value, "%" if field == "log_used_percent" else ""))
    if finding.title == "SQLSERVER_OLD_ACTIVE_TRANSACTION":
        fact = f"事务 {fact} · 会话 {_show(finding.evidence.get('session_id'))} · {format_disk_duration(finding.evidence.get('age_seconds'))}"
    advice = finding.recommendation if finding.title == "SQLSERVER_AG_REPLICA_UNHEALTHY" else ""
    return label, fact, advice


def _file_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    def growth(row: dict[str, Any]) -> str:
        value = row["growth_increment"]
        mode = row["growth_mode"]
        if mode in {"FIXED_PAGES", "PERCENT"}:
            return _show(value, "bytes" if mode == "FIXED_PAGES" else "%")
        return {"UNKNOWN": "未知", "DISABLED": "关闭"}[mode]
    return [{**row, "growth_label": growth(row),
             "file_type": DISK_FILE_TYPES.get(_show(row.get("file_type")), _show(row.get("file_type"))),
             "file_state": DISK_FILE_STATES.get(_show(row.get("file_state")), _show(row.get("file_state"))),
             "file_limit_label": "配置未设上限" if row["max_size_state"] == "UNLIMITED" else
             "禁止增长" if row["max_size_state"] == "NO_GROWTH" else _show(row["max_size_bytes"], "bytes")}
            for row in rows]


def sqlserver_disk_sections(report: DiagnosticReport, *, transaction_sql: tuple[ReportCodeBlock, ...] = ()) -> list[ReportSection]:
    details: dict[str, Any] = getattr(report, "details")
    other, log = details["other"], details["log"]
    vlf = other["vlf"]
    temp_sessions = other["temp_sessions"]
    eligible = max((row.get("eligible_session_count") or 0 for row in temp_sessions), default=0)
    tx_logs = [{**row, "session_list": ", ".join(str(sid) for sid in row["session_ids"])}
               for row in other["transaction_log_usage"]]
    tx_context = {"VERIFIED": "身份已核验", "IDENTITY_UNVERIFIED": "身份未核验",
                  "TEXT_UNAVAILABLE": "文本不可用", "NOT_OBSERVED": "无当前请求",
                  "AMBIGUOUS": "标识不唯一", "UNKNOWN": "未知"}
    transactions = [{**row, **{key: tx_context[row[key]] for key in ("current_sql_status", "recent_batch_status")
                               if key in row}} for row in other["transactions"]]
    observations = tuple(_finding(item) for item in report.findings[:20])
    largest_data: dict[str, Any] = max((row for row in details["space"] if row["category"] == "DATA"
                        and row.get("size_bytes") is not None), key=lambda row: row["size_bytes"], default={})
    file_columns = (("FILE_ID", "file_id", ""), ("逻辑名称", "file_name", ""), ("类型", "file_type", ""),
                    ("已分配", "size_bytes", "bytes"), ("自动增长", "growth_label", ""),
                    ("配置上限", "file_limit_label", ""))
    sections = [
        ReportSection("sqlserver-disk-overview", "当前空间与日志",
            summary="文件和事务以目标库为范围。TempDB 为连接实例范围。采样未测量文件系统余量或增长速率。",
            fields=(("目标数据库", _show(log.get("database_name") or report.instance.database)),
                    ("日志已分配内剩余", _show(log.get("remaining_log_bytes"), "bytes")),
                    *([("已采集最大数据文件",
                        f"{_show(largest_data['file_name'])} · {_show(largest_data['size_bytes'], 'bytes')}")] if largest_data else [])),
            tables=(ReportTable(("观察项", "对象或数值", "复核建议"), observations),) if observations else ()),
        ReportSection("sqlserver-disk-log", "事务日志与 VLF",
            summary=("SQLPERF 返回的容量与比例用于字节估算。" if log.get("normalization") == "SQLPERF_ESTIMATE"
                     else "") + "日志复用等待为上次检查点的原生原因。备份时间来自本机可见 msdb 历史。",
            fields=(("恢复模式", _show(log.get("recovery_model_desc"))),
                    ("日志已分配", _show(log.get("log_size_bytes"), "bytes")),
                    ("日志已使用", _show(log.get("log_used_bytes"), "bytes")),
                    ("日志使用率", _show(log.get("log_used_percent"), "%")),
                    ("日志复用等待", _REUSE_STATUS.get(log.get("log_reuse_wait_desc"), _show(log.get("log_reuse_wait_desc")))),
                    *(() if not vlf.get("log_truncation_holdup_reason") or
                       vlf["log_truncation_holdup_reason"] == log.get("log_reuse_wait_desc") else
                      (("日志状态 DMV 截断等待", _show(vlf["log_truncation_holdup_reason"])),)),
                    ("CDC", _show(log.get("is_cdc_enabled"), "bool")),
                    ("本机最后日志备份", _show(log.get("last_log_backup_time"), "time")
                     if other["log_backup_status"] == "AVAILABLE" else DISK_STATES[other["log_backup_status"]]),
                    ("VLF 采集", DISK_STATES[other["vlf_status"]]),
                    ("VLF 总数", _show(vlf.get("total_vlf_count"))), ("活动 VLF", _show(vlf.get("active_vlf_count"))),
                    ("活动 VLF 对应容量", _show(vlf.get("active_log_size_mb"), "megabytes")))),
        ReportSection("sqlserver-disk-files", "目标库文件",
            summary="数据文件的已用及已分配内剩余来自 FILEPROPERTY。",
            tables=_table(_file_rows([row for row in details["space"] if row["source"] == "disk_files"]), (
                *file_columns, ("已用", "used_bytes", "bytes"), ("已分配内剩余", "free_bytes", "bytes"),
                ("状态", "file_state", ""), ("物理名称", "physical_path", "")))),
        ReportSection("sqlserver-disk-temp", "TempDB 文件",
            summary="未分配区与各类对象保留页由文件级 DMV 报告，版本存储为文件级证据。",
            tables=(*_table(_file_rows([row for row in details["space"] if row["source"] == "disk_tempdb"]), file_columns),
                *_table(other["temp_file_usage"], (("FILE_ID", "file_id", ""), ("总页容量", "allocated_bytes", "bytes"),
                    ("未分配区", "unallocated_bytes", "bytes"), ("用户对象保留", "user_object_bytes", "bytes"),
                    ("内部对象保留", "internal_object_bytes", "bytes"),
                    ("版本存储保留", "version_store_bytes", "bytes"))))),
        ReportSection("sqlserver-disk-temp-sessions", "TempDB 会话占用",
            summary="按两类净页数各取前 50，会话去重；负值保留。"
                    + (f" 共有 {eligible} 个候选，采集 {len(temp_sessions)} 个。" if eligible > len(temp_sessions) else ""),
            tables=_table(temp_sessions, (("会话", "session_id", ""), ("登录时间", "login_time", "time"),
                ("账号", "login_name", ""), ("客户端", "host_name", ""), ("应用", "program_name", ""),
                ("已完成排名", "completed_rank", ""), ("当前排名", "active_rank", ""),
                ("完成任务：用户对象", "completed_user_bytes", "bytes"), ("完成任务：内部对象", "completed_internal_bytes", "bytes"),
                ("当前任务：用户对象", "active_user_bytes", "bytes"), ("当前任务：内部对象", "active_internal_bytes", "bytes")))),
        ReportSection("sqlserver-disk-transactions", "目标库事务",
            summary="日志字节按目标库事务列出一次。当前语句与最近连接批处理是会话上下文，事务起始语句未知。",
            fields=(("事务总数", _show(other["active_transaction_count"])),
                    ("已观察会话关联数", _show(other["transaction_session_link_count"]))),
            tables=(*_table(transactions, (("会话", "session_id", ""), ("事务 ID", "transaction_id", ""),
                ("账号", "login_name", ""), ("客户端", "host_name", ""), ("应用", "program_name", ""),
                ("开始时间", "transaction_begin_time", "time"), ("持续时间", "transaction_age_seconds", "seconds"),
                ("会话状态", "session_status", ""), ("当前 SQL", "current_sql_status", ""),
                ("最近批处理", "recent_batch_status", ""))),
                *_table(tx_logs, (("事务 ID", "transaction_id", ""), ("关联会话", "session_list", ""),
                ("目标库日志已用", "transaction_log_used_bytes", "bytes"),
                ("目标库日志预留", "transaction_log_reserved_bytes", "bytes")))),
            code_blocks=transaction_sql),
        ReportSection("sqlserver-disk-ag", "Always On",
            summary="目标库在连接实例可见的副本状态。发送与重做队列是各副本的独立观测。",
            fields=(("可用组证据", DISK_STATES[other["ag_status"]]),),
            tables=_table(other["availability_groups"], (("组名", "group_name", ""), ("副本", "replica_server_name", ""),
                ("角色", "role_desc", ""), ("本机", "is_local", "bool"), ("同步", "synchronization_state_desc", ""),
                ("健康", "synchronization_health_desc", ""), ("已暂停", "is_suspended", "bool"),
                ("暂停原因", "suspend_reason_desc", ""), ("发送队列", "log_send_queue_size", "kilobytes"),
                ("重做队列", "redo_queue_size", "kilobytes")))),
    ]
    return [section for section in sections if section.fields or section.tables]
