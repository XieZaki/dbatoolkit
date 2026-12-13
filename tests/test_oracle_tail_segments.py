import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest
from test_disk_growth import instance, result

from dba.core import DatabaseType
from dba.disk_reclaim import disk_reclaim_evidence
from dba.registry import SqlScriptRegistry
from dba.reporting.disk_reclaim import disk_reclaim_sections
from dba.reporting.model import ReportSection

SQL = Path(__file__).resolve().parents[1] / "sql"


@pytest.mark.parametrize("legacy", [False, True])
def test_oracle_tail_sql_takes_last_extent_and_ten_distinct_segments_per_file(legacy: bool) -> None:
    name = "disk_reclaim_tail_segments_legacy" if legacy else "disk_reclaim_tail_segments"
    script = SqlScriptRegistry(SQL).get(name, DatabaseType.ORACLE)
    assert script.metadata.max_rows == 2000 and "WHERE ROWNUM <= 2001" in script.text
    query = script.text.replace("WHERE ROWNUM <= 2001", "LIMIT 2001")
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        db.create_function("TO_NUMBER", 1, int)
        db.create_function("SYS_CONTEXT", 2, lambda _, key: {"CON_ID": "3", "CON_NAME": "P", "DB_NAME": "DB"}[key])
        db.executescript("""
            CREATE TABLE dba_data_files(file_id, relative_fno, tablespace_name, file_name, bytes, online_status);
            CREATE TABLE dba_tablespaces(tablespace_name, status);
            CREATE TABLE dba_extents(file_id, relative_fno, tablespace_name, owner, segment_name, segment_type,
                partition_name, block_id, blocks, bytes, extent_id);
            INSERT INTO dba_data_files VALUES (1,9,'APP','app.dbf',819200,'ONLINE'),
                (2,9,'APP','offline.dbf',819200,'OFFLINE'),(3,10,'APP','other.dbf',819200,'ONLINE');
            INSERT INTO dba_tablespaces VALUES ('APP','ONLINE');
            INSERT INTO dba_extents VALUES
                (1,9,'APP','APP','LARGE','TABLE',NULL,3,30,245760,1),
                (1,9,'APP','APP','OBJ11','TABLE PARTITION','P2',94,1,8192,2),
                (1,9,'APP','APP','OBJ11','TABLE PARTITION','P2',60,1,8192,1),
                (2,9,'APP','APP','OFFLINE','TABLE',NULL,98,1,8192,1),
                (1,10,'APP','APP','WRONG_FILE','TABLE',NULL,98,1,8192,1),
                (3,10,'APP','APP','OTHER_FILE','TABLE',NULL,97,1,8192,1);
        """)
        db.executemany("INSERT INTO dba_extents VALUES (1,9,'APP','APP',?,'TABLE',NULL,?,1,8192,1)",
                       [(f"OBJ{i}", 70 + i) for i in range(11)])
        rows = [dict(row) for row in db.execute(query)]
    assert len(rows) == 11
    assert [row["segment_rank"] for row in rows[:10]] == list(range(1, 11))
    assert rows[0]["segment_name"] == "OBJ11" and rows[0]["partition_name"] == "P2"
    assert rows[0]["extent_bytes"] == 8192 and rows[0]["end_block_exclusive"] == 95 and rows[0]["segment_count"] == 13
    assert rows[-1]["file_id"] == 3 and rows[-1]["segment_rank"] == 1
    assert rows[0]["con_id"] == (0 if legacy else 3)


@pytest.mark.parametrize(("variant", "status"), [
    ("complete", "AVAILABLE"), ("foreign_container", "PARTIAL"), ("wrong_path", "PARTIAL"),
    ("hwm_changed", "PARTIAL"), ("missing_rank", "PARTIAL"), ("extent_size_changed", "PARTIAL"),
    ("truncated", "TRUNCATED"), ("partial_files", "PARTIAL"), ("unknown_catalog", "PARTIAL"),
])
def test_oracle_tail_associates_only_matching_file_and_hwm(variant: str, status: str) -> None:
    common = {"file_id": 4, "relative_fno": 2, "tablespace_name": "APP", "file_name": "app.dbf", "size_bytes": 819200}
    scope = {"database_name": "DB", "con_id": 3, "con_name": "P"}
    file = {**common, **scope, "visible_file_count": 1, "online_status": "ONLINE", "tablespace_status": "ONLINE",
            "file_blocks": 100, "user_blocks": 98, "block_size": 8192, "hwm_end_block": 90, "free_blocks": 10,
            "tail_start_block": 90, "highest_free_end": 100, "invalid_extents": 0, "min_extlen": 8192,
            "contents": "PERMANENT"}
    row = {**common, **scope, "owner": "APP", "segment_name": "SHIPMENT", "segment_type": "TABLE",
           "partition_name": None, "segment_rank": 1, "segment_count": 1, "block_id": 88, "blocks": 2,
           "end_block_exclusive": 90, "extent_bytes": 16384}
    changes = {"foreign_container": {"con_id": 5}, "wrong_path": {"file_name": "old.dbf"},
               "hwm_changed": {"end_block_exclusive": 91, "block_id": 89}, "missing_rank": {"segment_count": 3},
               "extent_size_changed": {"extent_bytes": 8192}}
    row.update(changes.get(variant, {}))
    sample = replace(result("disk_reclaim_tail_segments", row), truncated=variant == "truncated")
    ordinary = [{**common, "visible_file_count": 1}]
    if variant in {"partial_files", "unknown_catalog"}:
        ordinary = [{**common, "file_id": number, "file_name": f"app{number}.dbf" if number != 4 else "app.dbf",
                     "visible_file_count": 4} for number in range(4, 8)]
        file["visible_file_count"] = 4
    inventory = replace(result("disk_files", *ordinary), truncated=variant == "unknown_catalog")
    reports = {"disk_files": inventory,
               "disk_reclaim_files": result("disk_reclaim_files", file), sample.collector_name: sample}
    other = {"container": {"con_id": 3, "con_name": "P"}, "identity": {"db_name": "DB"}, "datafiles": ordinary}
    evidence = disk_reclaim_evidence(instance(DatabaseType.ORACLE), reports, [], other, "oracle_disk_modern")
    tails = evidence["tail_segments"]
    assert tails["status"] == status
    assert evidence["files"]["rows"][0]["hwm_bytes"] == 90 * 8192
    usable = variant in {"complete", "truncated", "partial_files", "unknown_catalog"}
    assert tails["rows"][0].get("end_offset_bytes") == (90 * 8192 if usable else None)
    assert tails["rows"][0]["owner"] == "APP"
    overview, files, tail_section, *_ = disk_reclaim_sections(
        {"space_reclaim": evidence, "other": other}, DatabaseType.ORACLE, ReportSection("overview", "总览"),
    )
    assert files.tables[0].headers[1] == "文件 ID"
    if variant == "hwm_changed":
        parent = evidence["files"]
        assert parent["status"] == "PARTIAL"
        assert parent["rows"][0]["p1_snapshot"]["estimated_shrink_bytes"] == 9 * 8192
        assert parent["rows"][0]["estimated_shrink_bytes"] is None and parent["rows"][0]["tail_free_bytes"] is None
        assert parent["rows"][0]["reclaim_status"] == tails["files"][0]["status"] == "HWM_CHANGED_OR_CONFLICT"
        assert overview.metrics[3].value == "未核验" and "高水位冲突" in dict(files.fields)
    if variant == "partial_files":
        assert tails["verified_file_count"] == 1 and tails["unverified_file_count"] == 3
        assert dict(tail_section.fields)["文件覆盖"] == "已核验 1 / 4 · 未核验 3"
        assert len(files.tables[0].rows) == 4
    if variant == "unknown_catalog":
        assert tails["observed_file_count"] == 4 and tails["verified_file_count"] == 1
        assert tails["total_file_count"] is tails["unverified_file_count"] is None
        assert "总数及未核验数未知" in dict(tail_section.fields)["文件覆盖"]
