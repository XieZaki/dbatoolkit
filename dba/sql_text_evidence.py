"""Provenance and independent truncation states for sampled statement text."""

from typing import Any

PLAN_REFERENCE_SKIP_REASON = "SQL 完整性无法确认，已跳过执行计划参考生成。"


def plan_reference_skip_reason(row: dict[str, Any]) -> str | None:
    evidence = row.get("sql_text_evidence")
    text = row.get("sql_text") or row.get("query") or row.get("sql")
    if (isinstance(evidence, dict) and evidence.get("source_status") == "NOT_TRUNCATED"
            and evidence.get("toolkit_status") == "NOT_TRUNCATED" and isinstance(text, str) and text.strip()):
        return None
    return PLAN_REFERENCE_SKIP_REASON


def record_sql_text_evidence(row: dict[str, Any], truncated_key: str) -> None:
    source = row.get("source_text_view")
    setting = row.get("source_text_setting")
    limit = row.get("source_text_limit_bytes")
    length = row.get("source_text_bytes")
    limit = limit if type(limit) is int and limit >= 0 else None
    length = length if type(length) is int and length >= 0 else None
    # PostgreSQL reserves a terminating zero byte. Never adjust the measured text length.
    payload_limit = limit - 1 if setting == "track_activity_query_size" and limit else limit
    if row.get("source_text_truncated") is True:
        source_status = "TRUNCATED"
    elif payload_limit is not None and payload_limit > 0 and length == payload_limit:
        source_status = "LIMIT_REACHED"
    elif row.get("source_text_truncated") is False:
        source_status = "NOT_TRUNCATED"
    else:
        source_status = "UNKNOWN"
    clipped = row.get(truncated_key)
    toolkit_status = "TRUNCATED" if clipped in (True, 1) else "NOT_TRUNCATED" if clipped in (False, 0) else "UNKNOWN"
    row["sql_text_evidence"] = {
        "source": source,
        "source_limit_setting": setting,
        "source_limit_bytes": limit,
        "source_encoding": row.get("source_text_encoding"),
        "source_text_bytes": length,
        "source_status": source_status,
        "toolkit_status": toolkit_status,
    }
    row["plan_reference_skip_reason"] = plan_reference_skip_reason(row)


def sql_text_evidence_label(row: dict[str, Any]) -> str | None:
    evidence = row.get("sql_text_evidence")
    if not isinstance(evidence, dict):
        return None
    source = {"TRUNCATED": "数据库源端已截断", "LIMIT_REACHED": "达到数据库源端限制，可能截断",
              "NOT_TRUNCATED": "数据库源端确认未截断"}.get(str(evidence.get("source_status")),
                                                         "数据库源端文本完整性无法确认")
    toolkit = {"TRUNCATED": "Toolkit 采集时二次裁剪", "NOT_TRUNCATED": "Toolkit 采集时未二次裁剪"}.get(
        str(evidence.get("toolkit_status")), "Toolkit 采集裁剪状态未知")
    parts = [source, toolkit]
    if view := evidence.get("source"):
        parts.append(f"来源 {view}")
    if (limit := evidence.get("source_limit_bytes")) is not None:
        parts.append(f"{evidence.get('source_limit_setting') or '源端限制'}={limit} 字节")
    if (length := evidence.get("source_text_bytes")) is not None:
        parts.append(f"源端返回 {length} 字节")
    if encoding := evidence.get("source_encoding"):
        parts.append(f"服务端编码 {encoding}")
    return "；".join(parts)
