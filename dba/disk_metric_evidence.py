"""Distinguish a successful query from observed key storage measurements."""

from dba.collectors import CollectorResult
from dba.core import DatabaseType
from dba.mysql_disk_growth import mysql_disk_row, mysql_number

_FIELDS: dict[DatabaseType, dict[str, tuple[str, ...]]] = {
    DatabaseType.MYSQL: {
        "disk_schemas": ("data_bytes", "index_bytes"),
        "disk_binlogs": ("file_size",),
        "disk_binlog_config": ("binary_log_enabled",),
        "disk_binlog_config_legacy": ("binary_log_enabled",),
    },
    DatabaseType.POSTGRESQL: {
        "disk_database": ("size_bytes",), "disk_wal_settings": ("in_recovery",),
        "disk_wal_generation": ("wal_bytes",),
        "disk_wal_files": ("size_bytes",), "disk_temp_files": ("size_bytes",),
    },
    DatabaseType.ORACLE: {
        "disk_tablespaces": ("used_bytes", "allocated_bytes", "effective_limit_bytes"),
        "disk_files": ("size_bytes",), "disk_temp": ("size_bytes", "free_bytes"),
        "disk_temp_instance": ("size_bytes", "free_bytes"),
    },
    DatabaseType.SQLSERVER: {
        "disk_files": ("size_bytes",), "disk_log": ("log_size_bytes", "log_used_bytes", "log_used_percent",
                                                  "log_reuse_wait_desc"),
        "disk_log_legacy": ("log_size_bytes", "log_used_bytes", "log_used_percent"),
        "disk_log_context": ("log_reuse_wait_desc",),
        "disk_temp_usage": ("total_pages", "free_pages"), "disk_temp_usage_legacy": ("total_pages", "free_pages"),
    },
}
_SINGLETONS = {"disk_database", "disk_wal_settings", "disk_wal_generation", "disk_binlog_config",
               "disk_binlog_config_legacy", "disk_log", "disk_log_legacy", "disk_log_context"}


def disk_metric_gaps(db_type: DatabaseType, results: dict[str, CollectorResult]) -> dict[str, tuple[str, ...]]:
    gaps: dict[str, tuple[str, ...]] = {}
    for name, fields in _FIELDS[db_type].items():
        sample = results.get(name)
        if not sample or not sample.success:
            continue
        rows = [mysql_disk_row(row) for row in sample.rows] if db_type == DatabaseType.MYSQL else sample.rows
        missing: tuple[str, ...]
        if db_type == DatabaseType.MYSQL and name == "disk_binlogs":
            missing = ("file_size",) if any(mysql_number(row.get("file_size")) is None for row in rows) else ()
        else:
            missing = tuple(field for field in fields if (not rows and name in _SINGLETONS) or
                            any(row.get(field) is None or row.get(field) == "" for row in rows))
        if db_type == DatabaseType.SQLSERVER and name == "disk_files" and any(
                row.get("file_type") == "ROWS" and row.get("used_bytes") is None for row in sample.rows):
            missing += ("used_bytes",)
        if missing:
            gaps[name] = missing
    return gaps
