"""Cross-database catalog binding and evidence isolation, without a database."""

from dataclasses import replace
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
from test_slow import edge, sample
from test_sqlserver import FakeConnection, FakeDriver, MemoryCredentialProvider
from test_sqlserver_lock_resources import HOBT, TABLE, _blocking_report, lock

from dba.core import DatabaseInstance, DatabaseType
from dba.credentials import Mode
from dba.errors import ToolkitError
from dba.incident import build_incident_summary
from dba.registry import SqlScriptRegistry
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.sqlserver import SQLServerAdapter
from dba.sqlserver_lock_metadata import enrich_lock_rows
from dba.sqlserver_locks import build_lock_evidence

ROOT = Path(__file__).resolve().parents[1]


def adapter_for(rows: list[dict[str, Any]]) -> Any:
    adapter = Mock()
    adapter.registry = SqlScriptRegistry(ROOT / "sql")
    def execute(_script: Any, *, database_id: int, database_name: str,
                resources: tuple[tuple[str, int], ...]) -> Any:
        matches = [{"resource_type": kind, "associated_entity_id": entity,
                    "metadata_database_id": database_id, **TABLE}
                   for kind, entity in resources]
        return sample("lock_metadata", matches)
    adapter.execute_lock_metadata.side_effect = execute
    return adapter


@pytest.mark.parametrize("kind", ["KEY", "PAGE", "RID", "HOBT", "OBJECT", "ALLOCATION_UNIT"])
def test_master_connection_uses_resource_database_catalog(kind: str) -> None:
    entity = 1077578877 if kind == "OBJECT" else HOBT
    rows = [lock(55, "X", "GRANT", kind, entity=entity, connection_db=1),
            lock(56, "U", "CONVERT", kind, entity=entity, connection_db=1)]
    adapter = adapter_for(rows)
    if kind == "ALLOCATION_UNIT":
        original = adapter.execute_lock_metadata.side_effect
        def allocation(*args: Any, **kwargs: Any) -> Any:
            result = original(*args, **kwargs)
            return replace(result, rows=tuple({**r, "allocation_unit_type": 1} for r in result.rows))
        adapter.execute_lock_metadata.side_effect = allocation
    enriched = enrich_lock_rows(adapter, sample("lock_resources", rows))
    item = build_lock_evidence(enriched.rows, collected=True, success=True, truncated=False)["resources"][0]
    assert item["resource"]["database_id"] == 5 and item["resource"]["associated_entity_id"] == entity
    assert item["object"]["object_id"] == 1077578877 and item["object"]["index_id"] == 1
    assert item["object"]["partition_number"] == 1 and item["object"]["metadata_scope"] == "RESOURCE_DATABASE"
    assert item["resolution"] == "RESOLVED"
    assert adapter.execute_lock_metadata.call_count == 1  # Two rows, one database/resource batch.


def test_database_error_preserves_other_database_and_raw_lock() -> None:
    rows = [lock(55, "X", "GRANT", connection_db=1),
            lock(65, "X", "GRANT", database_id=9, connection_db=1)]
    adapter = adapter_for(rows)
    original = adapter.execute_lock_metadata.side_effect
    def execute(*args: Any, **kwargs: Any) -> Any:
        if kwargs["database_id"] == 5:
            return sample("lock_metadata", [], success=False, error_type="PermissionDenied",
                          error_message="SQL Server error 916: target database access denied")
        return original(*args, **kwargs)
    adapter.execute_lock_metadata.side_effect = execute
    enriched = enrich_lock_rows(adapter, sample("lock_resources", rows))
    assert enriched.success and enriched.row_count == 2
    assert enriched.rows[0]["metadata_error"]["error_type"] == "PermissionDenied"
    assert enriched.rows[0]["resource_associated_entity_id"] == HOBT
    assert enriched.rows[1]["metadata_database_id"] == 9
    adapter.connect.assert_called_once()


@pytest.mark.parametrize("mode", ["missing", "duplicate", "wrong_database", "truncated"])
def test_missing_ambiguous_or_rebound_catalog_identity_is_unresolved(mode: str) -> None:
    rows = [lock(55, "X", "GRANT", connection_db=1)]
    adapter = adapter_for(rows)
    metadata = {"resource_type": "KEY", "associated_entity_id": HOBT,
                "metadata_database_id": 6 if mode == "wrong_database" else 5, **TABLE}
    adapter.execute_lock_metadata.side_effect = None
    adapter.execute_lock_metadata.return_value = sample(
        "lock_metadata", [] if mode == "missing" else [metadata] * (2 if mode == "duplicate" else 1),
        truncated=mode == "truncated")
    enriched = enrich_lock_rows(adapter, sample("lock_resources", rows))
    result = build_lock_evidence(enriched.rows, collected=True, success=True, truncated=False)
    assert result["status"] == "PARTIAL" and not result["complete"]
    assert result["resources"][0]["object"]["object_id"] is None


def test_zero_raw_locks_with_key_wait_is_partial_in_json_and_html() -> None:
    report = _blocking_report(sample("lock_resources", []))
    locks = report.details["lock_resources"]
    assert locks["dmv_status"] == "COMPLETE" and locks["status"] == "PARTIAL"
    assert locks["raw_row_count"] == 0 and locks["unmatched_lock_waits"] == [56]
    summary = build_incident_summary(report)
    assert summary.data_completeness == "PARTIAL"
    page = HtmlReportRenderer().render(build_report_model(report, summary))
    assert 'id="lock-resource-evidence"' in page and str(HOBT) in page
    assert report.details["blocking_graph"]["roots"] == [55]


def test_stale_key_wait_and_task_address_evidence() -> None:
    rows = [lock(56, "S", "WAIT", entity=HOBT + 1, **TABLE,
                 lock_owner_address="0x1234", waiting_task_resource_address="0x1234", waiting_task_session_id=56)]
    request = edge(56, 55, wait_type="LCK_M_S", wait_resource=f"KEY: 5:{HOBT} (8194443284a0)")
    result = build_lock_evidence(rows, collected=True, success=True, truncated=False, requests=[request])
    assert result["unmatched_lock_waits"] == [56] and result["waiting_task_matches"] == 1
    assert result["resources"][0]["resource"]["associated_entity_id"] == HOBT + 1


def test_no_blocking_empty_raw_rows_are_complete() -> None:
    result = build_lock_evidence([], collected=True, success=True, truncated=False)
    assert result["complete"] and result["status"] == "COMPLETE"


def test_controlled_identifier_quoting_and_registry_authorization() -> None:
    instance = DatabaseInstance("test", "Test", DatabaseType.SQLSERVER, "test.invalid", 1433,
                                "example", database="master")
    driver = FakeDriver()
    adapter = SQLServerAdapter(instance, MemoryCredentialProvider(), SqlScriptRegistry(ROOT / "sql"),
                               mode=Mode.DEVELOPMENT, driver=driver)
    script = adapter.registry.get("lock_metadata")
    name = "Lab]Name; SELECT 9--"
    rendered = script.text.replace("[__LOCK_DATABASE__]", "[Lab]]Name; SELECT 9--]")
    driver.connection.scripts[rendered] = "lock_metadata"
    driver.connection.results["lock_metadata"] = []
    with adapter:
        result = adapter.execute_lock_metadata(script, database_id=5, database_name=name, resources=(("KEY", HOBT),))
        assert result.success
        parameters = driver.connection.bound_parameters[-1]
        assert parameters[1:] == (name, name, 5) and str(HOBT) in str(parameters[0])
        with pytest.raises(ToolkitError, match="controlled database"):
            adapter.execute_readonly(script)
    assert instance.database == "master" and driver.connection.closed


def test_two_databases_with_identical_hobt_keep_distinct_objects() -> None:
    rows = [lock(55, "X", "GRANT", connection_db=1),
            lock(65, "X", "GRANT", database_id=9, connection_db=1)]
    adapter = adapter_for(rows)
    original = adapter.execute_lock_metadata.side_effect
    def execute(*args: Any, **kwargs: Any) -> Any:
        result = original(*args, **kwargs)
        return replace(result, rows=tuple({**row, "resolved_object_id": kwargs["database_id"] * 101,
                                         "index_id": kwargs["database_id"]} for row in result.rows))
    adapter.execute_lock_metadata.side_effect = execute
    result = enrich_lock_rows(adapter, sample("lock_resources", rows))
    assert [(r["resource_database_id"], r["resource_associated_entity_id"], r["resolved_object_id"], r["index_id"])
            for r in result.rows] == [(5, HOBT, 505, 5), (9, HOBT, 909, 9)]
    assert adapter.execute_lock_metadata.call_count == 2


def test_catalog_invisibility_preserves_native_resource_without_fabricated_names() -> None:
    rows = [lock(55, "X", "GRANT", connection_db=1)]
    adapter = adapter_for(rows)
    adapter.execute_lock_metadata.side_effect = None
    adapter.execute_lock_metadata.return_value = sample("lock_metadata", [{
        "resource_type": "KEY", "associated_entity_id": HOBT, "metadata_database_id": 5,
        "resolved_object_id": None, "object_name": None, "index_id": None}])
    enriched = enrich_lock_rows(adapter, sample("lock_resources", rows))
    result = build_lock_evidence(enriched.rows, collected=True, success=True, truncated=False)
    item = result["resources"][0]
    assert item["resource"]["database_id"] == 5 and item["resource"]["associated_entity_id"] == HOBT
    assert item["resolution"] == "UNRESOLVED" and item["object"]["object_name"] is None
    assert result["status"] == "PARTIAL"


def test_registry_failure_retains_raw_lock() -> None:
    from dba.inventory import ValidationError
    rows = [lock(55, "X", "GRANT", connection_db=1)]
    adapter = adapter_for(rows)
    adapter.registry.get = Mock(side_effect=ValidationError("invalid reviewed source"))
    result = enrich_lock_rows(adapter, sample("lock_resources", rows))
    assert result.success and result.row_count == 1
    assert result.rows[0]["metadata_error"]["error_type"] == "RegistryRejected"
    assert result.rows[0]["resource_associated_entity_id"] == HOBT
    adapter.execute_lock_metadata.assert_not_called()


def test_real_adapter_discards_failed_connection_and_preflights_before_next_database() -> None:
    instance = DatabaseInstance("test", "Test", DatabaseType.SQLSERVER, "test.invalid", 1433,
                                "example", database="master")
    driver = FakeDriver()
    old, fresh = driver.connection, FakeConnection()
    driver.connect = Mock(side_effect=[old, fresh])
    adapter = SQLServerAdapter(instance, MemoryCredentialProvider(), SqlScriptRegistry(ROOT / "sql"),
                               mode=Mode.DEVELOPMENT, driver=driver)
    template = adapter.registry.get("lock_metadata").text
    old.scripts[template.replace("[__LOCK_DATABASE__]", "[AdventureWorks2022]")] = "lock_metadata"
    old.failures["lock_metadata"] = RuntimeError("42000 [SQL Server] database access denied (916)")
    fresh.scripts[template.replace("[__LOCK_DATABASE__]", "[OtherDb]")] = "lock_metadata"
    fresh.results["lock_metadata"] = [{"resource_type": "KEY", "associated_entity_id": HOBT,
                                       "metadata_database_id": 9, **TABLE}]
    rows = [lock(55, "X", "GRANT", connection_db=1),
            lock(65, "X", "GRANT", database_id=9, connection_db=1)]
    with adapter:
        result = enrich_lock_rows(adapter, sample("lock_resources", rows))
        assert old.closed and not fresh.closed
        assert result.rows[0]["metadata_status"] == "FAILED"
        assert result.rows[1]["metadata_database_id"] == 9
        assert "monitor_capabilities" in fresh.executed
        assert fresh.executed.index("monitor_capabilities") < fresh.executed.index("lock_metadata")
        assert old.executed.count("lock_metadata") == fresh.executed.count("lock_metadata") == 1
    assert fresh.closed


@pytest.mark.parametrize("column", ["resource_lock_partition", "resource_description"])
def test_nullable_native_resource_fields_do_not_drop_wait_and_grant(column: str) -> None:
    rows = [lock(55, "X", "GRANT", **TABLE), lock(56, "S", "WAIT", **TABLE)]
    for row in rows:
        row[column] = None
    result = build_lock_evidence(rows, collected=True, success=True, truncated=False,
                                 requests=[edge(56, 55, wait_type="LCK_M_S")])
    assert result["raw_row_count"] == 2 and result["unmatched_lock_waits"] == []
    assert [r["role"] for r in result["resources"][0]["requests"]] == ["HOLDER", "WAITER"]
