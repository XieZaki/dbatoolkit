"""Interpret Oracle disk-growth evidence at the scope exposed by each view."""

from decimal import Decimal
from typing import Any

from dba.collectors import CollectorResult
from dba.core import Finding, Severity


def oracle_disk_evidence(
    results: dict[str, CollectorResult], profile_id: str, transaction_threshold: int, usage_warning_percent: int,
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any], list[Finding], str | None]:
    def rows(name: str) -> list[dict[str, Any]]:
        sample = results.get(name)
        return [dict(row) for row in sample.rows] if sample and sample.success else []

    def first(name: str) -> dict[str, Any]:
        return next(iter(rows(name)), {})

    findings: list[Finding] = []

    def warn(title: str, source: str, evidence: dict[str, Any], recommendation: str) -> None:
        findings.append(Finding(title, Severity.WARNING, {"source": source, **evidence}, recommendation))

    identity = first("disk_redo")
    container = first("disk_scope")
    con_id = container.get("con_id")
    scope = ("NON_CDB" if profile_id == "oracle_disk_11gr2" or container.get("cdb") == "NO" else
             "CDB_ROOT" if con_id == 1 else "PDB" if type(con_id) is int and con_id > 1 else "UNKNOWN")
    mode = identity.get("log_mode")
    role = identity.get("database_role")
    archive_rows = rows("disk_archive")
    for row in archive_rows:
        if row.get("status") in {"ERROR", "FULL", "BAD PARAM", "DISABLED"}:
            warn("ORACLE_ARCHIVE_DEST_FAILURE", "disk_archive", {
                key: row.get(key) for key in ("inst_id", "dest_id", "status", "destination", "error")
            }, "核对该归档目标的配置及原生错误。")

    fra = first("disk_fra")
    fra_source = results.get("disk_fra")
    fra_status = ("CONFIGURED" if fra.get("recovery_dest") or (fra.get("space_limit") or 0) > 0 else
                  "NOT_CONFIGURED" if fra_source and fra_source.success and not fra_source.truncated
                  and scope in {"NON_CDB", "CDB_ROOT"} else "UNAVAILABLE")
    log = {**fra, "category": "FRA", "source": "disk_fra"} if fra else {}
    quota, used = fra.get("space_limit"), fra.get("space_used")
    if type(quota) is int and quota > 0 and type(used) is int and used >= 0:
        log.update(used_percent=round(used * 100 / quota, 2), remaining_quota_bytes=max(0, quota - used))
    elif fra_status == "CONFIGURED":
        fra_status = "PARTIAL"
    if type(quota) is int and quota > 0 and type(used) is int and used * 100 >= quota * usage_warning_percent:
        warn("ORACLE_FRA_HIGH_USAGE", "disk_fra", {
            "space_limit": quota, "space_used": used, "space_reclaimable": fra.get("space_reclaimable"),
            "recovery_dest": fra.get("recovery_dest"),
        }, "核对 FRA 配额、文件类型及备份保留策略。")

    space = []
    for row in rows("disk_tablespaces"):
        contents = row.get("contents")
        category = "UNDO" if contents == "UNDO" else "TEMP" if contents == "TEMPORARY" else "DATA"
        if category == "TEMP":
            continue
        used_bytes = row.get("used_bytes")
        if type(used_bytes) is int:
            for field, capacity in (("allocated_free_bytes", row.get("allocated_bytes")),
                                    ("effective_free_bytes", row.get("effective_limit_bytes"))):
                row[field] = max(0, capacity - used_bytes) if type(capacity) is int else None
        space.append({"category": category, **row, "source": "disk_tablespaces"})
        percent = row.get("used_percent")
        if category == "DATA" and percent is not None and Decimal(str(percent)) >= usage_warning_percent:
            warn("ORACLE_TABLESPACE_HIGH_USAGE", "disk_tablespaces",
                 {"tablespace_name": row.get("tablespace_name"), "used_percent": percent},
                 "核对表空间有效上限和数据文件自动扩展设置。")

    temp_source = "disk_temp" if profile_id in {"oracle_disk_11gr2", "oracle_disk_12c_121"} else "disk_temp_instance"
    if temp_source not in results and "disk_temp" in results:
        temp_source = "disk_temp"
    for row in rows(temp_source):
        space.append({"category": "TEMP", **row, "source": temp_source})
        size, free = row.get("size_bytes"), row.get("free_bytes")
        if type(size) is int and size > 0 and type(free) is int and 0 <= free <= size and (size - free) * 100 >= size * usage_warning_percent:
            warn("ORACLE_TEMP_HIGH_USAGE", temp_source, {"tablespace_name": row.get("tablespace_name"),
                 "inst_id": row.get("inst_id"), "used_percent": round((size - free) * 100 / size, 1)},
                 "核对该 TEMP 表空间的当前使用者和文件配置。")

    undo_source = "disk_undo" if profile_id == "oracle_disk_11gr2" else "disk_undo_container"
    undo = rows(undo_source)
    for row in undo:
        if (row.get("nospaceerrcnt") or 0) > 0 or (row.get("ssolderrcnt") or 0) > 0:
            warn("ORACLE_UNDO_ERRORS", undo_source, {
                key: row.get(key) for key in ("inst_id", "con_id", "begin_time", "end_time", "undotsn", "nospaceerrcnt", "ssolderrcnt")
            }, "核对该统计区间的 UNDO 保留时间和占用。")
            break

    tx_source = "disk_transactions_container" if "disk_transactions_container" in results else "disk_transactions"
    candidates = [row for row in rows(tx_source)
                  if isinstance(age := row.get("transaction_age_seconds"), (int, float)) and age >= transaction_threshold]
    if candidates:
        warn("ORACLE_LONG_TRANSACTION", tx_source, {
            "observed_count": len(candidates), "oldest": {key: candidates[0].get(key) for key in
            ("inst_id", "con_id", "sid", "serial_number", "xid", "transaction_age_seconds")},
            "threshold_seconds": transaction_threshold,
        }, "核对该会话的事务用途及 UNDO 占用。")

    metrics = rows("replication_metrics")
    data_guard_source = results.get("replication_metrics")
    lag_observed = {str(row.get("name", "")).lower() for row in metrics
                    if str(row.get("value") or "").strip().upper() not in {"", "UNKNOWN", "N/A"}}
    dg_status = ("NOT_APPLICABLE" if role == "PRIMARY" else
                 "AVAILABLE" if {"apply lag", "transport lag"} <= lag_observed
                 and data_guard_source and not data_guard_source.truncated else
                 "PARTIAL" if metrics else "EMPTY" if data_guard_source and data_guard_source.success and
                 not data_guard_source.truncated else "UNAVAILABLE")
    temp_sessions_source = ("disk_temp_sessions" if profile_id == "oracle_disk_11gr2"
                            else "disk_temp_sessions_container")
    other = {
        "identity": identity, "container": container, "container_scope": scope,
        "datafiles": rows("disk_files"), "fra_status": fra_status, "fra_usage": rows("disk_fra_usage"),
        "archive_destinations": archive_rows, "log_mode": mode,
        "archive_status": ("NOT_CONFIGURED" if mode == "NOARCHIVELOG" else
                           "CONFIGURED" if archive_rows else "NOT_OBSERVED" if (sample := results.get("disk_archive"))
                           and sample.success and not sample.truncated else "UNKNOWN"),
        "archive_24h": first("disk_archive_volume") or None,
        "archive_24h_semantics": "FIRST_RETAINED_NON_RMAN_COMPLETION_BY_REDO_IDENTITY",
        "temp_sessions_source": temp_sessions_source,
        "temp_sessions": rows(temp_sessions_source),
        "data_guard_status": dg_status, "data_guard_metrics": metrics,
        "undo_intervals": undo, "large_segments": rows("disk_segments"),
        "transaction_observed_count": len(rows(tx_source)) if tx_source in results and results[tx_source].success else None,
        "long_transaction_observed_count": len(candidates) if tx_source in results and results[tx_source].success else None,
        "long_transaction_threshold_seconds": transaction_threshold,
    }
    return space, log, other, findings, ("fra-archive" if any(
        item.title in {"ORACLE_FRA_HIGH_USAGE", "ORACLE_ARCHIVE_DEST_FAILURE"} for item in findings) else None)
