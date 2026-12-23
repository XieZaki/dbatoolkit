from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from dba.core import DatabaseInstance
from dba.errors import ToolkitError
from dba.logging import redact


@dataclass(frozen=True)
class CollectorResult:
    database_id: str
    collector_name: str
    started_at: datetime
    finished_at: datetime
    elapsed_ms: float
    rows: tuple[dict[str, Any], ...]
    row_count: int
    truncated: bool
    success: bool
    error_type: str | None = None
    error_message: str | None = None
    database_error: dict[str, Any] | None = None


@dataclass(frozen=True, kw_only=True)
class DerivedSample(CollectorResult):
    derived_from: str


def derive_sample(source: CollectorResult, name: str, rows: tuple[dict[str, Any], ...]) -> DerivedSample:
    """Keep the original snapshot time without charging its SQL time twice."""
    return DerivedSample(source.database_id, name, source.started_at, source.finished_at,
                         0.0, rows, len(rows), False, True, derived_from=source.collector_name)


def sample_evidence(result: CollectorResult) -> dict[str, Any]:
    """Expose execution evidence without copying SQL rows into the quality report."""
    return {"collector": result.collector_name, "success": result.success,
            "row_count": result.row_count, "truncated": result.truncated,
            "started_at": result.started_at.isoformat(),
            "error_type": result.error_type, "error_message": result.error_message,
            "database_error": result.database_error, "elapsed_ms": result.elapsed_ms,
            "finished_at": result.finished_at.isoformat()}


def reconnect_once(connect: Callable[[], None], database_id: str,
                   results: list[CollectorResult]) -> bool:
    """A failed fresh connection/preflight is terminal for this diagnostic."""
    started_at = datetime.now(timezone.utc)
    try:
        connect()
    except ToolkitError as error:
        finished_at = datetime.now(timezone.utc)
        results.append(CollectorResult(
            database_id, "reconnect", started_at, finished_at,
            (finished_at - started_at).total_seconds() * 1000, (), 0, False, False,
            error.error_type, redact(str(error)), redact(error.database_error_payload()),
        ))
        return False
    return True


def record_collection_gaps(details: dict[str, Any], planned: tuple[str, ...],
                           dependencies: dict[str, str]) -> None:
    """Keep unattempted work separate from the timestamped SQL samples."""
    samples = {s.get("collector") or s["source"]: s for s in details["samples"]}
    for sample in samples.values():
        if not sample["success"]:
            category = (sample["database_error"] or {}).get("error_category")
            sample["collection_status"] = (
                "TIMEOUT" if category == "TIMEOUT" or (sample["error_type"] or "").endswith("Timeout")
                else category or "FAILED")
    skipped = {}
    last = next(reversed(samples), "")
    stopped = (last and not samples[last]["success"] and (
        details.get("diagnostic_phase") == "EMERGENCY" or last in details.get("required_unavailable", ())))
    for name in planned:
        if name in samples or name in details.get("not_applicable", ()):
            continue
        parent = dependencies.get(name)
        if parent and parent in samples and not samples[parent]["success"]:
            skipped[name] = {"status": "DEPENDENCY_FAILED", "source": parent,
                             "reason": f"前置采集 {parent} 失败"}
        elif "reconnect" in samples:
            skipped[name] = {"status": "NOT_EXECUTED", "source": "reconnect",
                             "reason": "重连或预检失败，已停止后续采集"}
        elif stopped:
            skipped[name] = {"status": "NOT_EXECUTED", "source": last,
                             "reason": f"前序采集 {last} 失败，本阶段停止"}
    if skipped:
        details["collection_skips"] = skipped


class Collector(ABC):
    @abstractmethod
    def collect(self, instance: DatabaseInstance) -> CollectorResult: ...


class NativeTool(ABC):
    """Separate audited native read-only tooling, e.g. future remote mysqlbinlog.

    No arbitrary shell/command interface. Implementations must define their own
    fixed argument allowlist and time/output limits, without server SSH.
    """

    @abstractmethod
    def collect(self, instance: DatabaseInstance) -> CollectorResult: ...
