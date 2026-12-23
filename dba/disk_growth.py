"""Bounded, current-state disk and log diagnosis for four database engines."""

from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from typing import Any

from dba.collectors import (
    CollectorResult,
    DerivedSample,
    derive_sample,
    reconnect_once,
    record_collection_gaps,
)
from dba.core import DatabaseInstance, DatabaseType, DiagnosticReport, Finding
from dba.diagnostic_config import (
    DISK_DEFAULT_USAGE_WARNING_PERCENT,
    MYSQL_DISK_DEFAULT_BINLOG_BYTES,
    MYSQL_DISK_DEFAULT_TRANSACTION_SECONDS,
    ORACLE_DISK_DEFAULT_TRANSACTION_SECONDS,
    PG_DISK_DEFAULT_TRANSACTION_SECONDS,
)
from dba.disk_growth_profiles import (
    disk_supplemental_scripts,
    profile_for_disk,
    sql_profile_for_disk,
)
from dba.disk_metric_evidence import disk_metric_gaps
from dba.disk_reclaim import disk_reclaim_evidence
from dba.errors import ToolkitError
from dba.logging import redact
from dba.mysql import MySQLAdapter
from dba.mysql_disk_growth import mysql_disk_evidence, mysql_flag, mysql_storage_objects
from dba.oracle import OracleAdapter
from dba.oracle_disk_growth import oracle_disk_evidence
from dba.postgresql import PostgreSQLAdapter
from dba.postgresql_disk_growth import postgresql_disk_evidence
from dba.settings import SQLSERVER_LONG_TRANSACTION_SECONDS
from dba.sql_text_evidence import record_sql_text_evidence
from dba.sqlserver import SQLServerAdapter
from dba.sqlserver_disk_growth import (
    is_long_transaction,
    sqlserver_disk_evidence,
    sqlserver_transaction_context,
    sqlserver_vlf_supported,
)

DiskAdapter = SQLServerAdapter | PostgreSQLAdapter | MySQLAdapter | OracleAdapter

HISTORY_NOTE = "Current-state diagnosis only; growth rate unavailable without historical snapshot."


@dataclass(frozen=True)
class DiskGrowthReport(DiagnosticReport):
    details: dict[str, Any] = field(default_factory=dict)


def _number(value: Any) -> float | None:
    if type(value) in (int, float):
        return float(value)
    return None


def _rows(results: dict[str, CollectorResult], name: str) -> list[dict[str, Any]]:
    result = results.get(name)
    return [dict(row) for row in result.rows] if result and result.success else []


def build_disk_report(instance: DatabaseInstance, collected: tuple[CollectorResult, ...],
                      version: str, *, required_collectors: tuple[str, ...],
                      optional_collectors: tuple[str, ...], profile_id: str,
                      emergency_collectors: tuple[str, ...] = (), emergency: bool = False,
                      long_transaction_seconds: int = SQLSERVER_LONG_TRANSACTION_SECONDS,
                      mysql_binlog_warning_bytes: int = MYSQL_DISK_DEFAULT_BINLOG_BYTES,
                      mysql_disk_transaction_seconds: int = MYSQL_DISK_DEFAULT_TRANSACTION_SECONDS,
                      postgresql_disk_transaction_seconds: int = PG_DISK_DEFAULT_TRANSACTION_SECONDS,
                      oracle_disk_transaction_seconds: int = ORACLE_DISK_DEFAULT_TRANSACTION_SECONDS,
                      usage_warning_percent: int = DISK_DEFAULT_USAGE_WARNING_PERCENT) -> DiskGrowthReport:
    """Analyze only observed values; a failed/truncated source cannot prove absence."""
    results = {result.collector_name: result for result in collected}
    findings: list[Finding] = []
    space: list[dict[str, Any]] = []
    log: dict[str, Any] = {}
    other: dict[str, Any] = {}
    next_step: str | None = None

    if instance.db_type == DatabaseType.SQLSERVER:
        space, log, other, sqlserver_findings, next_step = sqlserver_disk_evidence(
            results, version, long_transaction_seconds, profile_id != "sqlserver_disk_2008r2", usage_warning_percent)
        findings.extend(sqlserver_findings)

    elif instance.db_type == DatabaseType.POSTGRESQL:
        space, log, other, pg_findings, next_step = postgresql_disk_evidence(
            results, profile_id, version, postgresql_disk_transaction_seconds)
        findings.extend(pg_findings)

    elif instance.db_type == DatabaseType.MYSQL:
        space = [{"category": "DATA", **row, "source": "disk_schemas"}
                 for row in mysql_storage_objects(results, "disk_schemas")]
        log, other, mysql_findings, next_step = mysql_disk_evidence(
            results, profile_id, mysql_binlog_warning_bytes, mysql_disk_transaction_seconds)
        findings.extend(mysql_findings)

    elif instance.db_type == DatabaseType.ORACLE:
        space, log, other, oracle_findings, next_step = oracle_disk_evidence(
            results, profile_id, oracle_disk_transaction_seconds, usage_warning_percent)
        findings.extend(oracle_findings)

    if instance.db_type in {DatabaseType.SQLSERVER, DatabaseType.ORACLE}:
        other["usage_warning_percent"] = usage_warning_percent

    not_applicable = ["disk_binlogs"] if log.get("binlog_status") == "NOT_CONFIGURED" else []
    if instance.db_type == DatabaseType.SQLSERVER and other["vlf_status"] == "UNSUPPORTED":
        not_applicable.append("disk_vlf")
    if instance.db_type == DatabaseType.ORACLE:
        if other["fra_status"] == "NOT_CONFIGURED":
            not_applicable.extend(("disk_fra", "disk_fra_usage"))
        if other["data_guard_status"] == "NOT_APPLICABLE":
            not_applicable.append("replication_metrics")
        redo_rows = _rows(results, "disk_redo")
        if redo_rows and redo_rows[0].get("log_mode") == "NOARCHIVELOG":
            not_applicable.append("disk_archive")
    if instance.db_type == DatabaseType.POSTGRESQL:
        slots_result = results.get("disk_slots_17_plus") or results.get("disk_slots")
        if slots_result and slots_result.success and not slots_result.truncated and not slots_result.rows:
            not_applicable.append(slots_result.collector_name)
    metric_gaps = disk_metric_gaps(instance.db_type, results)
    missing_required = [name for name in required_collectors if name not in results]
    failed_required = [name for name in required_collectors if name in results
                       and (not results[name].success or results[name].truncated or name in metric_gaps
                            or instance.db_type == DatabaseType.SQLSERVER and not results[name].rows)]
    unavailable_optional = [name for name in optional_collectors if name not in results
                            and name not in not_applicable]
    failed_optional = [name for name in optional_collectors if name in results
                       and (not results[name].success or results[name].truncated or name in metric_gaps)]
    incomplete = bool(missing_required or failed_required)
    transaction_result = (results.get("disk_transactions_container") or results.get("disk_transactions")
                          or results.get("transactions"))
    transaction_rows = list(transaction_result.rows) if transaction_result and transaction_result.success else []
    if instance.db_type in {DatabaseType.POSTGRESQL, DatabaseType.ORACLE}:
        transaction_rows = [dict(row) for row in transaction_rows]
        for row in transaction_rows:
            record_sql_text_evidence(row, "query_truncated" if instance.db_type == DatabaseType.POSTGRESQL
                                     else "sql_text_truncated")
            row.pop("plan_reference_skip_reason")
    if instance.db_type == DatabaseType.SQLSERVER:
        transaction_rows, tx_logs = sqlserver_transaction_context(transaction_rows, results, long_transaction_seconds)
        other["transaction_log_usage"] = tx_logs
        other["transaction_session_link_count"] = len(transaction_rows)
        if transaction_result and transaction_result.success and not transaction_result.truncated and not any(
                is_long_transaction(row, long_transaction_seconds) for row in transaction_rows):
            not_applicable.extend(("active_requests", "connections"))
    other["transactions"] = transaction_rows
    transaction_count = len(transaction_rows)
    if instance.db_type == DatabaseType.SQLSERVER:
        transaction_count = len(tx_logs)
    other["active_transaction_count"] = (transaction_count if transaction_result and transaction_result.success
                                          and not transaction_result.truncated else None)
    samples = [{"source": result.collector_name, "started_at": result.started_at.isoformat(),
                "finished_at": result.finished_at.isoformat(), "elapsed_ms": result.elapsed_ms,
                "row_count": result.row_count,
                "success": result.success, "truncated": result.truncated,
                "error_type": result.error_type, "error_message": result.error_message,
                "database_error": result.database_error,
                **({"derived_from": result.derived_from} if isinstance(result, DerivedSample) else {})}
               for result in collected]
    other["dominant_space_scope"] = "NOT_COMPARABLE"
    reclaim = disk_reclaim_evidence(instance, results, space, other, profile_id)
    if instance.db_type == DatabaseType.ORACLE:
        tails = reclaim.get("tail_segments")
        if tails and tails["source"] in optional_collectors and tails["status"] != "AVAILABLE":
            unavailable_optional.append(tails["source"])
        if "disk_fra" in optional_collectors and other["fra_status"] in {"UNAVAILABLE", "PARTIAL"}:
            unavailable_optional.append("disk_fra")
        if ("replication_metrics" in optional_collectors
                and other["data_guard_status"] in {"EMPTY", "PARTIAL", "UNAVAILABLE"}):
            unavailable_optional.append("replication_metrics")
    if instance.db_type == DatabaseType.SQLSERVER:
        if "disk_vlf" in optional_collectors and other["vlf_status"] not in {"AVAILABLE", "UNSUPPORTED"}:
            unavailable_optional.append("disk_vlf")
        if "disk_log_context" in optional_collectors and not _rows(results, "disk_log_context"):
            unavailable_optional.append("disk_log_context")
    optional_missing = list(dict.fromkeys(
        name for name in unavailable_optional + failed_optional if name not in not_applicable))
    optional_partial = bool(optional_missing) or (
        instance.db_type == DatabaseType.MYSQL and other["replica_status"] == "PARTIAL")
    by_name = results
    emergency_complete = not incomplete
    full_names = sql_profile_for_disk(profile_id).ordered_scripts
    details = {"version": version, "version_profile": profile_id, "space": space, "log": log, "other": other,
               "space_reclaim": reclaim,
               "samples": samples, "metric_gaps": metric_gaps, "incomplete": incomplete,
               "required_evidence_complete": not incomplete,
               "optional_evidence_status": "PARTIAL" if optional_partial else "COMPLETE",
               "data_visibility": "PARTIAL" if incomplete or optional_partial else "FULL",
               "dominant_space_category": None,
               "history_note": HISTORY_NOTE, "next_diagnostic_step": next_step,
               "required_unavailable": missing_required + failed_required,
               "optional_unavailable": optional_missing,
               "not_applicable": not_applicable,
               "unavailable": missing_required + failed_required,
               "diagnostic_phase": "EMERGENCY" if emergency else "FINAL",
               "emergency_evidence_complete": emergency_complete,
               "emergency_evidence_status": "COMPLETE" if emergency_complete else "INCOMPLETE",
               "full_profile_evidence_complete": not incomplete and not optional_partial,
               "full_profile_evidence_status": "COMPLETE" if not incomplete and not optional_partial else
               "INCOMPLETE" if incomplete else "PARTIAL",
               "supplemental_pending": bool(emergency),
               "supplemental_not_collected": tuple(name for name in full_names if name not in by_name and name not in not_applicable)
               if emergency else ()}
    dependencies = {
        "disk_reclaim_tail_segments": "disk_reclaim_files",
        "disk_reclaim_tail_segments_legacy": "disk_reclaim_files_legacy",
        "active_requests": "disk_transactions", "connections": "disk_transactions",
    }
    planned = emergency_collectors if emergency else required_collectors + optional_collectors
    record_collection_gaps(details, planned, dependencies)
    return DiskGrowthReport(instance, datetime.now(timezone.utc), "disk-growth",
                            tuple(findings), redact(details))


def _collect_disk_growth(adapter: DiskAdapter, *, emergency: bool = False,
                         existing: tuple[CollectorResult, ...] = ()) -> DiskGrowthReport:
    profile = profile_for_disk(adapter)
    if profile is None:
        raise ToolkitError("VersionVerificationRequired",
                           "Disk-growth diagnosis requires a verified version-aware diagnostic profile.")
    if profile.version_status.value != "VERIFIED":
        raise ToolkitError("VersionVerificationRequired",
                           "Disk-growth diagnosis requires a declared version family matching the detected server.",
                           trigger_reason={
                               "declared_family": profile.declared_version_family or "",
                               "detected_family": profile.detected_version_family or "",
                               "version_status": profile.version_status.value,
                           })
    if profile.support_state.value != "SUPPORTED" or not profile.sql_profile_id:
        raise ToolkitError("FeatureUnsupported", "No reviewed disk-growth profile is available for this version.",
                           trigger_reason={
                               "feature": "disk-growth",
                               "version_family": profile.detected_version_family or "UNKNOWN",
                               "support_state": profile.support_state.value,
                           })
    sql_profile = sql_profile_for_disk(profile.sql_profile_id)
    version = profile.detected_raw_version or adapter.get_server_version()
    results: list[CollectorResult] = list(existing)
    collected_names = {result.collector_name for result in results}
    shared_optional = disk_supplemental_scripts(profile.sql_profile_id, profile.runtime_variant)
    selected_names = sql_profile.emergency if emergency else sql_profile.ordered_scripts + shared_optional
    mysql = adapter.instance.db_type == DatabaseType.MYSQL
    oracle = adapter.instance.db_type == DatabaseType.ORACLE
    sqlserver = adapter.instance.db_type == DatabaseType.SQLSERVER
    sqlserver_tx_threshold = getattr(getattr(adapter, "settings", None),
                                    "sqlserver_long_transaction_seconds", SQLSERVER_LONG_TRANSACTION_SECONDS)

    def connection_discarded(result: CollectorResult) -> bool:
        return (not result.success or bool(sqlserver and result.collector_name == "disk_files" and result.error_type)
                or bool(mysql and result.truncated and result.collector_name in MySQLAdapter.STREAMING_SCRIPTS))

    reconnect = bool(existing and connection_discarded(existing[-1]))
    for name in selected_names:
        if "reconnect" in collected_names:
            break
        if name in collected_names or name == "disk_vlf" and not sqlserver_vlf_supported(version):
            continue
        if name.startswith("disk_reclaim_tail_segments"):
            file_sample = next((sample for sample in results
                                if sample.collector_name.startswith("disk_reclaim_files")), None)
            if file_sample is None or not file_sample.success or not file_sample.rows:
                continue
        if sqlserver and name in shared_optional and not any(
                sample.collector_name == "disk_transactions" and sample.success
                and any(is_long_transaction(row, sqlserver_tx_threshold) for row in sample.rows)
                for sample in results):
            continue
        if (name == "disk_binlogs" and results
                and any(result.collector_name in {"disk_binlog_config", "disk_binlog_config_legacy"}
                        and mysql_flag(result.rows[0].get("binary_log_enabled")) is False
                        for result in results if result.success and result.rows)):
            continue
        if name == "replication_metrics" and oracle and any(
                sample.collector_name == "disk_redo" and sample.success and sample.rows
                and sample.rows[0].get("database_role") == "PRIMARY" for sample in results):
            continue
        if (not reconnect and (empty_source := _empty_reclaim_source(name, results))
                and empty_source.database_id == adapter.instance.id):
            results.append(derive_sample(empty_source, name, ()))
            collected_names.add(name)
            continue
        if reconnect and not reconnect_once(adapter.connect, adapter.instance.id, results):
            break
        result = adapter.execute_readonly(adapter.registry.get(name, adapter.instance.db_type))
        if name == "disk_log_legacy":
            target = adapter.instance.database or "master"
            normalized: list[dict[str, Any]] = []
            for row in result.rows:
                source = {str(key).casefold(): value for key, value in row.items()}
                database_name = source.get("database name")
                if str(database_name).casefold() != target.casefold():
                    continue
                size_mb = _number(source.get("log size (mb)"))
                used_pct = _number(source.get("log space used (%)"))
                normalized.append({"database_name": database_name,
                                   "log_size_bytes": round(size_mb * 1024 * 1024) if size_mb is not None else None,
                                   "log_used_percent": used_pct,
                                   "log_used_bytes": (round(size_mb * 1024 * 1024 * used_pct / 100)
                                                      if size_mb is not None and used_pct is not None else None),
                                   "normalization": "SQLPERF_ESTIMATE", "source": "DBCC SQLPERF(LOGSPACE)"})
            result = replace(result, rows=tuple(normalized), row_count=len(normalized))
        results.append(result)
        collected_names.add(result.collector_name)
        if not result.success and name in sql_profile.required and not (oracle or sqlserver):
            break
        reconnect = connection_discarded(result)
    optional = (tuple(name for name in sql_profile.emergency
                      if name not in sql_profile.required and name in collected_names)
                if emergency else sql_profile.optional + shared_optional)
    report = build_disk_report(adapter.instance, tuple(results), version,
                               required_collectors=sql_profile.required,
                               optional_collectors=optional,
                               profile_id=profile.sql_profile_id,
                               emergency_collectors=sql_profile.emergency, emergency=emergency,
                               long_transaction_seconds=sqlserver_tx_threshold,
                               mysql_binlog_warning_bytes=getattr(getattr(adapter, "settings", None),
                                   "disk_binlog_warning_bytes", MYSQL_DISK_DEFAULT_BINLOG_BYTES),
                               mysql_disk_transaction_seconds=getattr(getattr(adapter, "settings", None),
                                   "disk_long_transaction_seconds", MYSQL_DISK_DEFAULT_TRANSACTION_SECONDS),
                               postgresql_disk_transaction_seconds=getattr(getattr(adapter, "settings", None),
                                   "postgresql_disk_long_transaction_seconds", PG_DISK_DEFAULT_TRANSACTION_SECONDS),
                               oracle_disk_transaction_seconds=getattr(getattr(adapter, "settings", None),
                                   "oracle_disk_long_transaction_seconds", ORACLE_DISK_DEFAULT_TRANSACTION_SECONDS),
                               usage_warning_percent=getattr(getattr(adapter, "settings", None),
                                   "disk_usage_warning_percent", DISK_DEFAULT_USAGE_WARNING_PERCENT))
    if emergency:
        report.details["supplemental_not_collected"] += tuple(
            name for name in shared_optional if name not in collected_names and name not in report.details["not_applicable"])
        report.details["full_profile_evidence_complete"] = False
        report.details["full_profile_evidence_status"] = "PENDING"
        if report.details["optional_evidence_status"] == "COMPLETE":
            report.details["optional_evidence_status"] = "PENDING"
        report.details["supplemental_pending"] = True
    object.__setattr__(report, "_collector_results", tuple(results))
    return report


def _empty_reclaim_source(name: str, results: list[CollectorResult]) -> CollectorResult | None:
    if name.startswith("disk_reclaim_tail_segments"):
        source_name = name.replace("tail_segments", "files")
    elif name in {"disk_reclaim_tables", "disk_reclaim_tables_legacy"}:
        source_name = "disk_schemas"
    else:
        return None
    source = next((item for item in results if item.collector_name == source_name), None)
    if (not source or any(not item.success for item in results) or source.truncated or not source.rows
            or source.row_count != len(source.rows)):
        return None
    if source_name == "disk_schemas":
        if all(type(row.get("innodb_base_tables")) is int and row["innodb_base_tables"] == 0
               and type(row.get("table_count")) is int and row["table_count"] > 0
               and row.get("schema_name") for row in source.rows):
            return source
    elif (len({row.get("file_id") for row in source.rows}) == source.row_count
          and all(type(row.get("file_id")) is int and row["file_id"] > 0
                  and type(row.get("visible_file_count")) is int and row["visible_file_count"] == source.row_count
                  and row.get("file_name") and row.get("tablespace_name")
                  and row.get("online_status") in {"ONLINE", "SYSTEM"}
                  and row.get("tablespace_status") in {"ONLINE", "READ ONLY"}
                  and "used_extent_count" in row and row["used_extent_count"] is None
                  and "hwm_end_block" in row and row["hwm_end_block"] is None for row in source.rows)):
        return source
    return None


def collect_disk_growth_phase(adapter: DiskAdapter, *, emergency: bool,
                              existing: tuple[CollectorResult, ...] = ()) -> DiskGrowthReport:
    """Collect the fixed emergency set or remaining reviewed supplemental scripts."""
    return _collect_disk_growth(adapter, emergency=emergency, existing=existing)


class SQLServerDiskGrowthAnalyzer:
    def diagnose(self, adapter: SQLServerAdapter) -> DiskGrowthReport:
        return _collect_disk_growth(adapter)


class PostgreSQLDiskGrowthAnalyzer:
    def diagnose(self, adapter: PostgreSQLAdapter) -> DiskGrowthReport:
        return _collect_disk_growth(adapter)


class MySQLDiskGrowthAnalyzer:
    def diagnose(self, adapter: MySQLAdapter) -> DiskGrowthReport:
        return _collect_disk_growth(adapter)


class OracleDiskGrowthAnalyzer:
    def diagnose(self, adapter: OracleAdapter) -> DiskGrowthReport:
        return _collect_disk_growth(adapter)


def diagnose_disk_growth(adapter: DiskAdapter) -> DiskGrowthReport:
    """Dispatch by Inventory database type without altering existing slow analyzers."""
    kind = adapter.instance.db_type
    if kind == DatabaseType.SQLSERVER:
        return SQLServerDiskGrowthAnalyzer().diagnose(adapter)  # type: ignore[arg-type]
    if kind == DatabaseType.POSTGRESQL:
        return PostgreSQLDiskGrowthAnalyzer().diagnose(adapter)  # type: ignore[arg-type]
    if kind == DatabaseType.MYSQL:
        return MySQLDiskGrowthAnalyzer().diagnose(adapter)  # type: ignore[arg-type]
    return OracleDiskGrowthAnalyzer().diagnose(adapter)  # type: ignore[arg-type]
