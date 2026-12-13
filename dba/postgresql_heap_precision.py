"""Explicit, bounded PostgreSQL heap inspection using the installed extension."""

from dataclasses import asdict
from math import isfinite
from typing import Any

from dba.collectors import CollectorResult
from dba.core import DatabaseType
from dba.disk_growth import DiskGrowthReport
from dba.logging import redact
from dba.postgresql import PostgreSQLAdapter
from dba.sql_timeout import SqlDeadline

OBJECT_LIMIT = 2
HEAP_BYTE_LIMIT = 32 * 1024**2
BUDGET_SECONDS = 9
SCAN = "disk_heap_approx"
IDENTITY = "disk_heap_identity"
CAPABILITY = "disk_heap_capability"
IDENTITY_KEYS = ("oid", "database_oid", "schema_oid", "filenode", "tablespace_oid",
                 "database_name", "schema_name", "table_name")
PG_HEAP_FAMILIES = frozenset({"14", "15", "16", "17", "18"})


def _identity(row: dict[str, Any]) -> tuple[Any, ...]:
    return tuple(row.get(key) for key in IDENTITY_KEYS)


def _failure(sample: CollectorResult) -> str:
    category = (sample.database_error or {}).get("error_category")
    if category == "TIMEOUT" or (sample.error_type or "").endswith("Timeout"):
        return "TIMEOUT"
    if category == "PERMISSION_DENIED":
        return "PERMISSION_DENIED"
    return "BUDGET_EXHAUSTED" if sample.error_type == "BudgetExhausted" else "FAILED"


def _inspect_target(adapter: PostgreSQLAdapter, budget: SqlDeadline, row: dict[str, Any],
                    capability: dict[str, Any], output: dict[str, Any]) -> str:
    identity = _identity(row)
    if (any(type(value) is not int or not 0 < value <= 4294967295 for value in identity[:5])
            or any(not isinstance(value, str) or not value for value in identity[5:])):
        return "IDENTITY_UNVERIFIED"

    def run(name: str, args: tuple[Any, ...], schema: str | None = None) -> CollectorResult:
        sample = adapter.execute_disk_heap(adapter.registry.get(name, DatabaseType.POSTGRESQL), budget,
                                           args, extension_schema=schema)
        output["samples"].append(asdict(sample))
        return sample

    before = run(IDENTITY, (row["oid"],))
    if not before.success:
        return _failure(before)
    if before.truncated or len(before.rows) != 1 or _identity(before.rows[0]) != identity:
        return "IDENTITY_CHANGED"
    heap_bytes = before.rows[0]["heap_bytes"]
    if type(heap_bytes) is not int or heap_bytes <= 0:
        return "EMPTY_HEAP" if heap_bytes == 0 else "INSUFFICIENT_EVIDENCE"
    if heap_bytes > HEAP_BYTE_LIMIT:
        return "SIZE_LIMIT"
    if budget.remaining() < 2:
        return "BUDGET_EXHAUSTED"
    scan = run(SCAN, (*identity, capability["function_oid"], capability["extension_schema"],
                     heap_bytes, HEAP_BYTE_LIMIT), capability["extension_schema"])
    if not scan.success:
        return _failure(scan)
    if scan.truncated or len(scan.rows) != 1:
        return "SCAN_GUARD_UNVERIFIED"
    if budget.remaining() < 1:
        return "BUDGET_EXHAUSTED"
    after = run(IDENTITY, (row["oid"],))
    if not after.success:
        return _failure(after)
    if after.truncated or len(after.rows) != 1 or _identity(after.rows[0]) != identity:
        return "IDENTITY_CHANGED"
    result = scan.rows[0]
    if heap_bytes != result["guard_heap_bytes"] or heap_bytes != result["table_len"] or heap_bytes != after.rows[0]["heap_bytes"]:
        return "SIZE_CHANGED"
    parts = tuple(result[key] for key in ("approx_tuple_len", "dead_tuple_len", "approx_free_space"))
    scanned = result["scanned_percent"]
    if (any(type(value) is not int or value < 0 for value in parts) or sum(parts) > heap_bytes
            or type(scanned) not in (float, int) or not isfinite(scanned) or not 0 <= scanned <= 100):
        return "INCONSISTENT_METRICS"
    output["metrics"] = {
        "heap_bytes": heap_bytes, "approx_live_tuple_bytes": parts[0], "dead_tuple_bytes": parts[1],
        "approx_internal_free_bytes": parts[2], "other_bytes": heap_bytes - sum(parts),
        "scanned_percent": scanned, "catalog_heap_bytes": row["catalog_heap_bytes"],
    }
    output["catalog_statistics_changed"] = any(
        row.get(key) != before.rows[0].get(key) or row.get(key) != after.rows[0].get(key)
        for key in ("relpages", "reltuples")
    )
    return "AVAILABLE"


def collect_heap_precision(adapter: PostgreSQLAdapter, results: list[CollectorResult],
                           version_family: str | None) -> dict[str, Any]:
    evidence: dict[str, Any] = {"source": "pgstattuple_approx", "status": "NOT_COLLECTED",
                                "limits": {"objects": OBJECT_LIMIT, "heap_bytes": HEAP_BYTE_LIMIT,
                                           "overall_seconds": BUDGET_SECONDS}, "objects": []}
    if version_family not in PG_HEAP_FAMILIES:
        return evidence | {"status": "UNSUPPORTED"}
    catalog = next((sample for sample in results if sample.collector_name == "disk_reclaim_heap"), None)
    if catalog is None or not catalog.success or catalog.truncated or not results[-1].success:
        return evidence | {"status": "CATALOG_UNAVAILABLE"}
    candidates = [row for row in catalog.rows if type(row.get("estimated_bloat_bytes")) is int][:OBJECT_LIMIT]
    if not candidates:
        return evidence | {"status": "NO_CANDIDATES"}
    budget = SqlDeadline.start(BUDGET_SECONDS)
    probe = adapter.execute_disk_heap(adapter.registry.get(CAPABILITY, DatabaseType.POSTGRESQL), budget)
    evidence["capability_sample"] = asdict(probe)
    if not probe.success:
        return evidence | {"status": _failure(probe)}
    if probe.truncated or len(probe.rows) > 1:
        return evidence | {"status": "INSUFFICIENT_EVIDENCE"}
    if not probe.rows:
        return evidence | {"status": "EXTENSION_MISSING"}
    capability = probe.rows[0]
    if type(capability.get("function_oid")) is not int:
        return evidence | {"status": "FUNCTION_MISSING"}
    if capability.get("schema_usage") is not True or capability.get("function_execute") is not True:
        return evidence | {"status": "PERMISSION_DENIED"}
    for row in candidates:
        target = {"identity": dict(zip(IDENTITY_KEYS, _identity(row), strict=True)), "samples": []}
        evidence["objects"].append(target)
        status = (_inspect_target(adapter, budget, row, capability, target) if budget.remaining() >= 1
                  else "BUDGET_EXHAUSTED")
        target["status"] = status
        if status in {"FAILED", "TIMEOUT", "PERMISSION_DENIED", "BUDGET_EXHAUSTED"}:
            # A failed optional collector may discard the connection. The inspection
            # budget excludes reconnect/preflight, so leave remaining targets explicitly unexecuted.
            remaining = candidates[len(evidence["objects"]):]
            evidence["objects"].extend(
                {"identity": dict(zip(IDENTITY_KEYS, _identity(item), strict=True)), "samples": [],
                 "status": "NOT_EXECUTED"} for item in remaining)
            break
    return evidence | {"status": "AVAILABLE" if all(row["status"] == "AVAILABLE" for row in evidence["objects"])
                       else "PARTIAL"}


def add_heap_precision(adapter: PostgreSQLAdapter, report: DiskGrowthReport, version_family: str | None) -> None:
    evidence = collect_heap_precision(adapter, list(getattr(report, "_collector_results")), version_family)
    details = report.details
    details["space_reclaim"]["heap"]["precision"] = redact(evidence)
    if evidence["status"] not in {"AVAILABLE", "NO_CANDIDATES"}:
        details.update(optional_evidence_status="PARTIAL", data_visibility="PARTIAL",
                       full_profile_evidence_complete=False)
        if details["full_profile_evidence_status"] != "INCOMPLETE":
            details["full_profile_evidence_status"] = "PARTIAL"
