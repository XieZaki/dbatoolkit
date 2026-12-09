"""Interpret bounded PostgreSQL disk and WAL evidence at their native scopes."""

from datetime import datetime
from typing import Any

from dba.collectors import CollectorResult
from dba.core import Finding, Severity

WAL_NOTE = "pg_wal filesystem size unavailable from database protocol"


def pg_storage_integer(value: Any) -> int | None:
    if type(value) is int and value >= 0:
        return value
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        return int(value)
    return None


def _rows(results: dict[str, CollectorResult], name: str) -> list[dict[str, Any]]:
    result = results.get(name)
    return [dict(row) for row in result.rows] if result and result.success else []


def _state(results: dict[str, CollectorResult], name: str) -> dict[str, Any]:
    sample = results.get(name)
    if sample is None:
        return {"status": "NOT_COLLECTED"}
    if not sample.success:
        code = sample.error_type or ""
        category = (sample.database_error or {}).get("error_category")
        status = ("PERMISSION_DENIED" if category == "PERMISSION_DENIED" or
                  code in {"MissingPermission", "PermissionDenied", "QueryDenied"} else
                  "TIMEOUT" if category == "TIMEOUT" or code.endswith("Timeout") else "FAILED")
        return {"status": status, "error_type": sample.error_type}
    return {"status": "TRUNCATED" if sample.truncated else "AVAILABLE" if sample.rows else "EMPTY",
            "started_at": sample.started_at.isoformat(), "finished_at": sample.finished_at.isoformat(),
            "row_count": sample.row_count}


def _file_sizes(results: dict[str, CollectorResult], name: str, scope: str) -> dict[str, Any]:
    evidence = _state(results, name)
    rows = _rows(results, name)
    values = [value for row in rows if (value := pg_storage_integer(row.get("size_bytes"))) is not None]
    sampled = evidence["status"] in {"AVAILABLE", "EMPTY", "TRUNCATED"}
    count = len(rows) if sampled else None
    complete = sampled and evidence["status"] != "TRUNCATED"
    return {"source": name, "scope": scope, "evidence": evidence, "files_observed": count,
            "file_count": count if complete else None,
            "size_bytes": sum(values) if complete and len(values) == count else None,
            "size_lower_bound_bytes": sum(values) if values and (not complete or len(values) != count) else None}


def _archive_failure_is_recent(row: dict[str, Any]) -> bool:
    failed, archived = row.get("last_failed_time"), row.get("last_archived_time")
    if row.get("archive_mode") == "off" or failed is None:
        return False
    if archived is None:
        return True
    failed_at, archived_at = (value if isinstance(value, datetime) else datetime.fromisoformat(value)
                              for value in (failed, archived))
    if (failed_at.utcoffset() is None) != (archived_at.utcoffset() is None):
        return False
    return failed_at > archived_at


def postgresql_disk_evidence(results: dict[str, CollectorResult], profile_id: str,
                             version: str, long_transaction_seconds: int) -> tuple[
                                 list[dict[str, Any]], dict[str, Any], dict[str, Any], list[Finding], str | None]:
    databases = _rows(results, "disk_database")
    space = [{"category": "DATA", **row, "source": "disk_database"} for row in databases]
    database = next(iter(databases), {})
    temp_cumulative = {key: database.get(key) for key in ("temp_bytes", "temp_files", "stats_reset")}
    temp_cumulative["note"] = "Cumulative counters; no current temp footprint or rate."
    slot_source = "disk_slots_17_plus" if profile_id == "postgresql_disk_17_18" else "disk_slots"
    slots = _rows(results, slot_source)
    slots_evidence = _state(results, slot_source)
    slot_collection = slots_evidence["status"]
    slot_count = len(slots) if slot_collection in {"AVAILABLE", "EMPTY", "TRUNCATED"} else None
    findings: list[Finding] = []
    next_step = None
    for row in slots:
        retained = pg_storage_integer(row.get("retained_wal_estimate_bytes"))
        status = str(row.get("wal_status") or "").lower()
        reason = row.get("invalidation_reason")
        if status in {"lost", "unreserved"} or reason:
            findings.append(Finding("PG_SLOT_WAL_UNAVAILABLE", Severity.WARNING,
                {"source": slot_source, "slot_name": row.get("slot_name"), "wal_status": status,
                 "invalidation_reason": reason},
                "核对复制槽有效性及消费端。"))
        elif row.get("active") is False and retained and row.get("synced") is not True:
            findings.append(Finding("PG_WAL_RETENTION_SLOT", Severity.WARNING,
                {"source": slot_source, "slot_name": row.get("slot_name"), "slot_type": row.get("slot_type"),
                 "active": False, "retained_wal_estimate_bytes": retained},
                "核对消费端与复制槽保留条件。"))
            next_step = "wal-growth"

    archive = next(iter(_rows(results, "disk_archiver")), {})
    if _archive_failure_is_recent(archive):
        findings.append(Finding("PG_ARCHIVE_FAILURE", Severity.WARNING,
            {"source": "disk_archiver", "last_failed_wal": archive.get("last_failed_wal"),
             "last_failed_time": archive.get("last_failed_time"), "failed_count": archive.get("failed_count")},
            "核对归档目的地与 PostgreSQL 日志。"))
        next_step = "wal-growth"

    transaction_source = "disk_transactions" if "disk_transactions" in results else "transactions"
    for row in _rows(results, transaction_source):
        age = pg_storage_integer(row.get("transaction_age_seconds"))
        if age is not None and age >= long_transaction_seconds:
            findings.append(Finding("PG_LONG_TRANSACTION", Severity.WARNING,
                {"source": transaction_source, "pid": row.get("pid"), "age_seconds": age,
                 "state": row.get("state"), "threshold_seconds": long_transaction_seconds},
                "核对事务持有的快照和清理条件。"))

    current = _file_sizes(results, "disk_wal_files", "LOCAL_PG_WAL_ORDINARY_FILES")
    temp_current = _file_sizes(results, "disk_temp_files", "LOCAL_PG_DEFAULT_ORDINARY_TEMP_FILES")
    generation = next(iter(_rows(results, "disk_wal_generation")), {})
    generation_evidence = ({"status": "UNSUPPORTED"} if profile_id == "postgresql_disk_13" else
                           _state(results, "disk_wal_generation"))
    settings = next(iter(_rows(results, "disk_wal_settings")), {})
    wal_retention = {
        "version": version, "in_recovery": settings.get("in_recovery"), "current_lsn": settings.get("current_lsn"),
        "lsn_source": ("pg_last_wal_receive_lsn" if settings.get("in_recovery") is True
                       else "pg_current_wal_lsn" if settings.get("in_recovery") is False else None),
        **{key: settings.get(key) for key in ("wal_keep_size", "max_slot_wal_keep_size", "max_wal_size")},
        "local_replay_lsn": settings.get("local_replay_lsn"),
        "receive_replay_distance_bytes": settings.get("receive_replay_distance_bytes"),
        "slots": slots, "slot_count_observed": slot_count,
        "slot_count": slot_count if slot_collection in {"AVAILABLE", "EMPTY"} else None,
        "slots_evidence": slots_evidence, "settings_evidence": _state(results, "disk_wal_settings"),
        "archive_evidence": _state(results, "disk_archiver"), "archive": archive or None,
        "settings_units_note": "Values are PostgreSQL current_setting text, not converted byte counts; -1 means unlimited for max_slot_wal_keep_size.",
        "safe_wal_size_note": "NULL can mean a lost slot or an unlimited max_slot_wal_keep_size; other cases remain unknown.",
        "limitations": "LSN distances are not exclusive physical disk usage; no growth trend or overall health assessed. Samples are not atomic.",
    }
    in_recovery = settings.get("in_recovery")
    mode = archive.get("archive_mode")
    other = {
        "replication_role": "STANDBY" if in_recovery is True else "PRIMARY" if in_recovery is False else "UNKNOWN",
        "temp_cumulative": temp_cumulative, "temp_current": temp_current,
        "largest_relations": _rows(results, "disk_relations"),
        "relation_evidence": _state(results, "disk_relations"),
        "slots": slots, "slot_status": {"AVAILABLE": "CONFIGURED", "EMPTY": "NOT_CONFIGURED"}.get(
            slot_collection, "UNAVAILABLE"),
        "archive_status": ("NOT_CONFIGURED" if mode == "off" else
                           "CONFIGURED" if mode in {"on", "always"} else "UNAVAILABLE"),
        "replicas": _rows(results, "disk_replicas"), "replica_evidence": _state(results, "disk_replicas"),
        "wal_receiver": [{key: row.get(key) for key in (
            "status", "slot_name", "written_lsn", "flushed_lsn", "latest_end_lsn", "latest_end_time",
            "sender_host", "sender_port")}
                         for row in _rows(results, "replication_receiver")],
        "receiver_evidence": _state(results, "replication_receiver"),
        "wal_filesystem": WAL_NOTE if current["size_bytes"] is None else "LOCAL_PG_WAL_ORDINARY_FILES",
        "wal_retention": wal_retention, "wal_current": current,
        "wal_generation": {"evidence": generation_evidence, "scope": "LOCAL_CLUSTER_SINCE_RESET",
                           **{key: generation.get(key) for key in ("wal_bytes", "wal_records", "wal_fpi", "stats_reset")}},
        "long_transaction_seconds": long_transaction_seconds,
        "transaction_evidence": _state(results, transaction_source),
    }
    return space, {**archive, "category": "WAL", "source": "disk_archiver"} if archive else {}, other, findings, next_step
