"""Focused Oracle disk-growth tests and the synthetic three-format fixture."""

import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from html import unescape
from pathlib import Path
from typing import Any

import pytest
import yaml
from test_disk_growth import instance, resolved_disk_profile, result
from test_oracle import ROOT, FakeCursor, FakeDriver
from test_oracle import fixture as oracle_fixture

from dba.cli import main
from dba.collectors import CollectorResult
from dba.core import DatabaseType
from dba.credentials import Credential, CredentialProvider
from dba.disk_growth import DiskGrowthReport, build_disk_report
from dba.disk_growth_profiles import disk_supplemental_scripts, sql_profile_for_disk
from dba.incident import build_incident_summary
from dba.registry import bind_oracle_sql_text_limit
from dba.reporting import HtmlReportRenderer, build_report_model

GIB = 1024**3
SQL = "SELECT 42 AS oracle_disk_test FROM dual"


def _report(*samples: CollectorResult) -> DiskGrowthReport:
    return build_disk_report(instance(DatabaseType.ORACLE), samples, "19.0.0.0.0",
                             required_collectors=(), optional_collectors=(), profile_id="oracle_disk_modern")


@pytest.mark.parametrize(("family", "variant", "temp", "tx"), [
    ("11gr2", "default", "disk_temp", "disk_transactions"),
    ("12c", "12_1", "disk_temp", "disk_transactions_container"),
    ("12c", "12_2_plus", "disk_temp_instance", "disk_transactions_container"),
    ("19c", "default", "disk_temp_instance", "disk_transactions_container"),
    ("26ai", "default", "disk_temp_instance", "disk_transactions_container"),
])
def test_oracle_version_route(family: str, variant: str, temp: str, tx: str) -> None:
    profile = resolved_disk_profile(DatabaseType.ORACLE, family, variant=variant)
    contract = sql_profile_for_disk(profile.sql_profile_id)
    assert temp in contract.required and tx in contract.optional
    assert "disk_scope" in contract.optional if family != "11gr2" else "disk_scope" not in contract.optional
    assert disk_supplemental_scripts(contract.profile_id, variant) == ("replication_metrics",)


@pytest.mark.parametrize(("container", "expected"), [(1, "NOT_CONFIGURED"), (3, "UNAVAILABLE")])
def test_empty_fra_is_scoped(container: int, expected: str) -> None:
    report = _report(result("disk_scope", {"cdb": "YES", "con_id": container}), result("disk_fra"))
    assert report.details["other"]["fra_status"] == expected


def test_capacities_and_truncated_transactions_are_independent() -> None:
    report = _report(
        result("disk_tablespaces", {"tablespace_name": "APP", "contents": "PERMANENT",
              "used_bytes": 4 * GIB, "allocated_bytes": 5 * GIB, "effective_limit_bytes": 20 * GIB,
              "file_limit_bytes": 32 * GIB, "used_percent": "20.00"},
              {"tablespace_name": "UNDO", "contents": "UNDO", "used_percent": 99}),
        result("disk_temp_instance", {"tablespace_name": "TEMP", "inst_id": 2, "size_bytes": GIB, "free_bytes": GIB}),
        result("disk_archive_volume", {"archived_bytes_24h": 99 * GIB}),
        result("disk_transactions_container", {"inst_id": 2, "con_id": 3, "sid": 9,
               "transaction_age_seconds": 4000}, truncated=True),
    )
    assert report.details["space"][0]["allocated_bytes"] == 5 * GIB
    assert report.details["dominant_space_category"] is None
    other = report.details["other"]
    assert other["active_transaction_count"] is None
    assert other["transaction_observed_count"] == other["long_transaction_observed_count"] == 1
    assert {finding.title for finding in report.findings} == {"ORACLE_LONG_TRANSACTION"}


@pytest.mark.parametrize(("role", "metrics", "status"), [
    ("PRIMARY", (), "NOT_APPLICABLE"), ("PHYSICAL STANDBY", (), "EMPTY"),
    ("PHYSICAL STANDBY", ({"name": "apply lag", "value": None},), "PARTIAL"),
])
def test_data_guard_empty_and_missing_value(role: str, metrics: tuple[dict[str, Any], ...], status: str) -> None:
    report = _report(result("disk_redo", {"database_role": role}), result("replication_metrics", *metrics))
    assert report.details["other"]["data_guard_status"] == status
    assert report.details["other"]["data_guard_metrics"] == list(metrics)


def write_inventory(path: Path) -> FakeDriver:
    oracle, registry, _, driver = oracle_fixture()
    names = sql_profile_for_disk("oracle_disk_modern").ordered_scripts + ("replication_metrics",)
    for name in names:
        query = registry.get(name, DatabaseType.ORACLE).text
        driver.connection.sql_names[query] = name
        bound, _ = bind_oracle_sql_text_limit(query, 1000, None)
        driver.connection.sql_names[bound] = name
    driver.connection.data.update({
        "preflight": [{"server_version": "19.0.0.0.0", "inst_id": 2, "rac_mode": "YES", "monitor_user": "MONITOR"}],
        "disk_scope": [{"cdb": "YES", "con_id": 1, "con_name": "CDB$ROOT"}],
        "disk_redo": [{"log_mode": "ARCHIVELOG", "db_name": "DISK", "db_unique_name": "DISK_STBY", "database_role": "PHYSICAL STANDBY",
                       "inst_id": 2, "instance_name": "disk2", "cluster_mode": "YES", "redo_thread": 2}],
        "disk_tablespaces": [{"tablespace_name": "APP", "contents": "PERMANENT", "used_bytes": 4 * GIB,
                              "allocated_bytes": 5 * GIB, "effective_limit_bytes": 6 * GIB,
                              "file_limit_bytes": 8 * GIB, "effective_extendable_bytes": GIB, "used_percent": "66.67"}],
        "disk_files": [{"tablespace_name": "APP", "file_id": 9, "relative_fno": 9, "visible_file_count": 1,
                        "file_name": "+DATA/DISK_STBY/app.dbf",
                        "size_bytes": 5 * GIB, "maxbytes": 8 * GIB, "autoextensible": "YES", "configured_extendable_bytes": 3 * GIB}],
        "disk_reclaim_files": [{"database_name": "DISK", "con_id": 1, "con_name": "CDB$ROOT",
            "tablespace_name": "APP", "file_id": 9, "relative_fno": 9, "file_name": "+DATA/DISK_STBY/app.dbf",
            "size_bytes": 5 * GIB, "visible_file_count": 1, "file_blocks": 655360, "user_blocks": 655232, "block_size": 8192,
            "min_extlen": 64 * 1024, "online_status": "ONLINE", "tablespace_status": "ONLINE",
            "contents": "PERMANENT", "hwm_end_block": 524288, "free_blocks": 131072, "invalid_extents": 0,
            "highest_free_end": 655360, "tail_start_block": 524288, "autoextensible": "YES", "maxbytes": 8 * GIB}],
        "disk_reclaim_tail_segments": [{
            "database_name": "DISK", "con_id": 1, "con_name": "CDB$ROOT", "tablespace_name": "APP", "file_id": 9,
            "relative_fno": 9, "file_name": "+DATA/DISK_STBY/app.dbf", "size_bytes": 5 * GIB, "owner": "APP",
            "segment_name": "ORDERS_TAIL", "segment_type": "TABLE PARTITION", "partition_name": "P202612",
            "block_id": 524160, "blocks": 128, "extent_bytes": 128 * 8192, "end_block_exclusive": 524288,
            "segment_count": 1, "segment_rank": 1}],
        "disk_temp_instance": [{"tablespace_name": "TEMP", "shared": "LOCAL_FOR_ALL", "inst_id": 2,
                                "size_bytes": GIB, "allocated_bytes": GIB, "used_bytes": GIB // 2, "free_bytes": GIB // 2}],
        "disk_temp_sessions_container": [{"inst_id": 2, "con_id": 1, "sid": 71, "serial_number": 639,
             "username": "APP", "machine": "client.test", "module": "loader", "allocated_bytes": 64 * 1024**2,
             "segment_count": 2, "tablespace_name": "TEMP_SORT", "segment_type": "SORT",
             "segment_sql_id": "8s3k1", "current_sql_id": "8s3k1"}],
        "disk_fra": [{"recovery_dest": "+FRA", "space_limit": 30 * GIB, "space_used": 27 * GIB,
                      "space_reclaimable": 3 * GIB, "number_of_files": 18}],
        "disk_fra_usage": [{"file_type": "ARCHIVED LOG", "percent_space_used": 70, "percent_space_reclaimable": 10}],
        "disk_archive": [{"inst_id": 2, "dest_id": 2, "type": "PHYSICAL", "status": "ERROR", "destination": "DG_PEER",
                          "error": "ORA-12514: service unknown", "archived_thread": 2, "archived_sequence": 40,
                          "applied_thread": 2, "applied_sequence": 38}],
        "disk_archive_volume": [{"redo_switches_24h": 25, "archived_count_24h": 25, "archived_bytes_24h": 11 * GIB}],
        "disk_segments": [{"owner": "APP", "segment_name": "ORDERS", "segment_type": "TABLE PARTITION",
                           "partition_name": "P202612", "tablespace_name": "APP", "allocated_bytes": 3 * GIB}],
        "disk_undo_container": [{"inst_id": 2, "con_id": 1, "undotsn": 4, "nospaceerrcnt": 0, "ssolderrcnt": 1}],
        "replication_metrics": [{"name": "apply lag", "value": "+00 00:01:14", "unit": "day(2) to second(0) interval",
                                 "datum_time": "12/07/2026 18:28:00", "time_computed": "12/07/2026 18:29:14"},
                                {"name": "transport lag", "value": "+00 00:00:00", "unit": "day(2) to second(0) interval",
                                 "datum_time": "12/07/2026 18:29:14", "time_computed": "12/07/2026 18:29:14"}],
        "disk_transactions_container": [{"inst_id": 2, "con_id": 1, "sid": 71, "serial_number": 639,
             "xid": "8.5.72", "transaction_age_seconds": 4200, "username": "APP", "machine": "client.test",
             "program": "loader", "sql_id": "8s3k1", "sql_text": SQL, "sql_text_truncated": 0,
             "source_text_view": "V$SQL.SQL_TEXT", "used_ublk": 31}],
    })
    path.write_text(yaml.safe_dump({"databases": [{**vars(oracle), "db_type": "oracle",
                                                    "service_name": "DISK_STBY", "version_family": "19c",
                                                    "environment": "test"}]}),
                    encoding="utf-8")
    return driver


def run_example(inventory: Path, html: Path, driver: FakeDriver, settings: Path) -> int:
    def cursor() -> FakeCursor:
        class SnapshotCursor(FakeCursor):
            def execute(self, sql: str, parameters: dict[str, Any] | None = None) -> None:
                now = datetime.now(timezone.utc).replace(microsecond=0, tzinfo=None)
                name = self.connection.sql_names[sql]
                if name == "disk_transactions_container":
                    row = self.connection.data[name][0]
                    row["transaction_sampled_at"] = now
                    row["transaction_start_time"] = now - timedelta(seconds=row["transaction_age_seconds"])
                elif name == "disk_undo_container":
                    row = self.connection.data[name][0]
                    row["begin_time"], row["end_time"] = now - timedelta(minutes=10), now
                super().execute(sql, parameters)

        return SnapshotCursor(driver.connection)

    driver.connection.cursor = cursor  # type: ignore[method-assign]
    class SyntheticProvider(CredentialProvider):
        def get_credential(self, alias: str) -> Credential:
            return Credential("MONITOR", "synthetic-only")

    return main(["--inventory", str(inventory), "--sql-root", str(ROOT / "sql"), "--settings", str(settings),
                 "diagnose", "oracle-test", "disk-growth", "--verbose", "--report", str(html)],
                provider=SyntheticProvider(), driver=driver)


def write_settings(path: Path) -> None:
    path.write_text("diagnostics:\n  max_sql_text_chars: 1000\n  disk_growth:\n    oracle:\n      long_transaction_seconds: 4000\n",
                    encoding="utf-8")


def test_oracle_single_run_produces_matching_reports_and_native_errors(tmp_path: Path, capsys: Any) -> None:
    inventory, settings, html = (tmp_path / name for name in ("inventory.yaml", "settings.yaml", "oracle.html"))
    driver = write_inventory(inventory)
    write_settings(settings)
    assert run_example(inventory, html, driver, settings) == 0
    cli = capsys.readouterr().out
    (tmp_path / "oracle-cli.txt").write_text(cli, encoding="utf-8")
    page = html.read_text(encoding="utf-8")
    payload = json.loads(html.with_suffix(".json").read_text(encoding="utf-8"))
    report = payload["report"]["details"]
    reclaim = report["space_reclaim"]["files"]["rows"][0]
    assert reclaim["tail_free_bytes"] == GIB and reclaim["hwm_bytes"] == 4 * GIB
    assert reclaim["estimated_shrink_bytes"] == GIB - 64 * 1024
    assert page.count("+DATA/DISK_STBY/app.dbf") == 1 and 'id="space-reclaim"' in page
    tail = report["space_reclaim"]["tail_segments"]
    assert tail["status"] == "AVAILABLE" and tail["rows"][0]["end_offset_bytes"] == 4 * GIB
    assert "APP.ORDERS_TAIL" in cli and "ORDERS_TAIL" in page and 'id="oracle-tail-segments"' in page
    assert sum(name == "disk_reclaim_tail_segments" for name, _ in driver.connection.calls) == 1
    tx = report["other"]["transactions"][0]
    assert report["space"][0]["allocated_bytes"] == 5 * GIB
    assert report["space"][0]["allocated_free_bytes"] == GIB
    assert report["space"][0]["effective_free_bytes"] == 2 * GIB
    assert report["log"]["used_percent"] == 90
    assert report["log"]["remaining_quota_bytes"] == 3 * GIB
    assert tx["sql_text"] == SQL and tx["inst_id"] == 2 and tx["con_id"] == 1
    assert tx["sql_text_evidence"]["toolkit_status"] == "NOT_TRUNCATED"
    assert (datetime.fromisoformat(tx["transaction_sampled_at"]) -
            datetime.fromisoformat(tx["transaction_start_time"])).total_seconds() == 4200
    assert f'data-copy="{SQL}"' in unescape(page)
    for expected in ("DISK_STBY", "5.00 GiB", "1 小时 6 分钟 40 秒", "ORA-12514", "CDB$ROOT", "P202612", "64.00 MiB", "TEMP_SORT", "SORT", SQL):
        assert expected in cli and expected in page
    assert "disk_segments" not in report["optional_unavailable"]
    assert "replication_metrics" not in report["optional_unavailable"]
    assert sum(name == "disk_transactions_container" for name, _ in driver.connection.calls) == 1

@pytest.mark.parametrize(("collector", "error", "label"), [
    ("disk_temp_sessions_container", "ORA-01031: insufficient privileges", "权限不足"),
    ("disk_undo_container", "ORA-01013: user requested cancel of current operation", "超时"),
    ("disk_temp_instance", "ORA-00904: invalid identifier", "采集失败"),
    ("disk_reclaim_tail_segments", "ORA-01031: insufficient privileges", "权限不足"),
    ("disk_reclaim_tail_segments", "ORA-01013: user requested cancel of current operation", "超时"),
    ("disk_reclaim_tail_segments", "ORA-00904: invalid identifier", "采集失败"),
])
def test_oracle_failed_collectors_preserve_later_evidence(
    tmp_path: Path, capsys: Any, collector: str, error: str, label: str,
) -> None:
    inventory, settings, html = (tmp_path / name for name in ("inventory.yaml", "settings.yaml", "oracle.html"))
    driver = write_inventory(inventory)
    write_settings(settings)
    driver.connection.fail[collector] = RuntimeError(error)
    required = collector == "disk_temp_instance"
    assert run_example(inventory, html, driver, settings) == (1 if required else 0)
    payload = json.loads(html.with_suffix(".json").read_text(encoding="utf-8"))
    report = payload["report"]["details"]
    assert report["required_evidence_complete"] is not required
    assert collector in report["required_unavailable" if required else "optional_unavailable"]
    assert report["other"]["transactions"][0]["sql_text"] == SQL
    assert report["other"]["data_guard_status"] == "AVAILABLE"
    page, cli = html.read_text(encoding="utf-8"), capsys.readouterr().out
    assert cli.count("Oracle 空间与日志诊断") == 1
    assert ("核心采集不完整" if required else "核心采集完整") in cli
    for value in (error.split(":", 1)[0], label):
        assert value in page and value in cli


def test_oracle_tail_dependency_denial_preserves_native_error_and_file_catalog(tmp_path: Path, capsys: Any) -> None:
    inventory, settings, html = (tmp_path / name for name in ("inventory.yaml", "settings.yaml", "oracle.html"))
    driver = write_inventory(inventory)
    write_settings(settings)
    driver.connection.fail["disk_reclaim_files"] = RuntimeError('ORA-00942: table or view "SYS"."DBA_EXTENTS" does not exist')
    assert run_example(inventory, html, driver, settings) == 0
    report = json.loads(html.with_suffix(".json").read_bytes())["report"]["details"]
    tail = report["space_reclaim"]["tail_segments"]
    assert tail["dependency_source"] == "disk_reclaim_files"
    assert tail["status"] == "NOT_EXECUTED" and tail["dependency_status"] == report["space_reclaim"]["files"]["status"]
    assert "database_error" not in tail and report["space_reclaim"]["files"]["database_error"]["vendor_code"] == "ORA-00942"
    assert not tail["rows"] and len(report["other"]["datafiles"]) == 1
    assert not any(name == "disk_reclaim_tail_segments" for name, _ in driver.connection.calls)
    for output in (html.read_text(encoding="utf-8"), capsys.readouterr().out):
        assert "SYS.DBA_EXTENTS" in output and "未执行 · 依赖的数据文件高水位证据" in output

def test_oracle_archive_window_uses_first_visible_completion_and_includes_deleted_input() -> None:
    query = (ROOT / "sql/oracle/disk_archive_volume.sql").read_text(encoding="utf-8")
    query = re.sub(r"(\w+)#", r"\1_num", query).replace("SYSDATE", "100")
    with sqlite3.connect(":memory:") as connection:
        connection.execute("CREATE TABLE v$log_history(first_time INTEGER)")
        connection.execute("CREATE TABLE v$archived_log(resetlogs_change_num, resetlogs_time, thread_num, sequence_num,"
                           "first_change_num, blocks, block_size, archived, completion_time, creator, name)")
        rows = [
            (1, 1, 2, 1, 1, 10, 512, "YES", 99.1, "ARCH", None),
            (1, 1, 2, 1, 1, 10, 512, "YES", 99.2, "ARCH", "second-destination"),
            (1, 1, 3, 1, 1, 20, 512, "YES", 99.2, "ARCH", "thread-3"),
            (1, 1, 2, 2, 2, 20, 512, "YES", 98, "ARCH", "first"),
            (1, 1, 2, 2, 2, 20, 512, "YES", 99.5, "ARCH", "later-copy"),
            (1, 1, 2, 3, 3, 20, 512, "YES", 99.5, "RMAN", "restore"),
            (1, 1, 2, 4, 4, 20, 512, "NO", 99.5, "ARCH", None),
        ]
        connection.executemany("INSERT INTO v$archived_log VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
        assert connection.execute(query).fetchone() == (0, 2, 15360)


@pytest.mark.parametrize(("role", "con_id", "metrics", "unavailable"), [
    ("PRIMARY", 1, (), []), ("PRIMARY", 3, (), ["disk_fra"]),
    ("PHYSICAL STANDBY", 1, (), ["replication_metrics"]),
    ("PHYSICAL STANDBY", 1, ({"name": "apply lag", "value": "UNKNOWN"},), ["replication_metrics"]),
])
def test_oracle_fra_and_lag_semantic_status(
    role: str, con_id: int, metrics: tuple[dict[str, Any], ...], unavailable: list[str],
) -> None:
    samples = (result("disk_scope", {"cdb": "YES", "con_id": con_id}),
               result("disk_redo", {"database_role": role}),
               result("replication_metrics", *metrics), result("disk_fra"))
    report = build_disk_report(instance(DatabaseType.ORACLE), samples, "19.0.0.0.0",
                               required_collectors=(), optional_collectors=("disk_fra", "replication_metrics"),
                               profile_id="oracle_disk_modern")
    summary = build_incident_summary(report)
    assert report.details["optional_unavailable"] == unavailable
    assert summary.status == ("UNKNOWN" if unavailable else "HEALTHY")


def test_oracle_archive_errors_are_visible_beyond_regular_display_limit() -> None:
    targets = [
        {"dest_id": i, "inst_id": 1, "status": "VALID" if i <= 5 else "ERROR", "destination": f"target-{i:02}"}
        for i in range(1, 32)
    ]
    report = _report(result("disk_archive", *targets))
    html = HtmlReportRenderer().render(build_report_model(report, build_incident_summary(report)))
    assert all(f"target-{i:02}" in html for i in range(6, 32))
