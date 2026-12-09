import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from test_disk_growth import resolved_disk_profile, result
from test_mysql import INSTANCE, ROOT, FakeDriver
from test_sqlserver import MemoryCredentialProvider

from dba.cli import main
from dba.collectors import CollectorResult
from dba.core import DatabaseType
from dba.diagnostic_config import flatten_diagnostics
from dba.disk_growth import build_disk_report
from dba.disk_growth_profiles import disk_supplemental_scripts, sql_profile_for_disk
from dba.incident import build_incident_summary
from dba.inventory import ValidationError
from dba.registry import bind_sql_text_limit


def build_mysql(*samples: CollectorResult) -> Any:
    contract = sql_profile_for_disk("mysql_disk_84")
    return build_disk_report(
        INSTANCE, (result("disk_schemas", {"schema_name": "app", "data_bytes": 100, "index_bytes": 0}), *samples), "8.4.11",
        required_collectors=contract.required,
        optional_collectors=contract.optional + ("replication_status",),
        profile_id=contract.profile_id,
    )


@pytest.mark.parametrize(("family", "version", "variant", "script"), [
    ("5.7", "5.7.44", None, "replication_status_legacy"),
    ("8.0", "8.0.21", "pre_8022", "replication_status_legacy"),
    ("8.0", "8.0.22", "8022_plus", "replication_status"),
    ("8.4", "8.4.11", None, "replication_status"),
])
def test_mysql_disk_replication_status_route(family: str, version: str,
                                               variant: str | None, script: str) -> None:
    profile = resolved_disk_profile(DatabaseType.MYSQL, family, version, variant)
    assert disk_supplemental_scripts(profile.sql_profile_id, profile.runtime_variant) == (script,)


@pytest.mark.parametrize(("error_type", "expected"), [
    ("QueryDenied", "PERMISSION_DENIED"), ("FetchTimeout", "TIMEOUT"),
    ("QueryError", "FAILED"), ("FeatureUnsupported", "UNSUPPORTED"),
])
def test_mysql_disk_replica_errors_are_not_empty(error_type: str, expected: str) -> None:
    sample = result("replication_status", success=False)
    failure = CollectorResult(**{**vars(sample), "error_type": error_type})
    report = build_mysql(failure, result("disk_replica"))
    assert report.details["other"]["replica_status"] == expected
    assert report.details["other"]["replica_channels"] == []
    assert build_incident_summary(report).status == "UNKNOWN"
    assert build_mysql(result("replication_status")).details["other"]["replica_status"] == "NOT_CONFIGURED"
    assert build_mysql().details["other"]["replica_status"] == "NOT_COLLECTED"


def test_mysql_relay_and_transactions_keep_scope() -> None:
    report = build_mysql(
        result("replication_status_legacy", {"Channel_Name": "", "Slave_IO_Running": "Yes",
               "Slave_SQL_Running": "No", "Relay_Log_Space": 0, "Seconds_Behind_Master": None},
               truncated=True),
        result("disk_transactions", {"trx_id": "42", "trx_mysql_thread_id": 108,
               "transaction_age_seconds": 3600}, truncated=True),
    )
    other = report.details["other"]
    assert other["replica_status"] == "TRUNCATED"
    assert other["replica_channels"][0]["relay_log_space_bytes"] == 0
    assert other["replica_channels"][0]["delay_seconds"] is None
    assert other["active_transaction_count"] is None
    assert other["transactions_observed_count"] == 1
    assert {item.title for item in report.findings} == {"LONG_TRANSACTION", "MYSQL_REPLICA_STOPPED"}
    long_trx = next(item for item in report.findings if item.title == "LONG_TRANSACTION")
    assert long_trx.evidence["source"] == "disk_transactions"
    assert long_trx.evidence["processlist_id"] == 108


def test_mysql_binlog_exact_bytes_partial_rank_and_expiration() -> None:
    config = result("disk_binlog_config", {"binary_log_enabled": "ON", "expiration_seconds": 86400})
    settings = result("disk_innodb", {"binlog_expire_logs_auto_purge": "OFF"})
    files = ({"Log_name": "bin.1", "File_size": 0}, {"Log_name": "bin.2", "File_size": 2**53 + 1})
    complete = build_mysql(config, settings, result("disk_binlogs", *files)).details["log"]
    assert complete["binlog_total_bytes"] == 2**53 + 1
    assert complete["binlog_file_count"] == 2
    assert complete["largest_binlogs"][0]["log_name"] == "bin.2"
    assert complete["retention_status"] == "AUTO_PURGE_DISABLED"
    assert complete["generation_evidence_status"] == "NOT_COLLECTED"
    partial = build_mysql(config, result("disk_binlogs", *files, truncated=True)).details["log"]
    assert partial["binlog_files_observed"] == 2
    assert "binlog_file_count" not in partial and "binlog_total_bytes" not in partial
    assert partial["binlog_size_lower_bound_bytes"] == 2**53 + 1
    assert len(partial["largest_binlogs"]) == 2
    malformed = build_mysql(config, result("disk_binlogs", {"log_name": "bin.3", "file_size": None}))
    assert malformed.details["log"]["binlog_file_count"] == 1
    assert "binlog_total_bytes" not in malformed.details["log"]
    empty = build_mysql(config, result("disk_binlogs")).details["log"]
    assert empty["binlog_total_bytes"] == empty["binlog_file_count"] == 0


def example_driver() -> FakeDriver:
    driver = FakeDriver()
    driver.connection.results["preflight"][0]["server_version"] = "8.4.11"
    driver.connection.results["version_detect"] = [{"raw_version": "8.4.11"}]
    mib = 1024**2
    driver.connection.results.update({
        "disk_schemas": [{"schema_name": "warehouse", "data_bytes": 64 * mib, "index_bytes": 8 * mib, "table_count": 1}],
        "disk_tables": [{"schema_name": "warehouse", "table_name": "shipment", "engine": "InnoDB",
                         "data_bytes": 64 * mib, "index_bytes": 8 * mib, "engine_reported_data_free_bytes": 0}],
        "disk_reclaim_tables": [
            {"schema_name": "warehouse", "table_name": "reclaim_parts", "partition_rows": 2,
             "mapped_partitions": 2, "distinct_spaces": 2, "data_free_bytes": 5 * mib,
             "data_bytes": 12 * mib, "index_bytes": 3 * mib},
            {"schema_name": "warehouse", "table_name": "reclaim_unknown", "partition_rows": 1,
             "mapped_partitions": 0, "distinct_spaces": 0, "data_free_bytes": None,
             "data_bytes": None, "index_bytes": None},
        ],
        "disk_reclaim_shared": [{"space_id": 41, "space_name": "warehouse_shared", "space_type": "General",
                                 "matched_files": 2, "data_free_bytes": 7 * mib}],
        "disk_tablespaces": [{"file_name": "./ibtmp1", "file_type": "TEMPORARY", "tablespace_name": "innodb_temporary",
                              "total_extents": 32, "extent_size": mib, "initial_size": 12 * mib,
                              "maximum_size": None, "engine_reported_data_free_bytes": 4 * mib}],
        "disk_binlog_config": [{"binary_log_enabled": 1, "expiration_seconds": 604800, "binlog_format": "ROW"}],
        "disk_binlogs": [{"Log_name": "binlog.000031", "File_size": 12 * 1024**3},
                        {"Log_name": "binlog.000032", "File_size": 0}],
        "disk_innodb": [{"redo_log_capacity": str(256 * mib), "binlog_expire_logs_auto_purge": "ON",
                         "relay_log_purge": "OFF", "relay_log_space_limit": "0"}],
        "disk_replica": [{"channel_name": "warehouse-channel", "service_state": "ON", "last_error_number": 0}],
        "replication_status": [{"Channel_Name": "warehouse-channel", "Replica_IO_Running": "Yes",
                                "Replica_SQL_Running": "No", "Relay_Log_Space": 96 * mib,
                                "Seconds_Behind_Source": None, "SQL_Delay": 0, "Last_SQL_Errno": 1062,
                                "Last_SQL_Error": "Synthetic duplicate-key indication"}],
        "disk_transactions": [{"trx_id": "601", "trx_mysql_thread_id": 78, "trx_state": "RUNNING",
                               "transaction_age_seconds": 3900, "trx_rows_modified": 11,
                               "trx_started": "2026-12-06T09:18:00", "user_name": "demo-app",
                               "host_raw": "client.test:49160", "database_name": "warehouse",
                               "trx_query": "SELECT 42 FROM warehouse.shipment", "query_truncated": 1,
                               "trx_tables_locked": 1, "trx_rows_locked": 7}],
    })
    return driver


def run_example(tmp_path: Path, driver: FakeDriver, *, json_stdout: bool = False,
                settings: Path | None = None, verbose: bool = False) -> int:
    inventory = tmp_path / "synthetic-inventory.yaml"
    inventory.write_text(yaml.safe_dump({"databases": [
        {**vars(INSTANCE), "db_type": "mysql", "version_family": "8.4"}]}), encoding="utf-8")
    args = ["--inventory", str(inventory), "--sql-root", str(ROOT / "sql")]
    if settings:
        args += ["--settings", str(settings)]
    args += ["diagnose", INSTANCE.id, "disk-growth", "--report", str(tmp_path / "mysql-disk.html")]
    if verbose:
        args += ["--verbose"]
    if json_stdout:
        args += ["--format", "json"]
    return main(args, provider=MemoryCredentialProvider(), driver=driver)


def test_mysql_disk_cli_html_json_share_native_evidence(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    driver = example_driver()
    assert run_example(tmp_path, driver) == 0
    console = capsys.readouterr().out
    (tmp_path / "mysql-disk-cli.txt").write_text(console, encoding="utf-8")
    html = (tmp_path / "mysql-disk.html").read_text(encoding="utf-8")
    output = json.loads((tmp_path / "mysql-disk.json").read_bytes().decode("utf-8"))
    report = output["report"]
    details = report["details"]
    assert report["instance"]["credential_alias"] == "[REDACTED]"
    reclaim = details["space_reclaim"]
    assert reclaim["tables"]["rows"][0]["data_free_bytes"] == 5 * 1024**2
    assert reclaim["tables"]["rows"][0]["internal_free_percent"] == 25
    assert reclaim["tables"]["rows"][1]["data_free_bytes"] is None
    assert reclaim["shared"]["rows"][0]["data_free_bytes"] == 7 * 1024**2
    assert driver.connection.executed.count("disk_reclaim_tables") == 1
    assert 'id="space-reclaim"' in html and "reclaim_parts" in html and "warehouse_shared" in html
    assert "独立表排行首位" in console and "25.00%" in html
    assert 'id="reclaim-unknown"' in html and "<meter" in html
    assert details["log"]["binlog_total_bytes"] == 12 * 1024**3
    assert details["other"]["innodb_tablespaces"][0]["full_extent_bytes"] == 32 * 1024**2
    assert details["other"]["replica_channels"][0]["relay_log_space_bytes"] == 96 * 1024**2
    assert driver.connection.executed.count("replication_status") == 1
    assert driver.connection.executed.count("disk_transactions") == 1
    assert "replication_status_legacy" not in driver.connection.executed
    assert "12.00 GiB" in console and "12.00 GiB" in html
    assert f"实例 ID  {INSTANCE.id}" in console and "数据库版本  8.4.11" in console
    assert "disk_binlogs" not in details["metric_gaps"]
    assert "已观察到长事务" in console and "已观察到长事务" in html
    assert "96.00 MiB" in html and "32.00 MiB" in html and "TEMPORARY" in html
    assert "Synthetic duplicate-key indication" in html
    assert "SHOW REPLICA STATUS" in html
    assert "无限制" in html
    assert "incident-summary" not in html and "diagnostic-timing" not in html
    assert "slow.threshold_seconds" not in str(output)
    assert output["incident_summary"]["primary_problem"] == "MYSQL_REPLICA_STOPPED"
    assert html.index("复制线程已停止") < html.index("当前 Binlog 总量达到关注阈值")
    assert console.index("复制线程已停止") < console.index("当前 Binlog 总量达到关注阈值")
    assert details["dominant_space_category"] is None
    assert details["other"]["dominant_space_scope"] == "NOT_COMPARABLE"
    assert details["space"][0]["total_bytes"] == 72 * 1024**2
    assert details["other"]["largest_tables"][0]["total_bytes"] == 72 * 1024**2
    assert "合计估算" in html and "复制采样 SQL" in html
    assert "demo-app" in html and "client.test:49160" in html and "时区未知" in html
    assert "SELECT 42 FROM warehouse.shipment" in html and "锁定行数" in html
    assert "&quot;channel_name&quot;" not in html


def test_mysql_disk_cli_permission_denial_preserves_receiver(tmp_path: Path,
                                                             capsys: pytest.CaptureFixture[str]) -> None:
    driver = example_driver()
    driver.connection.failures["replication_status"] = Exception(1227, "Synthetic REPLICATION CLIENT denied")
    assert run_example(tmp_path, driver) == 0
    cli = capsys.readouterr().out
    html = (tmp_path / "mysql-disk.html").read_text(encoding="utf-8")
    details = json.loads((tmp_path / "mysql-disk.json").read_bytes())["report"]["details"]
    assert details["other"]["replica_status"] == "PERMISSION_DENIED"
    assert details["other"]["replica"][0]["channel_name"] == "warehouse-channel"
    assert "replication_status" in details["optional_unavailable"]
    assert "权限不足" in cli and "权限不足" in html
    assert "1227" in html and "Synthetic REPLICATION CLIENT denied" in html

@pytest.mark.parametrize(("io", "apply", "errno", "runtime", "primary"), [
    ("Yes", "No", 0, "STOPPED", "MYSQL_REPLICA_STOPPED"),
    ("Connecting", "Yes", 0, "CONNECTING", "MYSQL_REPLICA_CONNECTING"),
    ("Yes", "Yes", 1062, "RUNNING", "BINLOG_TOTAL_SIZE_HIGH"),
])
def test_mysql_disk_replication_runtime_and_history(io: str, apply: str, errno: int,
                                                   runtime: str, primary: str) -> None:
    report = build_mysql(
        result("disk_binlogs", {"Log_name": "bin.1", "File_size": 11 * 1024**3}),
        result("replication_status", {"Replica_IO_Running": io, "Replica_SQL_Running": apply, "Last_SQL_Errno": errno}),
    )
    assert report.details["other"]["replica_channels"][0]["runtime_status"] == runtime
    assert build_incident_summary(report).primary_problem == primary
    if errno:
        assert report.findings[-1].title == "MYSQL_REPLICA_HISTORICAL_ERROR"
        assert report.findings[-1].severity.value == "INFO"


def test_mysql_disk_empty_show_does_not_discard_observed_receiver() -> None:
    contract = sql_profile_for_disk("mysql_disk_84")
    report = build_mysql(
        result("replication_status"), result("disk_replica", {"channel_name": "r", "service_state": "ON"}),
        result("disk_binlog_config", {"binary_log_enabled": True}),
        *(result(name) for name in contract.optional if name not in ("disk_replica", "disk_binlog_config")),
    )
    assert report.details["other"]["replica_status"] == "PARTIAL"
    assert report.details["optional_evidence_status"] == "PARTIAL"
    assert report.details["data_visibility"] == "PARTIAL"
    assert not report.details["full_profile_evidence_complete"]
    assert report.details["optional_unavailable"] == []
    incident = build_incident_summary(report)
    assert incident.data_completeness == "PARTIAL"
    assert incident.status == "UNKNOWN"


def test_mysql_disk_thresholds_provenance_and_existing_sql_limit(tmp_path: Path,
                                                                capsys: pytest.CaptureFixture[str]) -> None:
    driver = example_driver()
    settings = tmp_path / "settings.yaml"
    settings.write_text(yaml.safe_dump({"diagnostics": {
        "disk_growth": {"mysql": {"binlog_warning_bytes": 20 * 1024**3, "long_transaction_seconds": 4000}},
        "max_sql_text_chars": 16,
    }}), encoding="utf-8")
    reviewed = (ROOT / "sql/mysql/disk_transactions.sql").read_bytes().decode("utf-8")
    bound_sql, _ = bind_sql_text_limit(reviewed, 16, "%s", None)
    driver.connection.scripts[bound_sql] = "disk_transactions"
    transaction = driver.connection.results["disk_transactions"][0]
    transaction["trx_query"] = transaction["trx_query"][:16]
    assert run_example(tmp_path, driver, settings=settings, verbose=True) == 0
    cli = capsys.readouterr().out
    html = (tmp_path / "mysql-disk.html").read_text(encoding="utf-8")
    output = json.loads((tmp_path / "mysql-disk.json").read_bytes())
    details = output["report"]["details"]
    index = driver.connection.executed.index("disk_transactions")
    assert driver.connection.executed_parameters[index] == (16, 16)
    assert details["other"]["transactions"][0]["trx_query"] == transaction["trx_query"]
    assert details["diagnostic_configuration"]["disk_growth.mysql.binlog_warning_bytes"]["source"] == "SETTINGS_GLOBAL"
    assert {"LONG_TRANSACTION", "BINLOG_TOTAL_SIZE_HIGH"}.isdisjoint(
        item["title"] for item in output["report"]["findings"])
    for rendered in (cli, html):
        assert "20.00 GiB" in rendered and "1 小时 6 分钟 40 秒" in rendered and "全局诊断配置" in rendered
        assert transaction["trx_query"] in rendered and "已截断" in rendered
        assert "SELECT 42 FROM warehouse.shipment" not in rendered


def test_mysql_disk_sql_rank_matches_registry_truncation(tmp_path: Path,
                                                         capsys: pytest.CaptureFixture[str]) -> None:
    driver = example_driver()
    tablespaces = (ROOT / "sql/mysql/disk_tablespaces.sql").read_text(encoding="utf-8")
    assert "ORDER BY total_extents * extent_size DESC" in tablespaces
    assert tablespaces.strip().endswith("LIMIT 200")
    table_sql = (ROOT / "sql/mysql/disk_tables.sql").read_text(encoding="utf-8")
    assert table_sql.strip().endswith("LIMIT 200")
    for script in ("disk_tablespaces", "disk_tables"):
        first = driver.connection.results[script][0]
        driver.connection.results[script] = [dict(first) for _ in range(200)]
    assert run_example(tmp_path, driver) == 0
    capsys.readouterr()
    details = json.loads((tmp_path / "mysql-disk.json").read_bytes())["report"]["details"]
    for script in ("disk_tablespaces", "disk_tables"):
        assert details["other"]["source_states"][script] == "TRUNCATED"

@pytest.mark.parametrize(("key", "invalid"), [
    ("binlog_warning_bytes", 0), ("binlog_warning_bytes", 2**63),
    ("long_transaction_seconds", True), ("long_transaction_seconds", 86401),
])
def test_mysql_disk_threshold_validation(key: str, invalid: int | bool) -> None:
    with pytest.raises(ValidationError):
        flatten_diagnostics({"disk_growth": {"mysql": {key: invalid}}})


def test_mysql_disk_streaming_binlog_cap_keeps_later_replica_evidence(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    driver = example_driver()
    driver.connection.results["disk_binlogs"].extend(
        {"Log_name": f"binlog.{number:06}", "File_size": 1024} for number in range(33, 1031))
    assert run_example(tmp_path, driver) == 0
    cli = capsys.readouterr().out
    output = json.loads((tmp_path / "mysql-disk.json").read_bytes())
    details = output["report"]["details"]
    assert details["log"]["binlog_files_observed"] == 1000
    assert details["log"]["binlog_size_lower_bound_bytes"] == 12 * 1024**3 + 998 * 1024
    assert "binlog_total_bytes" not in details["log"]
    assert output["incident_summary"]["primary_problem"] == "MYSQL_REPLICA_STOPPED"
    assert driver.connect_count >= 2
    assert driver.connection.executed.count("disk_binlogs") == 1
    assert driver.connection.executed.count("replication_status") == 1
    assert "未知（下界" in cli
