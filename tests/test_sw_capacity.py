"""Oracle Slow supplementary capacity, offline fake drivers and synthetic rows."""

import json
from dataclasses import asdict
from pathlib import Path

import pytest
import yaml
from test_oracle import _connected_oracle_slow_adapter, fixture
from test_slow_workbench_production import INSTANCE, sample, views

from dba.cli import main
from dba.core import DatabaseType
from dba.credentials import CredentialProvider
from dba.oracle_collectors import SessionCapacityCollector
from dba.oracle_slow import build_slow_report
from dba.presentation import render_emergency_triage, render_json
from dba.settings import OracleSettings
from dba.versioning import PROFILE_RESOLVER, normalize_version

ROOT = Path(__file__).resolve().parents[1]
PDB = {"inst_id": 1, "con_id": 3, "current_con_id": 3, "current_con_name": "SAMPLEPDB",
       "resource_name": "sessions", "current_utilization": 8, "limit_value": "  200", "max_utilization": 99}
CDB = {**PDB, "con_id": 0, "current_utilization": 120, "limit_value": "400"}


def capacity_views(rows=(), *, version="19.0", **conditions):
    results = (sample("active_sessions", [{"inst_id": 1, "sid": 103, "serial_number": 42}]),
               sample("active_requests"), sample("transactions"), sample("blocking"),
               sample("session_capacity", rows, **conditions))
    report = build_slow_report(INSTANCE, results, OracleSettings(), version,
                               optional_collectors=("session_capacity",))
    details = json.loads(render_json(asdict(report)))["details"]
    capacity = details["session_capacity"]
    assert capacity["rows"] == list(rows)
    if capacity["status"] != "AVAILABLE":
        assert details["data_visibility"] == "PARTIAL"
    assert details["incomplete"] is False
    _, html = views(report)
    cli = render_emergency_triage(report, capture_started_at="test")
    return capacity, (html, cli)


@pytest.mark.parametrize("rows", [[PDB], [CDB, PDB], [PDB, CDB]])
def test_current_pdb_is_selected_by_context_without_summing_or_using_peak(rows):
    cap, outputs = capacity_views(rows)
    assert (cap["inst_id"], cap["con_id"], cap["total"], cap["maximum"]) == (1, 3, 8, "  200")
    assert cap["status"] == "AVAILABLE"
    for text in outputs:
        assert "INST_ID=1" in text and "PDB CON_ID=3" in text and "SAMPLEPDB" in text
        assert "总会话数：8" in text and "数据库最大会话数：200" in text
        if len(rows) == 2:
            assert "CDB CON_ID=0 已用/上限 120/400" in text


@pytest.mark.parametrize(("rows", "status", "expected"), [
    ([], "EMPTY", "无可见记录"),
    ([{**PDB, "inst_id": 2}], "INSTANCE_CONFLICT", "实例不一致"),
    ([PDB, {**CDB, "inst_id": 2}], "INSTANCE_CONFLICT", "实例不一致"),
    ([PDB, PDB], "UNVERIFIED", "身份未核验"),
    ([{**PDB, "inst_id": None}], "UNVERIFIED", "身份未核验"),
    ([{**PDB, "con_id": None}], "UNVERIFIED", "身份未核验"),
    ([{**PDB, "current_con_id": None}], "AMBIGUOUS", "范围未核验"),
    ([{**CDB, "current_con_id": None}], "AMBIGUOUS", "范围未核验"),
    ([{**PDB, "current_con_id": 9}], "CONTAINER_CONFLICT", "容器不一致"),
    ([{**row, "current_con_id": None} for row in (CDB, PDB)], "AMBIGUOUS", "范围未核验"),
])
def test_unresolved_capacity_stays_unavailable(rows, status, expected):
    cap, outputs = capacity_views(rows)
    assert cap["status"] == status and cap["total"] is cap["maximum"] is None
    for text in outputs:
        assert expected in text
        if len(rows) == 2 and status == "INSTANCE_CONFLICT":
            assert "INST_ID=1" in text and "INST_ID=2" in text


def test_truncation_and_permission_failure_are_not_zero():
    cap, outputs = capacity_views([PDB], truncated=True)
    assert cap["status"] == "TRUNCATED" and cap["total"] is cap["maximum"] is None
    assert all("采样截断" in text and "CON_ID=3" in text for text in outputs)
    cap, outputs = capacity_views(success=False, error_type="QueryDenied",
                                  database_error={"vendor_code": "ORA-01031",
                                                  "error_category": "PERMISSION_DENIED"})
    assert cap["status"] == "PERMISSION_DENIED" and cap["total"] is cap["maximum"] is None
    assert all("功能受限" in text and "ORA-01031" in text for text in outputs)


def test_capacity_timeout_retains_phase_and_cancel_status():
    timeout = {"script_path": "oracle/session_capacity.sql", "execution_phase": "Fetch",
               "elapsed_ms": 5007, "effective_timeout_seconds": 5, "cancellation_status": "UNKNOWN"}
    cap, (_, cli) = capacity_views(success=False, error_type="FetchTimeout",
                                   database_error={"vendor_code": "DPY-4024", "error_category": "TIMEOUT",
                                                   "timeout": timeout})
    assert cap["status"] == "TIMEOUT" and cap["total"] is None
    assert all(v in cli for v in ("DPY-4024", "采集超时", "Fetch", "5007", "有效超时 s 5", "取消状态 UNKNOWN"))


def test_legacy_non_cdb_zero_unlimited_and_null_are_distinct():
    legacy = {"inst_id": 1, "current_utilization": 0, "limit_value": "UNLIMITED"}
    cap, outputs = capacity_views([legacy], version="11.2.0.4")
    assert cap["total"] == 0 and cap["con_id"] is None
    for text in outputs:
        assert "INST_ID=1 · 非 CDB" in text and "总会话数：0" in text and "数据库最大会话数：不限" in text
    cap, outputs = capacity_views([{**PDB, "limit_value": None}])
    assert cap["status"] == "PARTIAL" and cap["total"] == 8
    assert all("数据库最大会话数：NULL" in text for text in outputs)


@pytest.mark.parametrize("version", ["11.2.0.4", "12.1.0.2", "12.2.0.1", "18.0", "19.0", "21.0", "23.0", "23.26"])
def test_capacity_registry_version_routes_keep_canonical_collector(version):
    adapter, driver = _connected_oracle_slow_adapter()
    try:
        detected = normalize_version(DatabaseType.ORACLE, version)
        adapter.slow_profile = PROFILE_RESOLVER.resolve(
            DatabaseType.ORACLE, detected.normalized_family, detected, "slow")
        legacy = detected.normalized_family == "11gr2"
        script_name = "session_capacity_11g" if legacy else "session_capacity"
        script = adapter.registry.get(script_name, DatabaseType.ORACLE)
        assert ("con_id" in script.text.lower()) is not legacy
        assert "current_utilization" in script.text and "limit_value" in script.text
        assert "max_utilization" not in script.text and not script.text.rstrip().endswith(";")
        driver.connection.sql_names[script.text] = script_name
        driver.connection.data[script_name] = [PDB] if not legacy else [{"inst_id": 1}]
        result = SessionCapacityCollector(adapter).collect(adapter.instance)
        assert result.success and result.collector_name == "session_capacity"
        assert driver.connection.calls[-1][0] == script_name
    finally:
        adapter.disconnect()


def test_only_global_row_keeps_native_scope_when_connected_to_pdb():
    cap, outputs = capacity_views([CDB])
    assert cap["con_id"] == 0 and cap["current_con_id"] == 3
    assert cap["total"] == 120 and cap["maximum"] == "400"
    for text in outputs:
        assert "CDB 全库 CON_ID=0（连接 CON_ID=3）" in text
        assert "PDB CON_ID=3" not in text


@pytest.mark.parametrize(("rows", "status", "expected"), [
    ([PDB, CDB], "COMPLETE", "INST_ID=1 · PDB CON_ID=3"),
    ([PDB], "PARTIAL", "ORA-01031"),
    ([PDB, CDB, PDB], "PARTIAL", "采样截断"),
    ([], "PARTIAL", "无可见记录"),
])
def test_slow_cli_emits_capacity_after_supplemental_phase_without_blocking(
    tmp_path, capsys, monkeypatch, rows, status, expected,
):
    instance, _, source, driver = fixture()

    class FixtureProvider(CredentialProvider):
        def get_credential(self, alias):
            return source.get_credential(alias)

    # A stable triage classification must still print the supplemental capacity once.
    if not rows:
        monkeypatch.setattr("dba.cli._triage_summary_fingerprint", lambda *_: ())
    driver.connection.data["session_capacity"] = rows
    if expected == "ORA-01031":
        driver.connection.fail["session_metrics"] = RuntimeError("ORA-01031: insufficient privileges")
    inventory = tmp_path / "inventory.yaml"
    inventory.write_text(yaml.safe_dump({"databases": [
        {**asdict(instance), "db_type": "oracle", "version_family": "19c"}]}), encoding="utf-8")
    path = tmp_path / "synthetic.html"
    assert main(["--inventory", str(inventory), "--sql-root", str(ROOT / "sql"),
                 "diagnose", instance.id, "slow", "--report", str(path)],
                provider=FixtureProvider(), driver=driver) == 0
    cli = capsys.readouterr().out
    html = path.read_text(encoding="utf-8")
    details = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))["report"]["details"]
    assert details["session_capacity"]["rows"] == rows
    assert details["full_profile_evidence_status"] == status
    assert cli.count("数据库最大会话数：") == 1
    assert "无额外补充查询" not in cli and "补充证据：无额外查询" not in cli
    assert expected in html and expected in cli
    if expected == "ORA-01031":
        assert cli.count(expected) == 1 and "会话资源：功能受限" in cli
        assert "操作失败" not in cli and "ORA-01031" in str(details["samples"])
