"""Single-use SQL Server ODBC mechanism control. No login or live CLI.

The test harness owns a dedicated lab connection. Only the preflighted, separate
monitor uses the Toolkit adapter. WAITFOR must never enter either SQL Registry.
"""
from __future__ import annotations

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter, sleep
from typing import Final

from dba.core import DatabaseType
from dba.database_errors import normalize_sqlserver_error
from dba.errors import ToolkitError
from dba.registry import SqlMetadata, SqlScript, SqlScriptRegistry
from dba.sqlserver import Connection, Cursor
from scripts.acceptance import verify_sqlserver_timeout as lab

DELAY: Final = "WAITFOR DELAY '00:00:04'"
DELAY_SHA256: Final = "b46f2ceb6329b14423a8cccf80dd64139e5937424bf5a54d4773f3846401ea0b"
IDENTITY_PIN: Final = "66d6593863711748a1cf800325c998e5c601ebd1d4dd4a53cf0688bba796d58b"
IDENTITY_ROOT = Path(__file__).with_name("fixtures") / "sqlserver_waitfor/sqlserver"


def _identity_script(registry: SqlScriptRegistry) -> SqlScript:
    script = registry.get("lab_identity")
    registry.authorize(script, DatabaseType.SQLSERVER)
    if registry._digest(script) != IDENTITY_PIN:
        raise ToolkitError("FixtureRejected", "Identity fixture changed.")
    return script


def stage_registry(root: Path) -> SqlScriptRegistry:
    registry = lab.stage_registry(root)
    for suffix in (".sql", ".yaml"):
        name = "lab_identity" + suffix
        with (root / "sqlserver" / name).open("xb") as dest:
            dest.write((IDENTITY_ROOT / name).read_bytes())
    _identity_script(registry)
    return registry


def _fixed_delay() -> str:
    if hashlib.sha256(DELAY.encode()).hexdigest() != DELAY_SHA256:
        raise ToolkitError("FixtureRejected", "Fixed delay changed.")
    return DELAY


@dataclass
class Evidence:
    trace: lab.Trace | None = None
    stage: str = "Admission"
    outcome: str = "NOT_EXECUTED"
    error: lab.Row | None = None
    cleanup_errors: list[lab.Row] = field(default_factory=list)
    cleanup_started: float | None = None
    closed_at: float | None = None
    observation_limit: str | None = None

    def summary(self) -> lab.Row:
        trace = self.trace
        observer_error = None
        elapsed = None
        if trace:
            observer_error = next((s.result.database_error or {"error_type": s.result.error_type}
                                   for s in trace.samples if not s.result.success), None)
            if trace.sent is not None and trace.returned is not None:
                elapsed = trace.returned - trace.sent
        return {
            "observer_error": observer_error,
            "scope": "LAB_ODBC_EXECUTE_ONLY", "sha256": DELAY_SHA256,
            "delay_seconds": 4, "query_timeout_seconds": 2,
            "stage": self.stage, "outcome": self.outcome, "error": self.error,
            "execute_entered": trace.sent if trace else None,
            "execute_returned": trace.returned if trace else None,
            "elapsed_ms": round(elapsed * 1000, 3) if elapsed is not None else None,
            "within_timeout_to_delay_window": 2 <= elapsed < 4 if elapsed is not None else None,
            "last_active": trace.last_active if trace else None,
            "first_idle": trace.first_idle if trace else None,
            "cleanup_started": self.cleanup_started, "closed_at": self.closed_at,
            "cleanup_errors": self.cleanup_errors,
            "connection": "DISCARDED" if self.closed_at is not None else "UNKNOWN",
            "observation": trace.reason if trace else "NOT_STARTED",
            "observation_limit": self.observation_limit,
            "poll_count": len(trace.samples) if trace else 0,
            "active_after_return": True if trace and trace.still_running else None,
            "end_observed": True if trace and trace.ended else None,
            "attention": "NOT_VERIFIED", "cancel_cause": "UNKNOWN",
            "product_acceptance": "NOT_EXECUTED", "network_fetch": "NOT_EXECUTED",
        }


def _identity(row: lab.Row) -> lab.Identity:
    if (row["major_version"] != 16 or row["transaction_count"] != 0
            or not re.fullmatch("[A-F0-9]{64}", row["principal_hash"])):
        raise ValueError("Unexpected version, transaction or principal")
    return lab.Identity.parse(row)


def _target_row(cursor: Cursor, script: SqlScript) -> lab.Row:
    cursor.execute(script.text)
    if not cursor.description:
        raise ValueError("Missing identity result")
    columns = [col[0] for col in cursor.description]
    rows = cursor.fetchmany(2)
    if len(rows) != 1:
        raise ValueError("Ambiguous identity")
    row = dict(zip(columns, rows[0], strict=True))
    if isinstance(row["login_time"], datetime):
        row["login_time"] = row["login_time"].isoformat()
    return row


def run_once(target: Connection, observer: lab.Observer, *,
             odbc_error: type[Exception]) -> Evidence:
    """Consume one isolated autocommit lab connection, never an application connection.

    Supply the driver's error class (pyodbc.Error on an approved host). The caller
    owns the independent observer and the host/asset checks. No connection factory.
    """
    if target is observer._connection:
        raise ToolkitError("IdentityRejected", "Do not use the monitor as the lab connection.")
    evidence = Evidence()
    closed = False

    def close(handle: Connection | Cursor, kind: str) -> None:
        try:
            handle.close()
        except odbc_error as exc:
            evidence.cleanup_errors.append({"operation": kind, **normalize_sqlserver_error(exc).to_dict()})
        else:
            if kind == "connection":
                evidence.closed_at = perf_counter()

    def discard() -> None:
        nonlocal closed
        closed = True
        close(target, "connection")

    def prepare() -> lab.Trace:
        asset = observer.instance
        if (asset.environment != "test" or asset.host not in {"127.0.0.1", "::1", "localhost"}
                or observer.capabilities is None
                or not observer.capabilities.product_version.startswith("16.")
                or observer.settings.effective_sql_timeout(2) != 2
                or 0 < target.timeout < 2
                or not target.autocommit):
            raise ToolkitError("AssetRejected", "Need an isolated SQL Server 2022 lab pair.")
        delay = _fixed_delay()
        script = _identity_script(observer.registry)
        evidence.stage = "ObserverIdentity"
        observed = observer.execute_readonly(script)
        if not observed.success:
            raise ToolkitError("ObserverFailed", "Observer identity failed.",
                               database_error=observed.database_error)
        monitor = lab.one(observed)
        other = _identity(monitor)
        evidence.stage = "TargetIdentity"
        target.timeout = 1
        if target.timeout != 1:
            raise ToolkitError("TimeoutRejected", "Identity query must have a one-second timeout.")
        cursor = target.cursor()
        try:
            own = _target_row(cursor, script)
        finally:
            close(cursor, "identity_cursor")
        if evidence.cleanup_errors:
            raise ToolkitError("CleanupFailed", "Identity cursor cleanup failed.")
        identity = _identity(own)
        if (own["principal_hash"] == monitor["principal_hash"]
                or identity.connection_id == other.connection_id
                or identity.session_id == other.session_id
                or identity.database_id != other.database_id):
            raise ToolkitError("IdentityRejected", "Separate principals and connections required.")
        # Text comparator for the frozen trace only. Unissued, unreviewed, non-READ_ONLY.
        fingerprint = SqlScript(SqlMetadata("waitfor_fingerprint", DatabaseType.SQLSERVER, "LAB_ONLY",
                                           2, 1, False, "Not an executable Registry entry."), delay)
        return lab.Trace(identity, other, fingerprint)

    def execute(trace: lab.Trace, until: float) -> None:
        cursor = None
        try:
            evidence.stage = "CursorSetup"
            target.timeout = 2
            if target.timeout != 2:
                raise ToolkitError("TimeoutRejected", "Unexpected ODBC timeout.")
            cursor = target.cursor()
            delay = _fixed_delay()
            entered = perf_counter()
            if entered + 6 > until:
                evidence.observation_limit = "INSUFFICIENT_WINDOW"
                return
            evidence.stage = "Execute"
            trace.sent = entered
            try:
                cursor.execute(delay)
            except odbc_error as exc:
                trace.returned = perf_counter()
                detail = normalize_sqlserver_error(exc)
                evidence.error = detail.to_dict()
                evidence.outcome = "DRIVER_REPORTED" if detail.sqlstate == "HYT00" else "EXECUTE_ERROR"
            else:
                trace.returned = perf_counter()
                evidence.outcome = "RETURNED_WITHOUT_TIMEOUT"
        finally:
            evidence.cleanup_started = perf_counter()
            try:
                if cursor is not None:
                    close(cursor, "execute_cursor")
            finally:
                discard()

    try:
        try:
            trace = prepare()
        except (KeyError, TypeError, ValueError):
            evidence.error = {"error_type": "InvalidIdentityEvidence"}
            return evidence
        evidence.trace = trace
        evidence.stage = "Readiness"
        until = perf_counter() + 8

        def poll() -> bool:
            start = perf_counter()
            if start + 1 >= until:
                evidence.observation_limit = "WINDOW_EXHAUSTED"
                return False
            result = observer.sample(trace.target)
            sample = lab.Sample(start, perf_counter(), result)
            if sample.end > until:
                trace.samples.append(sample)
                evidence.observation_limit = "WINDOW_EXCEEDED"
                return False
            return trace.record(sample)

        if not poll():
            return evidence
        # Reserve the nominal four-second delay plus two seconds for observation.
        if perf_counter() + 6 > until:
            evidence.observation_limit = "INSUFFICIENT_WINDOW"
            return evidence
        with ThreadPoolExecutor(max_workers=1) as pool:
            task = pool.submit(execute, trace, until)
            while len(trace.samples) < 80:
                sleep(0.1)
                if task.done() and trace.sent is None:
                    break
                if not poll():
                    break
                if (trace.returned is not None and trace.samples[-1].start > trace.returned
                        and trace.active is None):
                    break
            else:
                evidence.observation_limit = "POLL_LIMIT"
            task.result()
    except ToolkitError as exc:
        evidence.error = exc.database_error_payload() or {"error_type": exc.error_type}
    except odbc_error as exc:
        evidence.error = normalize_sqlserver_error(exc).to_dict()
    finally:
        if not closed:
            discard()
    return evidence


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        stage_registry(Path(directory))
        _fixed_delay()
        print(json.dumps({"fixture_sha256": DELAY_SHA256, "live": "NOT_EXECUTED"}))
