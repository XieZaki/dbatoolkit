"""Native collector status for current storage reports."""

from typing import Any

from dba.core import DiagnosticReport
from dba.reporters import _safe
from dba.reporting.disk_sections import DISK_STATES
from dba.reporting.model import ReportSection, ReportTable
from dba.reporting.normalizers import execution_status, execution_summary


def disk_sample_status(sample: dict[str, Any]) -> str:
    error = sample["database_error"] or {}
    kind = sample["error_type"] or ""
    category = error.get("error_category")
    return ("TRUNCATED" if sample["truncated"] else
            "AVAILABLE" if sample["success"] and sample["row_count"] else
            "EMPTY" if sample["success"] else
            "PERMISSION_DENIED" if category == "PERMISSION_DENIED" or kind in {"MissingPermission", "PermissionDenied"}
            else "TIMEOUT" if category == "TIMEOUT" or kind.endswith("Timeout")
            else "UNSUPPORTED" if kind in {"FeatureUnsupported", "UnsupportedVersion", "VersionNotSupported"}
            else "SOURCE_UNAVAILABLE" if kind == "CapabilityUnavailable" else "FAILED")


def disk_collection_section(report: DiagnosticReport, completeness: str) -> ReportSection:
    details: dict[str, Any] = getattr(report, "details")
    rows = []
    observed = set()
    for sample in details["samples"]:
        source = sample["source"]
        observed.add(source)
        error = sample["database_error"] or {}
        kind = sample["error_type"] or ""
        status = disk_sample_status(sample)
        if sample["success"] and source in details["optional_unavailable"] + details["required_unavailable"]:
            status = "PARTIAL" if status != "TRUNCATED" else status
        vendor_code = error.get("vendor_code")
        status_display = DISK_STATES[status]
        if not sample["success"] and execution_status(sample):
            rows.append((source, status_display, "—", execution_summary(sample, report.instance.db_type.value, details)))
            continue
        if not sample["success"] and vendor_code:
            status_display += f" · {_safe(vendor_code)}"
        values = [kind, error.get("sqlstate"),
                  error.get("message") or sample["error_message"]]
        if "derived_from" in sample:
            values.append(f"复用快照 {sample['derived_from']}")
        timeout = error.get("timeout") or {}
        values.extend(f"{label}={timeout[key]}" for key, label in (
            ("execution_phase", "阶段"), ("elapsed_ms", "耗时(ms)"), ("effective_timeout_seconds", "超时(秒)"),
            ("cancellation_status", "取消状态"), ("connection_status", "连接状态"), ("script_path", "SQL脚本"),
        ) if key in timeout)
        gaps = details.get("metric_gaps", {}).get(source)
        if gaps:
            values.append("关键指标缺失：" + "、".join(gaps))
        rows.append((source, status_display, str(sample["row_count"]) if sample["success"] else "—",
                     " · ".join(_safe(item) for item in values if item is not None and item != "") or "—"))
    tails = details.get("space_reclaim", {}).get("tail_segments", {})
    skipped_tail = tails.get("source") if tails.get("status") == "NOT_EXECUTED" else None
    for source, gap in details.get("collection_skips", {}).items():
        observed.add(source)
        rows.append((source, "依赖失败" if gap["status"] == "DEPENDENCY_FAILED" else "未执行", "—", gap["reason"]))
    rows.extend((source, "未执行" if source == skipped_tail else DISK_STATES["NOT_COLLECTED"], "—", "—")
                for source in dict.fromkeys(
        details["required_unavailable"] + details["optional_unavailable"] + list(details["supplemental_not_collected"]))
        if source not in observed)
    rows.extend((source, DISK_STATES["NOT_APPLICABLE"], "—", "—")
                for source in details["not_applicable"] if source not in observed)
    status = {"COMPLETE": "完整", "PARTIAL": "部分完整", "INCOMPLETE": "不完整"}[completeness]
    return ReportSection("collection-quality", f"采集明细 · 证据{status}",
                         tables=(ReportTable(("采集器", "状态", "行数", "证据限制或错误"), tuple(rows)),),
                         collapsed=True)
