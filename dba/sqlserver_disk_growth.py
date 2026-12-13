"""Interpret target-database, TempDB and availability-group evidence independently."""

import re
from collections import defaultdict
from typing import Any

from dba.blocking import sqlserver_connection_key, sqlserver_request_identity
from dba.collectors import CollectorResult
from dba.core import Finding, Severity
from dba.sqlserver_vlf_tail import check_log_capacity, sqlserver_vlf_evidence

PAGE_BYTES = 8192


def sqlserver_vlf_supported(version: str) -> bool:
    match = re.match(r"^(\d+)(?:\.(\d+)\.(\d+))?", version)
    return bool(match and (14 <= int(match[1]) <= 16 or
                           match[1] == "13" and match[3] and int(match[3]) >= 5026))


def sqlserver_file_growth(row: dict[str, Any]) -> dict[str, Any]:
    growth, maximum = row.get("growth"), row.get("max_size")
    is_percent = row.get("is_percent_growth") in (True, 1)
    if growth == 0 or maximum == 0:
        mode, increment = "DISABLED", 0
    elif growth is None:
        mode, increment = "UNKNOWN", None
    elif is_percent:
        mode, increment = "PERCENT", growth
    else:
        mode, increment = "FIXED_PAGES", growth * PAGE_BYTES
    max_state = ("UNLIMITED" if maximum == -1 else "NO_GROWTH" if maximum == 0
                 else "LIMITED" if maximum is not None else "UNKNOWN")
    max_bytes = maximum * PAGE_BYTES if maximum is not None and maximum >= 0 else None
    return {"growth_mode": mode, "growth_increment": increment,
            "growth_increment_unit": "percent" if is_percent else "bytes",
            "max_size_state": max_state, "max_size_bytes": max_bytes}


def is_long_transaction(row: dict[str, Any], threshold: int) -> bool:
    age = row.get("transaction_age_seconds")
    return isinstance(age, (int, float)) and age >= threshold


def sqlserver_transaction_context(
    rows: list[dict[str, Any]], results: dict[str, CollectorResult], threshold: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    requests = results.get("active_requests")
    connections = results.get("connections")
    requests_by_session: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    connections_by_id: dict[str, list[dict[str, Any]]] = defaultdict(list)
    connections_by_session: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    if requests and requests.success:
        for record in requests.rows:
            requests_by_session[record.get("session_id")].append(record)
    if connections and connections.success:
        for record in connections.rows:
            if key := sqlserver_connection_key(record.get("connection_id")):
                connections_by_id[key].append(record)
                connections_by_session[record.get("session_id")].append(record)

    transaction_logs: dict[tuple[Any, Any], dict[str, Any]] = {}
    projections = []
    for row in rows:
        projected = dict(row)
        projections.append(projected)
        tx_id = row.get("transaction_id")
        if tx_id is not None:
            tx_key = (row.get("database_id"), tx_id)
            measurement = transaction_logs.setdefault(tx_key, {
                "database_id": tx_key[0], "transaction_id": tx_key[1], "session_ids": [],
                "transaction_log_used_bytes": row.get("transaction_log_used_bytes"),
                "transaction_log_reserved_bytes": row.get("transaction_log_reserved_bytes"),
            })
            if (sid := row.get("session_id")) is not None and sid not in measurement["session_ids"]:
                measurement["session_ids"].append(sid)
            for field in ("transaction_log_used_bytes", "transaction_log_reserved_bytes"):
                if measurement[field] != row.get(field):
                    measurement[field] = None
        if not is_long_transaction(row, threshold):
            continue
        matching = [c for c in connections_by_session[row.get("session_id")]
                    if row.get("login_time") and c.get("session_login_time") == row["login_time"]]
        candidates = requests_by_session[row.get("session_id")]
        projected.update(current_sql_status="UNKNOWN", recent_batch_status="UNKNOWN")
        if len(candidates) == 1 and requests and not requests.truncated:
            request = candidates[0]
            key_text = sqlserver_connection_key(request.get("connection_id"))
            exact = connections_by_id[key_text]
            if (len(exact) == 1 and exact[0] in matching
                    and sqlserver_request_identity(request.get("start_time"), row["login_time"]) == "MATCHED"):
                projected["current_request"] = {name: request.get(name) for name in (
                    "request_id", "connection_id", "start_time", "database_id", "sql_handle",
                    "statement_start_offset", "statement_end_offset", "statement_sql_text",
                    "statement_sql_text_truncated", "statement_sql_text_unavailable_reason")}
                projected["current_sql_status"] = ("VERIFIED" if request.get("statement_sql_text")
                                                  else "TEXT_UNAVAILABLE")
            else:
                projected["current_sql_status"] = "IDENTITY_UNVERIFIED"
        elif not candidates and requests and requests.success and not requests.truncated:
            projected["current_sql_status"] = "NOT_OBSERVED"
        elif candidates:
            projected["current_sql_status"] = "AMBIGUOUS"
        if len(matching) == 1 and connections and not connections.truncated:
            connection = matching[0]
            connection_key = sqlserver_connection_key(connection.get("connection_id"))
            if (len(connections_by_id[connection_key]) == 1 and not connection.get("parent_connection_id")
                    and sqlserver_connection_key(connection.get("net_transport")) != "session"):
                projected["recent_batch"] = {name: connection.get(name) for name in (
                    "connection_id", "connect_time", "session_login_time", "last_sql", "last_sql_truncated")}
                projected["recent_batch_status"] = "VERIFIED" if connection.get("last_sql") else "TEXT_UNAVAILABLE"
        elif matching:
            projected["recent_batch_status"] = "AMBIGUOUS"
    return projections, list(transaction_logs.values())


def sqlserver_disk_evidence(
    results: dict[str, CollectorResult], version: str, transaction_threshold: int, ag_supported: bool,
    usage_warning_percent: int,
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any], list[Finding], str | None]:
    def rows(name: str) -> list[dict[str, Any]]:
        sample = results.get(name)
        return [dict(row) for row in sample.rows] if sample and sample.success else []

    findings: list[Finding] = []

    def warn(title: str, source: str, evidence: dict[str, Any], recommendation: str) -> None:
        findings.append(Finding(title, Severity.WARNING, {"source": source, **evidence}, recommendation))

    log_source = "disk_log_legacy" if "disk_log_legacy" in results else "disk_log"
    log_rows = rows(log_source)
    log = ({**log_rows[0], **next(iter(rows("disk_log_context")), {}),
            "category": "TRANSACTION_LOG", "source": log_source} if log_rows else
           next(iter(rows("disk_log_context")), {}))
    allocated, used = log.get("log_size_bytes"), log.get("log_used_bytes")
    if type(allocated) is int and type(used) is int and 0 <= used <= allocated:
        log["remaining_log_bytes"] = allocated - used
    log_percent, reason = log.get("log_used_percent"), log.get("log_reuse_wait_desc")
    if isinstance(log_percent, (float, int)) and log_percent >= usage_warning_percent:
        warn("SQLSERVER_LOG_HIGH_USAGE", log_source, {"log_used_percent": log_percent},
             "复核日志文件容量及上次检查点的日志复用等待。")
        if reason not in (None, "NOTHING", "CHECKPOINT"):
            warn("SQLSERVER_LOG_REUSE_BLOCKED", "disk_log_context" if log_source.endswith("legacy") else log_source,
                 {"log_reuse_wait_desc": reason}, "按原生复用等待值检查对应条件。")
    backup = rows("disk_log_backup")
    if backup:
        log["last_log_backup_time"] = backup[0].get("last_log_backup_time")

    space = []
    for source in ("disk_files", "disk_tempdb"):
        for row in rows(source):
            category = ("TEMP" if source == "disk_tempdb" else "TRANSACTION_LOG" if row.get("file_type") == "LOG"
                        else "DATA" if row.get("file_type") == "ROWS" else "OTHER")
            growth = sqlserver_file_growth(row)
            space.append({"category": category, **row, **growth, "source": source})
            size, used = row.get("size_bytes"), row.get("used_bytes")
            maximum = growth["max_size_bytes"]
            if category == "DATA" and size and used is not None and used * 100 >= size * usage_warning_percent and (
                    growth["growth_mode"] == "DISABLED" or maximum and size >= maximum):
                warn("SQLSERVER_DATAFILE_NEAR_LIMIT", source, {
                    "file_name": row.get("file_name"), "file_id": row.get("file_id"),
                    "size_bytes": size, "used_bytes": used, "max_size_bytes": maximum,
                }, "核对该文件剩余页及增长设置。")
    temp_source = "disk_temp_usage_legacy" if "disk_temp_usage_legacy" in results else "disk_temp_usage"
    temp = rows(temp_source)
    for row in temp:
        total, free = row.get("total_pages"), row.get("free_pages")
        if total is not None and free is not None:
            row.update(allocated_bytes=total * PAGE_BYTES, unallocated_bytes=free * PAGE_BYTES)
            if total > 0 and 0 <= free <= total and (total - free) * 100 >= total * usage_warning_percent:
                warn("SQLSERVER_TEMPDB_HIGH_USAGE", temp_source, {
                    "file_id": row.get("file_id"), "used_percent": round((total - free) * 100 / total, 1),
                }, "按 TempDB 文件拆分的对象保留页复核占用。")
        for field in ("user_object", "internal_object", "version_store"):
            pages = row.get(f"{field}_pages")
            row[f"{field}_bytes"] = pages * PAGE_BYTES if type(pages) is int else None

    tx_source = "disk_transactions" if "disk_transactions" in results else "transactions"
    long_tx = next((row for row in rows(tx_source) if is_long_transaction(row, transaction_threshold)), None)
    if long_tx:
        warn("SQLSERVER_OLD_ACTIVE_TRANSACTION", tx_source, {
            "transaction_id": long_tx.get("transaction_id"), "session_id": long_tx.get("session_id"),
            "age_seconds": long_tx.get("transaction_age_seconds"), "threshold_seconds": transaction_threshold,
        }, "核对该会话的目标库事务及日志使用量。")

    ag = rows("disk_ag")
    for row in ag:
        if row.get("is_suspended") in (True, 1) or row.get("synchronization_health_desc") == "NOT_HEALTHY":
            warn("SQLSERVER_AG_REPLICA_UNHEALTHY", "disk_ag", {key: row.get(key) for key in
                 ("replica_server_name", "role_desc", "synchronization_health_desc", "suspend_reason_desc")},
                 "核对副本同步状态、暂停原因及日志队列。")
    ag_source = results.get("disk_ag")
    vlf_tail = sqlserver_vlf_evidence([row for row in space if row["source"] == "disk_files"],
                                     results.get("disk_files"), results.get("disk_vlf"),
                                     supported=sqlserver_vlf_supported(version))
    check_log_capacity(vlf_tail, log)
    vlf_files = vlf_tail["files"]
    vlf = {
        "total_vlf_count": sum(file["vlf_count"] for file in vlf_files),
        "active_vlf_count": sum(file["active_vlf_count"] for file in vlf_files),
        "active_log_size_mb": sum(file["active_vlf_bytes"] for file in vlf_files) / 1024**2,
    } if vlf_files and all(file["vlf_count"] is not None for file in vlf_files) else {}
    other = {"temp_file_usage": temp, "temp_sessions": rows("disk_temp_sessions"), "vlf": vlf,
             "vlf_status": vlf_tail["status"], "vlf_tail": vlf_tail, "availability_groups": ag,
             "ag_status": ("UNSUPPORTED" if not ag_supported else "PARTIAL" if ag_source and ag_source.truncated else
                           "AVAILABLE" if ag else "EMPTY" if ag_source and ag_source.success else "UNAVAILABLE"),
             "log_backup_status": ("AVAILABLE" if log.get("last_log_backup_time") is not None else
                                   "EMPTY" if backup else "UNAVAILABLE"),
             "long_transaction_threshold_seconds": transaction_threshold}
    needs_log_review = any(item.title in {"SQLSERVER_LOG_HIGH_USAGE", "SQLSERVER_LOG_REUSE_BLOCKED"} for item in findings)
    return space, log, other, findings, "transaction-log" if needs_log_review else None
