from __future__ import annotations

import hashlib
import time
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
from types import TracebackType
from typing import Any, Protocol, cast

from dba.adapters import Adapter
from dba.capabilities import ServerCapabilities
from dba.collectors import CollectorResult
from dba.core import DatabaseInstance, DatabaseType
from dba.credentials import CredentialProvider, Mode, validate_monitoring_credential
from dba.database_errors import normalize_sqlserver_error
from dba.errors import (
    ToolkitError,
    client_sql_deadline_error,
    database_error_log_fields,
    deadline_interrupt_error,
    driver_error,
    record_query_cleanup,
    set_database_error_connection_status,
    sqlserver_connection_error,
)
from dba.inventory import ValidationError
from dba.logging import SENSITIVE, configure_logging, redact
from dba.registry import SqlScript, SqlScriptRegistry, bind_sql_text_limit, fetch_bounded_rows
from dba.settings import SQLServerSettings
from dba.sql_timeout import DeadlineInterrupt, InterruptOutcome, SqlDeadline, SqlDeadlineExpired


class Cursor(Protocol):
    description: Sequence[Sequence[Any]] | None

    def execute(self, sql: str, *parameters: object) -> Any: ...
    def fetchmany(self, size: int) -> Sequence[Sequence[Any]]: ...
    def close(self) -> None: ...


class Connection(Protocol):
    autocommit: bool
    timeout: int

    def cursor(self) -> Cursor: ...
    def rollback(self) -> None: ...
    def close(self) -> None: ...


class Driver(Protocol):
    def drivers(self) -> Sequence[str]: ...

    def connect(
        self, connection_string: str, *, timeout: int, autocommit: bool, readonly: bool
    ) -> Connection: ...


def load_driver() -> Driver:
    from dba.driver_manager import load_database_driver

    try:
        module = load_database_driver(DatabaseType.SQLSERVER, "pyodbc")
    except ToolkitError as exc:
        if exc.error_type == "DriverUnavailable":
            raise ToolkitError(
                "DriverUnavailable",
                "Install the sqlserver extra and approved Microsoft ODBC Driver 18 or compatible Driver 17.",
            ) from None
        raise
    # Set before this adapter calls drivers() or connect(): either can create
    # the process-wide ODBC environment. An existing environment is unchanged.
    setattr(module, "pooling", False)
    return cast(Driver, module)


def _odbc_value(value: str) -> str:
    if "\x00" in value:
        raise ToolkitError("InvalidConnectionOption", "NUL is prohibited in connection options.")
    return "{" + value.replace("}", "}}") + "}"


class SQLServerAdapter(Adapter):
    """One synchronous connection per adapter; not safe for concurrent sharing."""

    def __init__(
        self,
        instance: DatabaseInstance,
        provider: CredentialProvider,
        registry: SqlScriptRegistry,
        settings: SQLServerSettings | None = None,
        mode: Mode = Mode.PRODUCTION,
        *,
        driver: Driver | None = None,
    ) -> None:
        try:
            super().__init__(instance, provider, mode)
            if instance.environment == "production":
                from dba.credentials import validate_provider

                validate_provider(provider, Mode.PRODUCTION)
        except ValueError:
            raise ToolkitError(
                "CredentialRejected", "MockCredentialProvider is prohibited in production."
            ) from None
        if instance.db_type != DatabaseType.SQLSERVER:
            raise ToolkitError("NotImplemented", "Not implemented for this database type.")
        if not instance.enabled:
            raise ToolkitError("InstanceDisabled", "Inventory instance is disabled.")
        self.registry = registry
        self.settings = settings or SQLServerSettings()
        self._driver = driver
        self._connection: Connection | None = None
        self._password = ""
        self._ready = False
        self._version = ""
        self.preflight_server_info: CollectorResult | None = None
        self.preflight_checks: dict[str, bool] = {}
        self.privilege_classification: dict[str, Any] = {}
        self.capabilities: ServerCapabilities | None = None
        self.odbc_driver: str | None = None

    def script_for(self, name: str) -> SqlScript:
        if name == "active_sessions" and self.capabilities is not None:
            name = self.capabilities.sessions_script
        return self.registry.get(name)

    def connect(self) -> None:
        if self._connection is not None:
            raise ToolkitError("AlreadyConnected", "Adapter already connected.")
        self.preflight_checks = {}
        started = time.monotonic()
        connection_started = started
        error: ToolkitError | None = None
        phase = "Registry"
        try:
            # Validate local assets before asking for credentials or opening a socket.
            for name in (
                "monitor_capabilities",
                "monitor_permissions",
                "server_info",
                "database_status",
                "active_sessions",
                "active_sessions_legacy",
                "active_requests",
                "memory_grant_waiting",
                "memory_grant_granted",
            ):
                self.registry.authorize(self.registry.get(name), DatabaseType.SQLSERVER)
            phase = "Connection"
            driver = self._driver or load_driver()
            if self._driver is None:
                from dba.runtime import select_sqlserver_driver

                selected = select_sqlserver_driver(list(driver.drivers()))
                if selected is None:
                    raise ToolkitError(
                        "DriverUnavailable",
                        "SQL Server runtime unavailable: Microsoft ODBC Driver 18 or 17 is required. Run `dba doctor` for details.",
                    )
                self.odbc_driver = selected
            else:
                self.odbc_driver = "ODBC Driver 18 for SQL Server"
            try:
                credential = self.provider.get_credential(self.instance.credential_alias)
                validate_monitoring_credential(credential)
            except Exception:
                raise ToolkitError(
                    "CredentialRejected", "Monitoring credential unavailable or prohibited."
                ) from None
            self._password = credential.password
            parts = {
                "DRIVER": self.odbc_driver,
                "SERVER": f"tcp:{self.instance.host},{self.instance.port}",
                "DATABASE": self.instance.database or "master",
                "UID": credential.username,
                "PWD": credential.password,
                "Encrypt": "yes" if self.settings.encrypt else "no",
                "TrustServerCertificate": "yes" if self.settings.trust_server_certificate else "no",
                "APP": "dba-toolkit",
            }
            connection_string = ";".join(
                f"{key}={_odbc_value(value)}" for key, value in parts.items()
            )
            connection_started = time.monotonic()
            self._connection = driver.connect(
                connection_string,
                timeout=self.settings.connect_timeout,
                autocommit=True,
                readonly=True,
            )
            if not self._connection.autocommit:
                raise ToolkitError("AutocommitRequired", "Driver did not enable autocommit.")
            self.preflight_checks["connect"] = True
            from dba.preflight import SQLServerMonitorPreflight

            self.preflight_server_info = SQLServerMonitorPreflight().check(self)
            self._ready = True
        except ToolkitError as exc:
            error = exc
        except (ValidationError, OSError, UnicodeError) as exc:
            error = (
                ToolkitError("RegistryRejected", "Required SQL assets are missing or invalid.")
                if phase == "Registry"
                else sqlserver_connection_error(
                    exc,
                    driver=self.odbc_driver or "unavailable",
                    encrypt=self.settings.encrypt,
                    trust_server_certificate=self.settings.trust_server_certificate,
                    secret=self._password,
                    connection_timeout_seconds=self.settings.connect_timeout,
                    elapsed_ms=int((time.monotonic() - connection_started) * 1000),
                )
            )
        except Exception as exc:
            error = sqlserver_connection_error(
                exc,
                driver=self.odbc_driver or "unavailable",
                encrypt=self.settings.encrypt,
                trust_server_certificate=self.settings.trust_server_certificate,
                secret=self._password,
                connection_timeout_seconds=self.settings.connect_timeout,
                elapsed_ms=int((time.monotonic() - connection_started) * 1000),
            )
        except BaseException:
            error = ToolkitError("ConnectionInterrupted", "Connection interrupted.")
            raise
        finally:
            if error is not None:
                connection_established = self._connection is not None
                close_ok = self._close()
                if (error.error_type == "ConnectionTimeout" and error.error_category == "TIMEOUT"):
                    status = ("UNKNOWN" if not close_ok else
                              "DISCARDED" if connection_established else "NOT_ESTABLISHED")
                    set_database_error_connection_status(error, status)
            self._audit("connect", started, error)
        if error is not None:
            raise error from None

    def _close(self) -> bool:
        connection, self._connection = self._connection, None
        self._ready = False
        self._password = ""
        self._version = ""
        self.capabilities = None
        self.preflight_server_info = None
        self.odbc_driver = None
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
        if not ok:
            self._audit(
                "disconnect",
                time.monotonic(),
                ToolkitError("CleanupFailed", "Connection cleanup failed."),
            )
        return ok

    def disconnect(self) -> None:
        if not self._close():
            raise ToolkitError(
                "CleanupFailed", "Connection cleanup failed; check server session state manually."
            )

    def __enter__(self) -> SQLServerAdapter:
        self.connect()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if exc_type is None:
            self.disconnect()
        else:
            self._close()

    def _safe_value(self, value: Any) -> Any:
        if isinstance(value, str):
            text = value.replace(self._password, "[REDACTED]") if self._password else value
            return redact(text)
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        if isinstance(value, Decimal):
            return str(value)
        if isinstance(value, dict):
            # XML attributes can entity-encode a credential assignment. Leave
            # only this fixed internal column intact until the XML parser can
            # decode, redact and reserialize attributes safely.
            result: dict[str, Any] = {}
            for key, item in value.items():
                name = str(self._safe_value(key))
                result[name] = (
                    "[REDACTED]" if SENSITIVE.search(name) else
                    item if name == "plan_xml" and isinstance(item, str) else self._safe_value(item)
                )
            return result
        return redact(value)

    def execute_readonly(
        self, script: SqlScript, *, plan_parameters: tuple[int, int, int] | None = None,
        top_sql_parameters: tuple[int, str] | None = None,
        active_sql_top_n: int | None = None,
    ) -> CollectorResult:
        if not self._ready:
            raise ToolkitError(
                "PreflightRequired",
                "A connected, preflight-approved monitoring account is required.",
            )
        # Preserve the registry's controlled rejection path for runtime callers
        # passing a raw string despite the public type annotation.
        if not isinstance(script, SqlScript):
            return self._run(script)
        is_plan = script.metadata.name in {"plan_request", "plan_cached"}
        is_top_sql = script.metadata.name == "top_sql"
        is_active_sql = script.metadata.name == "active_sql"
        if script.metadata.name == "lock_metadata":
            raise ToolkitError("InvalidParameters", "Lock metadata requires the controlled database/ID binding.")
        if (is_plan != (plan_parameters is not None)
                or is_top_sql != (top_sql_parameters is not None)
                or is_active_sql != (active_sql_top_n is not None)
                or sum(value is not None for value in
                       (plan_parameters, top_sql_parameters, active_sql_top_n)) > 1):
            raise ToolkitError("InvalidParameters",
                               "Plan probes require matching controlled parameters; Top SQL and Active SQL "
                               "probes require their matching controlled parameters.")
        if plan_parameters is not None:
            size1, size2, session_id = plan_parameters
            if (type(size1) is not int or type(size2) is not int or type(session_id) is not int
                    or size1 != self.settings.plan_max_xml_size or size2 != size1
                    or not 1 <= session_id <= 32767):
                raise ToolkitError("InvalidParameters", "Plan limits or session identifier are invalid.")
        if top_sql_parameters is not None:
            top_n, metric = top_sql_parameters
            if (type(top_n) is not int or not 1 <= top_n <= 100
                    or metric not in {"cpu_time", "logical_reads", "physical_reads", "execution_count",
                                      "elapsed_time", "average_cpu_time", "average_elapsed_time"}):
                raise ToolkitError("InvalidParameters", "Top SQL limit or ranking metric is invalid.")
        if active_sql_top_n is not None and (type(active_sql_top_n) is not int
                                             or not 1 <= active_sql_top_n <= 100):
            raise ToolkitError("InvalidParameters", "Active SQL Top N must be an integer between 1 and 100.")
        parameters: tuple[Any, ...] | None = (
            plan_parameters or top_sql_parameters
            or ((active_sql_top_n, active_sql_top_n, active_sql_top_n)
                if active_sql_top_n is not None else None)
        )
        if script.metadata.name == "disk_files":
            return self._disk_file_pages(script)
        return self._run(script, parameters)

    def _disk_file_pages(self, script: SqlScript) -> CollectorResult:
        page = first = self._run(script, (0,))
        if not page.success or not page.rows:
            return page
        visible = page.rows[0].get("visible_file_count")
        # A missing catalog count prevents continuation. Preserve observed evidence.
        if type(visible) is not int:
            return page
        observed: list[dict[str, Any]] = []
        expected_db = (self.instance.database or "master").casefold()
        database_id = page.rows[0].get("database_id")
        last_id = 0
        elapsed = page.elapsed_ms
        for page_number in range(4):
            ids = [file_id for row in page.rows if type(file_id := row.get("file_id")) is int]
            verified = (
                type(database_id) is int and database_id > 0 and ids
                and len(ids) == len(page.rows) and all(last_id < value <= 32767 for value in ids)
                and ids == sorted(set(ids))
                and all(row.get("visible_file_count") == visible and row.get("database_id") == database_id
                        and str(row.get("database_name", "")).casefold() == expected_db for row in page.rows)
            )
            if not verified:
                break
            observed.extend(page.rows)
            if not page.truncated and len(observed) == visible:
                return replace(first, finished_at=page.finished_at, elapsed_ms=elapsed,
                               rows=tuple(observed), row_count=len(observed))
            if page.truncated or len(page.rows) < 8192 or page_number == 3:
                break
            last_id = ids[-1]
            page = self._run(script, (last_id,))
            elapsed += page.elapsed_ms
            if not page.success:
                break
        return replace(first, finished_at=page.finished_at, elapsed_ms=elapsed, rows=tuple(observed),
                       row_count=len(observed), truncated=True,
                       error_type=page.error_type, error_message=page.error_message, database_error=page.database_error)

    def execute_lock_metadata(
        self, script: SqlScript, *, database_id: int, database_name: str,
        resources: tuple[tuple[str, int], ...],
    ) -> CollectorResult:
        """Only the fixed reviewed catalog template may receive a quoted identifier."""
        if not self._ready:
            raise ToolkitError("PreflightRequired", "Connection preflight required.")
        if (not isinstance(script, SqlScript) or script.metadata.name != "lock_metadata"
                or type(database_id) is not int or not 1 <= database_id <= 32767
                or not isinstance(database_name, str) or not 1 <= len(database_name) <= 128
                or "\x00" in database_name or not 1 <= len(resources) <= 256
                or any(kind not in {"KEY", "PAGE", "RID", "HOBT", "OIB", "OBJECT", "ALLOCATION_UNIT"}
                       or type(entity) is not int or not 1 <= entity <= 9223372036854775807
                       for kind, entity in resources)):
            raise ToolkitError("InvalidParameters", "Invalid lock catalog database or resource IDs.")
        payload = ET.Element("resources")
        for kind, entity in sorted(set(resources)):
            ET.SubElement(payload, "resource", type=kind, id=str(entity))
        return self._run(script, (ET.tostring(payload, encoding="unicode"), database_name,
                                  database_name, database_id), lock_database=database_name)

    def _fetch_interrupt(self, deadline: SqlDeadline, cursor: Cursor) -> DeadlineInterrupt:
        connection = self._connection
        cancel = getattr(cursor, "cancel", None)

        def interrupt() -> InterruptOutcome:
            try:
                if (connection is None or self._connection is not connection
                        or getattr(cursor, "connection", None) is not connection):
                    return InterruptOutcome("fetch_cancel_skipped_identity_changed")
                if not callable(cancel):
                    return InterruptOutcome("fetch_cancel_unavailable")
                cancel()
            except Exception as exc:
                # The driver can report a second ODBC error from SQLCancel.
                native = normalize_sqlserver_error(exc, (self._password,), self.odbc_driver or "pyodbc")
                reason = f"fetch_cancel_failed_sqlstate_{native.sqlstate or 'unknown'}"
                if native.vendor_code is not None:
                    reason += f"_code_{native.vendor_code}"
                return InterruptOutcome(reason, "ODBC_CURSOR_CANCEL", failed=True)
            return InterruptOutcome("fetch_cancel_requested_server_stop_unconfirmed", "ODBC_CURSOR_CANCEL")

        return DeadlineInterrupt(deadline, interrupt)

    def _run(
        self, script: SqlScript, parameters: tuple[Any, ...] | None = None,
        *, lock_database: str | None = None,
    ) -> CollectorResult:
        """Private execution path shared only with the fixed preflight probes."""
        started_at = datetime.now(timezone.utc)
        started = time.monotonic()
        cursor: Cursor | None = None
        rows: tuple[dict[str, Any], ...] = ()
        truncated = False
        result_bytes = 0
        error: ToolkitError | None = None
        script_name = "unregistered"
        authorized = False
        execution_phase = "Execute"
        deadline: SqlDeadline | None = None
        interrupt: DeadlineInterrupt | None = None
        try:
            self.registry.authorize(script, DatabaseType.SQLSERVER)
            authorized = True
            script_name = script.metadata.name
            execution_text = script.text
            if lock_database is not None:
                if script_name != "lock_metadata" or "[__LOCK_DATABASE__]" not in execution_text:
                    raise ToolkitError("RegistryRejected", "Unexpected catalog template.")
                # Equivalent to QUOTENAME: only a single identifier is substituted.
                # Resource values and the database name/ID identity check remain bound parameters.
                execution_text = execution_text.replace(
                    "[__LOCK_DATABASE__]", "[" + lock_database.replace("]", "]]") + "]")
            if self._connection is None:
                raise ToolkitError("NotConnected", "Connection is closed.")
            deadline = SqlDeadline.start(
                self.settings.effective_sql_timeout(script.metadata.timeout_seconds)
            )
            # pyodbc applies connection.timeout to newly created cursors.
            self._connection.timeout = deadline.timeout_seconds
            cursor = self._connection.cursor()
            deadline.require_remaining("Execute")
            execution_text, execution_parameters = bind_sql_text_limit(
                execution_text, self.settings.max_sql_text_chars, "?", parameters,
            )
            if execution_parameters is None:
                cursor.execute(execution_text)
            else:
                cursor.execute(execution_text, *execution_parameters)
            deadline.require_remaining("Execute")
            if cursor.description is None:
                raise ToolkitError("InvalidResult", "Read-only script returned no rowset.")
            columns = [str(item[0]) for item in cursor.description]
            execution_phase = "Fetch"
            interrupt = self._fetch_interrupt(deadline, cursor)
            with interrupt:
                bounded = fetch_bounded_rows(
                    cursor, script.metadata.max_rows, script.metadata.max_result_bytes,
                    deadline=deadline,
                )
            deadline.require_remaining("Fetch")
            truncated = bounded.truncated
            result_bytes = bounded.result_bytes
            rows = tuple(self._safe_value(dict(zip(columns, row, strict=True))) for row in bounded.rows)
        except ToolkitError as exc:
            error = exc
        except SqlDeadlineExpired:
            assert deadline is not None
            error = client_sql_deadline_error(
                "sqlserver", self.odbc_driver or "pyodbc", execution_phase=execution_phase,
                timeout_seconds=deadline.timeout_seconds,
                script_timeout_seconds=script.metadata.timeout_seconds,
                elapsed_ms=int(deadline.elapsed() * 1000),
                script_path=f"{script.metadata.database_type.value}/{script_name}.sql",
            )
        except (ValidationError, OSError, UnicodeError) as exc:
            error = (
                ToolkitError(
                    "RegistryRejected",
                    "SQL is not an unchanged reviewed script from this registry.",
                )
                if not authorized
                else driver_error(
                    exc, "Query", secret=self._password, driver=self.odbc_driver or "pyodbc",
                    execution_phase=execution_phase,
                    timeout_seconds=self.settings.effective_sql_timeout(script.metadata.timeout_seconds),
                    effective_timeout_seconds=self.settings.effective_sql_timeout(
                        script.metadata.timeout_seconds),
                    script_timeout_seconds=script.metadata.timeout_seconds,
                    elapsed_ms=int((time.monotonic() - started) * 1000),
                    script_path=f"{script.metadata.database_type.value}/{script_name}.sql",
                )
            )
        except Exception as exc:
            error = driver_error(
                exc, "Query", secret=self._password, driver=self.odbc_driver or "pyodbc",
                execution_phase=execution_phase,
                timeout_seconds=self.settings.effective_sql_timeout(script.metadata.timeout_seconds),
                effective_timeout_seconds=self.settings.effective_sql_timeout(
                    script.metadata.timeout_seconds),
                script_timeout_seconds=script.metadata.timeout_seconds,
                elapsed_ms=int((time.monotonic() - started) * 1000),
                script_path=f"{script.metadata.database_type.value}/{script_name}.sql",
            )
        except BaseException:
            error = ToolkitError("QueryInterrupted", "Query interrupted.")
            raise
        finally:
            if interrupt and interrupt.outcome and error:
                error = deadline_interrupt_error(error, interrupt.outcome)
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
                details["script_timeout_seconds"] = script.metadata.timeout_seconds
                details["effective_timeout_seconds"] = self.settings.effective_sql_timeout(script.metadata.timeout_seconds)
                details.update(
                    {
                        "sql_sha256": hashlib.sha256(script.text.encode("utf-8")).hexdigest(),
                        "timeout_seconds": details["effective_timeout_seconds"],
                        "max_rows": script.metadata.max_rows,
                        "max_result_bytes": script.metadata.max_result_bytes,
                    }
                )
                if lock_database is not None:
                    details["rendered_sql_sha256"] = hashlib.sha256(execution_text.encode("utf-8")).hexdigest()
                    details["resource_database_id"] = parameters[-1] if parameters else None
            self._audit(script_name, started, error, details)
        return CollectorResult(
            self.instance.id,
            script_name,
            started_at,
            datetime.now(timezone.utc),
            (time.monotonic() - started) * 1000,
            rows,
            len(rows),
            truncated,
            error is None,
            error.error_type if error else None,
            str(error) if error else None,
            error.database_error_payload() if error else None,
        )

    def _audit(
        self,
        script: str,
        started: float,
        error: ToolkitError | None,
        details: dict[str, Any] | None = None,
    ) -> None:
        configure_logging().info(
            "event",
            extra={
                "event": {
                    **(details or {}),
                    "database_id": self.instance.id,
                    "module": "sqlserver",
                    "sql_script": script,
                    "result": "failed" if error else "ok",
                    "elapsed_time": time.monotonic() - started,
                    "error_type": error.error_type if error else None,
                    **database_error_log_fields(error.database_error_payload() if error else None),
                }
            },
        )

    def get_server_version(self) -> str:
        if not self._ready:
            raise ToolkitError("PreflightRequired", "Connection preflight required.")
        return self._version

    def health_check(self) -> bool:
        if not self._ready:
            return False
        return self.execute_readonly(self.registry.get("server_info")).success
