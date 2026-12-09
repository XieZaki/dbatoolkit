"""Space reclamation presentation for Disk-Growth."""

from dataclasses import replace
from typing import Any

from dba.core import DatabaseType
from dba.reporting.disk_sections import DISK_FILE_STATES, DISK_FILE_TYPES, DISK_STATES
from dba.reporting.formatting import format_bytes, format_percent
from dba.reporting.model import ReportMetric, ReportSection, ReportTable

_REASONS = {
    "ESTIMATED": "保守估算", "IDENTITY_UNVERIFIED": "身份未核验", "FILE_UNAVAILABLE": "文件非联机或不可见",
    "FILE_GEOMETRY_UNKNOWN": "块或文件范围未核验", "FREE_SPACE_UNVERIFIED": "内部空闲证据未核验",
    "TAIL_UNVERIFIED": "尾部未核验", "HWM_UNVERIFIED": "高水位未核验", "MINIMUM_UNVERIFIED": "最小文件限制未核验",
    "PARTIAL": "部分证据可用", "INTERNAL_ONLY": "仅核验文件内空闲", "DATABASE_LOG_ONLY": "仅有数据库级日志使用量",
    "UNVERIFIED": "未核验", "NO_HEAP_ESTIMATE": "缺少有效目录页数或行数", "NO_ANALYZE": "缺少分析统计",
    "STALE_STATS": "统计变动较大", "WIDTH_UNAVAILABLE": "列宽统计不可见", "WIDE_TOAST_UNCERTAIN": "宽列存储布局不确定",
}


def _text(value: Any) -> str:
    return "未核验" if value is None else str(value)


def _bytes(value: Any) -> str:
    if type(value) is not int:
        return "未核验"
    return format_bytes(value) if value >= 0 else "-" + format_bytes(-value)


def _percent(value: Any) -> str:
    return format_percent(value) if value is not None else "未核验"


def _status(source: dict[str, Any]) -> str:
    error = source.get("database_error") or {}
    code = error.get("vendor_code") or error.get("sqlstate")
    return " · ".join(str(value) for value in (DISK_STATES[source["status"]], code, source.get("inaccessible_view"))
                      if value)


def _ratio(part: Any, total: Any) -> float | None:
    if type(part) is int and type(total) is int and 0 <= part <= total and total > 0:
        return part * 100 / total
    return None


def _total(rows: list[dict[str, Any]], key: str) -> tuple[int | None, int]:
    values = [value for row in rows if type(value := row.get(key)) is int and value >= 0]
    return (sum(values) if values else None, len(values))


def _capacity(label: str, rows: list[dict[str, Any]], key: str, *, complete: bool) -> ReportMetric:
    value, count = _total(rows, key)
    note = "" if complete and count == len(rows) else f"已核验 {count:,} / 已观察 {len(rows):,} 个文件"
    return ReportMetric(label if not note or value is None else f"{label}（已核验小计）", _bytes(value), note)


def _basename(value: Any) -> str:
    return _text(value).replace(chr(92), "/").rsplit("/", 1)[-1]


def _technical(section_id: str, title: str, headers: tuple[str, ...],
               rows: tuple[tuple[str, ...], ...]) -> tuple[ReportSection, ...]:
    return (ReportSection(section_id, title, tables=(ReportTable(headers, rows),), collapsed=True),) if rows else ()


def _oracle(details: dict[str, Any], source: dict[str, Any]) -> tuple[tuple[ReportMetric, ...], tuple[ReportSection, ...]]:
    verified_files = {row["file_id"]: row for row in source["rows"] if row.get("file_identity_verified")}
    rows = sorted((ordinary | verified_files.get(ordinary["file_id"], {}) for ordinary in details["other"]["datafiles"]),
                  key=lambda row: (row.get("estimated_shrink_bytes") is None, -(row.get("estimated_shrink_bytes") or 0)))
    complete = source.get("coverage_complete", False) and source["status"] == "AVAILABLE"
    eligible = sum((row.get("estimated_shrink_bytes") or 0) > 0 for row in rows)
    _, verified = _total(rows, "estimated_shrink_bytes")
    file_total, sized = _total(rows, "size_bytes")

    def relative(label: str, key: str) -> ReportMetric:
        metric = _capacity(label, rows, key, complete=complete)
        value, known = _total(rows, key)
        ratio = _ratio(value, file_total) if complete and known == sized == len(rows) else None
        return replace(metric, ratio=ratio, note=f"占文件总容量 {_percent(ratio)}" if ratio is not None else metric.note)

    metrics = (
        _capacity("数据文件总容量", rows, "size_bytes", complete=complete),
        relative("文件内部空闲", "internal_free_bytes"),
        relative("尾部连续空闲", "tail_free_bytes"),
        relative("保守估算可收缩", "estimated_shrink_bytes"),
        ReportMetric("估算可收缩文件数" if complete and verified == len(rows) else "已核验可收缩文件数",
                     f"{eligible:,}" if verified else "未核验",
                     f"{verified:,} 个文件有估算证据" if verified else ""),
    )
    table = ReportTable(
        ("表空间", "文件", "当前容量", "内部空闲", "连续尾部", "保守估算可收缩", "证据"),
        tuple((_text(row.get("tablespace_name")), _basename(row.get("file_name")), _bytes(row.get("size_bytes")),
               _bytes(row.get("internal_free_bytes")), _bytes(row.get("tail_free_bytes")),
               _bytes(row.get("estimated_shrink_bytes")), _REASONS[row.get("reclaim_status", "UNVERIFIED")])
              for row in rows),
    )
    technical = _technical("reclaim-files-detail", "数据文件身份和高水位",
        ("文件路径", "容器", "文件 ID", "相对文件号", "联机状态", "HWM", "自动扩展", "配置上限"),
        tuple((_text(row.get("file_name")), _text(row.get("con_id")), _text(row.get("file_id")),
               _text(row.get("relative_fno")), DISK_FILE_STATES.get(row.get("online_status"), _text(row.get("online_status"))),
               _bytes(row.get("hwm_bytes")),
               _text(row.get("autoextensible")), _bytes(row.get("maxbytes"))) for row in rows))
    main = ReportSection("space-reclaim", "空间回收分析",
        summary="当前容器。估算预留文件头及最小区空间，实际最小文件尺寸仍需核验。",
        fields=(("逐文件证据", _status(source)),
                ("已核验身份 / 可见文件", f"{len(verified_files):,} / {_text(source.get('inventory_visible_file_count'))}")),
        tables=(table,) if rows else ())
    return metrics, (main, *technical)


def _growth(row: dict[str, Any]) -> str:
    mode, value = row.get("growth_mode"), row.get("growth_increment")
    if mode == "FIXED_PAGES":
        return _bytes(value)
    if mode == "PERCENT":
        return _percent(value)
    return "关闭" if mode == "DISABLED" else "未核验"


def _limit(row: dict[str, Any]) -> str:
    state = row.get("max_size_state")
    if state == "UNLIMITED":
        return "未限制"
    if state == "NO_GROWTH":
        return "禁止增长"
    return _bytes(row.get("max_size_bytes"))


def _sqlserver(details: dict[str, Any], source: dict[str, Any]) -> tuple[tuple[ReportMetric, ...], tuple[ReportSection, ...]]:
    rows = [row for row in details["space"] if row["source"] == "disk_files"]
    data = [row for row in rows if row.get("file_type") == "ROWS"]
    verified_data = [row for row in data if row.get("reclaim_status") == "INTERNAL_ONLY"]
    logs = [row for row in rows if row.get("file_type") == "LOG"]
    complete = source.get("visible_file_count") == len(rows) and source["status"] == "AVAILABLE"
    log = details["log"]
    log_used, log_total = log.get("log_used_bytes"), log.get("log_size_bytes")
    used = _capacity("数据已使用", verified_data, "used_bytes", complete=complete and len(data) == len(verified_data))
    total, _ = _total(data, "size_bytes")
    actual_used, _ = _total(verified_data, "used_bytes")
    ratio = _ratio(actual_used, total) if complete and len(verified_data) == len(data) else None
    metrics = (
        _capacity("数据文件容量", data, "size_bytes", complete=complete),
        ReportMetric(used.label, used.value, used.note or (_percent(ratio) if ratio is not None else ""), ratio),
        _capacity("数据文件内部空闲", data, "reclaim_upper_bound_bytes", complete=complete),
        _capacity("日志文件容量", logs, "size_bytes", complete=complete),
        ReportMetric("日志已使用", _bytes(log_used),
                     f"数据库级 · {_percent(_ratio(log_used, log_total))}", _ratio(log_used, log_total)),
    )
    table = ReportTable(
        ("逻辑文件", "类型", "当前容量", "已用容量", "使用率", "内部空闲 / 理论回收上限", "证据"),
        tuple((_text(row.get("file_name")), DISK_FILE_TYPES.get(row.get("file_type"), _text(row.get("file_type"))),
               _bytes(row.get("size_bytes")),
               _bytes(row.get("used_bytes") if row.get("reclaim_status") == "INTERNAL_ONLY" else None),
               _percent(row.get("file_usage_percent")), _bytes(row.get("reclaim_upper_bound_bytes")),
               _REASONS[row.get("reclaim_status", "UNVERIFIED")]) for row in rows),
    )
    technical = _technical("reclaim-files-detail", "目标库文件配置",
        ("逻辑文件", "文件 ID", "物理路径", "文件组", "文件状态", "已分配页", "增长配置", "配置上限"),
        tuple((_text(row.get("file_name")), _text(row.get("file_id")), _text(row.get("physical_path")),
               "不适用" if row.get("file_type") == "LOG" else _text(row.get("filegroup_name")),
               DISK_FILE_STATES.get(row.get("file_state"), _text(row.get("file_state"))),
               _text(row.get("used_pages") if row.get("reclaim_status") == "INTERNAL_ONLY" else None),
               _growth(row), _limit(row)) for row in rows))
    main = ReportSection("space-reclaim", "空间回收分析",
        summary="目标库全部已采集文件。实际尾部未核验，日志使用量为数据库级。",
        fields=(("文件采集", _status(source)), ("已观察文件 / 可见文件", f"{len(rows):,} / {_text(source.get('visible_file_count'))}")),
        tables=(table,) if rows else ())
    return metrics, (main, *technical)


def _mysql(sources: dict[str, Any]) -> tuple[ReportSection, ...]:
    leaf, shared = sources["tables"], sources["shared"]
    rank = sorted((row for row in leaf["rows"] if type(row.get("data_free_bytes")) is int),
                  key=lambda row: -row["data_free_bytes"])[:10]
    unresolved = [row for row in leaf["rows"] if row.get("data_free_bytes") is None]

    fields: tuple[tuple[str, str], ...] = (("独立表排行", _status(leaf)), ("共享表空间采集", _status(shared)),
              ("进入独立表排行", f"{len(rank):,} 张"))
    metrics: tuple[ReportMetric, ...] = ()
    if rank:
        first = rank[0]
        ratio = first.get("internal_free_percent")
        metrics = (ReportMetric("独立表排行首位",
                                f"{first['schema_name']}.{first['table_name']} · {_bytes(first['data_free_bytes'])}",
                                f"内部空闲比例 {_percent(ratio)}" if ratio is not None else "", ratio),)
    if unresolved:
        fields += (("容量未核验对象", "至少 11 张" if len(unresolved) > 10 else f"已观察 {len(unresolved):,} 张"),)
    main = ReportSection("space-reclaim", "空间回收分析", fields=fields, metrics=metrics,
        summary="空闲比例 = DATA_FREE /（数据 + 索引 + DATA_FREE）。目录容量为估算，可能使用缓存。",
        tables=(ReportTable(("排名", "数据库", "表", "数据容量", "索引容量", "DATA_FREE", "空闲比例"),
            tuple((str(index), _text(row.get("schema_name")), _text(row.get("table_name")), _bytes(row.get("data_bytes")),
                   _bytes(row.get("index_bytes")), _bytes(row["data_free_bytes"]), _percent(row.get("internal_free_percent")))
                  for index, row in enumerate(rank, 1))),) if rank else ())
    shared_section = _technical("reclaim-shared", "共享表空间 DATA_FREE",
        ("表空间 ID", "共享表空间", "类型", "匹配文件", "DATA_FREE"),
        tuple((_text(row.get("space_id")), _text(row.get("space_name")), _text(row.get("space_type")),
               _text(row.get("matched_files")), _bytes(row.get("data_free_bytes"))) for row in shared["rows"]))
    unknown = _technical("reclaim-unknown", "独立表容量未核验",
        ("数据库", "表", "已匹配分区", "已观察分区"),
        tuple((_text(row.get("schema_name")), _text(row.get("table_name")), _text(row.get("mapped_partitions")),
               _text(row.get("partition_rows"))) for row in unresolved[:10]))
    return (main, *shared_section, *unknown)


def _postgresql(heap: dict[str, Any]) -> tuple[ReportSection, ...]:
    rows = heap["rows"]
    first = rows[0] if rows else {}
    valid = first.get("estimable_heap_count")
    visible = first.get("visible_heap_count")
    unknown = first.get("unknown_heap_count")
    if unknown is None and type(valid) is int and type(visible) is int:
        unknown = visible - valid
    if heap["status"] == "EMPTY":
        valid = unknown = 0
    rank = sorted((row for row in rows if type(row.get("estimated_bloat_bytes")) is int),
                  key=lambda row: -row["estimated_bloat_bytes"])[:10]
    metrics: tuple[ReportMetric, ...] = (ReportMetric("有效估算对象", _text(valid)), ReportMetric("未知对象", _text(unknown)))
    if rank:
        head = rank[0]
        ratio = head.get("estimated_bloat_percent")
        metrics += (ReportMetric("估算膨胀首位", f"{head['schema_name']}.{head['table_name']} · {_bytes(head['estimated_bloat_bytes'])}",
                                 f"目录堆占比 {_percent(ratio)}" if ratio is not None else "", ratio),)
    main = ReportSection("space-reclaim", "空间回收分析", fields=(("表堆估算来源", _status(heap)),), metrics=metrics,
        summary="按估算膨胀量取前十，比例以目录堆容量为分母。估算不含索引和 TOAST，无法据此确认可归还磁盘量。",
        tables=(ReportTable(("排名", "模式", "表", "目录堆容量", "估算膨胀", "膨胀比例"), tuple(
            (str(index), _text(row.get("schema_name")), _text(row.get("table_name")), _bytes(row.get("catalog_heap_bytes")),
             _bytes(row["estimated_bloat_bytes"]), _percent(row.get("estimated_bloat_percent")))
            for index, row in enumerate(rank, 1))),) if rank else ())
    tech = _technical("reclaim-estimate-detail", "表堆有效估算口径",
        ("模式", "表", "填充因子", "每页估算行数", "目录页数"),
        tuple((_text(row.get("schema_name")), _text(row.get("table_name")), _percent(row.get("fillfactor")),
               _text(row.get("tuples_per_page")), _text(row.get("relpages"))) for row in rank))
    unresolved = _technical("reclaim-unknown", "表堆未知对象（最多十项）",
        ("模式", "表", "统计限制"),
        tuple((_text(row.get("schema_name")), _text(row.get("table_name")),
               _REASONS.get(row.get("statistics_status"), "未核验"))
              for row in rows if row.get("estimated_bloat_bytes") is None)[:10])
    return (main, *tech, *unresolved)


def disk_reclaim_sections(details: dict[str, Any], engine: DatabaseType,
                          overview: ReportSection) -> tuple[ReportSection, ...]:
    sources = details["space_reclaim"]
    if engine == DatabaseType.ORACLE:
        metrics, sections = _oracle(details, sources["files"])
    elif engine == DatabaseType.SQLSERVER:
        metrics, sections = _sqlserver(details, sources["files"])
    else:
        labels = ({"Binlog 当前总大小", "已采集最大数据库（估算）"} if engine == DatabaseType.MYSQL
                  else {"当前数据库容量", "本机 pg_wal 普通文件", "WAL 自重置累计生成量"})
        metrics = tuple(ReportMetric(label, value) for label, value in overview.fields if label in labels)
        overview = replace(overview, fields=tuple((label, value) for label, value in overview.fields if label not in labels))
        sections = _mysql(sources) if engine == DatabaseType.MYSQL else _postgresql(sources["heap"])
    return (replace(overview, metrics=metrics), *sections)

