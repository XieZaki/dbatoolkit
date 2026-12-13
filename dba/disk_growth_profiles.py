"""Version-aware, atomic SQL and collection contracts for disk-growth."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class DiskGrowthSqlProfile:
    profile_id: str
    required: tuple[str, ...]
    optional: tuple[str, ...]

    @property
    def emergency(self) -> tuple[str, ...]:
        """Existing minimum sources useful for an initial space/retention triage."""
        priority = {"disk_log_context", "disk_tempdb", "disk_temp_usage", "disk_temp_usage_legacy", "disk_transactions", "transactions",
                    "disk_slots", "disk_slots_17_plus", "disk_wal_settings", "disk_archiver", "disk_binlog_config",
                    "disk_binlog_config_legacy", "disk_binlogs", "disk_fra", "disk_fra_usage",
                    "disk_archive", "disk_archive_volume", "disk_redo", "disk_scope", "disk_transactions_container"}
        names = self.required + tuple(name for name in self.optional if name in priority)
        return tuple(dict.fromkeys(names))

    @property
    def ordered_scripts(self) -> tuple[str, ...]:
        return self.required + self.optional


_SQLSERVER_REQUIRED = ("disk_files", "disk_log")
_SQLSERVER_COMMON = ("disk_tempdb", "disk_temp_usage", "disk_temp_sessions", "disk_log_backup", "disk_transactions")
_SQLSERVER_OPTIONAL = _SQLSERVER_COMMON + ("disk_ag",)
_SQLSERVER_LEGACY = ("disk_log_context",) + _SQLSERVER_COMMON
_MYSQL_REQUIRED = ("disk_schemas",)
_MYSQL_OPTIONAL = ("disk_binlog_config", "disk_tables", "disk_tablespaces", "disk_binlogs", "disk_replica",
                   "disk_innodb", "disk_transactions", "disk_reclaim_tables", "disk_reclaim_shared")
_PG_REQUIRED = ("disk_database",)
_PG_OPTIONAL = ("disk_relations", "disk_wal_settings", "disk_archiver", "disk_replicas",
                "disk_transactions", "disk_wal_files", "disk_temp_files", "disk_reclaim_heap")
_ORACLE_REQUIRED = ("disk_tablespaces", "disk_files", "disk_temp")
_ORACLE_COMMON = ("disk_redo", "disk_fra", "disk_fra_usage", "disk_archive", "disk_archive_volume",
                  "disk_segments")
_ORACLE_LEGACY = _ORACLE_COMMON + ("disk_undo", "disk_transactions", "disk_temp_sessions", "disk_reclaim_files_legacy",
                                   "disk_reclaim_tail_segments_legacy")
_ORACLE_CDB = ("disk_scope",) + _ORACLE_COMMON + ("disk_undo_container", "disk_transactions_container",
                                               "disk_temp_sessions_container", "disk_reclaim_files",
                                               "disk_reclaim_tail_segments")
_ORACLE_INSTANCE_TEMP = ("disk_tablespaces", "disk_files", "disk_temp_instance")

DISK_GROWTH_SQL_PROFILES: dict[str, DiskGrowthSqlProfile] = {
    "sqlserver_disk_2008r2": DiskGrowthSqlProfile(
        "sqlserver_disk_2008r2", ("disk_files", "disk_log_legacy"),
        tuple("disk_temp_usage_legacy" if name == "disk_temp_usage" else name for name in _SQLSERVER_LEGACY)),
    "sqlserver_disk_2012": DiskGrowthSqlProfile(
        "sqlserver_disk_2012", ("disk_files", "disk_log_legacy"),
        _SQLSERVER_LEGACY + ("disk_ag",)),
    "sqlserver_disk_2014_2019": DiskGrowthSqlProfile(
        "sqlserver_disk_2014_2019", _SQLSERVER_REQUIRED, _SQLSERVER_OPTIONAL),
    "sqlserver_disk_2016_2019": DiskGrowthSqlProfile(
        "sqlserver_disk_2016_2019", _SQLSERVER_REQUIRED, _SQLSERVER_OPTIONAL + ("disk_vlf",)),
    "sqlserver_disk_2022": DiskGrowthSqlProfile(
        "sqlserver_disk_2022", _SQLSERVER_REQUIRED, _SQLSERVER_OPTIONAL + ("disk_vlf",)),
    "mysql_disk_57": DiskGrowthSqlProfile(
        "mysql_disk_57", _MYSQL_REQUIRED,
        ("disk_binlog_config_legacy", "disk_tables", "disk_tablespaces", "disk_binlogs",
         "disk_replica", "disk_innodb", "disk_transactions", "disk_reclaim_tables_legacy", "disk_reclaim_shared_legacy")),
    "mysql_disk_80": DiskGrowthSqlProfile("mysql_disk_80", _MYSQL_REQUIRED, _MYSQL_OPTIONAL),
    "mysql_disk_84": DiskGrowthSqlProfile("mysql_disk_84", _MYSQL_REQUIRED, _MYSQL_OPTIONAL),
    "postgresql_disk_13": DiskGrowthSqlProfile(
        "postgresql_disk_13", _PG_REQUIRED, _PG_OPTIONAL + ("disk_slots",)),
    "postgresql_disk_14_16": DiskGrowthSqlProfile(
        "postgresql_disk_14_16", _PG_REQUIRED, _PG_OPTIONAL + ("disk_slots", "disk_wal_generation")),
    "postgresql_disk_17_18": DiskGrowthSqlProfile(
        "postgresql_disk_17_18", _PG_REQUIRED, _PG_OPTIONAL + ("disk_slots_17_plus", "disk_wal_generation")),
    "oracle_disk_11gr2": DiskGrowthSqlProfile("oracle_disk_11gr2", _ORACLE_REQUIRED, _ORACLE_LEGACY),
    "oracle_disk_12c_121": DiskGrowthSqlProfile("oracle_disk_12c_121", _ORACLE_REQUIRED, _ORACLE_CDB),
    "oracle_disk_12c_122": DiskGrowthSqlProfile("oracle_disk_12c_122", _ORACLE_INSTANCE_TEMP, _ORACLE_CDB),
    "oracle_disk_modern": DiskGrowthSqlProfile("oracle_disk_modern", _ORACLE_INSTANCE_TEMP, _ORACLE_CDB),
}

DISK_GROWTH_PARSER_CONTRACTS = frozenset({"disk_growth_normalized_v1"})


def profile_for_disk(adapter: Any) -> Any | None:
    profile = getattr(adapter, "disk_growth_profile", None)
    if profile is not None and profile.feature == "disk-growth":
        return profile
    return None


def sql_profile_for_disk(profile_id: str) -> DiskGrowthSqlProfile:
    try:
        return DISK_GROWTH_SQL_PROFILES[profile_id]
    except KeyError:
        raise ValueError("Resolved profile has no disk-growth SQL contract") from None


def scripts_for_disk(profile_id: str) -> tuple[str, ...]:
    return sql_profile_for_disk(profile_id).ordered_scripts


_MYSQL_SHARED_REPLICA_STATUS = {
    ("mysql_disk_57", "default"): "replication_status_legacy",
    ("mysql_disk_80", "pre_8022"): "replication_status_legacy",
    ("mysql_disk_80", "8022_plus"): "replication_status",
    ("mysql_disk_84", "default"): "replication_status",
}


def disk_supplemental_scripts(profile_id: str, variant: str | None) -> tuple[str, ...]:
    """Reuse the reviewed replica-status scripts without duplicating Registry SQL."""
    if profile_id.startswith("sqlserver_disk_"):
        return ("active_requests", "connections")
    if profile_id.startswith("postgresql_disk_"):
        return ("replication_receiver",)
    if profile_id.startswith("oracle_disk_"):
        return ("replication_metrics",)
    name = _MYSQL_SHARED_REPLICA_STATUS.get((profile_id, variant or "default"))
    return (name,) if name else ()


def validate_disk_binding(binding: Any) -> tuple[str, ...]:
    errors: list[str] = []
    sql_profile = DISK_GROWTH_SQL_PROFILES.get(binding.sql_profile_id)
    if sql_profile is None:
        errors.append(f"missing disk-growth SQL profile: {binding.sql_profile_id}")
    elif (binding.sql_profile_id != binding.profile_family
          or binding.parser_contract_id not in DISK_GROWTH_PARSER_CONTRACTS):
        errors.append(f"invalid disk-growth parser/profile reference: {binding.version_family}")
    if sql_profile is not None:
        if not sql_profile.required or set(sql_profile.required) & set(sql_profile.optional):
            errors.append(f"invalid disk-growth collector roles: {binding.sql_profile_id}")
        if not set(sql_profile.required) <= set(sql_profile.emergency) \
                or not set(sql_profile.emergency) <= set(sql_profile.required + sql_profile.optional):
            errors.append(f"invalid emergency disk-growth collector roles: {binding.sql_profile_id}")
    return tuple(errors)


def validate_disk_profiles(registry: Any, bindings: tuple[Any, ...]) -> tuple[str, ...]:
    errors: list[str] = []
    supported = [item for item in bindings
                 if item.feature == "disk-growth" and item.support_state.value == "SUPPORTED"]
    for binding in supported:
        sql_profile = DISK_GROWTH_SQL_PROFILES.get(binding.sql_profile_id)
        if sql_profile is None:
            errors.append(f"missing disk-growth SQL profile {binding.sql_profile_id}")
            continue
        required = set(sql_profile.required)
        shared = disk_supplemental_scripts(binding.sql_profile_id, binding.runtime_variant)
        optional = set(sql_profile.optional + shared)
        if required & optional:
            errors.append(f"overlapping required/optional disk-growth SQL: {binding.sql_profile_id}")
        for name, role in [(name, "required") for name in sql_profile.required] + [
                (name, "optional") for name in sql_profile.optional + shared]:
            try:
                script = registry.get(name, binding.db_type)
                registry.authorize(script, binding.db_type)
            except Exception:
                errors.append(f"unavailable reviewed disk-growth SQL {binding.db_type.value}/{name}")
                continue
            metadata = script.metadata
            shared_feature = "slow" if binding.sql_profile_id.startswith("sqlserver_disk_") else "replication"
            expected = (shared_feature, None) if name in shared else ("disk-growth", role)
            if (metadata.feature, metadata.profile_role) != expected:
                errors.append(f"disk-growth SQL metadata role mismatch: {binding.db_type.value}/{name}")
            if metadata.version_families and binding.version_family not in metadata.version_families:
                errors.append(f"disk-growth SQL version applicability mismatch: {binding.db_type.value}/{name}/{binding.version_family}")
            if metadata.runtime_variants and binding.runtime_variant not in metadata.runtime_variants:
                errors.append(f"disk-growth SQL variant applicability mismatch: {binding.db_type.value}/{name}/{binding.runtime_variant}")
            if metadata.risk != "READ_ONLY" or not metadata.reviewed or metadata.max_rows < 2:
                errors.append(f"unsafe or insufficiently bounded disk-growth SQL: {binding.db_type.value}/{name}")
    for binding in bindings:
        if binding.feature == "disk-growth" and binding.support_state.value == "SUPPORTED":
            errors.extend(validate_disk_binding(binding))
    return tuple(dict.fromkeys(errors))
