from dataclasses import dataclass, fields, replace
from pathlib import Path
from typing import Any, cast

from dba.diagnostic_config import (
    DISK_DEFAULT_USAGE_WARNING_PERCENT,
    MAX_SQL_TEXT_CHARS,
    MYSQL_DISK_DEFAULT_BINLOG_BYTES,
    MYSQL_DISK_DEFAULT_TRANSACTION_SECONDS,
    ORACLE_DISK_DEFAULT_TRANSACTION_SECONDS,
    PG_DISK_DEFAULT_TRANSACTION_SECONDS,
    SQL_TEXT_LIMIT,
    validate_sql_text_limit_placement,
)
from dba.inventory import ValidationError, load_yaml
from dba.sql_timeout import (
    DEFAULT_DIAGNOSTIC_SQL_TIMEOUT_SECONDS,
    effective_sql_timeout,
    validate_diagnostic_sql_timeout,
)

# Shared by SQL Server disk growth and Slow triage for observed active transactions.
SQLSERVER_LONG_TRANSACTION_SECONDS = 3600


_DIAGNOSTIC_SQL_TIMEOUT = "diagnostic_sql_timeout_seconds"


def _diagnostic_overrides(data: object) -> dict[str, int]:
    """Validate the shared diagnostics section and map it onto engine settings fields."""
    if not isinstance(data, dict):
        return {}
    validate_sql_text_limit_placement(data)
    if "diagnostics" not in data:
        return {}
    from dba.diagnostic_config import PARAMETERS, flatten_diagnostics

    if not data["diagnostics"]:
        raise ValidationError("diagnostics may contain only supported nonempty policy sections")
    return {PARAMETERS[name][0]: value
            for name, value in flatten_diagnostics(data["diagnostics"]).items()}


def apply_diagnostic_settings(settings: object, path: Path | None) -> object:
    """Apply the shared diagnostics section without changing per-engine settings contracts."""
    if path is None:
        return settings
    overrides = _diagnostic_overrides(load_yaml(path))
    overrides = {key: value for key, value in overrides.items() if key in {f.name for f in fields(cast(Any, settings))}}
    return cast(Any, replace(cast(Any, settings), **overrides)) if overrides else settings


apply_diagnostic_threshold = apply_diagnostic_settings


def validate_diagnostic_settings(path: Path | None) -> None:
    if path is not None:
        _diagnostic_overrides(load_yaml(path))


def _engine_values(data: object, section: str, cls: type, missing: str, unknown: str) -> dict[str, Any]:
    if not isinstance(data, dict) or not set(data) <= {
        "sqlserver", "postgresql", "mysql", "oracle", "diagnostics"
    }:
        raise ValidationError(missing)
    validate_sql_text_limit_placement(data)
    values = data.get(section, {})
    if not isinstance(values, dict) or not set(values) <= {f.name for f in fields(cls)}:
        raise ValidationError(unknown)
    if _DIAGNOSTIC_SQL_TIMEOUT in values:
        raise ValidationError(
            "diagnostic_sql_timeout_seconds is global; set it only under diagnostics")
    return values


def _validate_sql_timeouts(settings: Any, cap_field: str, label: str) -> None:
    validate_diagnostic_sql_timeout(settings.diagnostic_sql_timeout_seconds)
    if type(settings.slow_top_n) is not int or not 1 <= settings.slow_top_n <= 100:
        raise ValidationError("slow_top_n must be in 1..100")
    cap = getattr(settings, cap_field)
    if cap is not None and (type(cap) is not int or not 1 <= cap <= 86400):
        raise ValidationError(f"{label} {cap_field} must be null or an integer in 1..86400")


def _validate_sql_text_limit(value: int | None) -> None:
    if value is not None and (type(value) is not int or not 1 <= value <= MAX_SQL_TEXT_CHARS):
        raise ValidationError(f"{SQL_TEXT_LIMIT} must be an integer in 1..{MAX_SQL_TEXT_CHARS}")


@dataclass(frozen=True)
class SQLServerSettings:
    connect_timeout: int = 5
    # Optional stricter legacy cap; the global diagnostic SQL timeout is the default ceiling.
    query_timeout: int | None = None
    diagnostic_sql_timeout_seconds: int = DEFAULT_DIAGNOSTIC_SQL_TIMEOUT_SECONDS
    encrypt: bool = True
    trust_server_certificate: bool = False
    long_running_seconds: int = 10
    slow_top_n: int = 10
    high_concurrency_threshold: int = 50
    sqlserver_long_transaction_seconds: int = 3600
    disk_usage_warning_percent: int = DISK_DEFAULT_USAGE_WARNING_PERCENT
    plan_cardinality_ratio_warning: int = 10
    plan_cardinality_ratio_critical: int = 100
    plan_top_operators: int = 10
    plan_max_xml_size: int = 1048576
    plan_large_scan_rows: int = 100000
    max_sql_text_chars: int | None = None

    def __post_init__(self) -> None:
        if type(self.disk_usage_warning_percent) is not int or not 1 <= self.disk_usage_warning_percent <= 100:
            raise ValidationError("disk_usage_warning_percent must be an integer in 1..100")
        _validate_sql_text_limit(self.max_sql_text_chars)
        _validate_sql_timeouts(self, "query_timeout", "SQL Server")
        for key in (
            "connect_timeout",
            "long_running_seconds",
            "slow_top_n",
            "high_concurrency_threshold",
            "plan_cardinality_ratio_warning",
            "plan_cardinality_ratio_critical",
            "plan_top_operators",
            "sqlserver_long_transaction_seconds",
        ):
            value = getattr(self, key)
            if type(value) is not int or not 1 <= value <= 86400:
                raise ValidationError("Timeouts and thresholds must be integers in 1..86400")
        if (self.plan_cardinality_ratio_critical <= self.plan_cardinality_ratio_warning):
            raise ValidationError("Critical cardinality ratio must exceed warning ratio")
        if type(self.plan_large_scan_rows) is not int or not 1 <= self.plan_large_scan_rows <= 1000000000:
            raise ValidationError("Large scan row threshold must be an integer in 1..1000000000")
        if type(self.plan_max_xml_size) is not int or not 4096 <= self.plan_max_xml_size <= 4 * 1048576:
            raise ValidationError("Plan XML size must be an integer in 4096..4194304 bytes")
        for key in ("encrypt", "trust_server_certificate"):
            if type(getattr(self, key)) is not bool:
                raise ValidationError("TLS options must be booleans")

    def effective_sql_timeout(self, script_timeout: int) -> int:
        return effective_sql_timeout(script_timeout, self.diagnostic_sql_timeout_seconds, self.query_timeout)

    @classmethod
    def load(cls, path: Path) -> "SQLServerSettings":
        return cls(**_engine_values(load_yaml(path), "sqlserver", cls,
                                    "Settings must contain sqlserver and optional postgresql",
                                    "Unknown or forbidden SQL Server setting"))


@dataclass(frozen=True)
class PostgreSQLSettings:
    connect_timeout: int = 5
    query_timeout: int | None = None
    diagnostic_sql_timeout_seconds: int = DEFAULT_DIAGNOSTIC_SQL_TIMEOUT_SECONDS
    sslmode: str = "verify-full"
    postgresql_disk_long_transaction_seconds: int = PG_DISK_DEFAULT_TRANSACTION_SECONDS
    long_running_seconds: int = 10
    slow_top_n: int = 10
    high_concurrency_threshold: int = 50
    idle_transaction_seconds: int = 60
    max_sql_text_chars: int | None = None

    def __post_init__(self) -> None:
        _validate_sql_text_limit(self.max_sql_text_chars)
        _validate_sql_timeouts(self, "query_timeout", "PostgreSQL")
        for key in ("connect_timeout", "long_running_seconds", "slow_top_n",
                    "high_concurrency_threshold", "idle_transaction_seconds"):
            value = getattr(self, key)
            if type(value) is not int or not 1 <= value <= 86400:
                raise ValidationError("PostgreSQL limits must be integers in 1..86400")
        if (type(self.postgresql_disk_long_transaction_seconds) is not int
                or not 1 <= self.postgresql_disk_long_transaction_seconds <= 86400):
            raise ValidationError("PostgreSQL disk transaction threshold must be an integer in 1..86400 seconds")
        if type(self.sslmode) is not str or self.sslmode not in {
            "disable", "allow", "prefer", "require", "verify-ca", "verify-full"
        }:
            raise ValidationError("Invalid PostgreSQL sslmode")

    def effective_sql_timeout(self, script_timeout: int) -> int:
        return effective_sql_timeout(script_timeout, self.diagnostic_sql_timeout_seconds, self.query_timeout)

    @classmethod
    def load(cls, path: Path) -> "PostgreSQLSettings":
        return cls.load_with_ssl_source(path)[0]

    @classmethod
    def load_with_ssl_source(cls, path: Path) -> tuple["PostgreSQLSettings", str]:
        values = _engine_values(load_yaml(path), "postgresql", cls,
                                "Settings must contain postgresql and optional sqlserver",
                                "Unknown or forbidden PostgreSQL setting")
        return cls(**values), "settings" if "sslmode" in values else "default"


@dataclass(frozen=True)
class MySQLSettings:
    connect_timeout: int = 5
    query_timeout: int | None = None
    diagnostic_sql_timeout_seconds: int = DEFAULT_DIAGNOSTIC_SQL_TIMEOUT_SECONDS
    charset: str = "utf8mb4"
    ssl_enabled: bool = True
    ssl_ca: str | None = None
    ssl_verify_cert: bool = True
    ssl_verify_identity: bool = True
    disk_binlog_warning_bytes: int = MYSQL_DISK_DEFAULT_BINLOG_BYTES
    disk_long_transaction_seconds: int = MYSQL_DISK_DEFAULT_TRANSACTION_SECONDS
    long_running_seconds: int = 10
    slow_top_n: int = 10
    high_concurrency_threshold: int = 50
    idle_transaction_seconds: int = 60
    max_sql_text_chars: int | None = None

    def __post_init__(self) -> None:
        _validate_sql_text_limit(self.max_sql_text_chars)
        _validate_sql_timeouts(self, "query_timeout", "MySQL")
        for key in ("connect_timeout", "long_running_seconds",
                    "slow_top_n", "high_concurrency_threshold", "idle_transaction_seconds"):
            value = getattr(self, key)
            if type(value) is not int or not 1 <= value <= 86400:
                raise ValidationError("MySQL limits must be integers in 1..86400")
        if type(self.disk_binlog_warning_bytes) is not int or not 1 <= self.disk_binlog_warning_bytes < 2**63:
            raise ValidationError("MySQL disk Binlog threshold must be a positive signed 64-bit byte count")
        if type(self.disk_long_transaction_seconds) is not int or not 1 <= self.disk_long_transaction_seconds <= 86400:
            raise ValidationError("MySQL disk transaction threshold must be an integer in 1..86400 seconds")
        if self.charset != "utf8mb4":
            raise ValidationError("MySQL charset must be utf8mb4")
        if any(type(getattr(self, key)) is not bool for key in (
            "ssl_enabled", "ssl_verify_cert", "ssl_verify_identity"
        )):
            raise ValidationError("MySQL SSL options must be booleans")
        if self.ssl_ca is not None and (type(self.ssl_ca) is not str or not self.ssl_ca.strip()):
            raise ValidationError("MySQL ssl_ca must be a nonempty path")

    def effective_sql_timeout(self, script_timeout: int) -> int:
        return effective_sql_timeout(script_timeout, self.diagnostic_sql_timeout_seconds, self.query_timeout)

    @classmethod
    def load(cls, path: Path) -> "MySQLSettings":
        return cls(**_engine_values(load_yaml(path), "mysql", cls,
                                    "Settings must contain mysql and optional other database sections",
                                    "Unknown or forbidden MySQL setting"))


@dataclass(frozen=True)
class OracleSettings:
    oracle_disk_long_transaction_seconds: int = ORACLE_DISK_DEFAULT_TRANSACTION_SECONDS
    disk_usage_warning_percent: int = DISK_DEFAULT_USAGE_WARNING_PERCENT
    connect_timeout: int = 5
    call_timeout: int | None = None
    diagnostic_sql_timeout_seconds: int = DEFAULT_DIAGNOSTIC_SQL_TIMEOUT_SECONDS
    long_running_seconds: int = 10
    slow_top_n: int = 10
    high_concurrency_threshold: int = 50
    idle_transaction_seconds: int = 60
    max_sql_text_chars: int | None = None

    def __post_init__(self) -> None:
        if type(self.disk_usage_warning_percent) is not int or not 1 <= self.disk_usage_warning_percent <= 100:
            raise ValidationError("disk_usage_warning_percent must be an integer in 1..100")
        _validate_sql_text_limit(self.max_sql_text_chars)
        _validate_sql_timeouts(self, "call_timeout", "Oracle")
        for item in fields(self):
            if item.name in {"call_timeout", "diagnostic_sql_timeout_seconds", SQL_TEXT_LIMIT}:
                continue
            value = getattr(self, item.name)
            if type(value) is not int or not 1 <= value <= 86400:
                raise ValidationError("Oracle limits must be integers in 1..86400")

    def effective_sql_timeout(self, script_timeout: int) -> int:
        return effective_sql_timeout(script_timeout, self.diagnostic_sql_timeout_seconds, self.call_timeout)

    @classmethod
    def load(cls, path: Path) -> "OracleSettings":
        return cls(**_engine_values(load_yaml(path), "oracle", cls,
                                    "Settings must contain oracle and optional other database sections",
                                    "Unknown or forbidden Oracle setting"))
