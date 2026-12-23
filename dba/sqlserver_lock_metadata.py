"""Bounded, per-resource-database catalog enrichment; raw lock rows always survive."""

from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import replace
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from dba.collectors import CollectorResult
from dba.errors import ToolkitError
from dba.inventory import ValidationError
from dba.logging import redact

if TYPE_CHECKING:
    from dba.sqlserver import SQLServerAdapter

FIELDS = ("metadata_database_id", "resolved_object_id", "schema_name", "object_name",
          "object_type_desc", "is_ms_shipped", "index_id", "index_name", "index_type_desc",
          "partition_number", "allocation_unit_type")
KINDS = {"KEY", "PAGE", "RID", "HOBT", "OIB", "OBJECT", "ALLOCATION_UNIT"}


def enrich_lock_rows(adapter: SQLServerAdapter, raw: CollectorResult) -> CollectorResult:
    if not raw.success:
        return raw
    started = time.monotonic()
    rows = [dict(row) for row in raw.rows]
    groups: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row.get("resource_type") in KINDS:
            database_id = row.get("resource_database_id")
            if type(database_id) is int and 1 <= database_id <= 32767:
                groups[database_id].append(row)
            else:
                row["metadata_status"] = "DATABASE_ID_UNAVAILABLE"
    reconnect = False
    stopped = False
    for number, (database_id, members) in enumerate(groups.items()):
        if stopped:
            for row in members:
                row["metadata_status"] = "NOT_EXECUTED_RECONNECT_FAILED"
            continue
        names = {row.get("resource_database_name") for row in members}
        pairs = sorted({(row["resource_type"], row["resource_associated_entity_id"])
                        for row in members if type(row.get("resource_associated_entity_id")) is int
                        and row["resource_associated_entity_id"] > 0})
        status = "NOT_EXECUTED_LIMIT" if number >= 8 or len(pairs) > 256 else "PENDING"
        if len(names) != 1 or not isinstance(next(iter(names)), str) or not next(iter(names)):
            status = "DATABASE_NAME_UNAVAILABLE_OR_AMBIGUOUS"
        if not pairs:
            status = "RESOURCE_ID_UNAVAILABLE"
        if status != "PENDING":
            for row in members:
                row["metadata_status"] = status
            continue
        database_name = next(iter(names))
        assert isinstance(database_name, str)
        try:
            if reconnect:
                adapter.connect()  # Complete connection and Preflight; never reuse the failed transport.
                reconnect = False
            result = adapter.execute_lock_metadata(
                adapter.registry.get("lock_metadata"), database_id=database_id,
                database_name=database_name, resources=tuple(pairs))
        except ToolkitError as exc:
            stopped = reconnect
            for row in members:
                row.update(metadata_status="RECONNECT_FAILED" if stopped else "FAILED", metadata_error={
                    "error_type": exc.error_type, "message": redact(str(exc)),
                    "database_error": redact(exc.database_error_payload())})
            reconnect = True
            continue
        except (ValidationError, OSError):
            for row in members:
                row.update(metadata_status="FAILED", metadata_error={
                    "error_type": "RegistryRejected", "message": "Reviewed catalog source is unavailable."})
            continue
        if not result.success:
            for row in members:
                row.update(metadata_status="FAILED", metadata_error={
                    "error_type": result.error_type, "message": result.error_message,
                    "database_error": result.database_error})
            reconnect = True
            continue
        matches: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
        for item in result.rows:
            kind, entity = item.get("resource_type"), item.get("associated_entity_id")
            if (item.get("metadata_database_id") == database_id and isinstance(kind, str)
                    and type(entity) is int and (kind, entity) in pairs):
                matches[(kind, entity)].append(item)
        for row in members:
            candidates = matches[(row["resource_type"], row["resource_associated_entity_id"])]
            row["metadata_status"] = ("TRUNCATED" if result.truncated else "SAMPLED" if len(candidates) == 1
                                      else "MISSING_OR_AMBIGUOUS")
            if len(candidates) == 1 and not result.truncated:
                row.update({field: candidates[0].get(field) for field in FIELDS})
    return replace(raw, rows=tuple(rows), row_count=len(rows), finished_at=datetime.now(timezone.utc),
                   elapsed_ms=raw.elapsed_ms + (time.monotonic() - started) * 1000)
