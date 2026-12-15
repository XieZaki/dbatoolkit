"""Focused storage evidence tests for PostgreSQL, with no live connections."""

import json
from datetime import datetime, timedelta, timezone
from html import unescape
from pathlib import Path
from typing import Any

import pytest
import yaml
from test_disk_growth import resolved_disk_profile, result
from test_postgresql import INSTANCE, ROOT, FakeConnection, FakeCursor, FakeDriver
from test_sqlserver import MemoryCredentialProvider

from dba.cli import main
from dba.collectors import CollectorResult
from dba.core import DatabaseType
from dba.disk_growth import build_disk_report
from dba.disk_growth_profiles import sql_profile_for_disk
from dba.incident import build_incident_summary
from dba.registry import bind_sql_text_limit
from dba.versioning import ProfileResolutionError

MIB = 1024**2


def build_pg(*samples: CollectorResult, family: str = "16") -> Any:
    resolved = resolved_disk_profile(DatabaseType.POSTGRESQL, family, f"{family}.1")
    contract = sql_profile_for_disk(resolved.sql_profile_id)
    return build_disk_report(
        INSTANCE, (result("disk_database", {"database_name": "demo", "size_bytes": 1}), *samples), f"{family}.1",
        required_collectors=contract.required, optional_collectors=contract.optional, profile_id=contract.profile_id,
    )


@pytest.mark.parametrize(("family", "generation", "slots"), [
    ("13", False, "disk_slots"), ("14", True, "disk_slots"), ("16", True, "disk_slots"),
    ("17", True, "disk_slots_17_plus"), ("18", True, "disk_slots_17_plus"),
])
def test_pg_disk_wal_generation_and_slot_sources_follow_server_version(family: str, generation: bool, slots: str) -> None:
    if family == "13":
        with pytest.raises(ProfileResolutionError):
            resolved_disk_profile(DatabaseType.POSTGRESQL, family, f"{family}.1")
        # Retain the historic contract check without making it a live route.
        contract = sql_profile_for_disk("postgresql_disk_13")
    else:
        resolved = resolved_disk_profile(DatabaseType.POSTGRESQL, family, f"{family}.1")
        contract = sql_profile_for_disk(resolved.sql_profile_id)
    names = contract.ordered_scripts
    assert ("disk_wal_generation" in names) is generation
    assert [name for name in names if name.startswith("disk_slots")] == [slots]
    assert {"disk_wal_files", "disk_temp_files"} <= set(names)
    report = build_disk_report(
        INSTANCE, (result("disk_database", {"database_name": "demo", "size_bytes": 1}),), f"{family}.1",
        required_collectors=contract.required, optional_collectors=contract.optional, profile_id=contract.profile_id,
    )
    assert report.details["other"]["wal_generation"]["evidence"]["status"] == (
        "NOT_COLLECTED" if generation else "UNSUPPORTED")


def test_pg_disk_file_size_scope_partial_and_denied() -> None:
    report = build_pg(result("disk_wal_files", {"size_bytes": 16 * MIB}, truncated=True),
                      result("disk_temp_files", success=False))
    other = report.details["other"]
    assert other["wal_current"]["size_bytes"] is None
    assert other["wal_current"]["file_count"] is None
    assert other["wal_current"]["files_observed"] == 1
    assert other["wal_current"]["size_lower_bound_bytes"] == 16 * MIB
    assert other["temp_current"]["size_bytes"] is None
    assert other["temp_current"]["evidence"]["status"] == "PERMISSION_DENIED"
    assert not report.details["incomplete"]
    assert build_pg(result("disk_temp_files")).details["other"]["temp_current"]["size_bytes"] == 0


def test_pg_disk_archive_uses_timestamps_and_explicit_mode() -> None:
    data = {"last_failed_time": "2026-12-06T08:30:00+02:00", "last_archived_time": "2026-12-06T07:00:00+00:00",
            "failed_count": 1, "archive_mode": "on"}
    report = build_pg(result("disk_archiver", data))
    assert not report.findings
    matched = {**data, "last_failed_time": "2026-12-06T09:30:00+02:00"}
    assert build_pg(result("disk_archiver", matched)).findings[0].title == "PG_ARCHIVE_FAILURE"
    assert not build_pg(result("disk_archiver", {**matched, "archive_mode": "off"})).findings


def test_pg_disk_17_slot_invalidation_is_separate_from_wal_distance() -> None:
    report = build_pg(
        result("disk_wal_files", {"size_bytes": 70}),
        result("disk_slots_17_plus",
               {"slot_name": "logical", "slot_type": "logical", "active": False,
                "invalidation_reason": "rows_removed", "retained_wal_estimate_bytes": 1000},
               {"slot_name": "standby-slot", "slot_type": "logical", "active": False, "synced": True,
                "retained_wal_estimate_bytes": 700}), family="17")
    other = report.details["other"]
    assert other["wal_current"]["size_bytes"] == 70
    assert [item.title for item in report.findings] == ["PG_SLOT_WAL_UNAVAILABLE"]
    assert other["wal_retention"]["slot_count"] == 2


class TransactionClockCursor(FakeCursor):
    def execute(self, sql: str, params: Any = None) -> None:
        if self.connection.scripts[sql] == "disk_transactions":
            sampled = datetime.now(timezone.utc)
            for transaction in self.connection.results["disk_transactions"]:
                transaction["transaction_sampled_at"] = sampled.isoformat()
                transaction["xact_start"] = (sampled - timedelta(seconds=transaction["transaction_age_seconds"])).isoformat()
        super().execute(sql, params)


class TransactionClockConnection(FakeConnection):
    def cursor(self) -> FakeCursor:
        cursor = TransactionClockCursor(self)
        self.cursors.append(cursor)
        return cursor


def example_driver() -> FakeDriver:
    driver = FakeDriver()
    driver.connection = TransactionClockConnection(driver.connection.scripts)
    sampled = datetime.now(timezone.utc).replace(microsecond=0)
    started = sampled - timedelta(seconds=4600)
    driver.connection.results.update({
        "disk_database": [{"database_name": INSTANCE.database, "size_bytes": 180 * MIB, "temp_bytes": 17 * MIB,
                           "temp_files": 11, "stats_reset": "2026-12-01T04:30:00+00:00"}],
        "disk_wal_files": [{"size_bytes": 16 * MIB}, {"size_bytes": 16 * MIB}, {"size_bytes": 16 * MIB}],
        "disk_wal_generation": [{"wal_bytes": "150994944", "wal_records": 2500, "wal_fpi": 120,
                                 "stats_reset": "2026-12-01T04:30:00+00:00"}],
        "disk_wal_settings": [{"in_recovery": False, "current_lsn": "1/06000000", "max_slot_wal_keep_size": "256MB",
                                "wal_keep_size": "32MB", "max_wal_size": "1GB"}],
        "disk_slots": [
            {"slot_name": "physical_demo", "slot_type": "physical", "active": True, "restart_lsn": "1/05000000",
             "confirmed_flush_lsn": None, "wal_status": "reserved", "safe_wal_size": 24 * MIB,
             "retained_wal_estimate_bytes": str(16 * MIB), "database": None, "plugin": None},
            {"slot_name": "logical_demo", "slot_type": "logical", "active": False, "restart_lsn": "1/04000000",
             "confirmed_flush_lsn": "1/04500000", "wal_status": "extended", "safe_wal_size": 8 * MIB,
             "retained_wal_estimate_bytes": str(32 * MIB), "database": INSTANCE.database, "plugin": "pgoutput"},
        ],
        "disk_archiver": [{"last_failed_wal": "000000010000000100000005", "last_failed_time": "2026-12-06T07:20:00+00:00",
                           "last_archived_time": "2026-12-06T07:18:00+00:00", "archive_mode": "on",
                           "archived_count": 13, "failed_count": 2}],
        "disk_replicas": [{ "pid": 606, "backend_start": started.isoformat(), "client_addr": "192.0.2.5",
                           "application_name": "standby_demo", "state": "streaming", "sync_state": "async",
                           "sent_lsn": "1/06000000", "write_lsn": "1/05E00000", "flush_lsn": "1/05A00000",
                           "replay_lsn": "1/05000000",
                           "sent_replay_distance_bytes": str(16 * MIB), "write_lag_seconds": 0.02,
                           "flush_lag_seconds": 0.07, "replay_lag_seconds": None}],
        "replication_receiver": [],
        "disk_temp_files": [{"size_bytes": 3 * MIB}],
        "disk_relations": [{"schema_name": "public", "relation_name": "orders", "relation_kind": "r",
                             "table_bytes": 45 * MIB, "index_bytes": 8 * MIB, "total_bytes": 53 * MIB}],
        "disk_reclaim_heap": [
            {"schema_name": "public", "table_name": "orders", "catalog_heap_bytes": 45 * MIB,
             "estimated_bloat_bytes": 9 * MIB, "fillfactor": 90, "statistics_status": "ESTIMATED",
             "estimable_heap_count": 1, "visible_heap_count": 2},
            {"schema_name": "public", "table_name": "pending", "catalog_heap_bytes": 12 * MIB,
             "estimated_bloat_bytes": None, "fillfactor": 100, "statistics_status": "STALE_STATS",
             "estimable_heap_count": 1, "visible_heap_count": 2},
        ],
        "disk_transactions": [{ "pid": 505, "datid": 16384, "datname": INSTANCE.database, "usename": "app_test", "state": "idle in transaction",
                               "backend_start": (started - timedelta(minutes=5)).isoformat(),
                               "xact_start": started.isoformat(), "transaction_sampled_at": sampled.isoformat(),
                               "transaction_age_seconds": 4600, "client_addr": "192.0.2.10", "client_port": 45123,
                               "client_hostname": "client.test", "application_name": "order-worker", "backend_xmin": "731",
                               "backend_xid": None, "wait_event_type": "Client", "wait_event": "ClientRead",
                               "query": "SELECT 42 AS synthetic_transaction", "query_truncated": False,
                               "source_text_view": "pg_stat_activity.query", "source_text_setting": "track_activity_query_size",
                               "source_text_limit_bytes": 1024, "source_text_encoding": "UTF8", "source_text_bytes": 34}],
    })
    return driver


def run_example(inventory: Path, report: Path, driver: FakeDriver, settings: Path | None = None) -> int:
    inventory.write_text(yaml.safe_dump({"databases": [
        {**vars(INSTANCE), "db_type": "postgresql", "version_family": "16"}]}), encoding="utf-8")
    args = ["--inventory", str(inventory), "--sql-root", str(ROOT / "sql")]
    if settings:
        args += ["--settings", str(settings)]
    args += ["diagnose", INSTANCE.id, "disk-growth", "--verbose", "--report", str(report)]
    return main(args, provider=MemoryCredentialProvider(), driver=driver)


def test_pg_disk_cli_html_json_agree_on_units_and_scopes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    driver = example_driver()
    html = tmp_path / "postgresql-disk.html"
    settings = tmp_path / "settings.yaml"
    settings.write_text("diagnostics:\n  disk_growth:\n    postgresql:\n      long_transaction_seconds: 4200\n")
    assert run_example(tmp_path / "inventory.yaml", html, driver, settings) == 0
    cli = capsys.readouterr().out
    (tmp_path / "postgresql-disk-cli.txt").write_text(cli, encoding="utf-8")
    rendered = html.read_text(encoding="utf-8")
    output = json.loads(html.with_suffix(".json").read_bytes())
    details = output["report"]["details"]
    other = details["other"]
    reclaim = details["space_reclaim"]["heap"]["rows"]
    assert [row["estimated_bloat_bytes"] for row in reclaim] == [9 * MIB, None]
    assert [row["estimated_bloat_percent"] for row in reclaim] == [20, None]
    assert driver.connection.executed.count("disk_reclaim_heap") == 1
    assert "9.00 MiB" in rendered and "统计变动较大" in rendered
    assert "有效估算对象" in cli and "20.00%" in rendered
    assert other["wal_current"]["size_bytes"] == 48 * MIB
    assert other["wal_generation"]["wal_bytes"] == "150994944"
    assert other["temp_current"]["size_bytes"] == 3 * MIB
    assert other["temp_cumulative"]["temp_bytes"] == 17 * MIB
    assert other["replicas"][0]["replay_lag_seconds"] is None
    assert details["diagnostic_configuration"]["disk_growth.postgresql.long_transaction_seconds"]["source"] == "SETTINGS_GLOBAL"
    assert output["report"]["instance"]["credential_alias"] == "[REDACTED]"
    assert {item["title"] for item in output["report"]["findings"]} == {
        "PG_WAL_RETENTION_SLOT", "PG_ARCHIVE_FAILURE", "PG_LONG_TRANSACTION"}
    assert "total_retained_wal_bytes" not in other["wal_retention"]
    for script in ("disk_wal_files", "disk_slots", "disk_wal_generation", "replication_receiver", "disk_transactions"):
        assert driver.connection.executed.count(script) == 1
    for report in (cli, rendered):
        assert "48.00 MiB" in report and "144.00 MiB" in report
        assert "3.00 MiB" in report and "17.00 MiB" in report
        assert "logical_demo" in report and "standby_demo" in report
        assert "LSN 距离" in report and "1 小时 10 分钟（全局诊断配置）" in report
        assert "order-worker" in report and "ClientRead" in report and "最近采样 SQL" in report
        assert "本次无 WAL 接收进程" in report
    assert output["incident_summary"]["primary_problem"] == "PG_WAL_RETENTION_SLOT"
    assert details["dominant_space_category"] is None
    assert other["replication_role"] == "PRIMARY"
    assert other["wal_retention"]["slots"] == other["slots"]
    assert details["log"]["last_failed_time"] == other["wal_retention"]["archive"]["last_failed_time"]
    assert output["diagnostic_configuration"] == details["diagnostic_configuration"]
    transaction = other["transactions"][0]
    assert transaction["datname"] == details["space"][0]["database_name"] == output["report"]["instance"]["database"]
    sampled = datetime.fromisoformat(transaction["transaction_sampled_at"])
    assert (sampled - datetime.fromisoformat(transaction["xact_start"])).total_seconds() == transaction["transaction_age_seconds"]
    assert datetime.fromisoformat(details["capture_started_at"]) <= sampled <= datetime.fromisoformat(details["capture_finished_at"])
    assert f'data-copy="{transaction["query"]}"' in rendered
    assert "采集明细" in rendered and "<details>" in rendered


def test_pg_disk_standby_receive_replay_is_a_local_distance() -> None:
    report = build_pg(result("disk_wal_settings", {
        "in_recovery": True, "current_lsn": "1/06000000", "local_replay_lsn": "1/05000000",
        "receive_replay_distance_bytes": str(16 * MIB),
    }))
    wal = report.details["other"]["wal_retention"]
    assert wal["lsn_source"] == "pg_last_wal_receive_lsn"
    assert wal["receive_replay_distance_bytes"] == str(16 * MIB)
    assert report.details["other"]["wal_current"]["size_bytes"] is None

def test_pg_disk_snapshot_sizes_do_not_imply_pressure() -> None:
    report = build_pg(result("disk_wal_files", {"size_bytes": 900 * MIB}))
    assert build_incident_summary(report).primary_problem == "NONE"
    assert report.details["dominant_space_category"] is None


def test_pg_disk_copy_keeps_globally_capped_sample(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    driver = example_driver()
    html = tmp_path / "postgresql-disk.html"
    settings = tmp_path / "settings.yaml"
    settings.write_text("diagnostics:\n  max_sql_text_chars: 16\n")
    reviewed = (ROOT / "sql/postgresql/disk_transactions.sql").read_bytes().decode("utf-8")
    bound_sql, _ = bind_sql_text_limit(reviewed, 16, "%s", None)
    driver.connection.scripts[bound_sql] = "disk_transactions"
    transaction = driver.connection.results["disk_transactions"][0]
    transaction["query"] = transaction["query"][:16]
    transaction["query_truncated"] = True
    assert run_example(tmp_path / "inventory.yaml", html, driver, settings) == 0
    cli = capsys.readouterr().out
    rendered = unescape(html.read_text(encoding="utf-8"))
    output = json.loads(html.with_suffix(".json").read_bytes())
    proof = output["report"]["details"]["other"]["transactions"][0]
    assert ("disk_transactions", (16, 16)) in driver.connection.bound_parameters
    assert proof["sql_text_evidence"]["toolkit_status"] == "TRUNCATED"
    assert f'data-copy="{transaction["query"]}"' in rendered
    assert "SELECT 42 AS synthetic_transaction" not in rendered and transaction["query"] in cli
