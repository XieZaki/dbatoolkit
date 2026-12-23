"""SQL-TIMEOUT-CANCEL-VERIFY-009. Two preflighted test adapters, no connection CLI.

The control is a tiny SELECT, not a slow workload. Only offline tests inject
timeouts. A request no longer visible in a DMV does not prove cancellation.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from uuid import UUID

from dba.collectors import CollectorResult
from dba.core import DatabaseType
from dba.errors import ToolkitError
from dba.registry import SqlScript, SqlScriptRegistry
from dba.sqlserver import SQLServerAdapter

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).with_name("fixtures") / "sqlserver_timeout" / "sqlserver"
# Registry digest binds the SQL bytes AND its parsed metadata.
PINS = {
    "timeout_control": "db2535d207e5bcc9447be67568b476eb51437c33df22ba3225cb0f639e2426a2",
    "timeout_identity": "e07244f5ed24c9f166fb00333e1d8c96e92ff737209c31b708cc2acff036337b",
    "timeout_observe": "91e9abe90d7ee7e3f268f09d1bf148ede954bdf8688d6e39407864b99f2dcb1a",
}
Row = dict[str, Any]


def fixture(registry: SqlScriptRegistry, name: str) -> SqlScript:
    script = registry.get(name)
    registry.authorize(script, DatabaseType.SQLSERVER)
    if registry._digest(script) != PINS[name]:
        raise ToolkitError("FixtureRejected", "SQL Server test fixture or limits changed.")
    return script


def stage_registry(root: Path) -> SqlScriptRegistry:
    dest = root / "sqlserver"
    dest.mkdir(parents=True, exist_ok=False)
    for source in (ROOT / "sql/sqlserver").iterdir():
        if source.suffix in {".sql", ".yaml"}:
            shutil.copyfile(source, dest / source.name)
    for name in PINS:
        for suffix in (".sql", ".yaml"):
            with (dest / (name + suffix)).open("xb") as f:
                f.write((FIXTURES / (name + suffix)).read_bytes())
    registry = SqlScriptRegistry(root)
    for name in PINS:
        fixture(registry, name)
    return registry


@dataclass(frozen=True)
class Identity:
    session_id: int
    login_time: datetime
    database_id: int
    connection_id: UUID

    @classmethod
    def parse(cls, row: Row) -> Identity:
        sid, db = row["session_id"], row["database_id"]
        if not (type(sid) is int and 1 <= sid <= 32767 and type(db) is int and db > 0):
            raise ValueError("Missing SQL Server identity")
        if not isinstance(row["connection_id"], str):
            raise ValueError("Missing connection identity")
        guid = UUID(row["connection_id"])
        if not guid.int:
            raise ValueError("Missing connection ID")
        return cls(sid, datetime.fromisoformat(row["login_time"]), db, guid)


class Observer(SQLServerAdapter):
    """Only the fixed parameterized observer may use the adapter's binding path."""

    def sample(self, target: Identity) -> CollectorResult:
        if not self._ready or self.instance.environment != "test":
            raise ToolkitError("PreflightRequired", "Use a preflighted test observer.")
        return self._run(fixture(self.registry, "timeout_observe"),
                         (target.session_id, str(target.connection_id)))


def one(result: CollectorResult) -> Row:
    if not result.success or result.truncated or len(result.rows) != 1:
        raise ValueError("Incomplete or ambiguous probe")
    return result.rows[0]


@dataclass(frozen=True)
class Sample:
    start: float
    end: float
    result: CollectorResult


@dataclass(frozen=True)
class Request:
    request_id: int
    started: datetime
    handle: str
    start_offset: int
    end_offset: int
    session_start: datetime


@dataclass
class Trace:
    target: Identity
    observer: Identity
    control: SqlScript
    samples: list[Sample] = field(default_factory=list)
    result: CollectorResult | None = None
    sent: float | None = None
    returned: float | None = None
    reason: str = "NO_MATCH"
    last_active: float | None = None
    first_idle: float | None = None
    still_running: bool = False
    ended: bool = False

    baseline: datetime | None = None
    active: Request | None = None

    def record(self, sample: Sample) -> bool:
        """Return whether another observation is permitted, never a cancellation verdict."""
        previous = self.samples[-1].end if self.samples else -1.0
        self.samples.append(sample)
        if not previous <= sample.start <= sample.end:
            self.reason = "INVALID_TIMING"
            return False
        if not sample.result.success:
            self.reason = "OBSERVER_FAILED"
            return False
        if not sample.result.rows:
            self.reason = "ABSENT_OR_INVISIBLE"
            return False
        try:
            self.reason = self._classify(sample, one(sample.result))
        except (KeyError, TypeError, ValueError):
            self.reason = "INVALID_OBSERVATION"
        return self.reason in {"READY", "NO_ACTIVE_SAMPLE", "ACTIVE_ONLY", "ACTIVE_AFTER_RETURN",
                               "IDLE_PENDING"}

    def _classify(self, sample: Sample, row: Row) -> str:
        if (Identity.parse(row) != self.target or row["observer_id"] != self.observer.session_id
                or self.observer.session_id == self.target.session_id):
            return "IDENTITY_CHANGED"
        idle = row["request_id"] is None and row["session_status"] == "sleeping"
        if len(self.samples) == 1:
            if not idle:
                return "NOT_READY"
            self.baseline = datetime.fromisoformat(row["last_request_start_time"])
            return "READY"
        if self.sent is None or sample.start <= self.sent:
            return "NO_ACTIVE_SAMPLE" if idle or self.sent is not None else "NOT_READY"
        if self.sent < self.samples[0].end or (
            self.returned is not None and self.sent >= self.returned
        ):
            return "INVALID_TIMING"
        if self.returned is not None and sample.start <= self.returned <= sample.end:
            # A sample crossing adapter return cannot establish either side.
            return self.reason
        after = self.returned is not None and sample.start > self.returned
        if idle:
            if self.active is None:
                return "NO_ACTIVE_SAMPLE"
            if not after:
                return "IDLE_BEFORE_RETURN"
            if (row["recent_handle"] != self.active.handle
                    or datetime.fromisoformat(row["last_request_start_time"]) != self.active.session_start
                    or datetime.fromisoformat(row["last_request_end_time"])
                    < self.active.started):
                return "PREVIOUS_REQUEST_UNKNOWN"
            if self.first_idle is None:
                self.first_idle = sample.end
                return "IDLE_PENDING"
            self.ended = True
            return "ENDED_CAUSE_UNKNOWN"

        body = self.control.text.encode("utf-16le")
        fingerprint = hashlib.sha256(body).hexdigest().upper()
        key = Request(row["request_id"], datetime.fromisoformat(row["start_time"]),
                      row["sql_handle"], row["statement_start_offset"], row["statement_end_offset"],
                      datetime.fromisoformat(row["last_request_start_time"]))
        ends = {-1, len(body), len(self.control.text.rstrip().encode("utf-16le"))}
        assert self.baseline is not None
        if (row["request_database_id"] != self.target.database_id
                or type(key.request_id) is not int or key.request_id < 0
                or not re.fullmatch("[0-9A-F]{128}", key.handle)
                or key.start_offset != 0 or key.end_offset not in ends
                or row["batch_sha256"] != fingerprint
                or key.session_start <= self.baseline
                or key.started <= self.baseline
                or (self.active is not None and key != self.active)
                or self.first_idle is not None):
            return "REQUEST_MISMATCH"
        if self.active is None and after:
            return "MISSING_ACTIVE_BASELINE"
        self.active = key
        self.last_active = sample.start
        if after:
            self.still_running = True
            return "ACTIVE_AFTER_RETURN"
        return "ACTIVE_ONLY"


def watch_control(target: SQLServerAdapter, observer: Observer) -> Trace:
    """One control only. Caller retains ownership of both preflighted adapters."""
    if (target is observer or target.instance != observer.instance
            or target.instance.environment != "test"
            or any(a.capabilities is None or not a.capabilities.product_version.startswith("16.")
                   for a in (target, observer))):
        raise ToolkitError("AssetRejected", "Two matching SQL Server 2022 test adapters required.")
    control = fixture(target.registry, "timeout_control")

    def identify(adapter: SQLServerAdapter) -> Identity:
        result = adapter.execute_readonly(fixture(adapter.registry, "timeout_identity"))
        if not result.success:
            raise ToolkitError(result.error_type or "IdentityRejected",
                               result.error_message or "Identity query failed.")
        return Identity.parse(one(result))

    a, b = identify(target), identify(observer)
    if (a.session_id == b.session_id or a.connection_id == b.connection_id
            or a.database_id != b.database_id):
        raise ToolkitError("IdentityRejected", "Independent test connections required.")
    trace = Trace(a, b, control)

    deadline = time.perf_counter() + 8

    def poll() -> bool:
        start = time.perf_counter()
        if start + 1 >= deadline:
            trace.reason = "WINDOW_EXHAUSTED"
            return False
        result = observer.sample(a)
        end = time.perf_counter()
        if end > deadline:
            trace.samples.append(Sample(start, end, result))
            trace.reason = "WINDOW_EXCEEDED"
            return False
        return trace.record(Sample(start, end, result))

    def run() -> None:
        trace.sent = time.perf_counter()
        trace.result = target.execute_readonly(control)
        trace.returned = time.perf_counter()

    if not poll():
        return trace
    if time.perf_counter() + 3 >= deadline:
        trace.reason = "WINDOW_EXHAUSTED"
        return trace
    # No Future timeout. ODBC and SqlDeadline own the target query timeout.
    with ThreadPoolExecutor(max_workers=1) as pool:
        task = pool.submit(run)
        while len(trace.samples) < 80:
            time.sleep(0.1)
            if not poll():
                break
            if task.done() and trace.returned is not None and trace.samples[-1].start > trace.returned:
                if trace.active is None or (trace.result is not None and trace.result.success):
                    break
        task.result()
    return trace


if __name__ == "__main__":
    # Offline fixture verification only. Never load Inventory, credentials or drivers.
    with TemporaryDirectory() as directory:
        stage_registry(Path(directory))
        print(json.dumps({"fixtures": PINS, "live": "NOT_EXECUTED"}, indent=2))
