from dataclasses import replace

import pytest
from test_disk_growth import result
from test_sqlserver import ROOT

from dba.core import DatabaseType
from dba.registry import SqlScriptRegistry
from dba.reporting.disk_reclaim import _sqlserver_log_tail
from dba.sqlserver_vlf_tail import sqlserver_vlf_evidence

MIB = 1024**2


def evidence(case: str):
    logs = [
        {"database_id": 7, "file_id": fid, "file_name": f"log_{fid}", "file_guid": f"guid-{fid}",
         "file_type": "LOG", "file_state": "ONLINE", "size_bytes": 3 * MIB, "visible_file_count": 2}
        for fid in (2, 3)
    ]
    rows = [
        {**file, "file_size_bytes": file["size_bytes"], "visible_vlf_count": 6,
         "vlf_begin_offset": offset, "vlf_size_mb": size, "vlf_active": active,
         "vlf_status": 2 if active else 0, "vlf_sequence_number": sequence}
        for file, flags in zip(logs, ((False, True, False), (False, False, True)), strict=True)
        for offset, size, active, sequence in zip((8192, MIB, 2 * MIB), (.99, 1, 1), flags, (33, 7, 1), strict=True)
    ]
    if case == "no_active":
        for row in rows[:3]:
            row.update(vlf_active=False, vlf_status=0)
    elif case == "foreign":
        rows[0]["database_id"] = 8
    elif case == "identity":
        rows[0]["file_guid"] = "replacement"
    elif case == "one_guid_missing":
        rows[0]["file_guid"] = None
    elif case == "absent_guid":
        logs[0]["file_guid"] = None
        for row in rows[:3]:
            row["file_guid"] = None
    elif case == "changed":
        rows[0]["file_size_bytes"] += MIB
    elif case == "duplicate":
        rows[0]["vlf_begin_offset"] = rows[1]["vlf_begin_offset"]
    elif case == "gap":
        rows[0]["vlf_size_mb"] = .80
    elif case == "nonfinite":
        rows[0]["vlf_size_mb"] = float("nan")
    elif case == "unknown_flag":
        rows[0]["vlf_active"] = None
    elif case == "unknown_status":
        rows[0]["vlf_status"] = 3
    elif case == "conflicting_status":
        rows[0]["vlf_status"] = 2
    elif case == "truncated":
        rows.pop()
    elif case == "count_mismatch":
        rows[0]["visible_vlf_count"] = 4
    catalog = replace(result("disk_files", *logs), truncated=case == "catalog_truncated")
    sample = result("disk_vlf", *reversed(rows))
    return sqlserver_vlf_evidence(logs, catalog, sample, supported=True)


def test_vlf_tail_uses_physical_offsets_and_keeps_log_files_separate():
    found = evidence("ok")
    assert found["status"] == "AVAILABLE"
    assert len(found["rows"]) == 6
    first, second = found["files"]
    assert (first["vlf_count"], first["active_vlf_count"], first["inactive_vlf_count"]) == (3, 1, 2)
    assert (first["last_active_offset_bytes"], first["tail_inactive_count"], first["estimated_tail_bytes"]) == (MIB, 1, MIB)
    assert first["physical_runs"] == [
        {"kind": "internal", "bytes": MIB - 8192}, {"kind": "active", "bytes": MIB}, {"kind": "tail", "bytes": MIB}]
    assert second["last_active_offset_bytes"] == 2 * MIB
    assert second["tail_inactive_count"] == second["estimated_tail_bytes"] == 0
    assert len(second["physical_runs"]) == 2


@pytest.mark.parametrize(("case", "reason"), [
    ("foreign", "FILE_IDENTITY_UNVERIFIED"), ("identity", "FILE_IDENTITY_UNVERIFIED"),
    ("one_guid_missing", "FILE_IDENTITY_UNVERIFIED"),
    ("changed", "FILE_SIZE_CHANGED"), ("duplicate", "VLF_LAYOUT_UNVERIFIED"),
    ("gap", "VLF_LAYOUT_UNVERIFIED"), ("unknown_flag", "VLF_STATE_UNKNOWN"),
    ("unknown_status", "VLF_STATE_UNKNOWN"), ("conflicting_status", "VLF_STATE_CONFLICT"),
    ("nonfinite", "VLF_LAYOUT_UNVERIFIED"), ("truncated", "TRUNCATED"),
    ("count_mismatch", "VLF_COUNT_UNVERIFIED"), ("catalog_truncated", "FILE_CATALOG_UNVERIFIED"),
])
def test_vlf_tail_rejects_incomplete_or_inconsistent_evidence(case, reason):
    found = evidence(case)
    assert found["status"] == ("TRUNCATED" if case == "truncated" else "PARTIAL")
    assert found["files"][0]["status"] == reason
    assert found["files"][0]["estimated_tail_bytes"] is None
    if case in {"identity", "one_guid_missing", "changed", "duplicate", "gap", "nonfinite",
                "unknown_flag", "unknown_status", "conflicting_status"}:
        assert found["files"][1]["estimated_tail_bytes"] == 0
    else:
        assert found["files"][1]["estimated_tail_bytes"] is None


def test_vlf_file_without_active_anchor_retains_counts_without_a_reclaim_estimate():
    first, second = evidence("no_active")["files"]
    assert first["status"] == "NO_ACTIVE_ANCHOR"
    assert first["vlf_count"] == first["tail_inactive_count"] == 3
    assert first["active_vlf_count"] == 0
    assert first["last_active_offset_bytes"] is first["estimated_tail_bytes"] is None
    assert second["estimated_tail_bytes"] == 0


def test_vlf_without_guid_can_match_stable_database_file_catalog_keys():
    first, second = evidence("absent_guid")["files"]
    assert first["status"] == "AVAILABLE" and first["identity_basis"] == "CATALOG_KEYS"
    assert first["estimated_tail_bytes"] == MIB
    assert second["identity_basis"] == "FILE_GUID_AND_CATALOG"


def test_many_alternating_vlfs_keep_full_evidence_without_an_unbounded_html_bar():
    count = 130
    file = {"database_id": 7, "file_id": 2, "file_name": "log", "file_guid": "guid", "file_type": "LOG",
            "file_state": "ONLINE", "size_bytes": count * MIB, "visible_file_count": 1}
    rows = [{**file, "file_size_bytes": file["size_bytes"], "visible_vlf_count": count,
             "vlf_begin_offset": i * MIB if i else 8192, "vlf_size_mb": 1.0 if i else .99,
             "vlf_active": i % 2 == 1, "vlf_status": 2 if i % 2 else 0}
            for i in range(count)]
    found = sqlserver_vlf_evidence([file], result("disk_files", file), result("disk_vlf", *rows), supported=True)
    section = _sqlserver_log_tail({"other": {"vlf_tail": found}, "samples": []})
    assert len(found["files"][0]["physical_runs"]) == count and found["rows"] == rows
    assert not section.distributions and "物理分布见同名 JSON" in section.summary
    assert section.tables[0].rows[0][2] == str(count)


def test_vlf_registry_query_is_single_target_bounded_and_has_an_explicit_truncation_proof():
    script = SqlScriptRegistry(ROOT / "sql").get("disk_vlf", DatabaseType.SQLSERVER)
    assert script.metadata.max_rows == 4096
    assert "TOP (4097)" in script.text and "COUNT_BIG(*) OVER ()" in script.text
    assert script.text.count("sys.dm_db_log_info(DB_ID())") == 1
    assert "sys.dm_db_log_stats" not in script.text
    assert "ORDER BY v.database_id, v.file_id, v.vlf_begin_offset" in script.text
