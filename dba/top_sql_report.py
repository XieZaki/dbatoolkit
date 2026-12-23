"""Top SQL report payload using the shared diagnostic report protocol."""

from dataclasses import dataclass, field
from typing import Any

from dba.core import DiagnosticReport
from dba.database_errors import sanitize_vendor_text


@dataclass(frozen=True)
class TopSQLDiagnosticReport(DiagnosticReport):
    details: dict[str, Any] = field(default_factory=dict)


_ERROR_LABELS = {
    "PERMISSION_DENIED": "权限不足",
    "TIMEOUT": "查询执行超时",
    "COLLECTION_FAILED": "采集失败",
    "SOURCE_NOT_CONFIGURED": "统计源未配置",
    "SOURCE_UNAVAILABLE": "统计源不可用",
}


def top_sql_error_fields(payload: dict[str, Any], *, include_timeout: bool = True) -> tuple[tuple[str, str], ...]:
    error = payload.get("database_error")
    if not isinstance(error, dict):
        return ()
    category = error.get("top_sql_category")
    if not isinstance(category, str) or category not in _ERROR_LABELS:
        category = "UNKNOWN"
    supplementary = payload.get("collection_status") == "COLLECTED"
    fields = [
        ("错误范围", "补充统计元数据" if supplementary else "主采集"),
        ("错误分类", f"{_ERROR_LABELS.get(category, '未知')} ({category})"),
    ]
    for key, label in (("collector", "采集模块"), ("error_type", "错误类型"),
                       ("vendor_code", "数据库错误码"), ("sqlstate", "SQLSTATE"),
                       ("message", "原因")):
        if error.get(key) not in (None, ""):
            fields.append((label, " ".join(sanitize_vendor_text(error[key]).split())[:512]))
    timeout = error.get("timeout")
    if include_timeout and isinstance(timeout, dict):
        for key, label in (
            ("execution_phase", "执行阶段"), ("script_path", "SQL 脚本"),
            ("elapsed_ms", "耗时（毫秒）"), ("script_timeout_seconds", "脚本上限（秒）"),
            ("timeout_seconds", "应用上限（秒）"), ("effective_timeout_seconds", "生效超时（秒）"),
            ("cancellation_status", "取消状态"), ("connection_status", "连接状态"),
            ("mechanism", "驱动或数据库报告机制"), ("cancellation_reason", "取消原因"),
        ):
            if timeout.get(key) is not None:
                fields.append((label, str(timeout[key])))
    return tuple(fields)
