"""Evaluate physical VLF evidence independently for each target log file."""

from collections import Counter, defaultdict
from decimal import Decimal
from itertools import groupby
from typing import Any

from dba.collectors import CollectorResult

_MIB = 1024**2
# The DMV exposes size rounded to 0.01 MiB. Offsets, rather than rounded
# sizes, define the byte estimate after the layout checks below.
_SIZE_TOLERANCE_BYTES = 5244  # ceil(0.005 MiB)


def _key(row: dict[str, Any]) -> tuple[Any, Any]:
    return row.get("database_id"), row.get("file_id")


def _unverified(file: dict[str, Any], status: str) -> dict[str, Any]:
    return dict(database_id=file.get("database_id"), file_id=file.get("file_id"), file_name=file.get("file_name"), status=status,
                vlf_count=None, active_vlf_count=None, inactive_vlf_count=None,
                identity_basis=None, last_active_offset_bytes=None, tail_inactive_count=None, estimated_tail_bytes=None,
                initialized_unused_vlf_count=None, physical_runs=[])


def _layout_spans(rows: list[dict[str, Any]], file_bytes: Any) -> list[int]:
    if not rows or type(file_bytes) is not int or file_bytes <= 0:
        return []
    offsets: list[int] = []
    for row in rows:
        offset = row.get("vlf_begin_offset")
        if type(offset) is not int or not 0 < offset < file_bytes:
            return []
        offsets.append(offset)
    spans = [end - start for start, end in zip(offsets, [*offsets[1:], file_bytes], strict=True)]
    for row, span in zip(rows, spans, strict=True):
        native = row.get("vlf_size_mb")
        if type(native) not in (float, int) or span <= 0:
            return []
        reported = Decimal(str(native))
        if not reported.is_finite() or reported < 0 or abs(reported * _MIB - span) > _SIZE_TOLERANCE_BYTES:
            return []
    return spans


def _file_tail(file: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    result = _unverified(file, "FILE_IDENTITY_UNVERIFIED")
    if not rows:
        return {**result, "status": "VLF_MISSING"}
    name, guid = file.get("file_name"), file.get("file_guid")
    if not name or file.get("file_state") != "ONLINE" or any(
        row.get("file_type") != "LOG" or row.get("file_state") != "ONLINE"
        or row.get("file_guid") != guid or row.get("file_name") != name
        for row in rows
    ):
        return result
    if any(row.get("file_size_bytes") != file.get("size_bytes") for row in rows):
        return {**result, "status": "FILE_SIZE_CHANGED"}
    if any(type(row.get("vlf_begin_offset")) is not int for row in rows):
        return {**result, "status": "VLF_LAYOUT_UNVERIFIED"}
    ordered = sorted(rows, key=lambda row: row["vlf_begin_offset"])
    spans = _layout_spans(ordered, file.get("size_bytes"))
    if not spans:
        return {**result, "status": "VLF_LAYOUT_UNVERIFIED"}
    states: list[int] = []
    for row in ordered:
        flag, state = row.get("vlf_active"), row.get("vlf_status")
        if type(flag) not in (bool, int) or flag not in (0, 1) or type(state) is not int or state not in (0, 1, 2):
            return {**result, "status": "VLF_STATE_UNKNOWN"}
        if bool(flag) != (state == 2):
            return {**result, "status": "VLF_STATE_CONFLICT"}
        states.append(state)
    active = [i for i, state in enumerate(states) if state == 2]
    last = active[-1] if active else None
    kinds = ("active" if state == 2 else "tail" if last is not None and i > last else "internal"
             for i, state in enumerate(states))
    runs = [{"kind": kind, "bytes": sum(span for _, span in group)}
            for kind, group in groupby(zip(kinds, spans, strict=True), key=lambda item: item[0])]
    # Some native catalog rows have no GUID (including the observed master
    # log). Matching IDs, names, type, state and size still bind both samples.
    result.update(identity_basis="FILE_GUID_AND_CATALOG" if guid else "CATALOG_KEYS",
                  vlf_count=len(ordered), active_vlf_count=len(active),
                  inactive_vlf_count=len(ordered) - len(active),
                  initialized_unused_vlf_count=states.count(1), physical_runs=runs,
                  active_vlf_bytes=sum(spans[index] for index in active))
    if last is None:
        return {**result, "status": "NO_ACTIVE_ANCHOR", "tail_inactive_count": len(ordered)}
    return {**result, "status": "AVAILABLE", "last_active_offset_bytes": ordered[last]["vlf_begin_offset"],
            "tail_inactive_count": len(ordered) - last - 1, "estimated_tail_bytes": sum(spans[last + 1:])}


def check_log_capacity(evidence: dict[str, Any], log: dict[str, Any]) -> None:
    total, used = log.get("log_size_bytes"), log.get("log_used_bytes")
    tails = [file["estimated_tail_bytes"] for file in evidence["files"] if file["status"] == "AVAILABLE"]
    if log.get("source") != "disk_log" or type(total) is not int or type(used) is not int or not 0 <= used <= total or not tails:
        return
    estimated, remaining = sum(tails), total - used
    if estimated > remaining:
        evidence.update(status="PARTIAL", reason="LOG_CAPACITY_CONFLICT",
                        capacity_conflict={"observed_tail_bytes": estimated, "log_remaining_bytes": remaining})


def sqlserver_vlf_evidence(
    files: list[dict[str, Any]], catalog: CollectorResult | None, sample: CollectorResult | None, *,
    supported: bool,
) -> dict[str, Any]:
    logs = [file for file in files if file.get("file_type") == "LOG"]
    rows = list(sample.rows) if sample is not None else []
    evidence: dict[str, Any] = {"source": "disk_vlf", "rows": rows, "files": [],
                                "visible_vlf_count": None, "observed_vlf_count": len(rows)}

    def incomplete(status: str, reason: str) -> dict[str, Any]:
        return {**evidence, "status": status, "reason": reason,
                "files": [_unverified(file, reason) for file in logs]}

    if not supported:
        return incomplete("UNSUPPORTED", "UNSUPPORTED")
    if sample is None:
        return incomplete("NOT_COLLECTED", "NOT_COLLECTED")
    if not sample.success:
        return incomplete("UNAVAILABLE", "COLLECTION_FAILED")
    counts = {row.get("visible_vlf_count") for row in rows}
    visible = next(iter(counts)) if len(counts) == 1 else None
    evidence["visible_vlf_count"] = visible
    if sample.truncated or type(visible) is int and visible > len(rows):
        return incomplete("TRUNCATED", "TRUNCATED")
    if not rows:
        return incomplete("PARTIAL", "VLF_MISSING")
    if type(visible) is not int or visible != len(rows) or sample.row_count != len(rows):
        return incomplete("PARTIAL", "VLF_COUNT_UNVERIFIED")
    file_counts = Counter(_key(file) for file in files)
    file_dbids = {file.get("database_id") for file in files}
    catalog_counts = {file.get("visible_file_count") for file in files}
    if (catalog is None or not catalog.success or catalog.truncated or catalog.row_count != len(files) or not logs
            or catalog_counts != {len(files)} or len(file_dbids) != 1
            or any(type(db) is not int or db <= 0 or type(fid) is not int or fid <= 0 or count != 1
                   for (db, fid), count in file_counts.items())):
        return incomplete("PARTIAL", "FILE_CATALOG_UNVERIFIED")
    by_file: dict[tuple[Any, Any], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        db, fid = _key(row)
        if type(db) is not int or type(fid) is not int:
            return incomplete("PARTIAL", "FILE_IDENTITY_UNVERIFIED")
        by_file[(db, fid)].append(row)
    if not by_file.keys() <= {_key(file) for file in logs}:
        return incomplete("PARTIAL", "FILE_IDENTITY_UNVERIFIED")
    projected = [_file_tail(file, by_file.get(_key(file), [])) for file in logs]
    complete = all(file["status"] == "AVAILABLE" for file in projected)
    return {**evidence, "status": "AVAILABLE" if complete else "PARTIAL", "reason": None, "files": projected}
