"""Evidence-based disk diagnosis; ordinary tests never connect to a database."""

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml
from test_oracle import ROOT
from test_oracle import fixture as oracle_fixture

from dba.cli import main
from dba.collectors import CollectorResult
from dba.core import DatabaseInstance, DatabaseType
from dba.credentials import Credential, CredentialProvider
from dba.disk_growth import (
    HISTORY_NOTE,
    build_disk_report,
    diagnose_disk_growth,
)
from dba.disk_growth_profiles import (
    disk_supplemental_scripts,
    sql_profile_for_disk,
    validate_disk_profiles,
)
from dba.disk_growth_reporter import render_console, render_markdown
from dba.incident import build_incident_summary
from dba.inventory import ValidationError
from dba.oracle import OracleAdapter
from dba.registry import SqlScriptRegistry
from dba.security import check_sql
from dba.sqlserver_disk_growth import sqlserver_file_growth
from dba.versioning import PROFILE_BINDINGS, PROFILE_RESOLVER, DetectedDatabaseVersion

FAMILY = {
    DatabaseType.SQLSERVER: "2022", DatabaseType.MYSQL: "8.4",
    DatabaseType.POSTGRESQL: "16", DatabaseType.ORACLE: "26ai",
}
RAW_VERSION = {
    DatabaseType.SQLSERVER: "16.0.1000.1", DatabaseType.MYSQL: "8.4.1",
    DatabaseType.POSTGRESQL: "16.1", DatabaseType.ORACLE: "23.0.0.0.0",
}


def resolved_disk_profile(db_type: DatabaseType, family: str | None = None,
                          raw: str | None = None, variant: str | None = None) -> Any:
    version_family = family or FAMILY[db_type]
    detected = DetectedDatabaseVersion(raw or RAW_VERSION[db_type], version_family, variant)
    return PROFILE_RESOLVER.resolve(db_type, version_family, detected, "disk-growth")


def report_with_default_profile(db_type: DatabaseType, collected: tuple[CollectorResult, ...],
                                version: str) -> Any:
    profile = resolved_disk_profile(db_type)
    contract = sql_profile_for_disk(profile.sql_profile_id or "")
    return build_disk_report(instance(db_type), collected, version,
                             required_collectors=contract.required,
                             optional_collectors=contract.optional,
                             profile_id=contract.profile_id)


def instance(db_type: DatabaseType) -> DatabaseInstance:
    return DatabaseInstance("demo", "Demo", db_type, "test.invalid", 1234, "monitor",
                            "test", environment="development")


@pytest.mark.parametrize("family", ["17", "18"])
def test_postgresql_new_version_slot_evidence_is_not_lost(family: str) -> None:
    profile = resolved_disk_profile(DatabaseType.POSTGRESQL, family, f"{family}.1")
    contract = sql_profile_for_disk(profile.sql_profile_id or "")
    report = build_disk_report(instance(DatabaseType.POSTGRESQL), (
        result("disk_database", {"size_bytes": 1}),
        result("disk_slots_17_plus", {"slot_name": "slot1", "slot_type": "logical",
                                      "active": False, "wal_status": "lost",
                                      "restart_lsn": None, "safe_wal_size": None}),
        result("disk_wal_settings", {"in_recovery": False, "max_slot_wal_keep_size": "-1"}),
    ), f"{family}.1", required_collectors=contract.required,
       optional_collectors=contract.optional, profile_id=contract.profile_id)
    wal = report.details["other"]["wal_retention"]
    assert wal["slots"][0]["wal_status"] == "lost"
    assert wal["slots"][0]["restart_lsn"] is None
    assert wal["slots_evidence"]["status"] == "AVAILABLE"
    assert "PG_SLOT_WAL_UNAVAILABLE" in {finding.title for finding in report.findings}


@pytest.mark.parametrize("status,alert", [("reserved", False), ("extended", False),
                                          ("unreserved", True), ("lost", True), (None, False)])
@pytest.mark.parametrize("slot_type", ["physical", "logical"])
def test_postgresql_wal_status_semantics(status: str | None, alert: bool, slot_type: str) -> None:
    report = report_with_default_profile(DatabaseType.POSTGRESQL, (
        result("disk_slots", {"slot_name": "test", "slot_type": slot_type, "active": True,
                              "wal_status": status, "safe_wal_size": None,
                              "restart_lsn": None, "retained_wal_estimate_bytes": None}),
        result("disk_wal_settings", {"in_recovery": True, "current_lsn": None,
                                     "max_slot_wal_keep_size": "-1"}),
    ), "16")
    wal = report.details["other"]["wal_retention"]
    assert wal["lsn_source"] == "pg_last_wal_receive_lsn"
    assert wal["slots"][0]["safe_wal_size"] is None
    assert ("PG_SLOT_WAL_UNAVAILABLE" in {x.title for x in report.findings}) is alert


def test_postgresql_wal_report_projects_the_same_slot_fields() -> None:
    from dba.postgresql_disk_growth_reporter import postgresql_disk_sections

    report = report_with_default_profile(DatabaseType.POSTGRESQL, (
        result("disk_slots", {"slot_name": "fixture", "slot_type": "physical", "active": True,
                              "restart_lsn": "0/123", "wal_status": "reserved", "safe_wal_size": 42}),
        result("disk_wal_settings", {"in_recovery": False, "current_lsn": "0/456"}),
    ), "16")
    sections = postgresql_disk_sections(report)
    wal = next(section for section in sections if section.section_id == "wal-retention")
    assert wal.tables
    assert "fixture" in str(wal.tables[0])
    assert "0/123" in str(wal.tables[0])


@pytest.mark.parametrize("status", ["reserved", "extended", "unreserved", "lost"])
@pytest.mark.parametrize("slot_type", ["physical", "logical"])
def test_wal_nonempty_report_contract(status: str, slot_type: str) -> None:
    from dba.postgresql_disk_growth_reporter import postgresql_disk_sections
    from dba.reporting.presenters import _finding_section

    slot = {"slot_name": "slot_fixture", "slot_type": slot_type, "active": True,
            "active_pid": 77, "restart_lsn": None, "confirmed_flush_lsn": None,
            "wal_status": status, "safe_wal_size": None, "retained_wal_estimate_bytes": None}
    report = report_with_default_profile(DatabaseType.POSTGRESQL, (
        result("disk_slots", slot), result("disk_wal_settings", {"in_recovery": False,
            "current_lsn": "0/ABC", "max_slot_wal_keep_size": "-1"}),
    ), "16")
    encoded = json.loads(json.dumps(report.details, default=str))
    assert encoded["other"]["wal_retention"]["slots"][0] == slot
    section = next(x for x in postgresql_disk_sections(report) if x.section_id == "wal-retention")
    table = section.tables[0]
    row = dict(zip(table.headers, table.rows[0], strict=True))
    assert row["槽名"] == slot["slot_name"] and row["类型"] == slot_type
    assert row["PID"] == "77" and row["WAL 状态"] == status
    assert all(row[key] == "—" for key in ("restart_lsn", "confirmed_flush_lsn"))
    assert "-1 表示无限制" in section.summary
    risk = status in {"lost", "unreserved"}
    assert ("PG_SLOT_WAL_UNAVAILABLE" in {x.title for x in report.findings}) is risk
    assert (_finding_section(report) is not None) is risk


def test_wal_truncated_report_does_not_claim_total_slot_count() -> None:
    from dba.postgresql_disk_growth_reporter import postgresql_disk_sections

    report = report_with_default_profile(DatabaseType.POSTGRESQL, (
        result("disk_slots", {"slot_name": "observed"}, truncated=True),
    ), "16")
    section = next(x for x in postgresql_disk_sections(report) if x.section_id == "wal-retention")
    assert "槽总数未知" in section.summary
    assert dict(section.fields)["槽采集状态"] == "采集截断"
    assert dict(section.fields)["已观察槽数"] == "1"


@pytest.mark.parametrize("collected", [(), ("failed",)])
def test_wal_unavailable_report_does_not_claim_empty(collected: tuple[str, ...]) -> None:
    from dba.postgresql_disk_growth_reporter import postgresql_disk_sections

    samples = (result("disk_slots", success=False),) if collected else ()
    report = report_with_default_profile(DatabaseType.POSTGRESQL, samples, "16")
    section = next(x for x in postgresql_disk_sections(report) if x.section_id == "wal-retention")
    assert dict(section.fields)["槽采集状态"] in {"未采集", "权限不足"}
    assert "共0条" not in section.summary
    assert dict(section.fields)["已观察槽数"] == "—"


@pytest.mark.parametrize("family,slot_name", [("14", "disk_slots"), ("15", "disk_slots"),
                                              ("17", "disk_slots_17_plus"), ("18", "disk_slots_17_plus")])
def test_postgresql_wal_profile_has_one_versioned_slot_source(family: str, slot_name: str) -> None:
    profile = resolved_disk_profile(DatabaseType.POSTGRESQL, family, f"{family}.1")
    names = sql_profile_for_disk(profile.sql_profile_id or "").ordered_scripts
    assert [name for name in names if name in {"disk_slots", "disk_slots_17_plus"}] == [slot_name]
    assert names.count("disk_wal_settings") == 1


@pytest.mark.parametrize("case,expected,count", [
    ("missing", "NOT_COLLECTED", None),
    ("empty", "EMPTY", 0),
    ("failed", "PERMISSION_DENIED", None),
    ("truncated", "TRUNCATED", 1),
])
def test_postgresql_wal_slot_evidence_state(case: str, expected: str, count: int | None) -> None:
    cases = {"empty": result("disk_slots"), "failed": result("disk_slots", success=False),
             "truncated": result("disk_slots", {"slot_name": "x"}, truncated=True)}
    collected = (cases[case],) if case in cases else ()
    report = report_with_default_profile(DatabaseType.POSTGRESQL, collected, "16")
    wal = report.details["other"]["wal_retention"]
    assert wal["slots_evidence"]["status"] == expected
    assert wal["slot_count_observed"] == count


def test_postgresql_wal_distances_are_not_summed_and_nulls_survive() -> None:
    slots = ({"slot_name": "physical", "slot_type": "physical", "active": True,
              "restart_lsn": "0/10", "confirmed_flush_lsn": None,
              "retained_wal_estimate_bytes": 100},
             {"slot_name": "logical", "slot_type": "logical", "active": True,
              "restart_lsn": None, "confirmed_flush_lsn": "0/20",
              "retained_wal_estimate_bytes": None})
    report = report_with_default_profile(DatabaseType.POSTGRESQL, (
        result("disk_slots", *slots), result("disk_wal_settings", {"in_recovery": False,
               "max_slot_wal_keep_size": "-1", "wal_keep_size": "128MB"}),
    ), "16")
    wal = report.details["other"]["wal_retention"]
    assert wal["lsn_source"] == "pg_current_wal_lsn"
    assert wal["slots"] == list(slots)
    assert "total_retained_wal_bytes" not in wal
    assert wal["max_slot_wal_keep_size"] == "-1"


@pytest.mark.parametrize("error,status", [("QueryDenied", "PERMISSION_DENIED"),
                                           ("QueryTimeout", "TIMEOUT"),
                                           ("QueryFailed", "FAILED")])
def test_postgresql_wal_failed_evidence_is_classified(error: str, status: str) -> None:
    now = datetime.now(timezone.utc)
    sample = CollectorResult("demo", "disk_slots", now, now, 1.0, (), 0, False,
                             False, error, None)
    report = report_with_default_profile(DatabaseType.POSTGRESQL, (sample,), "16")
    wal = report.details["other"]["wal_retention"]
    assert wal["slots_evidence"]["status"] == status
    assert wal["slot_count_observed"] is None


def result(name: str, *rows: dict[str, Any], success: bool = True,
           truncated: bool = False) -> CollectorResult:
    now = datetime.now(timezone.utc)
    return CollectorResult("demo", name, now, now, 1.0, rows, len(rows), truncated,
                           success, None if success else "QueryDenied", None)


@pytest.mark.parametrize(("db_type", "oracle_p1"), [
    *(pytest.param(kind, "nonempty", id=kind.value) for kind in FAMILY),
    pytest.param(DatabaseType.ORACLE, "empty", id="oracle-p1-empty"),
    pytest.param(DatabaseType.ORACLE, "failed", id="oracle-p1-failed"),
])
def test_registry_dispatch_uses_reviewed_scripts(db_type: DatabaseType, oracle_p1: str) -> None:
    registry = SqlScriptRegistry(ROOT / "sql")
    seen: list[str] = []
    oracle_file = {"file_id": 1, "relative_fno": 1, "file_name": "app.dbf", "tablespace_name": "APP",
                   "size_bytes": 819200, "visible_file_count": 1}
    oracle_scope = {"database_name": "DB", "con_id": 3, "con_name": "P"}
    oracle_data = {
        "disk_files": oracle_file, "disk_scope": {"con_id": 3, "con_name": "P"}, "disk_redo": {"db_name": "DB"},
        "disk_reclaim_files": {
            **oracle_file, **oracle_scope, "online_status": "ONLINE", "tablespace_status": "ONLINE",
            "contents": "PERMANENT", "file_blocks": 100, "user_blocks": 98, "block_size": 8192,
            "hwm_end_block": 80, "free_blocks": 20, "invalid_extents": 0, "highest_free_end": 100,
            "tail_start_block": 80, "min_extlen": 8192,
        },
        "disk_reclaim_tail_segments": {
            **oracle_file, **oracle_scope, "owner": "APP", "segment_name": "EVENTS", "segment_type": "TABLE",
            "partition_name": None, "block_id": 78, "blocks": 2, "extent_bytes": 16384,
            "end_block_exclusive": 80, "segment_count": 1, "segment_rank": 1,
        },
    }

    class Adapter:
        def __init__(self) -> None:
            self.instance = instance(db_type)
            self.registry = registry
            self.disk_growth_profile = resolved_disk_profile(db_type)
            self.reconnect_count = 0

        def get_server_version(self) -> str:
            return "test"

        def connect(self) -> None:
            self.reconnect_count += 1

        def execute_readonly(self, script: Any) -> CollectorResult:
            registry.authorize(script, db_type)
            seen.append(script.metadata.name)
            name = script.metadata.name
            if db_type == DatabaseType.ORACLE:
                if name == "disk_reclaim_files" and oracle_p1 != "nonempty":
                    return result(name, success=oracle_p1 == "empty")
                return result(name, oracle_data[name]) if name in oracle_data else result(name)
            data = {
                "disk_database": {"size_bytes": 1}, "disk_files": {"size_bytes": 1},
                "disk_log": {"log_size_bytes": 1, "log_used_bytes": 0, "log_used_percent": 0,
                             "log_reuse_wait_desc": "NOTHING"},
            }
            return result(name, data[name]) if name in data else result(name)

    adapter = Adapter()
    report = diagnose_disk_growth(adapter)  # type: ignore[arg-type]
    profile = resolved_disk_profile(db_type)
    supplemental = disk_supplemental_scripts(profile.sql_profile_id, profile.runtime_variant)
    if db_type == DatabaseType.SQLSERVER:
        assert set(supplemental) <= set(report.details["not_applicable"])
        supplemental = ()
    expected = list(sql_profile_for_disk(profile.sql_profile_id).ordered_scripts + supplemental)
    if db_type == DatabaseType.ORACLE:
        reclaim = report.details["space_reclaim"]
        if oracle_p1 == "nonempty":
            assert reclaim["files"]["status"] == "AVAILABLE"
            assert reclaim["tail_segments"]["status"] == "AVAILABLE"
            assert reclaim["tail_segments"]["rows"][0]["end_offset_bytes"] == 80 * 8192
        else:
            expected.remove("disk_reclaim_tail_segments")
            assert reclaim["files"]["status"] == ("EMPTY" if oracle_p1 == "empty" else "FAILED")
            assert reclaim["tail_segments"]["status"] == "NOT_EXECUTED"
            assert reclaim["tail_segments"]["dependency_source"] == "disk_reclaim_files"
            assert reclaim["tail_segments"]["dependency_status"] == reclaim["files"]["status"]
        assert adapter.reconnect_count == (1 if oracle_p1 == "failed" else 0)
    assert seen == expected
    assert report.scenario == "disk-growth"
    assert not report.details["incomplete"]
    assert report.details["history_note"] == HISTORY_NOTE


def test_disk_growth_profiles_bind_fixed_sql_and_parser_roles() -> None:
    registry = SqlScriptRegistry(ROOT / "sql")
    assert validate_disk_profiles(registry, PROFILE_BINDINGS) == ()
    assert PROFILE_RESOLVER.validate() == ()
    for binding in PROFILE_BINDINGS:
        if binding.feature != "disk-growth" or binding.support_state.value != "SUPPORTED":
            continue
        contract = sql_profile_for_disk(binding.sql_profile_id)
        assert contract.required
        assert not set(contract.required) & set(contract.optional)
        assert binding.parser_contract_id == "disk_growth_normalized_v1"


@pytest.mark.parametrize(("db_type", "family", "raw", "variant", "expected"), [
    (DatabaseType.SQLSERVER, "2008r2", "10.50.6000.34", None, "disk_log_legacy"),
    (DatabaseType.SQLSERVER, "2022", "16.0.4305.5", None, "disk_log"),
    (DatabaseType.MYSQL, "5.7", "5.7.44", None, "disk_binlog_config_legacy"),
    (DatabaseType.MYSQL, "8.0", "8.0.21", "pre_8022", "disk_binlog_config"),
    (DatabaseType.MYSQL, "8.0", "8.0.22", "8022_plus", "disk_binlog_config"),
    (DatabaseType.POSTGRESQL, "16", "16.3", None, "disk_slots"),
    (DatabaseType.POSTGRESQL, "17", "17.1", None, "disk_slots_17_plus"),
    (DatabaseType.ORACLE, "11gr2", "11.2.0.4", None, "disk_tablespaces"),
    (DatabaseType.ORACLE, "12c", "12.1.0.2", "12_1", "disk_tablespaces"),
])
def test_version_families_select_disk_sql_profile(db_type: DatabaseType, family: str,
                                                  raw: str, variant: str | None,
                                                  expected: str) -> None:
    profile = resolved_disk_profile(db_type, family, raw, variant)
    assert profile.version_status.value == "VERIFIED"
    assert expected in sql_profile_for_disk(profile.sql_profile_id or "").ordered_scripts


def test_disk_growth_mismatch_and_unknown_fail_closed() -> None:
    mismatch = PROFILE_RESOLVER.resolve(
        DatabaseType.MYSQL, "8.0", DetectedDatabaseVersion("8.4.1", "8.4"), "disk-growth")
    assert mismatch.version_status.value == "MISMATCH"
    assert mismatch.sql_profile_id is None
    detected_only = PROFILE_RESOLVER.resolve(
        DatabaseType.POSTGRESQL, None, DetectedDatabaseVersion("16.3", "16"), "disk-growth")
    assert detected_only.version_status.value == "AUTO_DETECTED"
    assert detected_only.sql_profile_id == "postgresql_disk_14_16"


def test_sqlserver_log_reuse_and_transaction() -> None:
    rows = (result("disk_files", {"file_name": "data", "file_type": "ROWS",
                                        "size_bytes": 100, "used_bytes": 90, "max_size": 0}),
            result("disk_log", {"log_used_percent": 91,
                                "log_reuse_wait_desc": "ACTIVE_TRANSACTION"}),
            result("transactions", {"transaction_id": 7, "transaction_age_seconds": 4000}))
    report = report_with_default_profile(DatabaseType.SQLSERVER, rows, "16")
    assert {item.title for item in report.findings} >= {
        "SQLSERVER_LOG_HIGH_USAGE", "SQLSERVER_LOG_REUSE_BLOCKED",
        "SQLSERVER_OLD_ACTIVE_TRANSACTION", "SQLSERVER_DATAFILE_NEAR_LIMIT"}
    assert report.details["next_diagnostic_step"] == "transaction-log"
    assert all(item.evidence["source"] for item in report.findings)


def test_sqlserver_growth_limits_distinguish_percent_fixed_and_unlimited() -> None:
    percent = sqlserver_file_growth({"growth": 10, "is_percent_growth": True, "max_size": -1})
    assert percent == {"growth_mode": "PERCENT", "growth_increment": 10.0,
                       "growth_increment_unit": "percent", "max_size_state": "UNLIMITED",
                       "max_size_bytes": None}
    fixed = sqlserver_file_growth({"growth": 128, "is_percent_growth": False, "max_size": 1024})
    assert fixed["growth_mode"] == "FIXED_PAGES"
    assert fixed["growth_increment"] == 128 * 8192
    assert fixed["max_size_bytes"] == 1024 * 8192


def test_postgresql_slot_archiver_and_unknown_wal_size() -> None:
    rows = (result("disk_slots", {"slot_name": "etl", "slot_type": "logical",
                                        "active": False, "retained_wal_estimate_bytes": 4096}),
            result("disk_archiver", {"failed_count": 3, "last_failed_time": "2026-01-02",
                                           "last_archived_time": "2026-01-01"}),
            result("disk_database", {"size_bytes": 9000, "temp_bytes": 100,
                                           "temp_files": 1, "stats_reset": "2026-01-01"}))
    report = report_with_default_profile(DatabaseType.POSTGRESQL, rows, "16")
    assert {item.title for item in report.findings} == {"PG_WAL_RETENTION_SLOT", "PG_ARCHIVE_FAILURE"}
    assert report.details["other"]["wal_filesystem"].startswith("pg_wal filesystem size unavailable")
    assert report.details["next_diagnostic_step"] == "wal-growth"
    assert "PG_TEMP_GROWTH" not in {item.title for item in report.findings}


def test_mysql_binlog_total_requires_complete_file_listing() -> None:
    large = 11 * 1024**3
    rows = (result("disk_binlogs", {"log_name": "bin.1", "file_size": large}),
            result("disk_schemas", {"schema_name": "app", "data_bytes": 50,
                                    "index_bytes": 10}))
    report = report_with_default_profile(DatabaseType.MYSQL, rows, "8.0")
    assert report.details["log"]["binlog_total_bytes"] == large
    assert report.details["next_diagnostic_step"] == "mysql-binlog"
    assert any(item.title == "BINLOG_TOTAL_SIZE_HIGH" for item in report.findings)
    truncated = report_with_default_profile(DatabaseType.MYSQL, (
        result("disk_schemas", {"schema_name": "app", "data_bytes": 50, "index_bytes": 10}),
        result("disk_binlog_config", {"binary_log_enabled": True}),
        result("disk_binlogs", {"file_size": large}, truncated=True),
    ), "8.0")
    assert "binlog_total_bytes" not in truncated.details["log"]
    assert not truncated.details["incomplete"]
    assert truncated.details["data_visibility"] == "PARTIAL"


def test_oracle_fra_tablespace_and_report_redaction() -> None:
    rows = (result("disk_fra", {"space_limit": 100, "space_used": 90,
                                     "space_reclaimable": 5, "secret": 'DBA-Test-Secret-987654'}),
            result("disk_tablespaces", {"tablespace_name": "APP", "contents": "PERMANENT",
                                             "used_percent": 91}))
    report = report_with_default_profile(DatabaseType.ORACLE, rows, "23")
    assert {item.title for item in report.findings} == {
        "ORACLE_FRA_HIGH_USAGE", "ORACLE_TABLESPACE_HIGH_USAGE"}
    assert report.details["next_diagnostic_step"] == "fra-archive"
    assert "hidden" not in json.dumps(report.details)
    assert "hidden" not in render_console(report)
    assert "hidden" not in render_markdown(report)


def test_oracle_archive_volume_and_sqlserver_tempdb_findings() -> None:
    oracle = report_with_default_profile(DatabaseType.ORACLE,
        (result("disk_archive_volume", {"archived_bytes_24h": 11 * 1024**3,
                                          "redo_switches_24h": 60}),), "23")
    assert not oracle.findings
    assert oracle.details["other"]["archive_24h"]["archived_bytes_24h"] == 11 * 1024**3
    sqlserver = report_with_default_profile(DatabaseType.SQLSERVER,
        (result("disk_temp_usage", {"file_id": 1, "total_pages": 100,
                                      "free_pages": 10}),), "16")
    temp = next(item for item in sqlserver.findings
                if item.title == "SQLSERVER_TEMPDB_HIGH_USAGE")
    assert temp.evidence["used_percent"] == 90


def test_missing_source_stops_after_failure() -> None:
    registry = SqlScriptRegistry(ROOT / "sql")
    calls: list[str] = []
    db_type = DatabaseType.POSTGRESQL

    def execute(script: Any) -> CollectorResult:
        calls.append(script.metadata.name)
        return result(script.metadata.name, success=len(calls) != 1)

    adapter = SimpleNamespace(instance=instance(db_type), registry=registry,
                              disk_growth_profile=resolved_disk_profile(db_type),
                              get_server_version=lambda: "16", execute_readonly=execute)
    report = diagnose_disk_growth(adapter)  # type: ignore[arg-type]
    assert len(calls) == 1
    assert report.details["incomplete"]
    assert calls[-1] in report.details["unavailable"]
    assert len(report.details["unavailable"]) >= 1
    assert not report.findings


def test_optional_collector_failure_keeps_core_diagnosis_complete() -> None:
    rows = (result("disk_database", {"database_name": "db", "size_bytes": 100}),
            result("disk_slots", success=False))
    report = report_with_default_profile(DatabaseType.POSTGRESQL, rows, "16")
    assert not report.details["incomplete"]
    assert report.details["data_visibility"] == "PARTIAL"
    assert "disk_slots" in report.details["optional_unavailable"]


def test_mysql_binary_logging_disabled_is_not_applicable() -> None:
    contract = sql_profile_for_disk(resolved_disk_profile(DatabaseType.MYSQL).sql_profile_id or "")
    rows = {"disk_binlog_config": {"binary_log_enabled": False},
            "disk_schemas": {"schema_name": "app", "data_bytes": 100, "index_bytes": 0}}
    observed = tuple(result(name, rows.get(name, {}))
                     for name in contract.required + tuple(n for n in contract.optional if n != "disk_binlogs"))
    report = report_with_default_profile(DatabaseType.MYSQL, observed, "8.4")
    assert not report.details["incomplete"]
    assert report.details["not_applicable"] == ["disk_binlogs"]


def test_mysql57_binary_logging_disabled_is_not_applicable() -> None:
    contract = sql_profile_for_disk("mysql_disk_57")
    observed = (result("disk_schemas", {"schema_name": "app", "data_bytes": 100, "index_bytes": 0}),
                result("disk_binlog_config_legacy", {"binary_log_enabled": False}))
    report = build_disk_report(instance(DatabaseType.MYSQL), observed, "5.7.44",
                               required_collectors=contract.required,
                               optional_collectors=contract.optional,
                               profile_id="mysql_disk_57")
    assert not report.details["incomplete"]
    assert report.details["not_applicable"] == ["disk_binlogs"]
    assert report.details["data_visibility"] == "PARTIAL"
    assert report.details["log"]["binlog_status"] == "NOT_CONFIGURED"


def test_mysql_binlog_configuration_failure_does_not_invalidate_schema_totals() -> None:
    contract = sql_profile_for_disk("mysql_disk_84")
    observed = (result("disk_schemas", {"schema_name": "app", "data_bytes": 100, "index_bytes": 0}),
                result("disk_binlog_config", {}, success=False))
    report = build_disk_report(instance(DatabaseType.MYSQL), observed, "8.4.11",
                               required_collectors=contract.required,
                               optional_collectors=contract.optional,
                               profile_id="mysql_disk_84")
    assert not report.details["incomplete"]
    assert "disk_binlog_config" in report.details["optional_unavailable"]
    assert report.details["data_visibility"] == "PARTIAL"


def test_postgresql_no_slots_and_archive_off_are_normal_states() -> None:
    rows = (result("disk_database", {"size_bytes": 100}), result("disk_slots"),
            result("disk_archiver", {"archive_mode": "off", "failed_count": 0}),
            result("disk_replicas"))
    report = report_with_default_profile(DatabaseType.POSTGRESQL, rows, "16")
    assert report.details["other"]["slot_status"] == "NOT_CONFIGURED"
    assert report.details["other"]["archive_status"] == "NOT_CONFIGURED"
    assert not report.details["incomplete"]


def _oracle_core_and_optional(*, optional_transactions: CollectorResult | None = None,
                              high_usage: bool = False) -> tuple[CollectorResult, ...]:
    contract = sql_profile_for_disk("oracle_disk_modern")
    required: list[CollectorResult] = [
        result("disk_tablespaces", {"tablespace_name": "APP", "contents": "PERMANENT",
                                     "used_percent": 91 if high_usage else 50, "used_bytes": 50,
                                     "allocated_bytes": 100, "effective_limit_bytes": 100}),
        result("disk_files", {"file_name": "app01.dbf", "size_bytes": 1000}),
        result("disk_temp_instance", {"tablespace_name": "TEMP", "size_bytes": 100, "free_bytes": 80}),
    ]
    optional = [result(name, success=False) for name in contract.optional]
    if optional_transactions is not None:
        optional = [item for item in optional if item.collector_name != "disk_transactions_container"]
        optional.append(optional_transactions)
    return tuple(required + optional)


def test_oracle_optional_denials_leave_overall_health_unknown() -> None:
    report = report_with_default_profile(DatabaseType.ORACLE,
                                         _oracle_core_and_optional(), "23.26.3.0.0")
    summary = build_incident_summary(report)
    assert report.details["required_evidence_complete"] is True
    assert report.details["optional_evidence_status"] == "PARTIAL"
    assert report.details["data_visibility"] == "PARTIAL"
    assert summary.data_completeness == "PARTIAL"
    assert summary.required_evidence_status == "COMPLETE"
    assert summary.optional_evidence_status == "PARTIAL"
    assert summary.status == "UNKNOWN"
    assert summary.severity == "INFO"
    assert summary.primary_problem == "NONE"
    assert summary.observed_now == "UNKNOWN"
    assert not summary.missing_evidence
    assert "disk_fra" in summary.unavailable_optional_evidence
    assert "未生成自动或破坏性处置操作。" in render_console_summary(summary)
    assert "未生成会话终止参考命令。" not in render_console_summary(summary)
    assert report.details["other"]["active_transaction_count"] is None


def render_console_summary(summary: Any) -> str:
    from dba.presentation import render_incident_summary

    return render_incident_summary(summary)


def test_oracle_zero_transaction_rows_are_valid_evidence() -> None:
    report = report_with_default_profile(DatabaseType.ORACLE,
        _oracle_core_and_optional(optional_transactions=result("disk_transactions_container")), "23.26.3.0.0")
    summary = build_incident_summary(report)
    assert report.details["other"]["transactions"] == []
    assert report.details["other"]["active_transaction_count"] == 0
    assert "disk_transactions_container" not in report.details["optional_unavailable"]
    assert "disk_transactions_container" not in summary.missing_evidence
    assert "Active transaction count: 0" in render_console(report)
    assert summary.status == "UNKNOWN" and summary.data_completeness == "PARTIAL"


def test_oracle_optional_failure_reconnects_for_later_transaction_evidence() -> None:
    registry = SqlScriptRegistry(ROOT / "sql")

    class FakeOracleAdapter(OracleAdapter):
        def __init__(self) -> None:
            self.instance = instance(DatabaseType.ORACLE)
            self.registry = registry
            self.disk_growth_profile = resolved_disk_profile(DatabaseType.ORACLE)
            self.reconnects = 0
            self.seen: list[str] = []

        def connect(self) -> None:
            self.reconnects += 1

        def disconnect(self) -> None:
            return None

        def get_server_version(self) -> str:
            return "23.26.3.0.0"

        def health_check(self) -> bool:
            return True

        def execute_readonly(self, script: Any) -> CollectorResult:
            name = script.metadata.name
            self.seen.append(name)
            if name == "disk_tablespaces":
                return result(name, {"tablespace_name": "APP", "contents": "PERMANENT",
                                     "used_percent": 50})
            if name == "disk_files":
                return result(name, {"file_name": "app01.dbf", "size_bytes": 1000})
            if name == "disk_temp_instance":
                return result(name, {"tablespace_name": "TEMP", "size_bytes": 100,
                                     "free_bytes": 80})
            if name == "disk_fra":
                return result(name, success=False)
            return result(name)

    adapter = FakeOracleAdapter()
    report = diagnose_disk_growth(adapter)
    summary = build_incident_summary(report)

    assert adapter.reconnects == 1
    assert adapter.seen.index("disk_transactions_container") > adapter.seen.index("disk_fra")
    assert report.details["other"]["active_transaction_count"] == 0
    assert "disk_transactions_container" not in report.details["optional_unavailable"]
    assert "disk_transactions_container" not in summary.missing_evidence
    assert summary.status == "UNKNOWN"


def test_oracle_one_transaction_row_is_reported_as_available_evidence() -> None:
    tx = result("disk_transactions_container", {"xid": "1.2.3", "transaction_age_seconds": 4000,
                                       "used_ublk": 4, "used_urec": 2})
    report = report_with_default_profile(DatabaseType.ORACLE,
                                         _oracle_core_and_optional(optional_transactions=tx), "23.26.3.0.0")
    assert report.details["other"]["active_transaction_count"] == 1
    assert report.details["other"]["transactions"][0]["xid"] == "1.2.3"
    assert "disk_transactions_container" not in report.details["optional_unavailable"]


def test_oracle_transaction_query_failure_is_optional_unavailability() -> None:
    tx = result("disk_transactions_container", success=False)
    report = report_with_default_profile(DatabaseType.ORACLE,
                                         _oracle_core_and_optional(optional_transactions=tx), "23.26.3.0.0")
    assert report.details["other"]["active_transaction_count"] is None
    assert "disk_transactions_container" in report.details["optional_unavailable"]
    summary = build_incident_summary(report)
    assert "disk_transactions_container" not in summary.missing_evidence
    assert "disk_transactions_container" in summary.unavailable_optional_evidence


def test_oracle_real_storage_risk_still_degrades_with_optional_evidence_missing() -> None:
    report = report_with_default_profile(DatabaseType.ORACLE,
                                         _oracle_core_and_optional(high_usage=True), "23.26.3.0.0")
    summary = build_incident_summary(report)
    assert summary.required_evidence_status == "COMPLETE"
    assert summary.data_completeness == "PARTIAL"
    assert summary.status == "DEGRADED"
    assert summary.severity == "WARNING"
    assert summary.primary_problem == "ORACLE_TABLESPACE_HIGH_USAGE"


def test_oracle_required_failure_is_unknown_not_healthy() -> None:
    report = report_with_default_profile(DatabaseType.ORACLE, (
        result("disk_tablespaces", {"tablespace_name": "APP", "used_percent": 50}),
        result("disk_files", success=True), result("disk_temp_instance", success=False),
    ), "23.26.3.0.0")
    summary = build_incident_summary(report)
    assert report.details["required_evidence_complete"] is False
    assert summary.data_completeness == "INCOMPLETE"
    assert summary.required_evidence_status == "INCOMPLETE"
    assert summary.status == "UNKNOWN"
    assert "disk_temp_instance" in summary.missing_evidence


def test_oracle_fra_empty_result_is_not_configured_not_missing() -> None:
    rows = list(_oracle_core_and_optional())
    rows = [item for item in rows if item.collector_name != "disk_fra"]
    rows.append(result("disk_fra"))
    rows = [item for item in rows if item.collector_name != "disk_scope"]
    rows.append(result("disk_scope", {"cdb": "YES", "con_id": 1}))
    report = report_with_default_profile(DatabaseType.ORACLE, tuple(rows), "23.26.3.0.0")
    assert report.details["other"]["fra_status"] == "NOT_CONFIGURED"
    assert "disk_fra" in report.details["not_applicable"]
    assert "disk_fra" not in report.details["optional_unavailable"]


def test_binary_log_allowlist_is_exact() -> None:
    check_sql("SHOW BINARY LOGS")
    for unsafe in ("SHOW BINARY LOGS; DELETE FROM x", "SHOW BINLOG EVENTS",
                   "SHOW BINARY LOGS -- suffix"):
        with pytest.raises(ValidationError):
            check_sql(unsafe)
    check_sql("DBCC SQLPERF(LOGSPACE)")
    with pytest.raises(ValidationError):
        check_sql("DBCC SQLPERF(LOGSPACE); DBCC CHECKDB")


def test_cli_oracle_disk_growth(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    oracle_instance, _, _, driver = oracle_fixture()
    driver.connection.data["preflight_object_grants"].extend(
        {"owner": "SYS", "table_name": name, "privilege": "SELECT", "grantable": "NO"}
        for name in ("DBA_TABLESPACE_USAGE_METRICS", "DBA_TABLESPACES",
                     "DBA_DATA_FILES", "DBA_TEMP_FREE_SPACE")
    )
    registry = SqlScriptRegistry(ROOT / "sql")
    profile = resolved_disk_profile(DatabaseType.ORACLE, "19c", "19.0.0.0.0")
    names = sql_profile_for_disk(profile.sql_profile_id or "").ordered_scripts
    names += disk_supplemental_scripts(profile.sql_profile_id, profile.runtime_variant)
    driver.connection.sql_names.update({registry.get(name, DatabaseType.ORACLE).text: name for name in names})

    class Provider(CredentialProvider):
        def get_credential(self, alias: str) -> Credential:
            return Credential("MONITOR", "TOPSECRET")

    inventory = tmp_path / "inventory.yaml"
    inventory.write_text(yaml.safe_dump({"databases": [
        {**vars(oracle_instance), "db_type": "oracle", "version_family": "19c"}]}), encoding="utf-8")
    report_path = tmp_path / "disk.html"
    args = ["--inventory", str(inventory), "--sql-root", str(ROOT / "sql"),
            "diagnose", oracle_instance.id, "disk-growth", "--format", "json",
            "--report", str(report_path)]
    assert main(args, provider=Provider(), driver=driver) == 0
    output = json.loads(capsys.readouterr().out)
    assert json.loads(report_path.with_suffix(".json").read_bytes().decode("utf-8")) == output
    assert output["report"]["scenario"] == "disk-growth"
    assert 'id="oracle-disk-overview"' in report_path.read_text(encoding="utf-8")
    assert "TOPSECRET" not in report_path.read_text(encoding="utf-8")
