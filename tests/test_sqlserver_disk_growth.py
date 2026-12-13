"""Focused SQL Server disk-growth route, degradation and presentation coverage."""

import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from test_disk_growth import instance, result
from test_sqlserver import ROOT, FakeDriver, MemoryCredentialProvider

from dba.cli import main
from dba.core import DatabaseType
from dba.disk_growth import build_disk_report
from dba.disk_growth_profiles import sql_profile_for_disk
from dba.incident import build_incident_summary
from dba.sqlserver_disk_growth import sqlserver_vlf_supported

GIB = 1024**3


@pytest.mark.parametrize(("version", "expected"), [
    ("10.50.6000.34", False), ("12.0.6000.0", False), ("13.0", False), ("13.0.4466.4", False),
    ("13.0.5026.0", True), ("13.0.5101.0", True), ("14.0.1000.6", True), ("16.0.1000.6", True),
    ("17.0.1000.6", False),
])
def test_sqlserver_disk_vlf_version_gate(version: str, expected: bool) -> None:
    assert sqlserver_vlf_supported(version) is expected


def test_sqlserver_secondary_vlf_uses_partial_evidence_and_preserves_replica_warning() -> None:
    report = build_disk_report(instance(DatabaseType.SQLSERVER), (
        result("disk_files", {"file_id": 1, "size_bytes": 100}),
        result("disk_log", {"log_used_percent": 20, "log_size_bytes": 100, "log_used_bytes": 20, "log_reuse_wait_desc": "NOTHING"}),
        result("disk_vlf", {"total_vlf_count": None, "active_vlf_count": None}),
        result("disk_ag", {"replica_server_name": "secondary", "role_desc": "SECONDARY", "is_suspended": True}),
    ), "16.0.1000.6", required_collectors=("disk_files", "disk_log"), optional_collectors=("disk_ag", "disk_vlf"),
        profile_id="sqlserver_disk_2022")
    assert report.details["other"]["vlf_status"] == "PARTIAL"
    assert report.details["optional_unavailable"] == ["disk_vlf"]
    summary = build_incident_summary(report)
    assert summary.data_completeness == "PARTIAL" and summary.status == "DEGRADED"
    assert summary.primary_problem == "SQLSERVER_AG_REPLICA_UNHEALTHY"


@pytest.mark.parametrize(("case", "expected"), [("healthy", "HEALTHY"), ("empty", "UNKNOWN"), ("failed", "UNKNOWN")])
def test_sqlserver_log_collection_status_is_not_inferred_from_empty_rows(case: str, expected: str) -> None:
    samples = (result("disk_files", {"file_id": 1, "size_bytes": 100}), result("disk_log", {"log_used_percent": 10, "log_size_bytes": 100, "log_used_bytes": 10, "log_reuse_wait_desc": "NOTHING"})) if case == "healthy" else (
        result("disk_files", {"file_id": 1, "size_bytes": 100}), result("disk_log", success=case == "empty"),
    )
    report = build_disk_report(instance(DatabaseType.SQLSERVER), samples, "16.0.1000.6",
                               required_collectors=("disk_files", "disk_log"), optional_collectors=(),
                               profile_id="sqlserver_disk_2022")
    assert build_incident_summary(report).status == expected


def write_inventory(path: Path, family: str = "2022") -> FakeDriver:
    path.write_text(yaml.safe_dump({"databases": [{
        "id": "sqlserver-disk-test", "name": "SQL Server disk test", "db_type": "sqlserver",
        "host": "example.invalid", "port": 1433, "credential_alias": "test-monitor",
        "database": "orders", "environment": "test", "version_family": family,
    }]}), encoding="utf-8")
    driver = FakeDriver()
    rows: dict[str, list[dict[str, Any]]] = {
        "disk_files": [
            {"database_name": "orders", "database_id": 5, "file_id": 1, "file_name": "orders_data", "file_type": "ROWS",
             "file_guid": "data-guid",
             "physical_path": "D:/data/orders.mdf", "filegroup_name": "PRIMARY", "file_state": "ONLINE",
             "size_bytes": 4 * GIB, "used_pages": 3 * GIB // 8192, "used_bytes": 3 * GIB, "free_bytes": GIB,
             "growth": 128, "max_size": -1, "visible_file_count": 2},
            {"database_name": "orders", "database_id": 5, "file_id": 2, "file_name": "orders_log", "file_type": "LOG",
             "physical_path": "D:/data/orders.ldf", "visible_file_count": 2, "file_state": "ONLINE", "file_guid": "log-guid",
             "size_bytes": 2 * GIB, "growth": 10, "max_size": 0, "is_percent_growth": True}],
        "disk_log": [{"database_name": "orders", "recovery_model_desc": "FULL", "log_size_bytes": 2 * GIB,
                      "log_used_bytes": 858993459, "log_used_percent": 40.0,
                      "log_reuse_wait_desc": "ACTIVE_TRANSACTION", "is_cdc_enabled": False}],
        "disk_log_context": [{"recovery_model_desc": "FULL", "log_reuse_wait_desc": "ACTIVE_TRANSACTION"}],
        "disk_log_legacy": [{"Database Name": "orders", "Log Size (MB)": 2048.0, "Log Space Used (%)": 90.0}],
        "disk_log_backup": [{"last_log_backup_time": "2026-12-07T18:35:10+08:00"}],
        "disk_vlf": [{"database_id": 5, "file_id": 2, "file_guid": "log-guid", "file_name": "orders_log",
                      "file_type": "LOG", "file_state": "ONLINE", "file_size_bytes": 2 * GIB,
                      "visible_vlf_count": 2, **native}
                     for native in (
                         {"vlf_begin_offset": 8192, "vlf_size_mb": 1023.99,
                          "vlf_active": True, "vlf_status": 2, "vlf_sequence_number": 83},
                         {"vlf_begin_offset": GIB, "vlf_size_mb": 1024.0,
                          "vlf_active": False, "vlf_status": 1, "vlf_sequence_number": 0},
                     )],
        "disk_tempdb": [{"file_id": 1, "file_name": "tempdev", "file_type": "ROWS", "size_bytes": GIB,
                         "growth": 8192, "max_size": -1}],
        "disk_temp_usage": [{"file_id": 1, "total_pages": 131072, "free_pages": 65536, "user_object_pages": 12000,
                             "internal_object_pages": 16384, "version_store_pages": 14000}],
        "disk_temp_sessions": [{"session_id": 57, "login_name": "orders_app", "program_name": "OrderLoader",
                                "completed_user_bytes": 96 * 1024**2, "completed_internal_bytes": 0,
                                "active_user_bytes": 4 * 1024**2, "active_internal_bytes": -128 * 1024}],
        "disk_ag": [{"database_id": 5, "database_name": "orders", "group_name": "ORDERS_AG",
                     "replica_server_name": "sql-b", "role_desc": "SECONDARY", "is_local": False,
                     "synchronization_health_desc": "NOT_HEALTHY", "is_suspended": True,
                     "log_send_queue_size": 4096, "redo_queue_size": 8192}],
        "disk_temp_usage_legacy": [{"file_id": 1, "total_pages": 131072, "free_pages": 65536}],
        "active_requests": [{"session_id": 57, "request_id": 2, "connection_id": "sample-c1",
                             "start_time": "2026-12-07T18:35:10", "database_id": 5,
                             "statement_sql_text": "SELECT 42 AS current_disk_context", "statement_sql_text_truncated": 0}],
        "connections": [{"session_id": 57, "connection_id": "sample-c1", "net_transport": "TCP",
                         "session_login_time": "2026-12-07T17:35:10",
                         "last_sql": "SELECT 41 AS recent_disk_batch", "last_sql_truncated": 0}],
        "disk_transactions": [{"session_id": 57, "database_id": 5, "transaction_id": 99, "login_name": "orders_app",
                               "session_status": "running", "login_time": "2026-12-07T17:35:10",
                               "transaction_age_seconds": 4200, "transaction_log_used_bytes": 58 * 1024**2,
                               "transaction_log_reserved_bytes": 64 * 1024**2}],
    }
    version = {"2022": "16.0.1000.6", "2016": "13.0.4466.4", "2012": "11.0.7001.0", "2008r2": "10.50.6000.34"}[family]
    if family != "2022":
        caps = driver.connection.results["monitor_capabilities"][0]
        caps.update(major_version=int(version.split(".")[0]), view_server_state=1, view_server_performance_state=0)
        driver.connection.results["monitor_permissions"][1]["permission_name"] = "VIEW SERVER STATE"
        driver.connection.results["version_detect"][0]["raw_version"] = version
        driver.connection.results["server_info"][0]["product_version"] = version
    driver.connection.results.update(rows)
    return driver


def run_example(inventory: Path, html: Path, driver: FakeDriver) -> int:
    return main(["--inventory", str(inventory), "--sql-root", str(ROOT / "sql"), "diagnose",
                 "sqlserver-disk-test", "disk-growth", "--verbose", "--report", str(html)],
                provider=MemoryCredentialProvider(), driver=driver)


@pytest.mark.parametrize("family", ["2022", "2016", "2012", "2008r2"])
def test_sqlserver_disk_cli_html_json_share_native_evidence(tmp_path: Path, capsys: Any, family: str) -> None:
    inventory, html = tmp_path / "inventory.yaml", tmp_path / "sqlserver.html"
    driver = write_inventory(inventory, family)
    assert run_example(inventory, html, driver) == 0
    cli, page = capsys.readouterr().out, html.read_text(encoding="utf-8")
    (tmp_path / "sqlserver-cli.txt").write_text(cli, encoding="utf-8")
    details = json.loads(html.with_suffix(".json").read_text(encoding="utf-8"))["report"]["details"]
    files = [row for row in details["space"] if row["source"] == "disk_files"]
    assert [row["reclaim_upper_bound_bytes"] for row in files] == [GIB, None]
    assert all(row["tail_status"] == "NOT_VERIFIED" for row in files)
    assert "PRIMARY" in page and "仅有数据库级日志使用量" in page
    ref = details["space_reclaim"]["files"]
    assert "rows" not in ref
    assert ref["rows_ref"] == {"json_pointer": "/report/details/space", "where": {"source": "disk_files"}}
    assert page.count("D:/data/orders.mdf") == 1 and "3.00 GiB" in page
    assert details["log"]["log_reuse_wait_desc"] == "ACTIVE_TRANSACTION"
    other = details["other"]
    expected = "AVAILABLE" if family == "2022" else "UNSUPPORTED"
    assert other["vlf_status"] == expected
    assert driver.connection.executed.count("disk_vlf") == (1 if family == "2022" else 0)
    if family == "2022":
        tail = other["vlf_tail"]["files"][0]
        assert tail["estimated_tail_bytes"] == GIB and tail["last_active_offset_bytes"] == 8192
        assert tail["active_vlf_count"] == tail["tail_inactive_count"] == 1
        assert tail["initialized_unused_vlf_count"] == 1
        assert other["vlf_tail"]["rows"][0]["vlf_sequence_number"] == 83
        assert "最大尾部估算" in cli and "潜在回收估算" in page and "50.00%" in page
        assert 'class="vlf-bar"' in page and "其中初始化未用" in page
    assert details["log"]["source"] == ("disk_log_legacy" if family in {"2012", "2008r2"} else "disk_log")
    assert driver.connection.executed.count(details["log"]["source"]) == 1
    assert other["temp_sessions"][0]["active_internal_bytes"] == -131072
    assert other["transactions"][0]["transaction_id"] == 99
    assert details["dominant_space_category"] is None
    assert ("disk_temp_usage_legacy" in driver.connection.executed) is (family == "2008r2")
    assert ("disk_temp_usage" in driver.connection.executed) is (family != "2008r2")
    assert 'data-copy="SELECT 42 AS current_disk_context"' in page
    assert 'data-copy="SELECT 41 AS recent_disk_batch"' in page
    for value in ("orders_data", "ACTIVE_TRANSACTION", "96.00 MiB", "-128.00 KiB", "58.00 MiB",
                  "当前采样语句", "最近连接批处理", "事务起始语句未知"):
        assert value in cli and value in page
    assert ("ORDERS_AG" in page) is (family != "2008r2")


def test_sqlserver_vlf_capacity_conflict_keeps_both_snapshots(tmp_path: Path, capsys: Any) -> None:
    inventory, html = tmp_path / "inventory.yaml", tmp_path / "sqlserver-conflict.html"
    driver = write_inventory(inventory)
    driver.connection.results["disk_log"][0].update(log_used_bytes=1932735283, log_used_percent=90.0)
    assert run_example(inventory, html, driver) == 0
    cli, page = capsys.readouterr().out, html.read_text(encoding="utf-8")
    (tmp_path / "sqlserver-conflict-cli.txt").write_text(cli, encoding="utf-8")
    details = json.loads(html.with_suffix(".json").read_bytes())["report"]["details"]
    tail = details["other"]["vlf_tail"]
    assert tail["status"] == "PARTIAL" and tail["reason"] == "LOG_CAPACITY_CONFLICT"
    assert tail["capacity_conflict"] == {"observed_tail_bytes": GIB, "log_remaining_bytes": 214748365}
    assert tail["files"][0]["estimated_tail_bytes"] == GIB and details["log"]["log_used_bytes"] == 1932735283
    assert tail["rows"] == driver.connection.results["disk_vlf"]
    assert driver.connection.executed.count("disk_vlf") == driver.connection.executed.count("disk_log") == 1
    assert "容量证据冲突" in cli and "容量证据冲突" in page and "最大尾部估算" not in cli


@pytest.mark.parametrize(("collector", "code", "label", "exit_code"), [
    ("disk_temp_sessions", "42000", "权限不足", 0),
    ("disk_vlf", "HYT00", "超时", 0),
    ("disk_vlf", "42000", "权限不足", 0),
    ("disk_vlf", "HY000", "采集失败", 0),
    ("disk_log", "42000", "权限不足", 1),
])
def test_sqlserver_disk_failures_preserve_other_evidence(
    tmp_path: Path, capsys: Any, collector: str, code: str, label: str, exit_code: int,
) -> None:
    inventory, html = tmp_path / "inventory.yaml", tmp_path / "sqlserver.html"
    driver = write_inventory(inventory)
    error = {
        "42000": "[Microsoft][SQL Server] The server principal is not able to access the database. (916)",
        "HYT00": "[Microsoft][ODBC Driver 18 for SQL Server]Query timeout expired",
        "HY000": "[Microsoft][SQL Server] Synthetic DMV execution error (50000)",
    }[code]
    driver.connection.failures[collector] = RuntimeError(code, error)
    assert run_example(inventory, html, driver) == exit_code
    cli, page = capsys.readouterr().out, html.read_text(encoding="utf-8")
    details = json.loads(html.with_suffix(".json").read_text(encoding="utf-8"))["report"]["details"]
    assert collector in details["required_unavailable" if exit_code else "optional_unavailable"]
    assert details["other"]["transactions"][0]["transaction_id"] == 99
    assert label in cli and label in page
    assert sql_profile_for_disk("sqlserver_disk_2022").required == ("disk_files", "disk_log")

def test_sqlserver_disk_reused_sid_does_not_attach_sql_and_shared_transaction_is_counted_once(
    tmp_path: Path, capsys: Any,
) -> None:
    inventory, html = tmp_path / "inventory.yaml", tmp_path / "sqlserver.html"
    driver = write_inventory(inventory)
    rows = driver.connection.results
    rows["disk_transactions"].append({**rows["disk_transactions"][0], "session_id": 58})
    rows["connections"][0]["session_login_time"] = "2026-12-07T18:40:00"
    assert run_example(inventory, html, driver) == 0
    detail = json.loads(html.with_suffix(".json").read_text(encoding="utf-8"))["report"]["details"]["other"]
    assert detail["active_transaction_count"] == 1
    assert detail["transaction_session_link_count"] == 2
    assert len(detail["transaction_log_usage"]) == 1
    assert detail["transaction_log_usage"][0]["session_ids"] == [57, 58]
    assert detail["transaction_log_usage"][0]["transaction_log_used_bytes"] == 58 * 1024**2
    assert detail["transactions"][0]["current_sql_status"] == "IDENTITY_UNVERIFIED"
    assert "current_disk_context" not in html.read_text(encoding="utf-8")
    assert "recent_disk_batch" not in capsys.readouterr().out


def test_sqlserver_legacy_normalization_preserves_database_error(tmp_path: Path, capsys: Any) -> None:
    inventory, html = tmp_path / "inventory.yaml", tmp_path / "sqlserver.html"
    driver = write_inventory(inventory, "2012")
    driver.connection.failures["disk_log_legacy"] = RuntimeError("42000", "[SQL Server] Permission denied. (916)")
    assert run_example(inventory, html, driver) == 1
    detail = json.loads(html.with_suffix(".json").read_text(encoding="utf-8"))["report"]["details"]
    sample = next(row for row in detail["samples"] if row["source"] == "disk_log_legacy")
    assert sample["database_error"]["sqlstate"] == "42000"
    assert str(sample["database_error"]["vendor_code"]) == "916"
    assert all("916" in output for output in (capsys.readouterr().out, html.read_text(encoding="utf-8")))
