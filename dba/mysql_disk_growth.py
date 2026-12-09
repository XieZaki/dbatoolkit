"""Interpret MySQL storage evidence from bounded, current-state collectors."""

from math import isfinite
from typing import Any

from dba.collectors import CollectorResult
from dba.core import Finding, Severity
from dba.database_errors import sanitize_vendor_text

_FINDING_ORDER = {
    "MYSQL_REPLICA_STOPPED": 0, "MYSQL_REPLICA_CONNECTING": 1,
    "MYSQL_RELAY_LOG_PURGE_DISABLED": 2, "BINLOG_TOTAL_SIZE_HIGH": 3,
    "LONG_TRANSACTION": 4, "MYSQL_REPLICA_HISTORICAL_ERROR": 5,
}

_NEXT_STEP = {
    "MYSQL_REPLICA_STOPPED": "replication", "MYSQL_REPLICA_CONNECTING": "replication",
    "MYSQL_RELAY_LOG_PURGE_DISABLED": "replication", "BINLOG_TOTAL_SIZE_HIGH": "mysql-binlog",
}


def mysql_number(value: Any) -> int | None:
    if type(value) is int and value >= 0:
        return value
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        return int(value)
    if type(value) is float and isfinite(value) and value.is_integer() and value >= 0:
        return int(value)
    return None


def mysql_flag(value: Any) -> bool | None:
    if type(value) in (bool, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        return {"ON": True, "OFF": False, "YES": True, "NO": False,
                "1": True, "0": False}.get(value.upper())
    return None


def mysql_disk_source_state(result: CollectorResult | None) -> str:
    if result is None:
        return "NOT_COLLECTED"
    if result.success:
        return "TRUNCATED" if result.truncated else "AVAILABLE" if result.rows else "EMPTY"
    category = (result.database_error or {}).get("error_category")
    error = result.error_type or ""
    if category == "TIMEOUT" or error.endswith("Timeout"):
        return "TIMEOUT"
    if category == "PERMISSION_DENIED" or error.endswith("Denied") or error == "MissingPermission":
        return "PERMISSION_DENIED"
    if error in {"FeatureUnsupported", "UnsupportedVersion", "VersionNotSupported"}:
        return "UNSUPPORTED"
    if error == "CapabilityUnavailable":
        return "SOURCE_UNAVAILABLE"
    return "FAILED"


def mysql_disk_row(row: dict[str, Any]) -> dict[str, Any]:
    return {str(key).lower(): value for key, value in row.items()}


def _observations(results: dict[str, CollectorResult], name: str) -> list[dict[str, Any]]:
    result = results.get(name)
    return [mysql_disk_row(row) for row in result.rows] if result and result.success else []


def mysql_storage_objects(results: dict[str, CollectorResult], name: str) -> list[dict[str, Any]]:
    rows = _observations(results, name)
    for row in rows:
        data, index = mysql_number(row.get("data_bytes")), mysql_number(row.get("index_bytes"))
        row["total_bytes"] = data + index if data is not None and index is not None else None
    return rows


def _replica_runtime(receiver: Any, applier: Any) -> str:
    if mysql_flag(receiver) is False or mysql_flag(applier) is False:
        return "STOPPED"
    if isinstance(receiver, str) and receiver.casefold() == "connecting":
        return "CONNECTING"
    if mysql_flag(receiver) is True and mysql_flag(applier) is True:
        return "RUNNING"
    return "UNKNOWN"


def _replica_channel(row: dict[str, Any]) -> dict[str, Any]:
    receiver = row.get("replica_io_running", row.get("slave_io_running"))
    applier = row.get("replica_sql_running", row.get("slave_sql_running"))
    return {
        "channel_name": row.get("channel_name", ""),
        "receiver_state": receiver,
        "applier_state": applier,
        "runtime_status": _replica_runtime(receiver, applier),
        "relay_log_space_bytes": mysql_number(row.get("relay_log_space")),
        "delay_seconds": mysql_number(row.get("seconds_behind_source", row.get("seconds_behind_master"))),
        "configured_delay_seconds": mysql_number(row.get("sql_delay")),
        "last_io_error_number": mysql_number(row.get("last_io_errno")),
        "last_io_error": sanitize_vendor_text(row["last_io_error"]) if row.get("last_io_error") else None,
        "last_sql_error_number": mysql_number(row.get("last_sql_errno")),
        "last_sql_error": sanitize_vendor_text(row["last_sql_error"]) if row.get("last_sql_error") else None,
    }


def mysql_disk_evidence(results: dict[str, CollectorResult], profile_id: str,
                        binlog_warning_bytes: int, long_transaction_seconds: int) -> tuple[
        dict[str, Any], dict[str, Any], list[Finding], str | None]:
    config_name = "disk_binlog_config_legacy" if profile_id == "mysql_disk_57" else "disk_binlog_config"
    config = next(iter(_observations(results, config_name)), {})
    log = {**config, "category": "BINLOG", "source": config_name}
    settings = _observations(results, "disk_innodb")
    variables = next(iter(settings), {})
    enabled = mysql_flag(config.get("binary_log_enabled"))
    log["binlog_status"] = ("CONFIGURED" if enabled is True else "NOT_CONFIGURED" if enabled is False
                            else "UNKNOWN")
    log["config_evidence_status"] = mysql_disk_source_state(results.get(config_name))
    listing = _observations(results, "disk_binlogs")
    state = mysql_disk_source_state(results.get("disk_binlogs"))
    log["listing_status"] = "NOT_APPLICABLE" if enabled is False and not listing else state
    if state in {"AVAILABLE", "EMPTY", "TRUNCATED"}:
        log["binlog_files_observed"] = len(listing)
    ranked = [(size, row) for row in listing if (size := mysql_number(row.get("file_size"))) is not None]
    if state == "AVAILABLE" and len(ranked) != len(listing):
        log["listing_status"] = "PARTIAL"
    log["largest_binlogs"] = [
        {**row, "file_size_bytes": size} for size, row in
        sorted(ranked, key=lambda pair: (-pair[0], str(pair[1].get("log_name", ""))))[:5]
    ]
    findings: list[Finding] = []
    if enabled is not False and state in {"AVAILABLE", "EMPTY", "TRUNCATED"}:
        observed_bytes = sum(size for size, _ in ranked)
        if state != "TRUNCATED":
            log["binlog_file_count"] = len(listing)
        if state != "TRUNCATED" and len(ranked) == len(listing):
            log["binlog_total_bytes"] = observed_bytes
        elif ranked:
            log["binlog_size_lower_bound_bytes"] = observed_bytes
        if observed_bytes >= binlog_warning_bytes:
            findings.append(Finding("BINLOG_TOTAL_SIZE_HIGH", Severity.WARNING,
                {"source": "disk_binlogs", "observed_bytes": observed_bytes,
                 "files_observed": len(listing), "threshold_bytes": binlog_warning_bytes,
                 "size_scope": "TOTAL" if "binlog_total_bytes" in log else "LOWER_BOUND"},
                "核对备份、下游复制和 Binlog 保留窗口。"))
    log["generation_evidence_status"] = "NOT_COLLECTED"
    days = mysql_number(config.get("expiration_days", variables.get("legacy_expiration_days")))
    seconds = mysql_number(config.get("expiration_seconds"))
    auto_purge = mysql_flag(variables.get("binlog_expire_logs_auto_purge"))
    policy_source = "expiration_seconds" if seconds else "expiration_days" if days else (
        "expiration_seconds" if seconds is not None else "expiration_days" if days is not None else None)
    expiration = (seconds if policy_source == "expiration_seconds" else days * 86400
                  if days is not None else None)
    log.update(expiration_configured_seconds=expiration, expiration_source=policy_source,
               binlog_expire_logs_auto_purge=auto_purge,
               retention_status="NOT_APPLICABLE" if enabled is False else
               "AUTO_PURGE_DISABLED" if enabled is True and (auto_purge is False or expiration == 0) else
               "CONFIGURED_INTERVAL" if enabled is True and expiration else "UNKNOWN")

    status_name = "replication_status_legacy" if "replication_status_legacy" in results else "replication_status"
    channels = [_replica_channel(row) for row in _observations(results, status_name)]
    replica_state = mysql_disk_source_state(results.get(status_name))
    receiver = _observations(results, "disk_replica")
    relay_purge = mysql_flag(variables.get("relay_log_purge"))
    for channel in channels:
        runtime = channel["runtime_status"]
        if runtime == "STOPPED":
            findings.append(Finding("MYSQL_REPLICA_STOPPED", Severity.WARNING, {"source": status_name, **channel},
                                    "核对停止的复制线程及最近错误。"))
        elif runtime == "CONNECTING":
            findings.append(Finding("MYSQL_REPLICA_CONNECTING", Severity.WARNING, {"source": status_name, **channel},
                                    "核对连接或重试状态。"))
        elif any(channel[key] for key in ("last_io_error_number", "last_sql_error_number",
                                          "last_io_error", "last_sql_error")):
            findings.append(Finding("MYSQL_REPLICA_HISTORICAL_ERROR", Severity.INFO, {"source": status_name, **channel},
                                    "核对错误发生时间及对应线程状态。"))
    if receiver:
        shown_channels = {channel["channel_name"] or "" for channel in channels}
        for row in receiver:
            if (row.get("channel_name") or "") in shown_channels:
                continue
            runtime = _replica_runtime(row.get("service_state"), None)
            if runtime in {"STOPPED", "CONNECTING"}:
                findings.append(Finding(f"MYSQL_REPLICA_{runtime}", Severity.WARNING,
                    {"source": "disk_replica", "channel_name": row.get("channel_name"),
                     "receiver_state": row["service_state"], "last_error_number": row.get("last_error_number")},
                    "核对复制接收线程与应用状态。"))
            elif row.get("last_error_number"):
                findings.append(Finding("MYSQL_REPLICA_HISTORICAL_ERROR", Severity.INFO,
                    {"source": "disk_replica", "channel_name": row.get("channel_name"),
                     "receiver_state": row.get("service_state"), "last_error_number": row["last_error_number"]},
                    "核对错误发生时间及对应线程状态。"))
    if relay_purge is False and any((channel["relay_log_space_bytes"] or 0) > 0 for channel in channels):
        findings.append(Finding("MYSQL_RELAY_LOG_PURGE_DISABLED", Severity.WARNING,
            {"source": "disk_innodb", "relay_log_purge": False},
            "已观察到 Relay Log，核对关闭自动清理的运维原因。"))
    spaces = _observations(results, "disk_tablespaces")
    for row in spaces:
        extents = mysql_number(row.get("total_extents"))
        extent_bytes = mysql_number(row.get("extent_size"))
        row["full_extent_bytes"] = extents * extent_bytes if extents is not None and extent_bytes is not None else None
        row["initial_size_bytes"] = mysql_number(row.get("initial_size"))
        row["maximum_size_bytes"] = mysql_number(row.get("maximum_size"))

    transactions = _observations(results, "disk_transactions")
    for row in transactions:
        age = mysql_number(row.get("transaction_age_seconds"))
        if age is not None and age >= long_transaction_seconds:
            findings.append(Finding("LONG_TRANSACTION", Severity.WARNING,
                {"source": "disk_transactions", "trx_id": row.get("trx_id"),
                 "processlist_id": row.get("trx_mysql_thread_id"), "age_seconds": age,
                 "threshold_seconds": long_transaction_seconds},
                "核对事务持有的读视图及 InnoDB purge 状态。"))
    other = {
        "largest_tables": mysql_storage_objects(results, "disk_tables"), "innodb_tablespaces": spaces,
        "transactions_observed_count": (len(transactions) if mysql_disk_source_state(results.get("disk_transactions"))
                                         in {"AVAILABLE", "EMPTY", "TRUNCATED"} else None),
        "binlog_warning_bytes": binlog_warning_bytes, "long_transaction_seconds": long_transaction_seconds,
        "replica": receiver, "replica_channels": channels,
        "replica_status": ("PARTIAL" if (replica_state == "EMPTY" and receiver or
                                         replica_state == "AVAILABLE" and
                                         any(channel["runtime_status"] == "UNKNOWN" for channel in channels)) else
                           {"AVAILABLE": "CONFIGURED", "EMPTY": "NOT_CONFIGURED"}.get(replica_state, replica_state)),
        "replica_status_source": status_name if status_name in results else None,
        "replica_receiver_status": mysql_disk_source_state(results.get("disk_replica")),
        "relay_log_purge": relay_purge, "relay_log_space_limit_bytes": mysql_number(variables.get("relay_log_space_limit")),
        "innodb": settings, "source_states": {name: mysql_disk_source_state(results.get(name)) for name in (
            "disk_schemas", "disk_tables", "disk_tablespaces", config_name, "disk_binlogs",
            "disk_replica", "disk_innodb", "disk_transactions", *results)},
        "data_free_semantics": "DATA_FREE 是引擎报告的表空间空闲量，可能由多个表共享。",
    }
    findings.sort(key=lambda finding: _FINDING_ORDER[finding.title])
    next_step = _NEXT_STEP.get(findings[0].title) if findings else None
    return log, other, findings, next_step
