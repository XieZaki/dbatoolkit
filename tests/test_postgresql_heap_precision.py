import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from test_disk_growth import result
from test_postgresql import INSTANCE, ROOT
from test_postgresql_disk_growth import MIB, example_driver
from test_sqlserver import MemoryCredentialProvider

from dba.cli import main
from dba.postgresql_heap_precision import (
    CAPABILITY,
    HEAP_BYTE_LIMIT,
    IDENTITY,
    SCAN,
    collect_heap_precision,
)


class QueryTimeout(RuntimeError):
    sqlstate = "57014"


@pytest.mark.parametrize(("variant", "status"), [
    ("default", None), ("normal", "AVAILABLE"), ("extension_missing", "EXTENSION_MISSING"),
    ("function_missing", "FUNCTION_MISSING"), ("denied", "PERMISSION_DENIED"),
    ("schema_denied", "PERMISSION_DENIED"),
    ("oversize", "PARTIAL"), ("recreated", "PARTIAL"), ("size_changed", "PARTIAL"),
    ("timeout", "PARTIAL"), ("guard_changed", "PARTIAL"), ("counts_invalid", "PARTIAL"),
])
def test_postgresql_precision_reports_and_bounds(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], variant: str, status: str | None,
) -> None:
    driver = example_driver()
    db = driver.connection
    schema = 'ext"% test'
    scan_sql = (ROOT / f"sql/postgresql/{SCAN}.sql").read_bytes().decode("utf-8")
    db.scripts[scan_sql.replace("__dba_pgstattuple_schema__", '"ext""%% test"')] = SCAN
    db.results[CAPABILITY] = [{"extension_version": "1.5", "extension_schema": schema, "function_oid": 9111,
                              "schema_usage": True, "function_execute": True}]
    catalog = db.results["disk_reclaim_heap"][0]
    for index, row in enumerate(db.results["disk_reclaim_heap"]):
        row.update(database_oid=5, database_name=INSTANCE.database, schema_oid=2200, oid=9901 + index,
                   filenode=9902 + index, tablespace_oid=1663, catalog_heap_bytes=16 * MIB,
                   relpages=2048, reltuples=1234.0)
    db.results[IDENTITY] = [catalog | {"heap_bytes": 16 * MIB}]
    db.results[SCAN] = [{"table_len": 16 * MIB, "guard_heap_bytes": 16 * MIB, "approx_tuple_len": 8 * MIB,
                         "dead_tuple_len": 2 * MIB, "approx_free_space": 4 * MIB, "scanned_percent": 12.5}]
    if variant == "extension_missing":
        db.results[CAPABILITY].clear()
    elif variant == "function_missing":
        db.results[CAPABILITY][0]["function_oid"] = None
    elif variant == "schema_denied":
        db.results[CAPABILITY][0]["schema_usage"] = False
    elif variant == "denied":
        db.results[CAPABILITY][0]["function_execute"] = False
    elif variant == "oversize":
        db.results[IDENTITY][0]["heap_bytes"] = HEAP_BYTE_LIMIT + 8192
    elif variant == "recreated":
        db.results[IDENTITY][0]["filenode"] += 1
    elif variant == "size_changed":
        db.results[SCAN][0]["table_len"] += 8192
    elif variant == "timeout":
        db.failures[SCAN] = QueryTimeout("canceling statement due to statement timeout")
    elif variant == "guard_changed":
        db.results[SCAN].clear()
    elif variant == "counts_invalid":
        db.results[SCAN][0]["approx_free_space"] = 15 * MIB
    inventory = tmp_path / "inventory.yaml"
    inventory.write_text(yaml.safe_dump({"databases": [
        {**vars(INSTANCE), "db_type": "postgresql", "version_family": "16"}]}), encoding="utf-8")
    html = tmp_path / f"{variant}.html"
    args = ["--inventory", str(inventory), "--sql-root", str(ROOT / "sql"),
            "diagnose", INSTANCE.id, "disk-growth", "--report", str(html)]
    if status:
        args.append("--pg-heap-precision")
    assert main(args, provider=MemoryCredentialProvider(), driver=driver) == 0
    cli = capsys.readouterr().out
    page = html.read_text(encoding="utf-8")
    (tmp_path / f"{variant}-cli.txt").write_text(cli, encoding="utf-8")
    payload = json.loads(html.with_suffix(".json").read_bytes())
    heap = payload["report"]["details"]["space_reclaim"]["heap"]
    assert len(heap["rows"]) == 2 and heap["rows"][0]["estimated_bloat_bytes"] == 9 * MIB
    if status is None:
        assert "precision" not in heap and not {CAPABILITY, IDENTITY, SCAN} & set(db.executed)
        return
    evidence = heap["precision"]
    assert evidence["status"] == status and "表堆精细检测" in page and "表堆精细检测" in cli
    assert (CAPABILITY, ("EXECUTE",)) in db.bound_parameters
    if variant == "normal":
        target = evidence["objects"][0]
        assert target["metrics"]["other_bytes"] == 2 * MIB
        assert target["metrics"]["scanned_percent"] == 12.5
        assert 'class="heap-dead"' in page and "12.50%" in cli
        params = dict(db.bound_parameters)[SCAN]
        assert params == (9901, 5, 2200, 9902, 1663, INSTANCE.database, "public", "orders", 9111, schema,
                          16 * MIB, HEAP_BYTE_LIMIT)
        assert db.executed.count(IDENTITY) == 2 and db.executed.count(SCAN) == 1
    elif variant in {"extension_missing", "function_missing", "denied", "schema_denied", "oversize", "recreated"}:
        assert SCAN not in db.executed
    elif variant == "timeout":
        target = evidence["objects"][0]
        assert target["status"] == "TIMEOUT" and "57014" in page and "57014" in cli
        assert target["samples"][-1]["database_error"]["sqlstate"] == "57014"
        assert db.executed.count(IDENTITY) == 1
    else:
        expected = {"size_changed": "SIZE_CHANGED", "guard_changed": "SCAN_GUARD_UNVERIFIED",
                    "counts_invalid": "INCONSISTENT_METRICS"}
        assert evidence["objects"][0]["status"] == expected[variant] and "metrics" not in evidence["objects"][0]


@pytest.mark.parametrize(("family", "remaining", "states"), [
    ("13", 9, []), ("16", 0, ["BUDGET_EXHAUSTED", "NOT_EXECUTED"]), ("16", 9, ["SIZE_LIMIT", "SIZE_LIMIT"]),
])
def test_precision_bounds_without_extending_catalog(
    monkeypatch: pytest.MonkeyPatch, family: str, remaining: int, states: list[str],
) -> None:
    rows = [{"oid": oid, "database_oid": 5, "schema_oid": 6, "filenode": oid, "tablespace_oid": 7,
             "database_name": "db", "schema_name": "public", "table_name": f"table{oid}", "estimated_bloat_bytes": 8}
            for oid in (21, 22, 23)]
    calls = []

    def execute(script: str, _: object, args: tuple[int, ...] = (), **kwargs: object) -> object:
        calls.append(script)
        if script == CAPABILITY:
            return result(script, {"function_oid": 17, "extension_schema": "ext",
                                   "schema_usage": True, "function_execute": True})
        row = rows[args[0] - 21]
        return result(script, row | {"heap_bytes": HEAP_BYTE_LIMIT + 1})

    monkeypatch.setattr("dba.postgresql_heap_precision.SqlDeadline.start",
                        lambda duration: SimpleNamespace(remaining=lambda: remaining, duration=duration))
    adapter = SimpleNamespace(registry=SimpleNamespace(get=lambda name, _: name), execute_disk_heap=execute)
    evidence = collect_heap_precision(adapter, [result("disk_reclaim_heap", *rows)], family)
    assert [item["status"] for item in evidence["objects"]] == states
    assert calls == ([] if family == "13" else [CAPABILITY] + [IDENTITY] * (2 if remaining else 0))
    assert evidence["limits"]["overall_seconds"] == 9
