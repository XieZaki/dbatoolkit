import re
import sqlite3
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from test_disk_growth import instance, result
from test_sqlserver_disk_growth import MemoryCredentialProvider

from dba.core import DatabaseType
from dba.disk_reclaim import disk_reclaim_evidence
from dba.registry import SqlScript, SqlScriptRegistry
from dba.reporting.disk_reclaim import disk_reclaim_sections
from dba.reporting.model import ReportSection
from dba.sqlserver import SQLServerAdapter

SQL_ROOT = Path(__file__).resolve().parents[1] / "sql"


def test_oracle_tail_merge_and_file_identity() -> None:
    sql = (SQL_ROOT / "oracle/disk_reclaim_files.sql").read_text(encoding="utf-8")
    with sqlite3.connect(":memory:") as connection:
        connection.row_factory = sqlite3.Row
        connection.create_function("SYS_CONTEXT", 2, lambda _, key: {"CON_ID": "3", "CON_NAME": "P", "DB_NAME": "DB"}[key])
        connection.create_function("TO_NUMBER", 1, int)
        connection.executescript("""
            CREATE TABLE dba_data_files (file_id, relative_fno, tablespace_name, file_name,
              bytes, blocks, user_blocks, autoextensible, maxbytes, online_status);
            CREATE TABLE dba_tablespaces (tablespace_name, block_size, min_extlen, contents, status);
            CREATE TABLE dba_extents (file_id, relative_fno, tablespace_name, block_id, blocks);
            CREATE TABLE dba_free_space (file_id, relative_fno, tablespace_name, block_id, blocks);
            INSERT INTO dba_tablespaces VALUES ('A',8192,65536,'PERMANENT','ONLINE'),
              ('B',16384,131072,'PERMANENT','ONLINE');
            INSERT INTO dba_data_files VALUES (3,1,'A','a',819200,100,98,'YES',1638400,'ONLINE'),
              (4,1,'B','b',1638400,100,98,'NO',0,'OFFLINE');
            INSERT INTO dba_extents VALUES (3,1,'A',2,18),(3,1,'A',30,40),(4,1,'B',2,98);
            INSERT INTO dba_free_space VALUES (3,1,'A',20,10),(3,1,'A',70,12),(3,1,'A',82,18),
              (4,1,'B',10,90);
        """)
        raw = [dict(row) for row in connection.execute(sql)]
    assert raw[0]["hwm_end_block"] == 70 and raw[0]["tail_start_block"] == 70
    assert raw[0]["free_blocks"] == 40
    samples = {"disk_reclaim_files": result("disk_reclaim_files", *raw), "disk_files": result("disk_files", *raw)}
    identity = {"container": {"con_id": 3, "con_name": "P"}, "identity": {"db_name": "DB"}, "datafiles": raw}
    files = disk_reclaim_evidence(instance(DatabaseType.ORACLE), samples, [], identity, "oracle_disk_modern")["files"]
    first, offline = files["rows"]
    assert first["hwm_bytes"] == 70 * 8192
    assert first["tail_free_bytes"] == 30 * 8192
    assert first["estimated_shrink_bytes"] == 22 * 8192
    assert offline["reclaim_status"] == "FILE_UNAVAILABLE" and offline["internal_free_bytes"] is None
    assert files["status"] == "PARTIAL"
    identity["container"] = {"con_id": 4, "con_name": "Q"}
    files = disk_reclaim_evidence(instance(DatabaseType.ORACLE), samples, [], identity, "oracle_disk_modern")["files"]
    assert files["rows"][0]["reclaim_status"] == "IDENTITY_UNVERIFIED"
    assert files["rows"][0]["estimated_shrink_bytes"] is None


@pytest.mark.parametrize(("scenario", "matched", "complete"), [
    ("all", 4, True), ("partial", 1, False), ("wrong_path", 3, False),
    ("wrong_container", 3, False), ("duplicate_id", 2, False),
    ("conflicting_counts", 4, False), ("inventory_truncated", 4, False),
])
def test_oracle_inventory_coverage_and_report(scenario: str, matched: int, complete: bool) -> None:
    ordinary = [{"file_id": num, "relative_fno": num, "file_name": f"file{num}.dbf",
                 "tablespace_name": "APP", "size_bytes": 819200, "visible_file_count": 4}
                for num in range(1, 5)]
    recovery = [{**row, "con_id": 3, "con_name": "P", "database_name": "DB",
                 "online_status": "ONLINE", "tablespace_status": "ONLINE", "contents": "PERMANENT",
                 "file_blocks": 100, "user_blocks": 98, "block_size": 8192, "hwm_end_block": 80,
                 "free_blocks": 20, "invalid_extents": 0, "highest_free_end": 100, "tail_start_block": 80,
                 "min_extlen": 8192} for row in ordinary]
    if scenario == "partial":
        recovery = recovery[:1]
    elif scenario == "wrong_path":
        recovery[0]["file_name"] = "different.dbf"
    elif scenario == "wrong_container":
        recovery[0]["con_id"] = 5
    elif scenario == "duplicate_id":
        recovery[0]["file_id"] = 2
    elif scenario == "conflicting_counts":
        recovery[0]["visible_file_count"] = 1
    samples = {"disk_files": replace(result("disk_files", *ordinary), truncated=scenario == "inventory_truncated"),
               "disk_reclaim_files": result("disk_reclaim_files", *recovery)}
    other = {"datafiles": ordinary, "container": {"con_id": 3, "con_name": "P"}, "identity": {"db_name": "DB"}}
    evidence = disk_reclaim_evidence(instance(DatabaseType.ORACLE), samples, [], other, "oracle_disk_modern")
    files = evidence["files"]
    assert files["matched_file_count"] == matched and files["coverage_complete"] == complete
    assert files["status"] == ("AVAILABLE" if complete else "PARTIAL")
    assert files["inventory_visible_file_count"] == 4
    overview, main, technical = disk_reclaim_sections(
        {"space_reclaim": evidence, "other": other}, DatabaseType.ORACLE, ReportSection("overview", "总览"))
    table = main.tables[0]
    id_col, name_col, estimate_col = (table.headers.index(label) for label in ("文件 ID", "文件", "保守估算可收缩"))
    assert {(row[id_col], row[name_col]) for row in table.rows} == {
        (str(row["file_id"]), row["file_name"]) for row in ordinary
    }
    assert sum(row[estimate_col] != "未核验" for row in table.rows) == matched
    assert {row[estimate_col] for row in table.rows if row[estimate_col] != "未核验"} == {"152.00 KiB"}
    assert sum(row["estimated_shrink_bytes"] or 0 for row in files["rows"]) == matched * 19 * 8192
    assert len(technical.tables[0].rows) == 4
    assert ("已核验小计" in overview.metrics[3].label) is not complete
    assert (overview.metrics[3].ratio is not None) == complete
    assert "实际最小文件尺寸仍需核验" in main.summary


def test_oracle_inaccessible_view_comes_from_native_message() -> None:
    error = {"vendor_code": "ORA-00942", "message": 'table or view "SYS"."DBA_EXTENTS" does not exist'}
    failed = replace(result("disk_reclaim_files", success=False), error_type="CapabilityUnavailable", database_error=error)
    other = {"datafiles": [], "container": {}, "identity": {}}
    evidence = disk_reclaim_evidence(instance(DatabaseType.ORACLE), {"disk_reclaim_files": failed}, [], other,
                                     "oracle_disk_modern")
    assert evidence["files"]["inaccessible_view"] == "SYS.DBA_EXTENTS"
    assert evidence["files"]["database_error"] == error
    _, main, tail = disk_reclaim_sections({"space_reclaim": evidence, "other": other}, DatabaseType.ORACLE,
                                          ReportSection("overview", "总览"))
    assert "ORA-00942 · SYS.DBA_EXTENTS" in main.fields[0][1]
    assert tail.fields[0][1] == "未执行 · 依赖的数据文件高水位证据不可用"


@pytest.mark.parametrize("fail_second", [False, True])
def test_sqlserver_file_pages_are_bounded_and_keep_observed_evidence(
    monkeypatch: pytest.MonkeyPatch, fail_second: bool,
) -> None:
    registry = SqlScriptRegistry(SQL_ROOT)
    adapter = SQLServerAdapter(instance(DatabaseType.SQLSERVER), MemoryCredentialProvider(), registry)
    script = registry.get("disk_files", DatabaseType.SQLSERVER)
    count = 8200
    calls = []

    def run(selected: SqlScript, parameters: tuple[int, ...]) -> Any:
        assert selected is script
        after = parameters[0]
        calls.append(after)
        if after and fail_second:
            return result("disk_files", success=False)
        return result("disk_files", *(
            {"file_id": file_id, "visible_file_count": count, "database_id": 7, "database_name": "test"}
            for file_id in range(after + 1, min(after + 8192, count) + 1)
        ))

    monkeypatch.setattr(adapter, "_run", run)
    captured = adapter._disk_file_pages(script)
    assert calls == [0, 8192]
    assert captured.row_count == (8192 if fail_second else count)
    assert captured.truncated == fail_second


def test_rankings_use_independent_bounded_catalog_sources() -> None:
    for sql_name in ("disk_reclaim_tables", "disk_reclaim_tables_legacy"):
        query = (SQL_ROOT / "mysql" / f"{sql_name}.sql").read_text(encoding="utf-8")
        assert "information_schema.PARTITIONS" in query and "COUNT(DISTINCT t.SPACE)" in query
        assert "ORDER BY data_free_bytes DESC" in query and "LIMIT 10" in query
    pg = (SQL_ROOT / "postgresql/disk_reclaim_heap.sql").read_text(encoding="utf-8")
    assert "pg_catalog.pg_stats" in pg and "n_mod_since_analyze" in pg and "fillfactor" in pg
    assert "ORDER BY estimated_bloat_bytes DESC NULLS LAST" in pg and "evidence_rank <= 10" in pg


@pytest.mark.parametrize(("engine", "profile", "key", "script"), [
    (DatabaseType.MYSQL, "mysql_disk_84", "tables", "disk_reclaim_tables"),
    (DatabaseType.POSTGRESQL, "postgresql_disk_14_16", "heap", "disk_reclaim_heap"),
    (DatabaseType.ORACLE, "oracle_disk_modern", "files", "disk_reclaim_files"),
    (DatabaseType.SQLSERVER, "sqlserver_disk_2022", "files", "disk_files"),
])
@pytest.mark.parametrize(("category", "status"), [
    ("PERMISSION_DENIED", "PERMISSION_DENIED"), ("TIMEOUT", "TIMEOUT"), ("EXECUTION", "FAILED"),
])
def test_reclaim_source_error_retains_native_evidence(
    engine: DatabaseType, profile: str, key: str, script: str, category: str, status: str,
) -> None:
    error = {"error_category": category, "vendor_code": "TEST-001", "message": "Synthetic source error."}
    sample = replace(result(script, success=False), database_error=error)
    source = disk_reclaim_evidence(instance(engine), {script: sample}, [],
                                   {"container": {}, "identity": {}}, profile)[key]
    assert source["status"] == status and source["database_error"] == error
    assert source.get("rows", []) == []


def test_mysql_partition_ranking_and_shared_free_are_not_double_counted() -> None:
    directory = SQL_ROOT / "mysql"
    rankings = [
        (directory / f"{name}.sql").read_text(encoding="utf-8").replace("BINARY ", "")
        for name in ("disk_reclaim_tables", "disk_reclaim_tables_legacy")
    ]
    shared = (directory / "disk_reclaim_shared.sql").read_text(encoding="utf-8").replace("BINARY ", "")
    with sqlite3.connect(":memory:") as connection:
        connection.row_factory = sqlite3.Row
        connection.create_function("regexp", 2, lambda pattern, value: bool(re.fullmatch(pattern, value or "")))
        connection.create_function("CONCAT", -1, lambda *values: None if None in values else "".join(values))
        connection.executescript("""
            ATTACH DATABASE ':memory:' AS information_schema;
            CREATE TABLE information_schema.PARTITIONS
                (TABLE_SCHEMA, TABLE_NAME, PARTITION_NAME, SUBPARTITION_NAME, DATA_FREE,
                 DATA_LENGTH DEFAULT 100, INDEX_LENGTH DEFAULT 50);
            CREATE TABLE information_schema.TABLES (TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE, ENGINE);
            CREATE TABLE information_schema.INNODB_TABLES (SPACE, SPACE_TYPE, NAME);
            CREATE TABLE information_schema.INNODB_SYS_TABLES (SPACE, SPACE_TYPE, NAME);
            CREATE TABLE information_schema.INNODB_TABLESPACES (SPACE, SPACE_TYPE, NAME);
            CREATE TABLE information_schema.FILES (FILE_ID, TABLESPACE_NAME, ENGINE, FILE_TYPE, DATA_FREE);
            INSERT INTO information_schema.PARTITIONS
                (TABLE_SCHEMA, TABLE_NAME, PARTITION_NAME, SUBPARTITION_NAME, DATA_FREE) VALUES
                ('lab','p','a',NULL,100),('lab','p','b',NULL,50),
                ('lab','s',NULL,NULL,900),('lab','missing',NULL,NULL,NULL),
                ('lab','empty',NULL,NULL,0), ('lab','other',NULL,NULL,700),
                ('lab','P',NULL,NULL,300);
            INSERT INTO information_schema.TABLES VALUES
                ('lab','p','BASE TABLE','InnoDB'),('lab','s','BASE TABLE','InnoDB'),
                ('lab','missing','BASE TABLE','InnoDB'),('lab','empty','BASE TABLE','InnoDB'),
                ('lab','other','BASE TABLE','MyISAM'),('lab','P','BASE TABLE','MyISAM');
            INSERT INTO information_schema.INNODB_TABLES VALUES
                (10,'Single','lab/p#p#a'),(11,'Single','lab/p#p#b'),(2,'General','lab/s'),
                (12,'Single','lab/empty');
            INSERT INTO information_schema.INNODB_SYS_TABLES SELECT * FROM information_schema.INNODB_TABLES;
            INSERT INTO information_schema.INNODB_TABLESPACES VALUES (2,'General','shared');
            INSERT INTO information_schema.FILES VALUES
                (2,'shared','InnoDB','TABLESPACE',900),(2,'shared','InnoDB','TABLESPACE',900);
        """)
        ranked_rows = [
            {row["table_name"]: row["data_free_bytes"] for row in connection.execute(query)}
            for query in rankings
        ]
        spaces = list(connection.execute(shared))
    assert ranked_rows == [{"p": 150, "empty": 0, "missing": None}] * 2
    assert all(list(rank) == ["p", "empty", "missing"] for rank in ranked_rows)
    assert [(row["space_id"], row["data_free_bytes"], row["matched_files"]) for row in spaces] == [(2, 900, 2)]


def test_postgresql_heap_model_uses_fillfactor_and_rejects_stale_stats() -> None:
    query = (SQL_ROOT / "postgresql/disk_reclaim_heap.sql").read_text(encoding="utf-8")
    query = re.sub(r"COALESCE\(\(SELECT option_value::integer FROM pg_catalog\.pg_options_to_table\(c\.reloptions\)"
                   r"\s+WHERE option_name = 'fillfactor'\), 100\)", "c.fillfactor", query)
    assert "pg_options_to_table" not in query
    query = query.replace("pg_catalog.current_database()", "current_database()")
    query = query.replace("::integer", "").replace("::bigint", "").replace("BOOL_OR(", "MAX(")
    with sqlite3.connect(":memory:") as connection:
        connection.row_factory = sqlite3.Row
        connection.create_function("current_setting", 1, lambda _: 8192)
        connection.create_function("current_database", 0, lambda: "db")
        connection.create_function("GREATEST", -1, lambda *values: max(value for value in values if value is not None))
        connection.executescript("""
            ATTACH DATABASE ':memory:' AS pg_catalog;
            CREATE TABLE pg_catalog.pg_class (oid, relnamespace, relname, relpages, reltuples, reltoastrelid,
                fillfactor, relkind, relpersistence, relam, relispartition, relfilenode, reltablespace);
            CREATE TABLE pg_catalog.pg_database (oid, datname, dattablespace);
            CREATE TABLE pg_catalog.pg_namespace (oid, nspname);
            CREATE TABLE pg_catalog.pg_stat_all_tables (relid, last_analyze, last_autoanalyze, n_mod_since_analyze, n_live_tup);
            CREATE TABLE pg_catalog.pg_am (oid, amname);
            CREATE TABLE pg_catalog.pg_attribute (attrelid, attnum, attisdropped, attalign, attname);
            CREATE TABLE pg_catalog.pg_stats (schemaname, tablename, attname, inherited, null_frac, avg_width);
            INSERT INTO pg_catalog.pg_namespace VALUES (1,'demo');
            INSERT INTO pg_catalog.pg_am VALUES (2,'heap');
            INSERT INTO pg_catalog.pg_database VALUES (20,'db',30);
            INSERT INTO pg_catalog.pg_class VALUES (3,1,'dense',100,1000,0,100,'r','p',2,1,103,0),
                (4,1,'reserved',100,1000,0,75,'r','p',2,0,104,31),(5,1,'stale',100,1000,0,100,'r','p',2,0,105,0);
            INSERT INTO pg_catalog.pg_stat_all_tables VALUES
                (3,'2026-12-09',NULL,0,1000),(4,'2026-12-09',NULL,0,1000),(5,'2026-12-09',NULL,101,1000);
            INSERT INTO pg_catalog.pg_attribute VALUES (3,1,0,'i','id'),(4,1,0,'i','id'),(5,1,0,'i','id');
            INSERT INTO pg_catalog.pg_stats VALUES
                ('demo','dense','id',0,0,4),('demo','reserved','id',0,0,4),('demo','stale','id',0,0,4);
        """)
        rows = list(connection.execute(query))
    assert [row["table_name"] for row in rows] == ["dense", "reserved", "stale"]
    assert rows[0]["estimated_bloat_bytes"] > rows[1]["estimated_bloat_bytes"] > 0
    assert [(row["database_oid"], row["schema_oid"], row["filenode"], row["tablespace_oid"]) for row in rows] == [
        (20, 1, 103, 30), (20, 1, 104, 31), (20, 1, 105, 30),
    ]
    assert rows[2]["estimated_bloat_bytes"] is None and rows[2]["statistics_status"] == "STALE_STATS"
