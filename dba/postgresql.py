"""PostgreSQL read-only adapter with bounded Registry execution."""

from __future__ import annotations

import hashlib
import math
import selectors
import time
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
from types import TracebackType
from typing import Any, Protocol, cast

from dba.adapters import Adapter
from dba.collectors import CollectorResult
from dba.core import DatabaseInstance, DatabaseType
from dba.credentials import CredentialProvider, Mode, validate_monitoring_credential
from dba.database_errors import (
    DatabaseErrorDetail,
    normalize_postgresql_error,
    with_timeout_evidence,
)
from dba.errors import (
    ToolkitError,
    client_sql_deadline_error,
    database_error_log_fields,
    record_query_cleanup,
)
from dba.inventory import ValidationError
from dba.logging import SENSITIVE, configure_logging, redact
from dba.registry import (
    SqlScript,
    SqlScriptRegistry,
    bind_sql_text_limit,
    fetch_bounded_rows,
)
from dba.settings import PostgreSQLSettings
from dba.sql_timeout import SqlDeadline, SqlDeadlineExpired

POSTGRESQL_TOP_SQL_METRICS = frozenset({
    "total_exec_time", "mean_exec_time", "calls", "shared_blks_read",
    "shared_blks_hit", "temp_blks_written", "wal_bytes",
})
_PREFLIGHT_RIGHTS = ("SET", "UPDATE")
_SESSION_SETUP_RESERVE_MS = 250
_SERVER_RESPONSE_MARGIN_MS = 250


def _server_timeout_budget_error(
    script: SqlScript, deadline: SqlDeadline, phase: str,
) -> ToolkitError:
    message = "Insufficient client deadline budget for PostgreSQL statement_timeout; SELECT was not sent."
    detail = with_timeout_evidence(
        DatabaseErrorDetail("postgresql", "psycopg", None, None, message, "TIMEOUT",
                            error_category="TIMEOUT"),
        execution_phase=phase,
        timeout_seconds=deadline.timeout_seconds,
        effective_timeout_seconds=deadline.timeout_seconds,
        script_timeout_seconds=script.metadata.timeout_seconds,
        elapsed_ms=int(deadline.elapsed() * 1000),
        script_path=f"postgresql/{script.metadata.name}.sql",
    )
    assert detail.timeout is not None
    detail = replace(detail, timeout=replace(
        detail.timeout, cancellation_status="NOT_APPLICABLE",
        mechanism=None, cancellation_reason=None,
    ))
    return ToolkitError("ServerTimeoutBudgetUnavailable", message, database_error=detail)


class _DeadlineWaitMixin:
    """Apply the active SQL deadline to Psycopg's synchronous socket wait."""

    _dba_sql_deadline: SqlDeadline | None = None

    def wait(self, gen: Any, interval: float = 0.1,
             timeout: float | None = None) -> Any:
        deadline = self._dba_sql_deadline
        if deadline is None:
            if timeout is None:
                return super().wait(gen, interval=interval)  # type: ignore[misc]
            return super().wait(gen, interval=interval, timeout=timeout)  # type: ignore[misc]
        # Psycopg 3.2 has no wait(timeout=...). Its generator yields read/write
        # masks compatible with selectors. Driving it here also bypasses the
        # driver's interrupt handler, which can send a protocol CancelRequest.
        deadline.require_remaining("Execute")
        wait_until = deadline.clock() + timeout if timeout is not None else deadline.expires_at
        try:
            events = next(gen)
            with selectors.DefaultSelector() as selector:
                sock = self.pgconn.socket  # type: ignore[attr-defined]
                selector.register(sock, events)
                while True:
                    remaining = min(deadline.require_remaining("Execute"), wait_until - deadline.clock())
                    if remaining <= 0:
                        raise SqlDeadlineExpired("Execute")
                    ready = selector.select(remaining)
                    deadline.require_remaining("Execute")
                    if ready:
                        new_events = gen.send(ready[0][1])
                        if new_events != events:
                            selector.modify(sock, new_events)
                            events = new_events
        except StopIteration as result:
            deadline.require_remaining("Execute")
            return result.value


def _connect_with_deadline_wait(driver: Any, **kwargs: Any) -> Any:
    """Use Psycopg's public Connection.connect factory with a deadline-aware subclass."""
    connection_type = getattr(driver, "Connection", None)
    if not isinstance(connection_type, type):
        # Lightweight injected Fake Drivers keep their existing connect API.
        return driver.connect(**kwargs)
    deadline_connection_type = type(
        "DeadlineConnection", (_DeadlineWaitMixin, connection_type), {}
    )
    connector = getattr(deadline_connection_type, "connect", None)
    if not callable(connector):
        return driver.connect(**kwargs)
    return connector(**kwargs)


class Cursor(Protocol):
    description: Sequence[Any] | None

    def execute(self, sql: str, params: Sequence[Any] | None = None) -> Any: ...
    def fetchmany(self, size: int) -> Sequence[Sequence[Any]]: ...
    def close(self) -> None: ...


class Connection(Protocol):
    autocommit: bool

    def cursor(self) -> Cursor: ...
    def execute(self, query: str, params: Sequence[Any] | None = None) -> Cursor: ...
    def rollback(self) -> None: ...
    def close(self) -> None: ...


class Driver(Protocol):
    def connect(self, **kwargs: Any) -> Connection: ...


def load_driver() -> Driver:
    from dba.driver_manager import load_database_driver

    return cast(Driver, load_database_driver(DatabaseType.POSTGRESQL, "psycopg"))


def _driver_error(
    exc: Exception,
    phase: str,
    secret: str = "",
    *,
    top_sql: bool = False,
    execution_phase: str | None = None,
    timeout_seconds: int | None = None,
    effective_timeout_seconds: int | None = None,
    script_timeout_seconds: int | None = None,
    elapsed_ms: int | None = None,
    script_path: str | None = None,
) -> ToolkitError:
    detail = normalize_postgresql_error(exc, (secret,), connecting=phase == "Connection")
    state = detail.sqlstate
    if script_path is not None and execution_phase is not None:
        detail = with_timeout_evidence(
            detail,
            execution_phase=execution_phase,
            timeout_seconds=timeout_seconds,
            effective_timeout_seconds=effective_timeout_seconds,
            script_timeout_seconds=script_timeout_seconds,
            elapsed_ms=elapsed_ms,
            script_path=script_path,
        )
    if detail.error_category == "TIMEOUT":
        return ToolkitError(f"{phase}Timeout", f"{phase} timed out; check configured limits.", database_error=detail)
    if detail.error_category == "PERMISSION_DENIED":
        return ToolkitError(
            "QueryDenied",
            f"{detail.message} Review docs/DATABASE_PERMISSIONS.md for this PostgreSQL version and denied operation.",
            database_error=detail,
        )
    if top_sql and state == "55000":
        return ToolkitError("TopSQLSourceNotConfigured",
                            "pg_stat_statements is not active; verify its reviewed module configuration manually.",
                            database_error=detail)
    if detail.error_category == "CONNECTION_LOST":
        error_type = "ConnectionLost" if phase == "Connection" else "QueryConnectionLost"
        return ToolkitError(error_type, "Connection was lost during database operation.", database_error=detail)
    if detail.error_category == "CANCELLED_CONFIRMED":
        return ToolkitError("QueryCancelled", "The database confirmed that the query was cancelled.",
                            database_error=detail)
    if detail.error_category == "CANCEL_STATUS_UNKNOWN":
        return ToolkitError("QueryCancelStatusUnknown", "Query cancellation status is unknown; connection will be discarded.",
                            database_error=detail)
    error_type = "ConnectionFailed" if phase == "Connection" else f"{phase}Failed"
    message = (f"{phase} failed; vendor error details are available below."
               if detail is not None else
               f"{phase} failed; check connectivity and monitoring account.")
    return ToolkitError(error_type, message, database_error=detail)


class PostgreSQLAdapter(Adapter):
    """One serial, autocommit, read-only connection per adapter."""

    REQUIRED = ("preflight", "server_info", "database_status", "active_sessions",
                "long_running", "transactions", "blocking")

    def __init__(self, instance: DatabaseInstance, provider: CredentialProvider,
                 registry: SqlScriptRegistry, settings: PostgreSQLSettings | None = None,
                 mode: Mode = Mode.PRODUCTION, *, driver: Driver | None = None) -> None:
        try:
            super().__init__(instance, provider, mode)
        except ValueError:
            raise ToolkitError("CredentialRejected", "MockCredentialProvider is prohibited in production.") from None
        if instance.db_type != DatabaseType.POSTGRESQL:
            raise ToolkitError("NotImplemented", "Not implemented for this database type.")
        if not instance.enabled:
            raise ToolkitError("InstanceDisabled", "Inventory instance is disabled.")
        self.registry = registry
        self.settings = settings or PostgreSQLSettings()
        self.ssl_evidence: dict[str, Any] = {
            "sslmode": self.settings.sslmode,
            "configured_sslmode": instance.connection.get("sslmode"),
            "sslmode_source": "inventory" if "sslmode" in instance.connection else "runtime",
            "driver_sslmode": None, "ssl_in_use": None,
        }
        self._driver = driver
        self._connection: Connection | None = None
        self._password = ""
        self._ready = False
        self._version = ""
        self._server_statement_timeout_ms: int | None = None
        self.preflight_checks: dict[str, bool] = {}
        self.privilege_classification: dict[str, object] = {}

    def _audit(self, script: str, started: float, error: ToolkitError | None,
               details: dict[str, Any] | None = None) -> None:
        configure_logging().info("event", extra={"event": {
            **(details or {}), "database_id": self.instance.id, "module": "postgresql",
            "sql_script": script, "result": "failed" if error else "ok",
            "elapsed_time": time.monotonic() - started,
            "error_type": error.error_type if error else None,
            **database_error_log_fields(error.database_error_payload() if error else None),
        }})

    def connect(self) -> None:
        if self._connection is not None:
            raise ToolkitError("AlreadyConnected", "Adapter already connected.")
        started = time.monotonic()
        error: ToolkitError | None = None
        phase = "Registry"
        try:
            scripts = [self.registry.get(name, DatabaseType.POSTGRESQL) for name in self.REQUIRED]
            for script in scripts:
                self.registry.authorize(script, DatabaseType.POSTGRESQL)
            preflight_timeout = self.settings.effective_sql_timeout(
                self.registry.get("preflight", DatabaseType.POSTGRESQL).metadata.timeout_seconds,
            )
            startup_timeout_ms = (
                preflight_timeout * 1000 - _SESSION_SETUP_RESERVE_MS - _SERVER_RESPONSE_MARGIN_MS
            )
            phase = "Connection"
            driver = self._driver or load_driver()
            try:
                credential = self.provider.get_credential(self.instance.credential_alias)
                validate_monitoring_credential(credential)
            except Exception:
                raise ToolkitError("CredentialRejected", "Monitoring credential unavailable or prohibited.") from None
            self._password = credential.password
            self.ssl_evidence.update(driver_sslmode=self.settings.sslmode, ssl_in_use=None)
            self._connection = _connect_with_deadline_wait(
                driver,
                host=self.instance.host, port=self.instance.port,
                dbname=self.instance.database or "postgres", user=credential.username,
                password=credential.password, connect_timeout=self.settings.connect_timeout,
                sslmode=self.settings.sslmode, application_name="dba-toolkit",
                options=(f"-c default_transaction_read_only=on "
                         f"-c statement_timeout={startup_timeout_ms}"),
                autocommit=True,
            )
            pgconn = getattr(self._connection, "pgconn", None)
            self.ssl_evidence["ssl_in_use"] = getattr(pgconn, "ssl_in_use", None)
            if not self._connection.autocommit:
                raise ToolkitError("AutocommitRequired", "Driver did not enable autocommit.")
            self._server_statement_timeout_ms = startup_timeout_ms
            self.preflight_checks["connect"] = True
            self._preflight()
            self._ready = True
        except ToolkitError as exc:
            error = exc
        except (ValidationError, OSError, UnicodeError) as exc:
            error = (ToolkitError("RegistryRejected", "Required SQL assets are missing or invalid.")
                     if phase == "Registry" else _driver_error(exc, "Connection", self._password))
        except Exception as exc:
            error = _driver_error(exc, "Connection", self._password)
        except BaseException:
            self._close()
            raise
        finally:
            self._audit("connect", started, error)
            if error is not None:
                self._close()
        if error is not None:
            raise error from None

    def _preflight(self) -> None:
        # Both values are permission names used only in read-only catalog checks.
        result = self._run(
            self.registry.get("preflight", DatabaseType.POSTGRESQL), _PREFLIGHT_RIGHTS
        )
        if not result.success or result.truncated or len(result.rows) != 1:
            raise ToolkitError(
                result.error_type or "PreflightFailed",
                result.error_message or "PostgreSQL monitor preflight is incomplete.",
                database_error=result.database_error,
            )
        row = result.rows[0]
        version_num = row.get("server_version_num")
        if type(version_num) is not int or not 140000 <= version_num < 190000:
            raise ToolkitError("UnsupportedVersion", "PostgreSQL 14 through 18 is required.")
        self._version = str(version_num)
        if row.get("default_transaction_read_only") != "on" or row.get("transaction_read_only") != "on":
            raise ToolkitError("ReadOnlyRequired", "PostgreSQL session is not read-only.")
        monitor = row.get("monitor_user")
        if not isinstance(monitor, str) or not monitor.strip():
            raise ToolkitError("PreflightFailed", "PostgreSQL monitoring identity is unavailable.")
        privileged = ("rolsuper", "rolcreatedb", "rolcreaterole", "rolreplication", "rolbypassrls")
        if any(row.get(name) is not False for name in privileged):
            raise ToolkitError("PrivilegedAccount", "Dedicated non-privileged monitoring account required.")
        risk = row.get("unsafe_capability")
        public_temp = row.get("public_temp")
        broad_read = row.get("broad_read_member")
        if (not isinstance(risk, str) or not risk or not isinstance(public_temp, bool)
                or not isinstance(broad_read, bool)):
            raise ToolkitError("PreflightFailed", "PostgreSQL permission evidence is incomplete.")
        if risk != "NONE":
            reason = {"type": "postgresql_permission", "name": risk}
            if risk == "ROLE_RISK":
                for field in ("direct_member", "inherited_now", "can_switch"):
                    flag = row.get(field)
                    reason[field] = str(flag) if type(flag) is bool else "UNKNOWN"
            raise ToolkitError(
                "PrivilegedAccount", "PostgreSQL monitoring account has an unsafe permission.",
                trigger_reason=reason,
            )
        if version_num >= 150000:
            self._check_parameter_permissions(version_num // 10000)
        self.privilege_classification = {
            "classification": "NON_PRIVILEGED",
            "public_temp": public_temp, "broad_read_member": broad_read,
        }
        # Feature visibility is not preflighted here. The selected reviewed
        # collector query reports its vendor access error when invoked.

    def _check_parameter_permissions(self, major: int) -> None:
        script = self.registry.get("preflight_parameters", DatabaseType.POSTGRESQL)
        if str(major) not in script.metadata.version_families:
            raise ToolkitError("RegistryRejected", "PostgreSQL parameter ACL route is unavailable.")
        result = self._run(script)
        if not result.success or result.truncated:
            raise ToolkitError(
                result.error_type or "PreflightFailed",
                result.error_message or "PostgreSQL parameter privilege inventory is incomplete.",
                database_error=result.database_error,
            )
        for row in result.rows:
            source = row.get("grant_source")
            privilege = row.get("privilege_type")
            grantable = row.get("is_grantable")
            if (source not in ("DIRECT", "MEMBER", "PUBLIC") or type(grantable) is not bool
                    or privilege not in ("SET", "ALTER SYSTEM")):
                raise ToolkitError("PreflightFailed", "Unverified PostgreSQL parameter privilege.")
            if grantable or privilege == "ALTER SYSTEM" or row.get("context") != "user":
                risk = ("PARAMETER_DELEGATION" if grantable else
                        "ALTER_SYSTEM" if privilege == "ALTER SYSTEM" else "RESTRICTED_SET")
                raise ToolkitError(
                    "PrivilegedAccount", "Unsafe or unverified PostgreSQL parameter permission.",
                    trigger_reason={"type": "parameter_permission", "name": risk, "source": str(source)},
                )

    def _close(self) -> bool:
        connection, self._connection = self._connection, None
        self._server_statement_timeout_ms = None
        self._ready = False
        self._password = ""
        self._version = ""
        ok = True
        if connection is not None:
            try:
                if not connection.autocommit:
                    connection.rollback()
            except Exception:
                ok = False
            finally:
                try:
                    connection.close()
                except Exception:
                    ok = False
        return ok

    def disconnect(self) -> None:
        if not self._close():
            raise ToolkitError("CleanupFailed", "Connection cleanup failed; check server session state.")

    def __enter__(self) -> PostgreSQLAdapter:
        self.connect()
        return self

    def __exit__(self, exc_type: type[BaseException] | None, exc: BaseException | None,
                 traceback: TracebackType | None) -> None:
        if exc_type is None:
            self.disconnect()
        else:
            self._close()

    def _safe_value(self, value: Any) -> Any:
        if isinstance(value, str):
            return redact(value.replace(self._password, "[REDACTED]") if self._password else value)
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        if isinstance(value, Decimal):
            return str(value)
        if isinstance(value, dict):
            return {str(key): "[REDACTED]" if SENSITIVE.search(str(key)) else self._safe_value(item)
                    for key, item in value.items()}
        return redact(value)

    def execute_readonly(self, script: SqlScript) -> CollectorResult:
        if not self._ready:
            raise ToolkitError("PreflightRequired", "A preflight-approved PostgreSQL monitor is required.")
        if (isinstance(script, SqlScript) and script.metadata.name == "top_sql"
                and script.metadata.feature == "top-sql"):
            raise ToolkitError("InvalidParameters", "Top SQL must use the validated parameter binding interface.")
        if isinstance(script, SqlScript) and script.metadata.name in {"blocking_locks", "blocking_locks_pg13"}:
            raise ToolkitError("InvalidParameters", "Lock evidence must use the observed PID binding interface.")
        if isinstance(script, SqlScript) and script.metadata.name in {
                "disk_heap_capability", "disk_heap_identity", "disk_heap_approx"}:
            raise ToolkitError("InvalidParameters", "Heap evidence requires the bounded binding interface.")
        return self._run(script)

    def execute_top_sql_readonly(self, script: SqlScript, top_n: int, metric: str) -> CollectorResult:
        """Execute only the fixed, parameterized PostgreSQL Top SQL Registry entry."""
        if not self._ready:
            raise ToolkitError("PreflightRequired", "A preflight-approved PostgreSQL monitor is required.")
        if (script.metadata.name != "top_sql" or script.metadata.feature != "top-sql"
                or script.metadata.database_type != DatabaseType.POSTGRESQL
                or type(top_n) is not int or not 1 <= top_n <= 100
                or metric not in POSTGRESQL_TOP_SQL_METRICS):
            raise ToolkitError("InvalidParameters", "Top SQL limit or ranking metric is invalid.")
        return self._run(script, (top_n, metric))

    def execute_blocking_locks(self, script: SqlScript, pids: list[int]) -> CollectorResult:
        if not self._ready:
            raise ToolkitError("PreflightRequired", "A preflight-approved PostgreSQL monitor is required.")
        if (script.metadata.name not in {"blocking_locks", "blocking_locks_pg13"}
                or script.metadata.feature != "slow" or script.metadata.database_type != DatabaseType.POSTGRESQL
                or not 1 <= len(pids) <= script.metadata.max_rows
                or any(type(pid) is not int or not 0 < pid <= 2147483647 for pid in pids)):
            raise ToolkitError("InvalidParameters", "Lock evidence requires a bounded list of observed PIDs.")
        return self._run(script, (pids,))

    def execute_disk_heap(self, script: SqlScript, budget: SqlDeadline, parameters: tuple[Any, ...] = (),
                          *, extension_schema: str | None = None) -> CollectorResult:
        if not self._ready:
            raise ToolkitError("PreflightRequired", "A preflight-approved PostgreSQL monitor is required.")
        expected = {"disk_heap_capability": 0, "disk_heap_identity": 1, "disk_heap_approx": 12}
        name = script.metadata.name
        if (script.metadata.feature != "disk-growth" or script.metadata.database_type != DatabaseType.POSTGRESQL
                or expected.get(name) != len(parameters)
                or (name == "disk_heap_approx") != (extension_schema is not None)
                or extension_schema is not None and (not extension_schema or "\x00" in extension_schema)):
            raise ToolkitError("InvalidParameters", "Heap evidence requires the reviewed PostgreSQL bindings.")
        arguments = ("EXECUTE",) if name == "disk_heap_capability" else parameters
        return self._run(script, arguments, budget=budget, extension_schema=extension_schema)

    def _run(self, script: SqlScript, parameters: tuple[Any, ...] | None = None, *,
             budget: SqlDeadline | None = None, extension_schema: str | None = None) -> CollectorResult:
        started_at = datetime.now(timezone.utc)
        started = time.monotonic()
        cursor: Cursor | None = None
        rows: tuple[dict[str, Any], ...] = ()
        truncated = False
        result_bytes = 0
        error: ToolkitError | None = None
        authorized = False
        script_name = "unregistered"
        execution_phase = "Execute"
        deadline: SqlDeadline | None = None
        server_timeout_ms: int | None = None
        pre_execute_remaining_ms: int | None = None
        timeout_reconfigured = False
        try:
            self.registry.authorize(script, DatabaseType.POSTGRESQL)
            authorized = True
            script_name = script.metadata.name
            if self._connection is None:
                raise ToolkitError("NotConnected", "Connection is closed.")
            effective_timeout = self.settings.effective_sql_timeout(script.metadata.timeout_seconds)
            if budget is not None:
                effective_timeout = min(effective_timeout, math.floor(budget.remaining()))
                if effective_timeout < 1:
                    raise ToolkitError("BudgetExhausted", "The overall heap inspection budget was exhausted.")
            deadline = SqlDeadline.start(effective_timeout)
            setattr(self._connection, "_dba_sql_deadline", deadline)
            execution_phase = "SessionSetup"
            if parameters is not None and not (
                (script.metadata.name == "preflight" and script.metadata.feature == "preflight"
                 and parameters == _PREFLIGHT_RIGHTS)
                or (script.metadata.name == "top_sql" and script.metadata.feature == "top-sql" and len(parameters) == 2)
                or (script.metadata.name in {"blocking_locks", "blocking_locks_pg13"}
                    and script.metadata.feature == "slow" and len(parameters) == 1)
                or (budget is not None and script.metadata.name in {
                    "disk_heap_capability", "disk_heap_identity", "disk_heap_approx"})
            ):
                raise ToolkitError("InvalidParameters", "Bindings require a reviewed parameterized PostgreSQL query.")
            sql = script.text
            if extension_schema is not None:
                marker = "__dba_pgstattuple_schema__"
                if sql.count(marker) != 1:
                    raise ToolkitError("RegistryRejected", "The reviewed heap query requires one schema marker.")
                identifier = extension_schema.replace('"', '""').replace("%", "%%")
                sql = sql.replace(marker, '"' + identifier + '"')
            execution_text, execution_parameters = bind_sql_text_limit(sql, self.settings.max_sql_text_chars,
                                                                          "%s", parameters)
            cursor = self._connection.cursor()
            remaining_ms = math.floor(deadline.require_remaining(execution_phase) * 1000)
            nominal_ms = effective_timeout * 1000 - _SESSION_SETUP_RESERVE_MS - _SERVER_RESPONSE_MARGIN_MS
            # Startup already installs the normal cap. Reuse it when it fits;
            # otherwise budget one SET using the time left after local preparation.
            if self._server_statement_timeout_ms == nominal_ms and remaining_ms > (
                nominal_ms + _SERVER_RESPONSE_MARGIN_MS
            ):
                server_timeout_ms = nominal_ms
            else:
                candidate_ms = remaining_ms - _SESSION_SETUP_RESERVE_MS - _SERVER_RESPONSE_MARGIN_MS
                if candidate_ms <= 0:
                    raise _server_timeout_budget_error(script, deadline, execution_phase)
                if self._server_statement_timeout_ms != candidate_ms:
                    timeout_cursor = self._connection.execute(
                        "SELECT pg_catalog.set_config('statement_timeout', %s, false)",
                        (f"{candidate_ms}ms",),
                    )
                    timeout_cursor.close()
                    self._server_statement_timeout_ms = candidate_ms
                    timeout_reconfigured = True
                server_timeout_ms = candidate_ms
            deadline.require_remaining(execution_phase)
            execution_phase = "Execute"
            pre_execute_remaining_ms = math.floor(deadline.require_remaining(execution_phase) * 1000)
            if pre_execute_remaining_ms <= server_timeout_ms + _SERVER_RESPONSE_MARGIN_MS:
                raise _server_timeout_budget_error(script, deadline, execution_phase)
            if execution_parameters is None:
                cursor.execute(execution_text)
            else:
                cursor.execute(execution_text, execution_parameters)
            deadline.require_remaining("Execute")
            if cursor.description is None:
                raise ToolkitError("InvalidResult", "Read-only script returned no rowset.")
            columns = [str(column.name) for column in cursor.description]
            execution_phase = "Fetch"
            bounded = fetch_bounded_rows(
                cursor, script.metadata.max_rows, script.metadata.max_result_bytes,
                deadline=deadline,
            )
            truncated = bounded.truncated
            result_bytes = bounded.result_bytes
            rows = tuple(self._safe_value(dict(zip(columns, row, strict=True))) for row in bounded.rows)
        except ToolkitError as exc:
            error = exc
        except SqlDeadlineExpired:
            assert deadline is not None
            error = client_sql_deadline_error(
                "postgresql", "psycopg", execution_phase=execution_phase,
                timeout_seconds=deadline.timeout_seconds,
                script_timeout_seconds=script.metadata.timeout_seconds,
                elapsed_ms=int(deadline.elapsed() * 1000),
                script_path=f"{script.metadata.database_type.value}/{script_name}.sql",
            )
        except (ValidationError, OSError, UnicodeError) as exc:
            error = (ToolkitError("RegistryRejected", "SQL is not an unchanged reviewed script from this registry.")
                     if not authorized else _driver_error(
                         exc, "Query", self._password, top_sql=script_name == "top_sql",
                         execution_phase=execution_phase,
                         timeout_seconds=deadline.timeout_seconds if deadline else None,
                         effective_timeout_seconds=(deadline.timeout_seconds if deadline else
                                                     self.settings.effective_sql_timeout(
                                                         script.metadata.timeout_seconds)),
                         script_timeout_seconds=script.metadata.timeout_seconds,
                         elapsed_ms=int((time.monotonic() - started) * 1000),
                         script_path=f"{script.metadata.database_type.value}/{script_name}.sql"))
        except Exception as exc:
            error = _driver_error(
                exc, "Query", self._password, top_sql=script_name == "top_sql",
                execution_phase=execution_phase,
                timeout_seconds=deadline.timeout_seconds if deadline else None,
                effective_timeout_seconds=(deadline.timeout_seconds if deadline else
                                           self.settings.effective_sql_timeout(
                                               script.metadata.timeout_seconds)),
                script_timeout_seconds=script.metadata.timeout_seconds,
                elapsed_ms=int((time.monotonic() - started) * 1000),
                script_path=f"{script.metadata.database_type.value}/{script_name}.sql")
        except BaseException:
            self._close()
            raise
        finally:
            cursor_status = "NOT_OPENED"
            if cursor is not None:
                try:
                    cursor.close()
                    cursor_status = "SUCCESS"
                except Exception:
                    cursor_status = "FAILED"
                    error = error or ToolkitError("CleanupFailed", "Query cursor cleanup failed.")
            if error is not None:
                rows = ()
                truncated = False
                result_bytes = 0
                close_ok = self._close()
                record_query_cleanup(error, cursor_status, close_ok)
            details: dict[str, Any] = {"row_count": len(rows), "truncated": truncated,
                                       "result_bytes": result_bytes}
            if authorized:
                details.update({"sql_sha256": hashlib.sha256(script.text.encode()).hexdigest(),
                                "timeout_seconds": deadline.timeout_seconds if deadline else None,
                                "script_timeout_seconds": script.metadata.timeout_seconds,
                                "server_statement_timeout_ms": server_timeout_ms,
                                "postgresql_pre_execute_remaining_ms": pre_execute_remaining_ms,
                                "postgresql_statement_timeout_reconfigured": timeout_reconfigured,
                                "effective_timeout_seconds": (deadline.timeout_seconds if deadline else
                                                               self.settings.effective_sql_timeout(
                                                                   script.metadata.timeout_seconds)),
                                "max_rows": script.metadata.max_rows})
                details["max_result_bytes"] = script.metadata.max_result_bytes
            self._audit(script_name, started, error, details)
        return CollectorResult(self.instance.id, script_name, started_at,
                               datetime.now(timezone.utc), (time.monotonic() - started) * 1000,
                               rows, len(rows), truncated, error is None,
                               error.error_type if error else None, str(error) if error else None,
                               error.database_error_payload() if error else None)

    def get_server_version(self) -> str:
        if not self._ready:
            raise ToolkitError("PreflightRequired", "Connection preflight required.")
        return self._version

    def health_check(self) -> bool:
        return self.execute_readonly(self.registry.get("server_info", DatabaseType.POSTGRESQL)).success
