"""Engine-specific storage evidence for the Disk-Growth report."""

import re
from collections import Counter
from typing import Any

from dba.collectors import CollectorResult
from dba.core import DatabaseInstance, DatabaseType


def _source(results: dict[str, CollectorResult], names: tuple[str, ...]) -> dict[str, Any]:
    name = next((name for name in names if name in results), names[0])
    sample = results.get(name)
    if sample is None:
        return {"source": name, "status": "NOT_COLLECTED", "rows": []}
    if not sample.success:
        category = (sample.database_error or {}).get("error_category")
        kind = sample.error_type or ""
        status = ("TIMEOUT" if category == "TIMEOUT" or kind.endswith("Timeout") else
                  "PERMISSION_DENIED" if category == "PERMISSION_DENIED" or kind in {"MissingPermission", "PermissionDenied"}
                  else "SOURCE_UNAVAILABLE" if kind == "CapabilityUnavailable" else "FAILED")
        return {"source": name, "status": status, "rows": [],
                "error_type": sample.error_type, "database_error": sample.database_error}
    return {"source": name, "status": "TRUNCATED" if sample.truncated else "AVAILABLE" if sample.rows else "EMPTY",
            "rows": [dict(row) for row in sample.rows],
            "error_type": sample.error_type, "database_error": sample.database_error}


def _oracle_file(
    row: dict[str, Any], *, scope_matches: bool,
) -> dict[str, Any]:
    projected = {**row, "internal_free_bytes": None, "hwm_bytes": None, "tail_free_bytes": None,
                 "estimated_shrink_bytes": None, "conservative_floor_bytes": None}
    if not scope_matches:
        return {**projected, "reclaim_status": "IDENTITY_UNVERIFIED"}
    if row["online_status"] not in {"ONLINE", "SYSTEM"} or row["tablespace_status"] not in {"ONLINE", "READ ONLY"}:
        return {**projected, "reclaim_status": "FILE_UNAVAILABLE"}
    blocks, user, block_size = row.get("file_blocks"), row.get("user_blocks"), row.get("block_size")
    if (type(blocks) is not int or type(user) is not int or type(block_size) is not int
            or not 0 < user < blocks or block_size <= 0 or row.get("size_bytes") != blocks * block_size):
        return {**projected, "reclaim_status": "FILE_GEOMETRY_UNKNOWN"}

    hwm, free, tail = row.get("hwm_end_block"), row.get("free_blocks"), row.get("tail_start_block")
    highest_free = row.get("highest_free_end")
    header = blocks - user
    if type(hwm) is int and header <= hwm <= blocks:
        projected["hwm_bytes"] = hwm * block_size
    else:
        hwm = None
    if free is None and hwm == blocks:
        # A visible, online file at its HWM can have no tail. Interior holes
        # are still unknown when its free-space source supplies no extents.
        projected["tail_free_bytes"] = 0
        projected["estimated_shrink_bytes"] = 0
        return {**projected, "reclaim_status": "PARTIAL"}
    if (type(free) is not int or not 0 <= free <= user or row.get("invalid_extents") != 0
            or type(highest_free) is not int or not header <= highest_free <= blocks):
        return {**projected, "reclaim_status": "FREE_SPACE_UNVERIFIED"}
    projected["internal_free_bytes"] = free * block_size

    if tail is None and highest_free < blocks:
        projected["tail_free_bytes"] = 0
        projected["estimated_shrink_bytes"] = 0
        return {**projected, "reclaim_status": "ESTIMATED" if hwm is not None else "HWM_UNVERIFIED"}
    if (type(tail) is not int or not header <= tail < blocks or blocks - tail > free
            or hwm is None or hwm > tail):
        return {**projected, "reclaim_status": "TAIL_UNVERIFIED"}
    projected["tail_free_bytes"] = (blocks - tail) * block_size
    min_extent = row.get("min_extlen")
    if (type(min_extent) is not int or min_extent <= 0 or row.get("contents") != "PERMANENT"
            or row["tablespace_status"] != "ONLINE"):
        return {**projected, "reclaim_status": "MINIMUM_UNVERIFIED"}
    # Keep one minimum extent past both the HWM and the metadata area.
    # Oracle's exact resize floor is not exposed by these dictionary views.
    reserve = (min_extent + block_size - 1) // block_size
    floor = min(blocks, max(tail, hwm + reserve, header + reserve))
    return {**projected, "reclaim_status": "ESTIMATED", "conservative_floor_bytes": floor * block_size,
            "estimated_shrink_bytes": (blocks - floor) * block_size}


def _oracle_file_key(row: dict[str, Any]) -> tuple[Any, ...]:
    return tuple(row.get(name) for name in ("file_id", "relative_fno", "tablespace_name", "file_name"))


def _visible_count(rows: list[dict[str, Any]]) -> int | None:
    counts = {row.get("visible_file_count") for row in rows}
    count = next(iter(counts)) if len(counts) == 1 else None
    return count if type(count) is int and count > 0 else None


def _oracle_reclaim(
    source: dict[str, Any], other: dict[str, Any], inventory: dict[str, Any], *, legacy: bool,
) -> None:
    rows = source["rows"]
    ordinary = inventory["rows"]
    container, identity = other["container"], other["identity"]
    expected_container = 0 if legacy else container.get("con_id")
    expected_database = identity.get("db_name")
    expected_name = expected_database if legacy else container.get("con_name")
    recovery_ids = Counter((row.get("con_id"), row.get("file_id")) for row in rows)
    ordinary_ids = Counter(row.get("file_id") for row in ordinary)
    ordinary_by_key = {_oracle_file_key(row): row for row in ordinary}
    projected = []
    for row in rows:
        key = _oracle_file_key(row)
        file_id, relative_fno, tablespace, path = key
        con_id = row.get("con_id")
        baseline = ordinary_by_key.get(key)
        match = bool(
            type(expected_container) is int and con_id == expected_container
            and expected_database and row.get("database_name") == expected_database
            and expected_name and row.get("con_name") == expected_name
            and type(file_id) is int and file_id > 0 and type(relative_fno) is int and relative_fno > 0
            and tablespace and path and recovery_ids[(con_id, file_id)] == 1 and ordinary_ids[file_id] == 1
            and baseline is not None and baseline.get("size_bytes") == row.get("size_bytes")
        )
        projected.append({**_oracle_file(row, scope_matches=match), "file_identity_verified": match})
    source["rows"] = projected
    visible = _visible_count(rows)
    inventory_visible = _visible_count(ordinary)
    matched = sum(row["file_identity_verified"] for row in projected)
    coverage_complete = (
        source["status"] == inventory["status"] == "AVAILABLE"
        and visible == inventory_visible == len(rows) == len(ordinary) == matched
    )
    source.update(visible_file_count=visible, inventory_visible_file_count=inventory_visible,
                  matched_file_count=matched, coverage_complete=coverage_complete)
    if source["status"] == "AVAILABLE" and (
            not coverage_complete or any(row["reclaim_status"] != "ESTIMATED" for row in projected)):
        source["status"] = "PARTIAL"
    error = source.get("database_error") or {}
    if error.get("vendor_code") == "ORA-00942":
        view = re.search(r'"SYS"\."(DBA_(?:EXTENTS|FREE_SPACE|DATA_FILES|TABLESPACES))"', error.get("message") or "")
        if view:
            source["inaccessible_view"] = f"SYS.{view[1]}"


def _sqlserver_reclaim(
    source: dict[str, Any], instance: DatabaseInstance, space: list[dict[str, Any]],
) -> None:
    database = (instance.database or "master").casefold()
    files = [row for row in space if row["source"] == "disk_files"]
    del source["rows"]
    source["rows_ref"] = {"json_pointer": "/report/details/space", "where": {"source": "disk_files"}}
    keys = Counter((row.get("database_id"), row.get("file_id")) for row in files)
    for row in files:
        size, used, pages = row.get("size_bytes"), row.get("used_bytes"), row.get("used_pages")
        key = (row.get("database_id"), row.get("file_id"))
        identity = (str(row.get("database_name", "")).casefold() == database and type(key[0]) is int
                    and key[0] > 0 and type(key[1]) is int and key[1] > 0 and keys[key] == 1)
        data_file = row.get("file_type") == "ROWS"
        row.update(file_identity_verified=identity, reclaim_upper_bound_bytes=None, file_usage_percent=None,
                   tail_status="NOT_VERIFIED",
                   reclaim_status="DATABASE_LOG_ONLY" if identity and row.get("file_type") == "LOG" else "UNVERIFIED")
        if (identity and data_file and row.get("file_state") == "ONLINE" and type(size) is int and size > 0
                and type(used) is int and 0 <= used <= size and type(pages) is int and pages * 8192 == used):
            row.update(reclaim_upper_bound_bytes=size - used, file_usage_percent=used * 100 / size,
                       reclaim_status="INTERNAL_ONLY")
    visible = {row.get("visible_file_count") for row in files}
    source["visible_file_count"] = next(iter(visible)) if len(visible) == 1 else None
    if (source["status"] == "AVAILABLE" and
            (source["visible_file_count"] != len(files) or any(row["reclaim_status"] == "UNVERIFIED" for row in files))):
        source["status"] = "PARTIAL"


def disk_reclaim_evidence(
    instance: DatabaseInstance, results: dict[str, CollectorResult], space: list[dict[str, Any]],
    other: dict[str, Any], profile_id: str,
) -> dict[str, dict[str, Any]]:
    if instance.db_type == DatabaseType.SQLSERVER:
        source = _source(results, ("disk_files",))
        _sqlserver_reclaim(source, instance, space)
        return {"files": source}
    if instance.db_type == DatabaseType.ORACLE:
        legacy = profile_id == "oracle_disk_11gr2"
        source = _source(results, ("disk_reclaim_files_legacy" if legacy else "disk_reclaim_files",))
        _oracle_reclaim(source, other, _source(results, ("disk_files",)), legacy=legacy)
        return {"files": source}
    if instance.db_type == DatabaseType.MYSQL:
        suffix = "_legacy" if profile_id == "mysql_disk_57" else ""
        sources = {kind: _source(results, (f"disk_reclaim_{kind}{suffix}",)) for kind in ("tables", "shared")}
        for row in sources["tables"]["rows"]:
            data, index, free = row.get("data_bytes"), row.get("index_bytes"), row.get("data_free_bytes")
            row["internal_free_percent"] = (
                free * 100 / (data + index + free)
                if type(data) is int and type(index) is int and type(free) is int
                and min(data, index, free) >= 0 and data + index + free > 0 else None
            )
        return sources
    heap = _source(results, ("disk_reclaim_heap",))
    for row in heap["rows"]:
        bloat, size = row.get("estimated_bloat_bytes"), row.get("catalog_heap_bytes")
        row["estimated_bloat_percent"] = (bloat * 100 / size if type(size) is int and type(bloat) is int
                                           and size > 0 and 0 <= bloat <= size else None)
    return {"heap": heap}
