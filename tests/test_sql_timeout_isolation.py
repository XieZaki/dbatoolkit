"""SQL-TIMEOUT-ISOLATION-006. Fault injection only, without database drivers."""

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from test_disk_growth import FAMILY, RAW_VERSION, ROOT, instance, resolved_disk_profile, result
from test_slow_database_errors import _command
from test_sqlserver import FakeConnection, FakeDriver, MemoryCredentialProvider
from test_sqlserver_cross_database_locks import adapter_for, lock, sample

from dba import cli, mysql_slow, oracle_slow, postgresql_slow, slow
from dba.collectors import CollectorResult
from dba.core import DatabaseType
from dba.disk_growth import collect_disk_growth_phase
from dba.errors import ToolkitError
from dba.incident import build_incident_summary
from dba.registry import SqlScriptRegistry
from dba.reporting.disk_quality import disk_collection_section
from dba.settings import MySQLSettings, OracleSettings, PostgreSQLSettings, SQLServerSettings
from dba.slow_profiles import (
    emergency_collectors_for_adapter,
    optional_collectors_for_adapter,
    required_collectors_for_adapter,
)
from dba.sql_timeout import SqlDeadlineExpired
from dba.sqlserver_lock_metadata import enrich_lock_rows
from dba.versioning import PROFILE_RESOLVER, DetectedDatabaseVersion

ENGINES = {
    DatabaseType.SQLSERVER: (slow, SQLServerSettings),
    DatabaseType.ORACLE: (oracle_slow, OracleSettings),
    DatabaseType.MYSQL: (mysql_slow, MySQLSettings),
    DatabaseType.POSTGRESQL: (postgresql_slow, PostgreSQLSettings),
}


class Probe:
    def __init__(self, db: DatabaseType, fail: str, refuse: bool = False) -> None:
        self.instance = instance(db)
        self.registry = SqlScriptRegistry(ROOT / "sql")
        self.disk_growth_profile = resolved_disk_profile(db)
        self.slow_profile = PROFILE_RESOLVER.resolve(
            db, FAMILY[db], DetectedDatabaseVersion(RAW_VERSION[db], FAMILY[db]), "slow")
        self.settings = ENGINES[db][1]()
        self.calls: list[str] = []
        self.fail = fail
        self.refuse = refuse
        self._ready = True
        self.rac_enabled = False
        self.capabilities = {"rac_global_snapshot": True, "lock_evidence": True}
        self.statement_script = "active_requests"

    def get_server_version(self) -> str:
        assert self._ready
        return RAW_VERSION[self.instance.db_type]

    def connect(self) -> None:
        assert not self._ready
        self.calls.append("connect")
        if self.refuse:
            raise ToolkitError("PreflightFailed", "preflight password=hidden-value",
                               database_error={"vendor_code": "DENIED", "sqlstate": "42501",
                                               "message": "permission denied"})
        self._ready = True

    def execute_readonly(self, script: Any) -> CollectorResult:
        return self.collect(script.metadata.name)

    def collect(self, name: str) -> CollectorResult:
        assert self._ready, "attempted to reuse a discarded connection"
        assert name not in self.calls, "a failed or completed SQL slot was retried"
        self.calls.append(name)
        if name == self.fail:
            self._ready = False
            return replace(result(name, success=False), error_type="FetchTimeout",
                           error_message="client deadline", database_error={
                               "error_category": "TIMEOUT", "vendor_code": "TIMEOUT_CODE",
                               "timeout": {"execution_phase": "Fetch", "cancellation_status": "UNKNOWN"}})
        return result(name)


def install_slots(monkeypatch: pytest.MonkeyPatch, module: Any) -> None:
    def slot(name: str) -> Any:
        class Slot:
            def __init__(self, target: Probe):
                self.target = target

            def collect(self, asset: Any) -> CollectorResult:
                return self.target.collect(name)
        return Slot

    for name in module._STAGED_COLLECTORS:
        monkeypatch.setitem(module._STAGED_COLLECTORS, name, slot(name))


def check_errors(samples: list[dict[str, Any]], field: str, fail: str) -> None:
    errors = [s for s in samples if not s["success"]]
    assert [s[field] for s in errors] == [fail, "reconnect"]
    assert errors[0]["collection_status"] == "TIMEOUT"
    assert errors[0]["database_error"]["timeout"]["cancellation_status"] == "UNKNOWN"
    assert errors[1]["error_type"] == "PreflightFailed"
    assert errors[1]["database_error"]["sqlstate"] == "42501"
    assert errors[1]["database_error"]["vendor_code"] == "DENIED"
    assert "hidden-value" not in str(samples)


@pytest.mark.parametrize("db", ENGINES)
@pytest.mark.parametrize("refuse", [False, True])
def test_slow_core_boundary(db: DatabaseType, refuse: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    module = ENGINES[db][0]
    install_slots(monkeypatch, module)
    target = Probe(db, "transactions", refuse)
    names = emergency_collectors_for_adapter(target)
    first = module.collect_slow_phase(target, names)
    assert first[-1].collector_name == "transactions" and not first[-1].success
    assert "connect" not in target.calls
    full = required_collectors_for_adapter(target, ()) + optional_collectors_for_adapter(target)
    final = module.collect_slow_phase(target, full, first)
    assert final[:len(first)] == first
    assert target.calls.count("connect") == 1
    params = {} if db == DatabaseType.ORACLE else {"version": RAW_VERSION[db]}
    report = module.build_slow_phase_report(target, final, emergency=False, **params)
    assert report.details["full_profile_evidence_complete"] is False
    assert build_incident_summary(report).data_completeness != "COMPLETE"
    independent = {DatabaseType.SQLSERVER: "connections", DatabaseType.POSTGRESQL: "long_running",
                   DatabaseType.ORACLE: "session_metrics", DatabaseType.MYSQL: "blocking"}[db]
    if refuse:
        check_errors(report.details["samples"], "collector", target.fail)
        assert target.calls[-1] == "connect"
        assert report.details["collection_skips"][independent]["status"] == "NOT_EXECUTED"
        assert module.collect_slow_phase(target, full, final) == final
        assert target.calls.count("connect") == 1
    else:
        assert target.calls.index(independent) > target.calls.index("connect")
        assert any(s.success and s.collector_name == independent for s in final)
        if db == DatabaseType.MYSQL:
            assert report.details["collection_skips"]["recent_statements"]["status"] == "DEPENDENCY_FAILED"


@pytest.mark.parametrize("db", [DatabaseType.POSTGRESQL, DatabaseType.ORACLE])
def test_slow_blocking_failure_skips_only_dependents(db: DatabaseType, monkeypatch: pytest.MonkeyPatch) -> None:
    module = ENGINES[db][0]
    install_slots(monkeypatch, module)
    target = Probe(db, "blocking")
    first = module.collect_slow_phase(target, emergency_collectors_for_adapter(target))
    final = module.collect_slow_phase(target, optional_collectors_for_adapter(target), first)
    assert "blocking_locks" not in target.calls
    assert target.calls.count("connect") == 1 and final[-1].success
    params = {} if db == DatabaseType.ORACLE else {"version": RAW_VERSION[db]}
    report = module.build_slow_phase_report(target, final, emergency=False, **params)
    gap = report.details["collection_skips"]["blocking_locks"]
    assert gap["status"] == "DEPENDENCY_FAILED" and gap["source"] == "blocking"


@pytest.mark.parametrize("db", ENGINES)
@pytest.mark.parametrize("refuse", [True, False])
def test_disk_recovery_crosses_phase_once(db: DatabaseType, refuse: bool) -> None:
    fail = {DatabaseType.POSTGRESQL: "disk_archiver", DatabaseType.MYSQL: "disk_binlogs",
            DatabaseType.SQLSERVER: "disk_transactions", DatabaseType.ORACLE: "disk_fra"}[db]
    target: Any = Probe(db, fail, refuse)
    first = collect_disk_growth_phase(target, emergency=True)
    final = collect_disk_growth_phase(target, emergency=False, existing=first._collector_results)
    assert target.calls.count("connect") == 1
    assert target.calls.count(fail) == 1
    assert final.details["samples"][0] == first.details["samples"][0]
    assert final.details["samples"][0]["success"]
    assert build_incident_summary(final).data_completeness != "COMPLETE"
    if refuse:
        check_errors(final.details["samples"], "source", fail)
        assert target.calls[-1] == "connect"
        assert any(s["status"] == "NOT_EXECUTED" for s in final.details["collection_skips"].values())
        section = disk_collection_section(final, "PARTIAL")
        assert "未执行" in str(section) and "DENIED" in str(section)
        assert "hidden-value" not in str(section)
    else:
        assert target.calls[-1] != "connect"
        assert final.details["samples"][-1]["success"]
    if db == DatabaseType.SQLSERVER:
        for slot in ("active_requests", "connections"):
            assert slot not in target.calls
            assert final.details["collection_skips"][slot]["status"] == "DEPENDENCY_FAILED"


def test_disk_tail_dependency_preserves_independent_evidence() -> None:
    target: Any = Probe(DatabaseType.ORACLE, "disk_reclaim_files")
    final = collect_disk_growth_phase(target, emergency=False)
    assert "disk_reclaim_tail_segments" not in target.calls
    assert target.calls[-2:] == ["connect", "replication_metrics"]
    assert final.details["collection_skips"]["disk_reclaim_tail_segments"]["source"] == target.fail
    assert final.details["space_reclaim"]["tail_segments"]["status"] == "NOT_EXECUTED"


def test_lock_metadata_reconnect_failure_stops_without_losing_raw_rows() -> None:
    rows = [lock(55, "X", "GRANT", database_id=i) for i in (5, 6, 7)]
    adapter = adapter_for(rows)
    adapter.execute_lock_metadata.side_effect = ToolkitError("FetchTimeout", "timeout")
    adapter.connect.side_effect = ToolkitError("PreflightFailed", "preflight")
    enriched = enrich_lock_rows(adapter, sample("lock_resources", rows))
    adapter.connect.assert_called_once()
    adapter.execute_lock_metadata.assert_called_once()
    assert [row["metadata_status"] for row in enriched.rows] == [
        "FAILED", "RECONNECT_FAILED", "NOT_EXECUTED_RECONNECT_FAILED"]
    assert enriched.rows[1]["metadata_error"]["error_type"] == "PreflightFailed"
    assert enriched.row_count == 3


@pytest.mark.parametrize(("refuse", "console"), [(False, False), (True, False), (True, True)])
def test_cli_fresh_preflight_and_same_report(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                             refuse: bool, console: bool) -> None:
    original = FakeConnection()
    original.failures["active_requests"] = SqlDeadlineExpired("Execute")
    fresh = FakeConnection()
    fresh.results.update(transactions=[], connections=[])
    if refuse:
        fresh.failures["monitor_capabilities"] = Exception("42000", "Recheck access denied (229)")

    class Driver(FakeDriver):
        def __init__(self) -> None:
            super().__init__()
            self.available = [original, fresh]

        def connect(self, connection_string: str, **kwargs: Any) -> FakeConnection:
            assert self.available, "must not attempt another recovery"
            connection = self.available.pop(0)
            if connection is fresh:
                assert original.closed
            return connection

    driver = Driver()
    command = _command(tmp_path, "sqlserver", json_mode=not console)
    assert cli.main(command, provider=MemoryCredentialProvider(), driver=driver) == 1
    output = capsys.readouterr().out
    document = json.loads((tmp_path / "slow.json").read_bytes())
    if console:
        assert "重连或预检失败，后续采集停止" in output
    else:
        assert document == json.loads(output)
    html = (tmp_path / "slow.html").read_text(encoding="utf8")
    details = document["report"]["details"]
    assert details["all_sessions"][0]["session_id"] == 51
    assert document["collector_name"] == "active_requests"
    assert document["error_type"] == "ExecuteTimeout"
    assert original.executed[-1] == "active_requests"
    assert driver.available == [] and fresh.closed
    assert "active_requests" not in fresh.executed
    assert "active_sessions" not in fresh.executed
    assert "monitor_capabilities" in fresh.executed
    if refuse:
        assert fresh.executed[-1] == "monitor_capabilities"
        assert details["samples"][-1]["collector"] == "reconnect"
        assert details["samples"][-1]["database_error"]["vendor_code"] == 229
        assert details["collection_skips"]["transactions"]["status"] == "NOT_EXECUTED"
        assert "重连或预检失败" in html and "229" in html
    else:
        assert fresh.executed.index("monitor_permissions") < fresh.executed.index("transactions")
        assert "connections" in fresh.executed
        assert "collection_skips" not in details
    assert document["incident_summary"]["data_completeness"] != "COMPLETE"


@pytest.mark.parametrize("db", [DatabaseType.MYSQL, DatabaseType.POSTGRESQL])
def test_disk_required_error_does_not_retry_on_second_pass(db: DatabaseType) -> None:
    source = "disk_schemas" if db == DatabaseType.MYSQL else "disk_database"
    target: Any = Probe(db, source)
    first = collect_disk_growth_phase(target, emergency=True)
    assert target.calls == [source]
    assert first.details["collection_skips"]["disk_transactions"]["status"] == "NOT_EXECUTED"
    final = collect_disk_growth_phase(target, emergency=False, existing=first._collector_results)
    assert target.calls[:2] == [source, "connect"] and target.calls.count("connect") == 1
    assert any(s["success"] and s["source"] == "disk_transactions" for s in final.details["samples"])
    assert final.details["required_unavailable"] == [source]
    assert "collection_skips" not in final.details
    assert final.details["full_profile_evidence_status"] == "INCOMPLETE"


def test_legacy_log_normalization_retains_database_error() -> None:
    target: Any = Probe(DatabaseType.SQLSERVER, "disk_log_legacy")
    target.disk_growth_profile = resolved_disk_profile(DatabaseType.SQLSERVER, "2008r2", "10.50.6000.34")
    report = collect_disk_growth_phase(target, emergency=False)
    log = next(s for s in report.details["samples"] if s["source"] == "disk_log_legacy")
    assert log["collection_status"] == "TIMEOUT"
    assert log["database_error"]["vendor_code"] == "TIMEOUT_CODE"
    assert log["database_error"]["timeout"]["execution_phase"] == "Fetch"
    assert target.calls.count("connect") == 1
    assert target.calls.index("disk_tempdb") > target.calls.index("connect")


def test_mysql_truncated_stream_needs_fresh_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    target: Any = Probe(DatabaseType.MYSQL, "unused")
    install_slots(monkeypatch, mysql_slow)
    target._ready = False
    first = (result("active_sessions", truncated=True),)
    final = mysql_slow.collect_slow_phase(target, ("active_sessions", "transactions"), first)
    assert target.calls == ["connect", "transactions"]
    assert final[0].truncated and final[1].success
