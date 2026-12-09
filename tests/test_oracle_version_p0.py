"""Oracle SQL termination and fail-closed version routing regressions."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from test_mysql import INSTANCE as MYSQL_INSTANCE
from test_mysql_disk_growth import example_driver
from test_oracle_disk_growth import ROOT, run_example, write_inventory, write_settings
from test_sqlserver import MemoryCredentialProvider

from dba.cli import main
from dba.core import DatabaseType
from dba.disk_growth_profiles import sql_profile_for_disk
from dba.errors import ToolkitError
from dba.inventory import ValidationError
from dba.registry import SqlScriptRegistry
from dba.security import check_sql
from dba.versioning import PROFILE_RESOLVER, VersionStatus, resolve_profile_for_adapter


def test_oracle_formal_registry_accepts_every_driver_ready_script() -> None:
    registry = SqlScriptRegistry(ROOT / "sql")
    oracle_paths = sorted((ROOT / "sql" / "oracle").glob("*.sql"))
    assert oracle_paths
    for path in oracle_paths:
        script = registry.load(path)
        registry.authorize(script, DatabaseType.ORACLE)
        assert not script.text.rstrip().endswith((";", "/"))


@pytest.mark.parametrize("suffix", [";", "; -- comment", "\n/", " / /* trailing comment */"])
def test_oracle_client_terminator_rejected(suffix: str) -> None:
    with pytest.raises(ValidationError, match="omit SQL client statement terminators"):
        check_sql("SELECT 1 FROM dual" + suffix, DatabaseType.ORACLE)


def test_oracle_quote_comment_and_division_are_not_terminators() -> None:
    check_sql("SELECT q'[; /]', 8 / /* ; */ 2 FROM dual -- ; /", DatabaseType.ORACLE)
    check_sql("SELECT VERSION() AS raw_version;", DatabaseType.MYSQL)


@pytest.mark.parametrize(("version", "profile_id"), [
    ("12.1.0.2.0", "oracle_disk_12c_121"),
    ("12.2.0.1.0", "oracle_disk_12c_122"),
])
def test_oracle_12c_disk_version_uses_reviewed_subversion_profile(
    tmp_path: Path, version: str, profile_id: str,
) -> None:
    inventory, settings, html = [tmp_path / name for name in ("inventory.yaml", "settings.yaml", "report.html")]
    driver = write_inventory(inventory)
    write_settings(settings)
    source = yaml.safe_load(inventory.read_text(encoding="utf-8"))
    source["databases"][0]["version_family"] = "12c"
    inventory.write_text(yaml.safe_dump(source), encoding="utf-8")
    driver.connection.data["version_detect"] = [{"raw_version": f"Oracle Database 12c Enterprise Edition Release {version}"}]
    if profile_id == "oracle_disk_12c_121":
        script = SqlScriptRegistry(ROOT / "sql").get("disk_temp", DatabaseType.ORACLE)
        driver.connection.sql_names[script.text] = "disk_temp"
        driver.connection.data["disk_temp"] = driver.connection.data["disk_temp_instance"]
    assert run_example(inventory, html, driver, settings) == 0
    payload = json.loads(html.with_suffix(".json").read_bytes())
    assert payload["version_profile"]["version_status"] == "VERIFIED"
    assert payload["version_profile"]["sql_profile_id"] == profile_id


def test_oracle_failed_version_preserves_driver_error_across_reports(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    inventory, settings, html = [tmp_path / name for name in ("inventory.yaml", "settings.yaml", "report.html")]
    driver = write_inventory(inventory)
    write_settings(settings)
    source = yaml.safe_load(inventory.read_text(encoding="utf-8"))
    source["databases"][0]["version_family"] = "12c"
    inventory.write_text(yaml.safe_dump(source), encoding="utf-8")
    driver.connection.fail["version_detect"] = RuntimeError("ORA-00933: SQL command not properly ended")
    assert run_example(inventory, html, driver, settings) == 1
    capture = capsys.readouterr()
    assert "ORA-00933" in capture.out and "Traceback" not in capture.out + capture.err
    failure = json.loads(html.with_suffix(".json").read_bytes())
    assert failure["success"] is False
    assert failure["error_type"] == "VersionVerificationRequired"
    assert failure["error"]["vendor_code"] == "ORA-00933"
    assert "ORA-00933" in html.read_text(encoding="utf-8")
    assert set(name for name, _ in driver.connection.calls).isdisjoint(
        sql_profile_for_disk("oracle_disk_12c_121").ordered_scripts)


def test_mysql_80_detection_failure_has_no_minor_fallback(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    inventory, html = tmp_path / "inventory.yaml", tmp_path / "report.html"
    inventory.write_text(yaml.safe_dump({"databases": [
        {**vars(MYSQL_INSTANCE), "db_type": "mysql", "version_family": "8.0"},
    ]}), encoding="utf-8")
    driver = example_driver()
    driver.connection.failures["version_detect"] = Exception(1227, "Synthetic version-read denied")
    assert main(["--inventory", str(inventory), "--sql-root", str(ROOT / "sql"), "diagnose",
                 MYSQL_INSTANCE.id, "disk-growth", "--report", str(html)],
                provider=MemoryCredentialProvider(), driver=driver) == 1
    capture = capsys.readouterr()
    assert "1227" in capture.out and "Traceback" not in capture.out + capture.err
    failure = json.loads(html.with_suffix(".json").read_bytes())
    assert failure["error_type"] == "VersionVerificationRequired" and failure["success"] is False
    assert str(failure["error"]["vendor_code"]) == "1227"
    assert "disk_schemas" not in driver.connection.executed


@pytest.mark.parametrize(("db_type", "family"), [(DatabaseType.MYSQL, "8.0"), (DatabaseType.ORACLE, "12c")])
def test_unverified_route_returns_no_sql_profile(db_type: DatabaseType, family: str) -> None:
    profile = PROFILE_RESOLVER.resolve(db_type, family, None, "disk-growth")
    assert profile.version_status == VersionStatus.UNVERIFIED
    assert profile.sql_profile_id is None and profile.runtime_variant is None


def test_adapter_boundary_converts_missing_verified_route() -> None:
    from test_versioning import FakeExecutor

    executor = FakeExecutor({"raw_version": "8.0.22"})
    adapter = SimpleNamespace(instance=SimpleNamespace(db_type=DatabaseType.MYSQL, version_family="8.0"),
                              registry=SqlScriptRegistry(ROOT / "sql"), execute_readonly=executor.execute_readonly)
    with pytest.raises(ToolkitError, match="No explicit diagnostic profile route") as caught:
        resolve_profile_for_adapter(adapter, "unregistered-feature")
    assert caught.value.error_type == "ProfileResolutionError"
