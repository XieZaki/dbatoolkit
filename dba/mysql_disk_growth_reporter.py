"""Present the MySQL disk snapshot in the existing report model."""

from datetime import datetime, timezone
from typing import Any

from dba.core import DiagnosticReport
from dba.mysql_disk_growth import mysql_number
from dba.reporters import _safe
from dba.reporting.disk_sections import DISK_STATES
from dba.reporting.disk_sections import format_disk_duration as _seconds
from dba.reporting.formatting import format_bytes, format_time
from dba.reporting.model import ReportCodeBlock, ReportSection, ReportTable

_STATES = {
    "CONFIGURED": "已配置", "NOT_CONFIGURED": "未配置",
    "STOPPED": "线程停止", "CONNECTING": "正在连接", "RUNNING": "运行中",
    "AUTO_PURGE_DISABLED": "自动清理关闭",
    "CONFIGURED_INTERVAL": "已设置过期间隔",
}
_FINDINGS = {
    "BINLOG_TOTAL_SIZE_HIGH": "当前 Binlog 总量达到关注阈值",
    "MYSQL_REPLICA_STOPPED": "复制线程已停止",
    "MYSQL_REPLICA_CONNECTING": "复制接收线程正在连接",
    "MYSQL_REPLICA_HISTORICAL_ERROR": "复制最近错误记录",
    "MYSQL_RELAY_LOG_PURGE_DISABLED": "已观察到 Relay Log，自动清理关闭",
    "LONG_TRANSACTION": "已观察到长事务",
}
def _state(value: str) -> str:
    return DISK_STATES[value] if value in DISK_STATES else _STATES[value]


def _cell(value: Any) -> str:
    if type(value) is bool:
        return "开启" if value else "关闭"
    return "未知" if value is None else _safe(value)


def mysql_disk_time(value: datetime | str | None) -> str:
    if value is None:
        return "未知"
    return format_time(value, target=timezone.utc)

def _bytes(value: Any) -> str:
    return format_bytes(mysql_number(value))


def _thread(value: Any) -> str:
    labels = {"yes": "运行中", "on": "运行中", "no": "已停止", "off": "已停止", "connecting": "正在连接"}
    return labels.get(str(value).casefold(), _cell(value))


def _table(rows: list[dict[str, Any]], columns: tuple[tuple[str, str], ...], limit: int | None = None
           ) -> tuple[ReportTable, ...]:
    if not rows:
        return ()
    return (ReportTable(tuple(label for label, _ in columns), tuple(
        tuple((_bytes if key.endswith("_bytes") else _seconds if key.endswith("_seconds")
               else _thread if key in {"receiver_state", "applier_state", "service_state"} else _cell)(
                   row.get(key)) for _, key in columns)
        for row in rows[:limit])),)


def mysql_disk_sections(report: DiagnosticReport, *,
                        transaction_sql: tuple[ReportCodeBlock, ...] = ()) -> list[ReportSection]:
    details: dict[str, Any] = getattr(report, "details")
    log, other = details["log"], details["other"]
    states = other["source_states"]
    schemas, tables = details["space"], other["largest_tables"]
    largest_schema: dict[str, Any] = max((row for row in schemas if row.get("total_bytes") is not None),
                         key=lambda row: row["total_bytes"], default={})
    spaces, transactions = other["innodb_tablespaces"], other["transactions"]
    channels, receiver = other["replica_channels"], other["replica"]
    binlogs = log["largest_binlogs"]
    observed_binlog = log.get("binlog_files_observed")
    binlog_count = log.get("binlog_file_count")
    binlog_count_display = (_cell(binlog_count) if binlog_count is not None else
                            f"未知（已观察 {observed_binlog}）" if observed_binlog is not None else "未知")
    binlog_size = _bytes(log.get("binlog_total_bytes"))
    if "binlog_size_lower_bound_bytes" in log:
        binlog_size += f"（下界 {_bytes(log['binlog_size_lower_bound_bytes'])}）"
    transaction_count = other["active_transaction_count"]
    transactions_seen = other["transactions_observed_count"]
    transaction_count_display = (_cell(transaction_count) if transaction_count is not None else
                                 f"未知（已观察 {transactions_seen}）" if transactions_seen is not None else "未知")
    replica_status = ("无本机入站复制通道" if other["replica_status"] == "NOT_CONFIGURED"
                      else _state(other["replica_status"]))
    issues = []
    for finding in report.findings[:20]:
        evidence = finding.evidence
        target = evidence.get("trx_id", evidence.get("channel_name"))
        if finding.title == "LONG_TRANSACTION":
            fact = f"事务 {_cell(target)}，会话 {_cell(evidence['processlist_id'])}，{_seconds(evidence['age_seconds'])}"
        elif finding.title == "BINLOG_TOTAL_SIZE_HIGH":
            scope = "总大小" if evidence["size_scope"] == "TOTAL" else "已采集下界"
            fact = f"{scope} {_bytes(evidence['observed_bytes'])}"
        elif target is not None:
            fact = f"通道 {_cell(target or '默认')}"
        else:
            fact = "实例级配置"
        advice = finding.recommendation if finding.title == "BINLOG_TOTAL_SIZE_HIGH" else ""
        issues.append((_FINDINGS[finding.title], fact, advice))
    sections = [ReportSection("mysql-disk-overview", "当前空间与日志",
        summary="监控账号可见的当前容量。增长速率和文件系统余量未采集。",
        fields=(("Binlog 当前总大小", binlog_size), ("Binlog 文件总数", binlog_count_display),
                *([("已采集最大数据库（估算）",
                    f"{_cell(largest_schema['schema_name'])} · {_bytes(largest_schema['total_bytes'])}")] if largest_schema else []),
                ("本机入站复制", replica_status), ("当前事务总数", transaction_count_display)),
        tables=(ReportTable(("观察项", "本次证据", "复核建议"), tuple(issues)),) if issues else (),
    )]
    top = ("数据估算", "data_bytes"), ("索引估算", "index_bytes"), ("合计估算", "total_bytes")
    ranked_tables = [row for row in tables if str(row.get("table_type", "")).upper() not in {"VIEW", "SYSTEM VIEW"}
                     and any(mysql_number(row.get(key)) is not None for key in ("data_bytes", "index_bytes"))]
    excluded_tables = len(tables) - len(ranked_tables)
    sections.append(ReportSection("mysql-disk-objects", "数据库、表与索引占用",
        summary=("按监控账号可见的非系统对象统计。InnoDB 数据估算包含聚簇索引，索引估算为二级索引合计。"
                 " 表排行取自最多 200 个已采集对象，单个索引大小未采集。"
                 + (f" {excluded_tables:,} 个无存储容量证据或明确为视图的对象未进入排行，原记录见同名 JSON。"
                    if excluded_tables else "")),
        fields=(("数据库", _state(states["disk_schemas"])), ("表", _state(states["disk_tables"]))),
        tables=(*_table(schemas, (("数据库", "schema_name"), *top, ("可见对象数", "table_count"))),
                *_table(ranked_tables, (("数据库", "schema_name"), ("表", "table_name"), ("引擎", "engine"),
                                 *top, ("DATA_FREE", "engine_reported_data_free_bytes"))))))
    sections.append(ReportSection("mysql-disk-binlog", "Binlog 文件与保留",
        summary=("生成速率和实际保留原因未采集。过期间隔、清理开关和文件大小为独立证据。"
                 + (" 文件排名限本次取得的文件，完整文件数量未知。" if log["listing_status"] == "TRUNCATED" else "")),
        fields=(("Binlog 配置状态", _state(log["binlog_status"])),
                ("文件采集", _state(log["listing_status"])),
                ("过期设置", _state(log["retention_status"])),
                ("配置间隔", _seconds(log["expiration_configured_seconds"])),
                ("自动清理开关", _cell(log["binlog_expire_logs_auto_purge"]))),
        tables=_table(binlogs, (("文件", "log_name"), ("容量", "file_size_bytes")))))
    if states["disk_innodb"] != "NOT_COLLECTED" or channels or receiver or other["replica_status_source"]:
        shown_channels = [{**channel, "channel_name": channel["channel_name"] or "默认",
                           "runtime_status": _state(channel["runtime_status"])} for channel in channels]
        replica_rows = _table(shown_channels, (("通道", "channel_name"), ("当前状态", "runtime_status"), ("接收状态", "receiver_state"),
            ("应用状态", "applier_state"), ("Relay Log 容量", "relay_log_space_bytes"),
            ("应用延迟", "delay_seconds"), ("设定延迟", "configured_delay_seconds"),
            ("最近接收错误码", "last_io_error_number"), ("最近接收错误", "last_io_error"),
            ("最近应用错误码", "last_sql_error_number"), ("最近应用错误", "last_sql_error")))
        if other["replica_status"] != "NOT_CONFIGURED":
            covered = {row["channel_name"] for row in shown_channels}
            backup = [{**row, "channel_name": row.get("channel_name") or "默认"}
                      for row in receiver if (row.get("channel_name") or "默认") not in covered]
            replica_rows += _table(backup, (("Performance Schema 通道", "channel_name"),
                ("接收状态", "service_state"), ("最近错误码", "last_error_number")))
        sections.append(ReportSection("mysql-disk-relay", "复制通道与 Relay Log",
            summary=("Relay_Log_Space 为通道现存文件容量。"
                     + (" 通道清单截断，完整范围未知。" if other["replica_status"] == "TRUNCATED" else "")
                     + (" 部分复制线程状态未知。" if other["replica_status"] == "PARTIAL" else "")
                     ),
            fields=(("清理开关", _cell(other["relay_log_purge"])),
                    ("配置空间上限", "无限制" if other["relay_log_space_limit_bytes"] == 0
                     else _bytes(other["relay_log_space_limit_bytes"]))), tables=replica_rows))

    innodb: dict[str, Any] = next(iter(other["innodb"]), {})
    redo_fields = (("Redo 配置容量", "redo_log_capacity"), ("Undo 表空间截断配置阈值", "max_undo_log_size"))
    fields: tuple[tuple[str, str], ...] = (("表空间", _state(states["disk_tablespaces"])), ("InnoDB 设置", _state(states["disk_innodb"])))
    fields += tuple((label, _bytes(innodb[key])) for label, key in redo_fields if innodb.get(key) is not None)
    legacy_redo: tuple[tuple[str, str], ...] = (("旧版单个 Redo 文件配置容量", _bytes(innodb["legacy_redo_log_file_size"])),) if (
        innodb.get("legacy_redo_log_file_size") is not None) else ()
    if innodb.get("redo_log_files") is not None:
        legacy_redo += (("旧版 Redo 文件数配置", _cell(innodb["redo_log_files"])),)
    space_columns = (("表空间", "tablespace_name"), ("文件", "file_name"), ("类型", "file_type"),
                     ("完整区容量", "full_extent_bytes"), ("初始容量", "initial_size_bytes"),
                     ("配置上限", "maximum_size_bytes"), ("DATA_FREE", "engine_reported_data_free_bytes"))
    zero_spaces: list[dict[str, Any]] = []
    main_spaces: list[dict[str, Any]] = []
    for row in spaces:
        target_spaces = zero_spaces if mysql_number(row.get("full_extent_bytes")) == 0 else main_spaces
        target_spaces.append(row)
    sections.append(ReportSection("mysql-disk-innodb", "InnoDB 数据、Undo 与临时空间",
        summary=("按当前完整区容量展示至多 200 个可见 InnoDB 文件。完整区容量不含末尾非完整区。"
                 " 初始容量为配置值。DATA_FREE 是表空间空闲量，可能被多个表共享，与可归还给操作系统的容量口径不同。"
                ),
        fields=fields,
        tables=_table(main_spaces, space_columns)))
    if legacy_redo or zero_spaces:
        title = f"InnoDB 补充明细（{len(zero_spaces):,} 个文件完整区为 0）" if zero_spaces else "InnoDB 补充明细"
        sections.append(ReportSection("mysql-disk-innodb-details", title, collapsed=True,
                                      fields=legacy_redo, tables=_table(zero_spaces, space_columns)))
    sections.append(ReportSection("mysql-disk-transactions", "InnoDB 当前事务",
        summary=("按开始时间从早到晚展示已采集事务。事务记录不提供可回收容量。"
                ),
        fields=(("采集状态", _state(states["disk_transactions"])),),
        tables=_table([{**row, "started_display": mysql_disk_time(row.get("trx_started")),
                       "sql_state": "已截断" if row.get("query_truncated") else "已采集" if row.get("trx_query") else "未采集"}
                      for row in transactions], (("事务 ID", "trx_id"), ("会话 ID", "trx_mysql_thread_id"),
            ("原生状态", "trx_state"), ("持续时间", "transaction_age_seconds"),
            ("开始时间", "started_display"), ("用户", "user_name"), ("客户端", "host_raw"), ("数据库", "database_name"),
            ("锁定表数", "trx_tables_locked"), ("锁定行数", "trx_rows_locked"),
            ("修改行数", "trx_rows_modified"), ("SQL", "sql_state"))), code_blocks=transaction_sql))
    source_refs = [ReportCodeBlock("复核 Binlog 文件（只读）", "SHOW BINARY LOGS", "sql", collapsed=True)]
    if other["replica_status_source"]:
        replica_sql = ("SHOW SLAVE STATUS" if other["replica_status_source"] == "replication_status_legacy"
                       else "SHOW REPLICA STATUS")
        source_refs.append(ReportCodeBlock("复核复制通道（只读）", replica_sql, "sql", collapsed=True))
    sections.append(ReportSection("mysql-disk-reference", "只读复核语句", collapsed=True,
                                  code_blocks=tuple(source_refs)))
    return sections
