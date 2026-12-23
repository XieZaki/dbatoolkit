"""Offline query counts, evidence parity and conservative fallbacks."""
import json
import sqlite3
from pathlib import Path

import pytest
import test_mysql_disk_growth as my
import test_oracle_disk_growth as ora
from test_disk_growth import result
from test_pg_sync_ssl import sender
from test_postgresql import session
from test_sql_timeout_recovery import make_driver
from test_sql_timeout_report import capture

from dba.disk_growth import _empty_reclaim_source

SQL = Path(__file__).resolve().parents[1] / "sql"


def check_source(details, page, console, target, source, reused):
    sample = next(item for item in details["samples"] if item.get("collector", item.get("source")) == target)
    assert sample["success"]
    assert sample.get("derived_from") == (source if reused else None)
    for output in (page, console):
        assert (f"复用快照 {source}" in output) == reused


@pytest.mark.parametrize("fault", ["none", "missing", "duplicate", "truncated", "identity"])
def test_pg_long_snapshot(tmp_path, capsys, fault):
    driver = make_driver("postgresql")
    rows = [session(i, query_truncated=False, duration_ms=ms) for i, ms in
            [(1, 9999), (2, 10000), (3, 120000)]]
    rows.append(session(4, state="idle", query_truncated=False))
    rows[2].update(wait_event_type="IPC", wait_event="SyncRep")
    if fault == "missing":
        for row in rows:
            del row["client_port"]
    if fault == "duplicate":
        rows.append(rows[0].copy())
    if fault == "truncated":
        rows[0]["query_truncated"] = True
    if fault == "identity":
        rows[0]["backend_start"] = None
    driver.connection.results.update(active_sessions=rows, sync_rep=[sender()], long_running=[session(91)])
    details, page, console = capture(tmp_path, capsys, "postgresql", "slow", driver)
    reuse = fault == "none"
    assert driver.connection.executed.count("long_running") == int(not reuse)
    assert [r["pid"] for r in details["long_running"]] == ([3, 2] if reuse else [91])
    check_source(details, page, console, "long_running", "active_sessions", reuse)
    assert [r["pid"] for r in details["sync_rep"]["waiters"]] == [3]
    assert "同步复制确认等待" in page and "同步复制确认等待" in console


@pytest.mark.parametrize("count", [0, 1, None, False])
def test_mysql_skip_only_no_innodb(tmp_path, capsys, count):
    driver = my.example_driver()
    driver.connection.results["disk_schemas"][0]["innodb_base_tables"] = count
    reuse = type(count) is int and count == 0
    if reuse:
        driver.connection.results["disk_reclaim_tables"] = []
    assert my.run_example(tmp_path, driver) == 0
    assert driver.connection.executed.count("disk_reclaim_tables") == int(not reuse)
    assert driver.connection.executed.count("disk_reclaim_shared") == 1
    details = json.loads((tmp_path / "mysql-disk.json").read_bytes())["report"]["details"]
    page = (tmp_path / "mysql-disk.html").read_text("utf8")
    check_source(details, page, capsys.readouterr().out, "disk_reclaim_tables", "disk_schemas", reuse)
    assert "warehouse_shared" in page


@pytest.mark.parametrize("change", [{}, {"visible_file_count": 2}, {"used_extent_count": 1}, {"hwm_end_block": 9}])
def test_oracle_skip_only_proven_empty(tmp_path, capsys, change):
    inventory, settings, html = (tmp_path / name for name in ("inventory.yaml", "settings.yaml", "oracle.html"))
    driver = ora.write_inventory(inventory)
    ora.write_settings(settings)
    data = driver.connection.data
    data["disk_reclaim_files"][0].update(used_extent_count=None, hwm_end_block=None)
    data["disk_reclaim_files"][0].update(change)
    data["disk_reclaim_tail_segments"] = []
    assert ora.run_example(inventory, html, driver, settings) == 0
    target = "disk_reclaim_tail_segments"
    assert sum(name == target for name, _ in driver.connection.calls) == int(bool(change))
    details = json.loads(html.with_suffix(".json").read_bytes())["report"]["details"]
    check_source(details, html.read_text("utf8"), capsys.readouterr().out, target, "disk_reclaim_files", not change)


@pytest.mark.parametrize("suffix", ["", "_legacy"])
def test_incomplete_or_mixed_source_requires_query(suffix):
    target = "disk_reclaim_tables" + suffix
    empty = dict(schema_name="app", table_count=2, innodb_base_tables=0)
    sample = result("disk_schemas", empty)
    assert _empty_reclaim_source(target, [sample]) is sample
    for source in (result("disk_schemas", empty, truncated=True), result("disk_schemas", empty, success=False),
                   result("disk_schemas", empty, dict(empty, schema_name="b", innodb_base_tables=1))):
        assert not _empty_reclaim_source(target, [source])
    assert not _empty_reclaim_source(target, [sample, result("other", success=False)])
    row = dict(file_id=1, file_name="db", tablespace_name="APP", visible_file_count=1, online_status="ONLINE",
               tablespace_status="ONLINE", used_extent_count=None, hwm_end_block=None)
    target = "disk_reclaim_tail_segments" + suffix
    sample = result("disk_reclaim_files" + suffix, row)
    assert _empty_reclaim_source(target, [sample]) is sample
    del row["used_extent_count"]
    assert not _empty_reclaim_source(target, [sample])


def test_exact_rank_before_detail_calls():
    db = sqlite3.connect(":memory:")
    db.executescript("CREATE TABLE pg_namespace(oid,nspname); INSERT INTO pg_namespace VALUES(1,'app');"
                     "CREATE TABLE pg_class(oid,relnamespace,relname,relkind);")
    db.executemany("INSERT INTO pg_class VALUES(?,1,?,'r')", [(i, str(i)) for i in range(207)])
    calls = []
    db.create_function("pg_total_relation_size", 1, lambda oid: 1000 - oid)
    for name in ("pg_relation_size", "pg_table_size", "pg_indexes_size"):
        db.create_function(name, 1, lambda oid: calls.append(oid) or oid)
    rows = db.execute((SQL / "postgresql/disk_relations.sql").read_text("utf8")).fetchall()
    assert [r[-1] for r in rows] == list(range(1000, 800, -1))
    assert sorted(calls) == sorted(list(range(200)) * 3)
    db.close()


def test_blocking_preserves_full_probe_and_owner_scope():
    sql = (SQL / "postgresql/blocking.sql").read_text("utf8")
    assert sql.count("pg_stat_activity") == 1
    assert "pg_blocking_pids(a.pid)" in sql and "WITH ORDINALITY" in sql
    assert "LEFT JOIN activity AS owner" in sql
    assert "WHERE" not in sql.split(")")[0] and "wait_event" not in sql.split("WHERE")[-1]


def test_mysql_schema_count_matches_reclaim_filter():
    db = sqlite3.connect(":memory:")
    db.executescript("ATTACH DATABASE ':memory:' AS information_schema;"
                     "CREATE TABLE information_schema.tables(table_schema,table_type,engine,data_length,index_length);"
                     "INSERT INTO information_schema.tables VALUES ('app','BASE TABLE','InnoDB',2,1),"
                     "('app','VIEW',NULL,NULL,NULL),('other','BASE TABLE','MyISAM',6,2),"
                     "('mysql','BASE TABLE','InnoDB',99,0);")
    rows = db.execute((SQL / "mysql/disk_schemas.sql").read_text("utf8")).fetchall()
    assert rows == [("other", 6, 2, 1, 0), ("app", 2, 1, 2, 1)]
    db.close()
