"""Common presentation for Disk-Growth only."""

from dataclasses import replace
from math import isfinite
from typing import Any

from dba.reporters import _safe
from dba.reporting.formatting import format_bytes, format_percent, format_seconds
from dba.reporting.model import ReportModel, ReportSection, ReportTable
from dba.reporting.normalizers import diagnostic_configuration_label, diagnostic_configuration_value

DISK_EMPTY = frozenset({"—", "-", "", "未知", "UNKNOWN", "NULL", "N/A"})

DISK_STATES = {
    "AVAILABLE": "已采集", "EMPTY": "无数据", "NOT_COLLECTED": "未采集",
    "NOT_APPLICABLE": "不适用", "UNSUPPORTED": "版本不支持", "FAILED": "采集失败",
    "PERMISSION_DENIED": "权限不足", "TIMEOUT": "采集超时", "TRUNCATED": "采集截断",
    "PARTIAL": "证据不完整", "UNAVAILABLE": "不可用", "UNKNOWN": "未知",
    "SOURCE_UNAVAILABLE": "采集对象不可用",
}
DISK_FILE_TYPES = {"ROWS": "数据文件", "LOG": "日志文件"}
DISK_FILE_STATES = {"ONLINE": "联机", "OFFLINE": "脱机", "SYSTEM": "系统文件", "RECOVER": "需要恢复",
                    "READ ONLY": "只读", "RECOVERY_PENDING": "等待恢复", "RESTORING": "还原中", "SUSPECT": "可疑",
                    "SYSOFF": "系统脱机", "DEFUNCT": "已废弃"}


def format_disk_duration(value: Any) -> str:
    if type(value) not in (int, float) or value < 0 or (type(value) is float and not isfinite(value)):
        return "未知"
    total = round(value, 3)
    whole = int(total)
    days, remaining = divmod(whole, 86400)
    hours, remaining = divmod(remaining, 3600)
    minutes, seconds = divmod(remaining, 60)
    parts = [f"{amount:,} {unit}" for amount, unit in ((days, "天"), (hours, "小时"), (minutes, "分钟")) if amount]
    if seconds or total != whole or not parts:
        parts.append(format_seconds(round(seconds + (total - whole), 3)))
    return " ".join(parts)


def disk_table_for_display(table: ReportTable) -> ReportTable:
    visible = [index for index in range(len(table.headers))
               if any(row[index] not in DISK_EMPTY for row in table.rows)]
    reindex = {index: new_index for new_index, index in enumerate(visible)}
    prior_advice = set()
    rows: list[tuple[str, ...]] = []
    for row in table.rows:
        cells = [row[index] for index in visible]
        if visible and table.headers[visible[-1]] == "复核建议":
            advice = cells[-1]
            cells[-1] = "—" if advice in prior_advice else advice
            prior_advice.add(advice)
        rows.append(tuple(cells))
    return replace(table, headers=tuple(table.headers[index] for index in visible), rows=tuple(rows),
                   cell_links=tuple((row, reindex[col], href) for row, col, href in table.cell_links if col in reindex))


def disk_report_sections(sections: list[ReportSection]) -> list[ReportSection]:
    projected = []
    for section in sections:
        tables = tuple(filtered for table in section.tables
                       if (filtered := disk_table_for_display(table)).headers)
        if tables or section.fields or section.code_blocks or section.detail_fields or section.metrics:
            projected.append(replace(section, tables=tables))
    return projected


def disk_configuration_section(details: dict[str, Any]) -> ReportSection:
    def shown(key: str, entry: dict[str, Any]) -> str:
        value, source = entry["value"], entry["source"]
        generic = diagnostic_configuration_value(key, value, source)
        suffix = generic[generic.rindex("（"):]
        if key.endswith("_bytes"):
            return f"{format_bytes(value)}{suffix}"
        if key.endswith("_seconds"):
            return f"{format_disk_duration(value)}{suffix}"
        if key.endswith("_percent"):
            return f"{format_percent(value)}{suffix}"
        return generic

    return ReportSection("disk-configuration", "诊断配置", collapsed=True,
                         fields=tuple((diagnostic_configuration_label(key), shown(key, entry))
                                      for key, entry in details.get("diagnostic_configuration", {}).items()))


def render_disk_console(model: ReportModel, *, verbose: bool) -> str:
    lines = [model.title]
    labels = {"Database ID": "实例 ID", "Version": "数据库版本", "报告时间（UTC）": "报告时间（UTC）"}
    lines.extend(f"{labels[label]}  {value}" for label, value in model.metadata if label in labels)
    overview = model.sections[0]
    sections = model.sections if verbose else (overview, *(
        section for section in model.sections[1:] if section.section_id in {
            "space-reclaim", "sqlserver-log-tail", "oracle-tail-segments", "collection-quality"}))
    for section in sections:
        lines.extend(("", section.title))
        if verbose and section.summary:
            lines.append(section.summary)
        if verbose or section.section_id != "sqlserver-log-tail":
            lines.extend(f"{item.label}  {item.value}" + (f" · {item.note}" if item.note else "") for item in section.metrics)
        lines.extend(f"{label}  {value}" for label, value in section.fields)
        if not verbose and section is overview:
            capacity_fields = {
                "oracle-fra": {"配额": "FRA 配额", "已使用": "FRA 已使用", "剩余配额": "FRA 剩余配额"},
                "sqlserver-disk-log": {"日志已分配": "日志已分配", "日志已使用": "日志已使用",
                                       "日志复用等待": "日志复用等待"},
            }
            lines.extend(f"{capacity_fields[item.section_id][label]}  {value}" for item in model.sections
                         if item.section_id in capacity_fields for label, value in item.fields
                         if label in capacity_fields[item.section_id]
                         and all(metric.label != label for metric in overview.metrics))
        for table in section.tables:
            if verbose:
                lines.append("  ".join(table.headers))
                lines.extend("  ".join(row) for row in table.rows)
            elif section.section_id == "collection-quality":
                ordinary = {DISK_STATES[key] for key in ("AVAILABLE", "EMPTY", "NOT_APPLICABLE")}
                limited = [row for row in table.rows if row[1] not in ordinary]
                timeouts = [row for row in limited if row[1] == DISK_STATES["TIMEOUT"]]
                lines.extend("  ".join((row[1], row[3])) for row in timeouts)
                limited = [row for row in limited if row[1] != DISK_STATES["TIMEOUT"]]
                lines.extend("  ".join(row[:2]) for row in limited[:4])
                if len(limited) > 4:
                    lines.append(f"另有 {len(limited) - 4} 项采集限制。")
                if limited:
                    lines.append("采集限制及原生错误见报告采集明细。")
            elif section.section_id not in {"space-reclaim", "sqlserver-log-tail", "oracle-tail-segments"}:
                lines.extend("  ".join(row) for row in table.rows[:5])
                if len(table.rows) > 5:
                    lines.append("其余观察见同名报告。")
        if verbose:
            for block in section.code_blocks:
                lines.extend((block.title, block.copy_content or block.content))
    return _safe("\n".join(lines))
