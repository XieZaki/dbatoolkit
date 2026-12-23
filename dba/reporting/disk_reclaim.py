"""Space reclamation presentation for Disk-Growth."""

from dataclasses import replace
from typing import Any

from dba.core import DatabaseType
from dba.reporting.disk_quality import disk_sample_status
from dba.reporting.disk_sections import DISK_FILE_STATES, DISK_FILE_TYPES, DISK_STATES
from dba.reporting.formatting import format_bytes, format_percent
from dba.reporting.model import ReportDistribution, ReportMetric, ReportSection, ReportTable

_REASONS = {
    "ESTIMATED": "保守估算", "IDENTITY_UNVERIFIED": "身份未核验", "FILE_UNAVAILABLE": "文件非联机或不可见",
    "FILE_GEOMETRY_UNKNOWN": "块或文件范围未核验", "FREE_SPACE_UNVERIFIED": "内部空闲证据未核验",
    "TAIL_UNVERIFIED": "尾部未核验", "HWM_UNVERIFIED": "高水位未核验", "MINIMUM_UNVERIFIED": "最小文件限制未核验",
    "HWM_CHANGED_OR_CONFLICT": "两次采样高水位不一致",
    "PARTIAL": "部分证据可用", "INTERNAL_ONLY": "仅核验文件内空闲", "DATABASE_LOG_ONLY": "仅有数据库级日志使用量",
    "UNVERIFIED": "未核验", "NO_HEAP_ESTIMATE": "缺少有效目录页数或行数", "NO_ANALYZE": "缺少分析统计",
    "STALE_STATS": "统计变动较大", "WIDTH_UNAVAILABLE": "列宽统计不可见", "WIDE_TOAST_UNCERTAIN": "宽列存储布局不确定",
}
_HEAP_STATES = {
    "AVAILABLE": "已核验", "PARTIAL": "部分证据可用", "CATALOG_UNAVAILABLE": "目录估算未采集或不完整",
    "NO_CANDIDATES": "无有效目录排行候选", "EXTENSION_MISSING": "当前库未安装 pgstattuple",
    "FUNCTION_MISSING": "扩展未提供 pgstattuple_approx(regclass)", "PERMISSION_DENIED": "权限不足",
    "UNSUPPORTED": "版本不支持", "INSUFFICIENT_EVIDENCE": "证据不足", "FAILED": "采集失败",
    "TIMEOUT": "采集超时", "IDENTITY_UNVERIFIED": "目录对象身份未核验",
    "IDENTITY_CHANGED": "对象身份变化", "SIZE_CHANGED": "采样期间堆容量变化",
    "SIZE_LIMIT": "超过单表容量上限", "EMPTY_HEAP": "表堆为空",
    "SCAN_GUARD_UNVERIFIED": "检测前身份、容量或函数复核未通过",
    "INCONSISTENT_METRICS": "空间指标不一致", "BUDGET_EXHAUSTED": "执行预算不足", "NOT_EXECUTED": "未执行",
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
        ("表空间", "文件 ID", "文件", "当前容量", "内部空闲", "连续尾部", "保守估算可收缩", "证据"),
        tuple((_text(row.get("tablespace_name")), _text(row.get("file_id")), _basename(row.get("file_name")),
               _bytes(row.get("size_bytes")),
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
    fields = [("逐文件证据", _status(source)),
              ("已核验身份 / 可见文件", f"{len(verified_files):,} / {_text(source.get('inventory_visible_file_count'))}")]
    conflicts = sum(row.get("reclaim_status") == "HWM_CHANGED_OR_CONFLICT" for row in rows)
    if conflicts:
        fields.append(("高水位冲突", f"{conflicts:,} 个文件的当前可收缩量未核验"))
    main = ReportSection("space-reclaim", "空间回收分析",
        summary="当前容器。估算预留文件头及最小区空间，实际最小文件尺寸仍需核验。",
        fields=tuple(fields),
        tables=(table,) if rows else ())
    return metrics, (main, *technical)


def _oracle_tail_section(source: dict[str, Any]) -> ReportSection:
    rows = [row for row in source["rows"] if "end_offset_bytes" in row]
    fields = [("段证据", "未执行 · 依赖的数据文件高水位证据不可用"
               if source["status"] == "NOT_EXECUTED" else _status(source))]
    if rows:
        first = min((row for row in rows if row["segment_rank"] == 1),
                    key=lambda row: row["size_bytes"] - row["end_offset_bytes"])
        partition = f" / {first['partition_name']}" if first.get("partition_name") else ""
        fields.append(("距文件末尾最近的已核验段",
                       f"{first['owner']}.{first['segment_name']}{partition} · 文件 {first['file_id']} · "
                       f"距末尾 {_bytes(first['size_bytes'] - first['end_offset_bytes'])}"))
    if source["unmatched_row_count"]:
        fields.append(("未匹配区段记录", str(source["unmatched_row_count"])))
    verified, total, unknown = (source[key] for key in ("verified_file_count", "total_file_count", "unverified_file_count"))
    if total is None:
        fields.append(("文件覆盖", f"已核验 {verified:,} · 已观察 {source['observed_file_count']:,} · 总数及未核验数未知"))
    else:
        fields.append(("文件覆盖", f"已核验 {verified:,} / {total:,} · 未核验 {unknown:,}"))
    table = ReportTable(
        ("表空间", "文件 ID", "排名", "所有者", "段", "段类型", "分区", "末端偏移", "末端区段大小"),
        tuple((_text(row["tablespace_name"]), _text(row["file_id"]), _text(row["segment_rank"]),
               _text(row["owner"]), _text(row["segment_name"]), _text(row["segment_type"]),
               _text(row.get("partition_name")) if row.get("partition_name") else "—",
               _bytes(row["end_offset_bytes"]), _bytes(row["extent_bytes"])) for row in rows),
    )
    labels = {"FILE_HWM_UNVERIFIED": "文件身份或高水位未核验", "SEGMENTS_UNAVAILABLE": "无可核验段",
              "RANK_COVERAGE_UNVERIFIED": "排行覆盖未核验", "HWM_CHANGED_OR_CONFLICT": _REASONS["HWM_CHANGED_OR_CONFLICT"],
              "EXTENT_GEOMETRY_UNVERIFIED": "区段边界未核验"}
    limitations = tuple((_text(file.get("tablespace_name")), _text(file.get("file_id")), labels[file["status"]])
                        for file in source["files"] if file["status"] != "AVAILABLE")
    tables = ((table,) if rows else ()) + ((ReportTable(("表空间", "文件 ID", "未核验原因"), limitations),)
                                          if limitations else ())
    return ReportSection("oracle-tail-segments", "数据文件尾部段",
        summary="按各文件段末端偏移取前 10。末端偏移从文件起点计，区段大小为该段最靠后的区段大小。",
        fields=tuple(fields), tables=tables)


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
        summary="日志已用量按目标库统计。数据文件内部空闲作为理论回收上限。",
        fields=(("文件采集", _status(source)), ("已观察文件 / 可见文件", f"{len(rows):,} / {_text(source.get('visible_file_count'))}")),
        tables=(table,) if rows else ())
    return metrics, (main, *technical)


def _sqlserver_log_tail(details: dict[str, Any]) -> ReportSection:
    evidence = details["other"]["vlf_tail"]
    status = evidence["status"]
    state_details = {
        "AVAILABLE": "可估算", "NO_ACTIVE_ANCHOR": "无活动 VLF，回收量未知",
        "FILE_SIZE_CHANGED": "两次文件容量不一致", "FILE_IDENTITY_UNVERIFIED": "文件身份未核验",
        "VLF_LAYOUT_UNVERIFIED": "VLF 偏移与大小未核验", "VLF_COUNT_UNVERIFIED": "VLF 行数未核验",
        "VLF_STATE_CONFLICT": "VLF 活动标记与状态冲突", "VLF_STATE_UNKNOWN": "VLF 原生状态无法识别",
        "VLF_MISSING": "VLF 记录缺失", "FILE_CATALOG_UNVERIFIED": "文件清单未核验",
        "COLLECTION_FAILED": "原生采集失败", "TRUNCATED": "VLF 采集截断",
        "NOT_COLLECTED": "未采集", "UNSUPPORTED": "版本不支持",
    }
    sample = next((row for row in details["samples"] if row["source"] == evidence["source"]), None)
    if status == "UNAVAILABLE" and sample is not None:
        status = disk_sample_status(sample)
    rows = evidence["files"]
    verified = [row for row in rows if row["status"] == "AVAILABLE"]
    positives = sum(row["estimated_tail_bytes"] > 0 for row in verified)
    display_state = DISK_STATES[status]
    reason = evidence["reason"]
    conflict = reason == "LOG_CAPACITY_CONFLICT"
    if reason in {"FILE_IDENTITY_UNVERIFIED", "FILE_CATALOG_UNVERIFIED", "VLF_COUNT_UNVERIFIED", "VLF_MISSING"}:
        display_state += f" · {state_details[reason]}"
    fields: tuple[tuple[str, str], ...] = (("VLF 尾部证据", display_state),)
    if conflict:
        amounts = evidence["capacity_conflict"]
        fields += (("容量证据冲突",
                    f"已观测尾部 {_bytes(amounts['observed_tail_bytes'])}，超过数据库日志剩余 "
                    f"{_bytes(amounts['log_remaining_bytes'])}。两次采集不能共同用于回收结论。"),)
    if rows and status != "UNSUPPORTED":
        fields += (("可估算文件", f"{len(verified)} / {len(rows)}"),)
        if verified and not conflict:
            fields += (("有非活动尾部的文件", str(positives)),)
        if positives and not conflict:
            largest = max(verified, key=lambda row: row["estimated_tail_bytes"])
            fields += (("最大尾部估算", f"{_text(largest['file_name'])} · {_bytes(largest['estimated_tail_bytes'])}"),)
    distributions: list[ReportDistribution] = []
    omitted_distributions = 0
    any_initialized = any(row["initialized_unused_vlf_count"] for row in rows)
    table_rows = []
    for row in rows:
        name = _text(row["file_name"])
        value = row["estimated_tail_bytes"]
        runs = row["physical_runs"]
        if runs and len(distributions) < 4 and len(runs) <= 128:
            distributions.append(ReportDistribution(name, tuple((run["kind"], run["bytes"]) for run in runs)))
        elif runs:
            omitted_distributions += 1
        row_status = state_details[row["status"]]
        if conflict and row["status"] == "AVAILABLE":
            row_status = "物理估算 · 容量证据冲突"
        if row["identity_basis"] == "CATALOG_KEYS":
            row_status += " · 目录键核对"
        table_rows.append((name, _text(row["file_id"]), _text(row["vlf_count"]), _text(row["active_vlf_count"]),
                           _text(row["inactive_vlf_count"]),
                           *((_text(row["initialized_unused_vlf_count"]),) if any_initialized else ()),
                           _bytes(row["last_active_offset_bytes"]),
                           _text(row["tail_inactive_count"]), _bytes(value), row_status))
    table = ReportTable(("日志文件", "文件 ID", "VLF 总数", "活动", "非活动",
                         *(("其中初始化未用",) if any_initialized else ()), "最后活动 VLF 起始偏移",
                         "尾部连续非活动 VLF", "潜在回收估算", "证据"), tuple(table_rows))
    summary = "按文件物理偏移估算连续非活动尾部。数据库状态随时在变，实际能释放多少空间需要再确认。"
    if omitted_distributions:
        summary += f" 另有 {omitted_distributions} 个文件的物理分布见同名 JSON。"
    return ReportSection("sqlserver-log-tail", "日志文件 VLF 尾部",
        summary=summary, fields=fields, distributions=tuple(distributions),
        tables=(table,) if rows and status != "UNSUPPORTED" else ())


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
        summary="空闲比例 = DATA_FREE /（数据 + 索引 + DATA_FREE）。数据来自系统表统计，可能存在缓存滞后。",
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


def _heap_precision_error(sample: dict[str, Any]) -> str:
    error = sample.get("database_error") or {}
    return " · ".join(str(value) for value in (error.get("sqlstate"), error.get("message")) if value)


def _heap_precision_sections(main: ReportSection, evidence: dict[str, Any]) -> tuple[ReportSection, ...]:
    if not evidence:
        return (main,)
    status = _HEAP_STATES[evidence["status"]]
    error = _heap_precision_error(evidence.get("capability_sample", {}))
    fields = [*main.fields, ("表堆精细检测", f"{status} · {error}" if error else status)]
    keys = ("heap_bytes", "approx_live_tuple_bytes", "dead_tuple_bytes", "approx_internal_free_bytes", "other_bytes")
    distributions = []
    rows = []
    for target in evidence["objects"]:
        identity = target["identity"]
        label = f"{identity['schema_name']}.{identity['table_name']} · OID {identity['oid']}"
        metrics = target.get("metrics")
        if metrics:
            statistics = " · 目录统计已变化" if target["catalog_statistics_changed"] else ""
            fields.append((label, f"实际堆 {_bytes(metrics['heap_bytes'])} · 死亡元组 {_bytes(metrics['dead_tuple_bytes'])}"
                                   f" · 扫描 {_percent(metrics['scanned_percent'])}{statistics}"))
            runs = tuple((kind, metrics[key]) for kind, key in zip(("live", "dead", "free", "other"), keys[1:], strict=True)
                         if metrics[key])
            distributions.append(ReportDistribution(label, runs, "heap"))
            rows.append((label, *(_bytes(metrics[key]) for key in keys), _percent(metrics["scanned_percent"])))
        else:
            error = _heap_precision_error(target["samples"][-1]) if target["samples"] else ""
            reason = _HEAP_STATES[target["status"]]
            fields.append((label, f"{reason} · {error}" if error else reason))
    limits = evidence["limits"]
    note = (f"pgstattuple_approx 最多扫 {limits['objects']} 张表堆、单表上限 {_bytes(limits['heap_bytes'])}、"
            f"总超时 {limits['overall_seconds']} 秒。死亡元组和内部空闲不等于最终能归还给磁盘的空间。")
    main = replace(main, fields=tuple(fields), distributions=tuple(distributions), summary=f"{main.summary} {note}")
    detail = _technical("reclaim-native-heap", "表堆精细检测明细",
        ("对象", "实际表堆", "活动元组（估算）", "死亡元组", "内部空闲（估算）", "其他开销（差额）", "实际扫描"),
        tuple(rows))
    return (main, *detail)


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
        summary="按估算膨胀量取前 10，比例按表堆大小计算。不含索引和 TOAST，也不代表实际能归还给磁盘的空间。",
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
    return (*_heap_precision_sections(main, heap.get("precision", {})), *tech, *unresolved)


def disk_reclaim_sections(details: dict[str, Any], engine: DatabaseType,
                          overview: ReportSection) -> tuple[ReportSection, ...]:
    sources = details["space_reclaim"]
    if engine == DatabaseType.ORACLE:
        metrics, sections = _oracle(details, sources["files"])
        if "tail_segments" in sources:
            sections = (sections[0], _oracle_tail_section(sources["tail_segments"]), *sections[1:])
    elif engine == DatabaseType.SQLSERVER:
        metrics, sections = _sqlserver(details, sources["files"])
        if "vlf_tail" in details["other"]:
            sections = (*sections, _sqlserver_log_tail(details))
    else:
        labels = ({"Binlog 当前总大小", "已采集最大数据库（估算）"} if engine == DatabaseType.MYSQL
                  else {"当前数据库容量", "本机 pg_wal 普通文件", "WAL 自重置累计生成量"})
        metrics = tuple(ReportMetric(label, value) for label, value in overview.fields if label in labels)
        overview = replace(overview, fields=tuple((label, value) for label, value in overview.fields if label not in labels))
        sections = _mysql(sources) if engine == DatabaseType.MYSQL else _postgresql(sources["heap"])
    return (replace(overview, metrics=metrics), *sections)

