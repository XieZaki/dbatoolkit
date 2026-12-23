import argparse
import re
import sys
from collections.abc import Sequence
from contextlib import suppress
from dataclasses import asdict
from datetime import datetime, timezone
from functools import partial
from pathlib import Path
from time import perf_counter
from typing import Any, NoReturn, cast
from uuid import uuid4

from dba import __version__
from dba.active_sql_collectors import SQLServerActiveSQLCollector
from dba.active_sql_profiles import validate_active_sql_profiles
from dba.active_sql_report import ActiveSQLDiagnosticReport, render_active_sql_human
from dba.collectors import CollectorResult, reconnect_once, record_collection_gaps, sample_evidence
from dba.connection import public_connection_settings, resolve_connection_settings
from dba.core import DatabaseType, DiagnosticReport
from dba.credential_session import (
    CredentialSessionClient,
    parse_ttl,
)
from dba.credentials import (
    Credential,
    CredentialProvider,
    CredentialStore,
    KeyringCredentialStore,
    PromptCredentialProvider,
    confirm_action,
    prompt_credential_for_storage,
    validate_alias,
)
from dba.diagnostic_config import (
    DISK_USAGE_WARNING_PERCENT,
    MYSQL_DISK_BINLOG_BYTES,
    MYSQL_DISK_TRANSACTION_SECONDS,
    ORACLE_DISK_TRANSACTION_SECONDS,
    PG_DISK_TRANSACTION_SECONDS,
    resolve_diagnostics,
)
from dba.disk_growth import collect_disk_growth_phase
from dba.disk_growth_profiles import validate_disk_profiles
from dba.encrypted_credentials import (
    CredentialResolver,
    EncryptedFileCredentialStore,
    prompt_master_password,
    prompt_new_master_password,
)
from dba.environment import driver_info
from dba.errors import ToolkitError, database_error_log_fields
from dba.execution_plan import diagnose_plan
from dba.execution_plan_profiles import validate_plan_profiles
from dba.incident import (
    IncidentSummary,
    build_incident_summary,
    build_performance_triage,
    build_priority_candidates,
    manual_action_decisions,
)
from dba.inventory import Inventory, ValidationError, file_read_reason
from dba.logging import configure_logging, redact
from dba.memory_grant import (
    MemoryGrantDiagnosticReport,
    SQLServerMemoryGrantCollector,
)
from dba.memory_grant_profiles import validate_memory_grant_profiles
from dba.memory_grant_report import render_memory_grant_human
from dba.mysql import MySQLAdapter
from dba.mysql_collectors import COLLECTORS as MYSQL_COLLECTORS
from dba.mysql_collectors import collect_recent_statements as collect_mysql_recent_statements
from dba.mysql_slow import build_slow_phase_report as build_mysql_slow_phase_report
from dba.mysql_slow import collect_slow_phase as collect_mysql_slow_phase
from dba.mysql_slow import publish_mysql_recent_history
from dba.mysql_slow_reporter import render_recent_statements as render_mysql_recent_statements
from dba.oracle import OracleAdapter
from dba.oracle_collectors import COLLECTORS as ORACLE_COLLECTORS
from dba.oracle_plan import diagnose_oracle_plan
from dba.oracle_plan_profiles import validate_oracle_plan_profiles
from dba.oracle_slow import build_slow_phase_report as build_oracle_slow_phase_report
from dba.oracle_slow import collect_slow_phase as collect_oracle_slow_phase
from dba.postgresql import PostgreSQLAdapter
from dba.postgresql_blocking import compact_postgresql_evidence
from dba.postgresql_collectors import COLLECTORS as PG_COLLECTORS
from dba.postgresql_heap_precision import add_heap_precision
from dba.postgresql_slow import build_slow_phase_report as build_pg_slow_phase_report
from dba.postgresql_slow import collect_slow_phase as collect_pg_slow_phase
from dba.presentation import (
    OutputMode,
    StatusResult,
    render_emergency_triage,
    render_human,
    render_incident_summary,
    render_json,
    render_oracle_plan_human,
    render_oracle_session_resources,
    render_top_sql_human,
    write_json_report,
)
from dba.registry import SqlScriptRegistry
from dba.replication import diagnose_replication
from dba.replication_collectors import validate_replication_profiles
from dba.reporting import (
    HtmlReportRenderer,
    ReportCodeBlock,
    ReportModel,
    ReportSection,
    build_report_model,
    render_bounded,
)
from dba.reporting.normalizers import (
    display_message,
    display_value,
    execution_status,
    execution_summary,
)
from dba.runtime import RuntimeStatus, database_runtime_status, doctor, report_build, runtime_info
from dba.settings import (
    MySQLSettings,
    OracleSettings,
    PostgreSQLSettings,
    SQLServerSettings,
    apply_diagnostic_threshold,
    validate_diagnostic_settings,
)
from dba.slow import build_slow_phase_report as build_sqlserver_slow_phase_report
from dba.slow import collect_slow_phase as collect_sqlserver_slow_phase
from dba.slow_profiles import (
    emergency_collectors_for_adapter,
    optional_collectors_for_adapter,
    required_collectors_for_adapter,
    validate_slow_profiles,
)
from dba.sqlserver import SQLServerAdapter
from dba.sqlserver_collectors import COLLECTORS
from dba.sqlserver_locks import LOCK_COLLECTOR
from dba.top_sql import TOP_LIMIT
from dba.top_sql_collectors import METRICS as SQLSERVER_TOP_SQL_METRICS
from dba.top_sql_collectors import MYSQL_METRICS as MYSQL_TOP_SQL_METRICS
from dba.top_sql_collectors import ORACLE_METRICS as ORACLE_TOP_SQL_METRICS
from dba.top_sql_collectors import POSTGRESQL_METRICS as POSTGRESQL_TOP_SQL_METRICS
from dba.top_sql_collectors import (
    MySQLTopSQLCollector,
    OracleTopSQLCollector,
    PostgreSQLTopSQLCollector,
    SQLServerTopSQLCollector,
)
from dba.top_sql_profiles import validate_top_sql_profiles
from dba.top_sql_report import TopSQLDiagnosticReport
from dba.versioning import (
    DEFAULT_VERSION_DETECTOR,
    PROFILE_RESOLVER,
    ResolvedDiagnosticProfile,
    SupportState,
    VersionStatus,
    build_version_profile,
    resolve_profile_for_adapter,
)

TOP_SQL_METRIC_CHOICES = tuple(dict.fromkeys((*SQLSERVER_TOP_SQL_METRICS,
                                             *POSTGRESQL_TOP_SQL_METRICS,
                                             *MYSQL_TOP_SQL_METRICS,
                                             *ORACLE_TOP_SQL_METRICS)))


class _InputFileError(ValidationError):
    def __init__(self, path: Path, reason: str, guidance: str) -> None:
        super().__init__(reason)
        self.path = path
        self.guidance = guidance


def _load_cli_inventory(path: Path) -> Inventory:
    try:
        return Inventory.load(path)
    except (ValidationError, OSError) as exc:
        reason = file_read_reason(exc) if isinstance(exc, OSError) else str(exc)
        raise _InputFileError(path, reason, "核对 --inventory 路径和读取权限，按示例检查 YAML 后运行 dba validate。") from None


def _input_file_payload(error: _InputFileError) -> dict[str, Any]:
    return {"success": False, "error_type": "ValidationError", "error_message": str(error),
            "input_path": str(error.path), "guidance": error.guidance}


class _ChineseArgumentParser(argparse.ArgumentParser):
    """Keep argparse's generated labels consistent with the Chinese CLI."""

    def error(self, message: str) -> NoReturn:
        argument = re.match(r"^(argument [^:]+): invalid (choice|[\w-]+ value):", message)
        if argument:
            message = f"{argument[1]} 参数值无效"
        elif message.startswith("unrecognized arguments:"):
            message = "存在无法识别的参数"
        self.print_usage(sys.stderr)
        self.exit(2, f"{self.prog}: 参数错误。{str(redact(message))}。请运行 {self.prog} --help 查看用法。\n")

    def format_help(self) -> str:
        result = super().format_help()
        for source, target in (("usage:", "用法："),
                               ("positional arguments:", "位置参数："),
                               ("options:", "选项："),
                               ("optional arguments:", "选项："),
                               ("show this help message and exit", "显示帮助信息并退出"),
                               ("show program's version number and exit", "显示程序版本并退出")):
            result = result.replace(source, target)
        return result


def _triage_summary_fingerprint(
    candidates: Sequence[dict[str, Any]], triage: dict[str, Any]
) -> tuple[Any, ...]:
    assessments = tuple(sorted(
        (str(item.get("session_key") or item.get("session_id") or ""),
         tuple(item.get("classification_labels", ())), item.get("classification_status"))
        for item in candidates
    ))
    return triage.get("status"), tuple(triage.get("unknown_reasons", ())), assessments


class _CachedCredentialProvider(CredentialProvider):
    def __init__(self, credential: Credential) -> None:
        self.credential = credential

    def get_credential(self, alias: str) -> Credential:
        return self.credential


_PREFLIGHT_SCOPES = {
    DatabaseType.SQLSERVER: "服务器与当前数据库",
    DatabaseType.POSTGRESQL: "角色与当前数据库",
    DatabaseType.MYSQL: "当前账号授权与角色状态",
    DatabaseType.ORACLE: "当前容器与会话用户",
}


def _admission(engine: DatabaseType, error_type: str = "") -> dict[str, Any]:
    scope = _PREFLIGHT_SCOPES[engine]
    if not error_type:
        return {"admission_status": "ALLOWED", "scope": scope,
                "classification": "NON_PRIVILEGED", "evidence_source": "monitor_preflight",
                "summary": f"准入通过（{scope}），仅覆盖已检查项，不保证全部功能可用"}
    reason = {
        "UnsafeMonitoringAccount": "检测到写入或非监控操作能力",
        "PrivilegedAccount": "检测到不符合监控策略的权限或角色",
        "PrivilegeClassificationUnknown": "关键权限或角色未能核实",
        "PreflightDenied": "未满足预检条件",
    }.get(error_type, "连接或权限预检未完成")
    denied = error_type in {"UnsafeMonitoringAccount", "PrivilegedAccount",
                            "PrivilegeClassificationUnknown", "PreflightDenied"}
    return {"admission_status": "DENIED" if denied else "NOT_VERIFIED",
            "scope": scope, "read_only_verified": False,
            "classification": "PRIVILEGED" if error_type == "PrivilegedAccount" else "UNKNOWN",
            "reason": "WRITE_CAPABILITY" if error_type == "UnsafeMonitoringAccount" else error_type,
            "summary": f"{'拒绝准入' if denied else '准入未核实'}（{scope}），{reason}"}


def _account_security(adapter: Any) -> dict[str, Any]:
    """Capture only approved, non-identifying facts from a successful preflight."""
    security = _admission(adapter.instance.db_type)
    if isinstance(adapter, OracleAdapter):
        missing = adapter.slow_missing_grants
        security["slow_unobserved_direct_grants"] = missing
        gaps = [f"{label} {'、'.join(missing[key])}" for key, label in
                (("session_capacity", "会话容量"), ("session_metrics", "会话资源")) if missing.get(key)]
        if gaps:
            security["summary"] += "。Slow 未观察到直授：" + "；".join(gaps) + "。以当前容器实际查询为准。"
        if "pdb_session_limit" in missing:
            direct = not missing["pdb_session_limit"]
            security["pdb_parameter_direct"] = direct
            note = "已见直授，按需补采" if direct else "未见直授，跳过补采"
            security["summary"] = security["summary"].rstrip("。") + f"。PDB 上限补采（可选）SYS.V_$PARAMETER {note}。"
    elif isinstance(adapter, SQLServerAdapter):
        evidence = adapter.privilege_classification
        if warning := evidence.get("master_guest_warning"):
            security.update(warning=True, master_guest_warning=warning,
                            master_guest_rights=evidence["master_guest_rights"])
            security["summary"] += f"。{warning}"
    elif isinstance(adapter, PostgreSQLAdapter):
        evidence = adapter.privilege_classification
        security["evidence"] = evidence
        if evidence.get("public_temp"):
            security["summary"] += "。存在 PUBLIC 临时对象权限"
        if evidence.get("broad_read_member"):
            security["summary"] += "。存在广泛读取角色成员关系"
    return security


def _status_snapshot(adapter: Any, collectors: Any, security: dict[str, Any]) -> dict[str, Any]:
    instance = adapter.instance
    names = [name for name in ("server-info", "database-status", "active-sessions",
                               "active-requests", "long-running") if name in collectors]
    results: dict[str, CollectorResult] = {}
    samples: list[dict[str, Any]] = []
    warnings: list[str] = []
    dependencies = ({"long-running": "active-requests"}
                    if isinstance(adapter, (SQLServerAdapter, MySQLAdapter)) else {})

    def fresh_connection() -> None:
        if adapter._ready:
            adapter.disconnect()
        adapter.connect()

    reconnect = False
    for name in names:
        # These long-running collectors use the same request SQL. Never replay a failed query.
        if name in dependencies and not results[dependencies[name]].success:
            continue
        if reconnect:
            recovery: list[CollectorResult] = []
            if not reconnect_once(fresh_connection, instance.id, recovery):
                failure = recovery[0]
                security = _admission(instance.db_type, failure.error_type or "PreflightFailed")
                samples.append(sample_evidence(failure))
                warnings.append(f"重连或预检失败：{failure.error_type} {failure.error_message}")
                break
            security = _account_security(adapter)
        # The first status slot needs only the version from this connection's preflight.
        if name == "server-info" and isinstance(adapter, SQLServerAdapter):
            info = adapter.preflight_server_info
            if info and info.success and not info.truncated and info.row_count == len(info.rows) == 1:
                results[name] = info
                samples.append({**sample_evidence(info), "collector": name, "derived_from": "preflight.server_info"})
                continue
        started = datetime.now(timezone.utc)
        try:
            result = collectors[name](adapter).collect(instance)
        except (ToolkitError, ValidationError) as exc:
            finished = datetime.now(timezone.utc)
            error = exc if isinstance(exc, ToolkitError) else ToolkitError(
                "RegistryRejected", "采集脚本未通过注册表校验。")
            result = CollectorResult(instance.id, name, started, finished,
                                     (finished - started).total_seconds() * 1000, (), 0, False, False,
                                     error.error_type, redact(str(error)), redact(error.database_error_payload()))
        results[name] = result
        samples.append({**sample_evidence(result), "collector": name})
        if not result.success:
            native = result.database_error or {}
            codes = " ".join(f"{key}={native[key]}" for key in ("vendor_code", "sqlstate")
                             if native.get(key) is not None)
            warnings.append(f"{name} 采集失败（{result.error_type}）：{result.error_message} {codes}".rstrip())
        elif result.truncated:
            warnings.append(f"{name} 采集结果已截断")
        reconnect = not result.success or not adapter._ready
        if reconnect and result.success and not result.truncated:
            warnings.append(f"{name} 采集后连接已丢弃")

    details: dict[str, Any] = {"samples": samples}
    record_collection_gaps(details, tuple(names), dependencies)
    for name, gap in details.get("collection_skips", {}).items():
        warnings.append(f"{name} 未执行：{gap['reason']}")

    def count(key: str) -> int | None:
        sample = results.get(key)
        return sample.row_count if sample and sample.success else None

    states: dict[str, int] = {}
    databases = results.get("database-status")
    if databases and databases.success:
        for row in databases.rows:
            state = str(row.get("state", "UNKNOWN"))
            states[state] = states.get(state, 0) + 1
    server = results["server-info"]
    version = None
    if server.success and server.rows:
        version = str(server.rows[0].get("product_version") or server.rows[0].get("version") or "UNKNOWN")
    status = StatusResult(
        {"id": instance.id, "db_type": instance.db_type.value, "target": f"{instance.host}:{instance.port}"},
        version, "READY" if adapter._ready else "DISCONNECTED",
        count("active-sessions"), count("active-requests"), count("long-running"),
        states, "PARTIAL" if warnings else "READY", tuple(warnings),
    )
    return {**asdict(status), **details, "account_security": security, "success": not warnings}


def _collector_failure_payload(sample: CollectorResult) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "collector_name": sample.collector_name,
        "error_type": sample.error_type or "QueryFailed",
        "error_message": sample.error_message or "Required sample unavailable.",
    }
    if sample.database_error is not None:
        payload["error"] = sample.database_error
    return payload


class _InjectedCredentialProvider(CredentialProvider):
    """Use only the explicitly injected store; never auto-resolve another backend."""

    def __init__(self, store: CredentialStore) -> None:
        self.store = store
        self.last_backend: str | None = None

    def get_credential(self, alias: str) -> Credential:
        credential = self.store.get(validate_alias(alias))
        if credential is None:
            raise ToolkitError("CredentialNotFound", "Credential alias was not found in the injected store.")
        self.last_backend = self.store.backend_name
        return credential


def _add_output_options(command: argparse.ArgumentParser) -> None:
    command.add_argument("--json", action="store_true", help="输出结构化 JSON")
    command.add_argument("--quiet", action="store_true", help="仅显示最终状态")


def _add_credential_backend(command: argparse.ArgumentParser) -> None:
    command.add_argument("--credential-store-path", type=Path, default=None,
                         help="所选加密后端使用的显式 Store 路径")
    command.add_argument(
        "--credential-backend", choices=("auto", "os", "encrypted", "sqlite", "interactive"),
        default="auto", help="选择凭据来源；加密凭据会话可减少重复解锁提示",
    )


def _emit(args: Any, command: str, result: Any) -> None:
    mode = OutputMode.JSON if bool(getattr(args, "json", False)) or (
        command == "diagnose" and getattr(args, "format", "console") == "json"
    ) else OutputMode.HUMAN
    if mode == OutputMode.JSON:
        print(render_json(result))
    elif getattr(args, "quiet", False):
        status = result.get("status", "READY" if result.get("success", True) else "FAILED")
        print(f"{display_value(status)}  {result.get('database_id', result.get('database', {}).get('id', ''))}".rstrip())
    else:
        print(render_human(command, result))


def _redact_diagnostic_json(result: Any) -> Any:
    """Redact credential aliases from an exported diagnostic payload copy."""
    payload = redact(result)
    if not isinstance(payload, dict):
        return payload
    report = payload.get("report")
    if not isinstance(report, dict):
        return payload
    instance = report.get("instance")
    if isinstance(instance, dict) and "credential_alias" in instance:
        instance["credential_alias"] = "[REDACTED]"
    return payload


def _runtime_defaults(database_type: DatabaseType, path: Path | None) -> object:
    if database_type == DatabaseType.SQLSERVER:
        return apply_diagnostic_threshold(SQLServerSettings.load(path) if path else SQLServerSettings(), path)
    if database_type == DatabaseType.MYSQL:
        return apply_diagnostic_threshold(MySQLSettings.load(path) if path else MySQLSettings(), path)
    if database_type == DatabaseType.ORACLE:
        return apply_diagnostic_threshold(OracleSettings.load(path) if path else OracleSettings(), path)
    if database_type in {DatabaseType.MONGODB, DatabaseType.REDIS}:
        return object()
    raise ToolkitError("NotImplemented", "Connection settings are not implemented for this database type.")


def _effective_settings(instance: Any, path: Path | None) -> object:
    return _settings_with_ssl_source(instance, path)[0]


def _settings_with_ssl_source(instance: Any, path: Path | None) -> tuple[object, str]:
    try:
        source = "default"
        if instance.db_type == DatabaseType.POSTGRESQL:
            pg, source = PostgreSQLSettings.load_with_ssl_source(path) if path else (PostgreSQLSettings(), "default")
            defaults = apply_diagnostic_threshold(pg, path)
            if "sslmode" in instance.connection:
                source = "inventory"
        else:
            defaults = _runtime_defaults(instance.db_type, path)
        settings = resolve_connection_settings(instance.db_type, instance.connection, defaults)
        return resolve_diagnostics(settings, instance, path)[0], source
    except (ValidationError, OSError) as exc:
        if path is None:
            raise
        reason = file_read_reason(exc) if isinstance(exc, OSError) else str(exc)
        raise _InputFileError(path, reason, "核对 --settings 路径、配置项及取值范围。") from None


def _diagnostic_report_path(database_id: str, scenario: str, requested: Path | None) -> Path:
    if requested is not None:
        return requested if requested.suffix.lower() == ".html" else requested.with_suffix(".html")
    safe_id = re.sub(r"[^A-Za-z0-9_.-]", "_", database_id).strip("._") or "database"
    stamp = datetime.now().astimezone().strftime("%Y%m%d_%H%M%S")
    directory = Path("reports")
    base = f"{safe_id}_{scenario}_{stamp}"
    candidate = directory / f"{base}.html"
    suffix = 2
    companions = (".json", ".sqlplan") if scenario == "plan" else (".json",)
    while candidate.exists() or any(candidate.with_suffix(ext).exists() for ext in companions):
        candidate = directory / f"{base}_{suffix:02d}.html"
        suffix += 1
    return candidate


def _diagnostic_json_path(html_path: Path, requested: Path | None) -> Path:
    if requested is not None:
        return requested
    path = html_path.with_suffix(".json")
    if path.exists() and not html_path.exists():
        raise ToolkitError("JsonReportWriteFailed", "The default JSON report path already exists.")
    return path


def _write_diagnostic_json(path: Path, document: Any, *, overwrite: bool) -> None:
    try:
        write_json_report(path, document, overwrite=overwrite)
    except (OSError, ValueError):
        raise ToolkitError("JsonReportWriteFailed", "JSON report could not be written and verified.") from None


def _write_diagnostic_html(path: Path, html: str) -> None:
    with path.open("x", encoding="utf-8") as stream:
        try:
            stream.write(html)
            stream.flush()
        except (OSError, UnicodeError):
            stream.close()
            with suppress(OSError):
                path.unlink()
            raise


def _publish_diagnostic_failure(
    args: argparse.Namespace, document: dict[str, Any], render_failure_path: Path | None,
) -> None:
    path = render_failure_path or _diagnostic_report_path(document["database_id"], args.scenario, args.report)
    json_path = _diagnostic_json_path(path, args.json_report)
    failure = {key: value for key, value in document.items() if key != "alias"}
    if render_failure_path is None:
        reported_at = datetime.now(timezone.utc).isoformat()
        failure.update({"scenario": args.scenario, "failure_reported_at": reported_at})
        incident = IncidentSummary(
            snapshot_time="未完成采样", data_completeness="INCOMPLETE", missing_evidence=(),
            required_evidence_status="MISSING_REQUIRED", optional_evidence_status="NOT_APPLICABLE",
            unavailable_optional_evidence=(), status="FAILED", severity="WARNING",
            primary_problem="诊断失败", observed_now="未形成完整诊断", impact={}, timing={}, wait=None,
            root_cause_candidate=None, source=None, immediate_action=None, recovery_actions=(),
            termination_risk=None, report_path=None, secondary_signals={}, collector_summary=(),
        )
        model = ReportModel(
            "诊断失败", (("Database ID", document["database_id"]), ("Scenario", args.scenario),
                     ("失败记录时间 (UTC)", reported_at)), incident,
            (ReportSection("diagnostic-error", "错误详情", "WARNING", code_blocks=(
                ReportCodeBlock("诊断错误", render_human("diagnose", failure)),)),),
        )
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            _write_diagnostic_html(path, render_bounded(model, HtmlReportRenderer().render))
        except (OSError, UnicodeError, ToolkitError) as exc:
            failure["html_report_error"] = {
                "error_type": exc.error_type if isinstance(exc, ToolkitError) else type(exc).__name__,
                "message": "诊断失败 HTML 报告无法生成。",
            }
            print(failure["html_report_error"]["message"], file=sys.stderr)
        else:
            failure["report_path"] = str(path)
    _write_diagnostic_json(json_path, failure, overwrite=args.json_report is not None)


def _elapsed_ms(started: float, finished: float) -> int:
    elapsed = finished - started
    return max(1, round(elapsed * 1000)) if elapsed > 0 else 0


def _diagnostic_collection_timings(started: float, stage_started: float, stage_finished: float,
                                   first_summary: float | None) -> dict[str, int | None]:
    # `started` precedes Inventory loading. The stage window includes analysis
    # interleaved with capture, while the full window also includes setup and
    # final diagnostic assembly, before any HTML report work.
    return {
        "time_to_first_summary_ms": _elapsed_ms(started, first_summary) if first_summary is not None else None,
        "collection_ms": _elapsed_ms(stage_started, stage_finished),
        "full_collection_ms": _elapsed_ms(started, perf_counter()),
        "report_write_ms": None,
        "report_write_duration_ms": None,
        "total_report_ms": None,
    }


def _write_timed_diagnostic_html(path: Path, html: str, started: float,
                                 placeholders: dict[str, str]) -> dict[str, int]:
    data = html.encode("utf-8")
    slots = {key: (data.index(token.encode("ascii")), len(token)) for key, token in placeholders.items()}
    write_started = perf_counter()
    created = False
    try:
        with path.open("xb") as report_file:
            created = True
            report_file.write(data)
            report_file.flush()
            # A report cannot include the time taken to write its own final
            # timing values. Use the same content-flush endpoint for both
            # formats, then fill only the two reserved values in place.
            content_written = perf_counter()
            write_duration = _elapsed_ms(write_started, content_written)
            timings = {"report_write_ms": write_duration, "report_write_duration_ms": write_duration,
                       "total_report_ms": _elapsed_ms(started, content_written)}
            for key, (offset, width) in slots.items():
                report_file.seek(offset)
                report_file.write(f"{timings[key]} ms".ljust(width).encode("ascii"))
    except BaseException:
        if created:
            with suppress(OSError):
                path.unlink(missing_ok=True)
        raise
    return timings


def _configure_windows_pipe_encoding() -> None:
    """Keep human-readable UTF-8 output when Windows redirects CLI streams."""
    if not sys.platform.startswith("win"):
        return
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if not stream.isatty() and callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def main(
    argv: Sequence[str] | None = None,
    *,
    provider: CredentialProvider | None = None,
    driver: Any | None = None,
    credential_store: CredentialStore | None = None,
) -> int:
    _configure_windows_pipe_encoding()
    parser = _ChineseArgumentParser(
        prog="dba", description="常用 DBA 命令。命令首次需要数据库凭据时，可在交互提示中输入。",
        epilog=("常用 DBA 命令：\n"
                "  dba list\n"
                "  dba check <database_id>\n"
                "  dba status <database_id>\n"
                "  dba diagnose <database_id> slow\n"
                "  dba diagnose <database_id> top-sql\n"
                "  dba diagnose <database_id> disk-growth\n\n"
                "高级命令：dba -h"),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"dba-toolkit {__version__}")
    parser.add_argument("--inventory", type=Path, default=Path("config/inventory.yaml"))
    parser.add_argument("--sql-root", type=Path, default=Path("sql"))
    parser.add_argument(
        "--settings", type=Path, help="可选的运行时 YAML；省略时使用安全默认值"
    )
    commands = parser.add_subparsers(dest="command", title="命令")
    commands.add_parser("help", help="显示常用 DBA 任务")
    listing = commands.add_parser("list", help="列出资产清单")
    _add_output_options(listing)
    listing.add_argument("--type", choices=[t.value for t in DatabaseType])
    listing.add_argument("--env")
    listing.add_argument("--group")
    listing.add_argument("--tag")
    showing = commands.add_parser("show", help="显示一个数据库资产")
    showing.add_argument("database_id")
    _add_output_options(showing)
    validation = commands.add_parser("validate", help="校验资产清单及全部正式 SQL 脚本")
    _add_output_options(validation)
    driver_info_command = commands.add_parser(
        "driver-info", help="检查本机 Python/ODBC 环境，不建立数据库连接"
    )
    _add_output_options(driver_info_command)
    doctor_command = commands.add_parser("doctor", help="检查本机 Toolkit 运行环境，不读取凭据或连接数据库")
    doctor_command.add_argument("--database", action="append", choices=[t.value for t in DatabaseType],
                                help="检查指定数据库运行组件（可重复指定）")
    _add_output_options(doctor_command)
    runtime_command = commands.add_parser("runtime-info", help="显示本机运行组件，不建立数据库连接")
    _add_output_options(runtime_command)
    driver_command = commands.add_parser("driver", help="检查和管理显式安装的本机数据库驱动")
    driver_commands = driver_command.add_subparsers(dest="driver_command", required=True)
    driver_commands.add_parser("list", help="列出当前和备份的受管驱动")
    driver_check = driver_commands.add_parser("check", help="检查驱动软件包及原生组件要求")
    driver_check.add_argument("--database", choices=("mysql", "postgresql", "oracle", "sqlserver"))
    driver_install = driver_commands.add_parser("install", help="安装可信的本机驱动 ZIP")
    driver_install.add_argument("--file", type=Path, required=True)
    driver_rollback = driver_commands.add_parser("rollback", help="切换到上一版驱动")
    driver_rollback.add_argument("--database", choices=("mysql", "postgresql", "oracle", "sqlserver"), required=True)
    for subcommand in driver_commands.choices.values():
        _add_output_options(subcommand)
    credentials = commands.add_parser(
        "credentials", help="管理安全凭据；数据库命令需要时可按提示登记缺失的别名",
        description=("数据库命令首次需要缺失的凭据别名时，可按提示登记。"
                     "此命令也用于管理凭据会话和高级凭据操作。"),
    )
    credential_commands = credentials.add_subparsers(dest="credential_command", required=True)
    credential_set = credential_commands.add_parser(
        "set", help="高级操作：显式保存或更新一个凭据"
    )
    credential_set.add_argument("credential_alias")
    credential_set.add_argument("--backend", choices=("auto", "os", "encrypted", "sqlite"), default="auto")
    _add_output_options(credential_set)
    credential_list = credential_commands.add_parser("list", help="列出已保存的凭据别名")
    credential_list.add_argument("--backend", choices=("auto", "os", "encrypted", "sqlite"), default="auto")
    credential_show = credential_commands.add_parser("show", help="仅显示凭据元数据")
    credential_show.add_argument("credential_alias")
    credential_show.add_argument("--backend", choices=("auto", "os", "encrypted", "sqlite"), default="auto")
    _add_output_options(credential_show)
    credential_delete = credential_commands.add_parser("delete", help="删除一个已保存的凭据")
    credential_delete.add_argument("credential_alias")
    credential_delete.add_argument("--backend", choices=("auto", "os", "encrypted", "sqlite"), default="auto")
    _add_output_options(credential_delete)
    credential_test = credential_commands.add_parser("test", help="仅测试能否读取凭据")
    credential_test.add_argument("credential_alias")
    credential_test.add_argument("--backend", choices=("auto", "os", "encrypted", "sqlite"), default="auto")
    _add_output_options(credential_test)
    _add_output_options(credential_commands.choices["list"])
    credential_init = credential_commands.add_parser("init", help="初始化本地加密凭据存储")
    credential_init.add_argument("--backend", choices=("encrypted", "sqlite"), required=True)
    _add_output_options(credential_init)
    credential_backend = credential_commands.add_parser("backend", help="显示凭据后端可用状态")
    _add_output_options(credential_backend)
    credential_rekey = credential_commands.add_parser("rekey", help="更改加密存储的主密码")
    credential_rekey.add_argument("--backend", choices=("encrypted", "sqlite"), required=True)
    _add_output_options(credential_rekey)
    credential_unlock = credential_commands.add_parser("unlock", help="在有限时长内解锁加密凭据")
    credential_unlock.add_argument("--backend", choices=("encrypted", "sqlite"), default="encrypted")
    credential_unlock.add_argument("--ttl", default=None, help="会话绝对有效期，5 分钟至 8 小时（默认 30 分钟）")
    credential_unlock.add_argument("--renew", action="store_true", help="重新验证并替换当前会话")
    _add_output_options(credential_unlock)
    credential_status = credential_commands.add_parser("status", help="显示凭据会话状态")
    _add_output_options(credential_status)
    credential_lock = credential_commands.add_parser("lock", help="锁定并清除当前凭据会话")
    _add_output_options(credential_lock)
    check = commands.add_parser("check", help="检查运行环境、连接和检测到的数据库版本")
    check.add_argument("database_id")
    _add_credential_backend(check)
    _add_output_options(check)
    status_command = commands.add_parser("status", help="查看数据库当前轻量状态")
    status_command.add_argument("database_id")
    _add_credential_backend(status_command)
    _add_output_options(status_command)
    connection = commands.add_parser(
        "test-connection", help="建立连接、核验服务器基本身份后关闭连接"
    )
    connection.add_argument("database_id")
    _add_credential_backend(connection)
    _add_output_options(connection)
    collect = commands.add_parser("collect", help="运行已审核的数据库采集器")
    collect.add_argument("database_id")
    _add_credential_backend(collect)
    collect.add_argument("collector", choices=tuple(dict.fromkeys((*COLLECTORS, *PG_COLLECTORS,
                                                                    *MYSQL_COLLECTORS,
                                                                    *ORACLE_COLLECTORS))))
    _add_output_options(collect)
    diagnose = commands.add_parser("diagnose", help="只读诊断慢 SQL、活动 SQL、Top SQL、Memory Grant、磁盘增长、复制或缓存执行计划")
    diagnose.add_argument("database_id")
    _add_credential_backend(diagnose)
    diagnose.add_argument("scenario", choices=("slow", "plan", "active-sql", "top-sql", "memory-grant", "disk-growth", "replication"))
    diagnose.add_argument("--session", type=int, help="执行计划诊断使用的正整数会话 ID")
    diagnose.add_argument("--sql-id", help="Oracle 缓存执行计划 SQL_ID（需要同时指定 --child-number）")
    diagnose.add_argument("--child-number", type=int, help="Oracle 缓存计划的子游标编号")
    diagnose.add_argument("--inst-id", type=int, help="Oracle 当前 RAC 实例 ID")
    diagnose.add_argument("--con-id", type=int, help="Oracle 当前容器 ID（12c 及以上）")
    diagnose.add_argument("--plan-hash", type=int, help="期望的 Oracle PLAN_HASH_VALUE")
    diagnose.add_argument("--metric", choices=TOP_SQL_METRIC_CHOICES, default=None,
                          help="仅用于 top-sql（默认：SQL Server/Oracle cpu_time；PostgreSQL total_exec_time；MySQL sum_timer_wait）")
    diagnose.add_argument("--top", type=int, default=None,
                          help="top-sql 或 active-sql 的行数上限（1–100，默认 10）")
    diagnose.add_argument("--sort", choices=("cpu", "logical-reads", "elapsed"), default="cpu",
                          help="活动 SQL 终端主排序方式（HTML 报告始终包含三种排序）")
    diagnose.add_argument("--include-top-sql", action="store_true", help=argparse.SUPPRESS)
    diagnose.add_argument("--report", type=Path, help="HTML 报告输出路径")
    diagnose.add_argument("--json-report", type=Path, metavar="PATH.json",
                          help="直接写入同次诊断的 UTF-8 JSON 报告")
    diagnose.add_argument("--format", choices=("console", "json"), default="console",
                          help=argparse.SUPPRESS)
    diagnose.add_argument("--verbose", action="store_true",
                          help="在事件摘要中包含次要信号和采集器质量")
    diagnose.add_argument("--pg-heap-precision", action="store_true",
                          help="仅 PostgreSQL disk-growth，最多检测两个不超过 32 MiB 的表堆")
    _add_output_options(diagnose)
    credential_migrate = credential_commands.add_parser("migrate", help="将旧版 Store 复制并核验到新的 SQLite Store")
    credential_migrate.add_argument("--source", type=Path, required=True)
    credential_migrate.add_argument("--destination", type=Path, required=True)
    _add_output_options(credential_migrate)
    for credential_parser in credential_commands.choices.values():
        credential_parser.add_argument("--store-path", type=Path, default=None,
                                       help="Explicit encrypted Store path; never inferred from another Store")
    args = parser.parse_args(argv)
    if args.command == "diagnose":
        argument_error = None
        if args.json_report is not None and args.json_report.suffix.lower() != ".json":
            parser.error("--json-report requires a .json path")
        if args.pg_heap_precision and args.scenario != "disk-growth":
            parser.error("--pg-heap-precision 仅用于 PostgreSQL disk-growth")
        if args.include_top_sql:
            argument_error = "--include-top-sql 已移除。"
        elif args.scenario == "slow" and (args.metric is not None or args.top is not None):
            argument_error = "slow 不接受 --metric 或 --top。"
        if argument_error is not None:
            _emit(args, "diagnose", {"success": False, "error_type": "InvalidArgument",
                                     "error_message": argument_error,
                                     "guidance": "累计统计请使用 dba diagnose <database_id> top-sql。"})
            return 1
        args.explicit_top = args.top
    if args.command == "driver":
        from dba.driver_manager import DriverManager

        manager = DriverManager.from_environment()
        try:
            if args.driver_command == "list":
                driver_result = manager.list()
            elif args.driver_command == "check":
                database = DatabaseType(args.database) if args.database else None
                driver_result = manager.check(database)
            elif args.driver_command == "install":
                driver_result = manager.install(args.file)
            else:
                driver_result = manager.rollback(DatabaseType(args.database))
            _emit(args, "driver", driver_result)
            if args.driver_command == "check":
                return 0 if all(item.get("status") in {"READY", "SYSTEM_DRIVER_AVAILABLE"}
                                for item in driver_result.get("checks", [])) else 1
            return 0
        except ToolkitError as exc:
            _emit(args, "driver", {"success": False, "error_type": exc.error_type,
                                    "error_message": str(exc)})
            return 1
    from dba.sqlite_credentials import SQLiteCredentialStore
    backend = getattr(args, "backend", getattr(args, "credential_backend", "auto"))
    store_path = getattr(args, "store_path", None) or getattr(args, "credential_store_path", None)
    encrypted_store = (SQLiteCredentialStore(store_path) if backend == "sqlite" else
                       EncryptedFileCredentialStore(store_path) if store_path else EncryptedFileCredentialStore())
    if args.command is None or args.command == "help":
        parser.print_help()
        return 0
    if args.command == "driver-info":
        info = driver_info()
        _emit(args, "driver-info", info)
        return 0 if info["ready"] else 1
    if args.command == "doctor":
        if args.database:
            configured = {DatabaseType(item) for item in args.database}
        else:
            try:
                inventory = _load_cli_inventory(args.inventory)
            except _InputFileError as exc:
                _emit(args, "doctor", redact(_input_file_payload(exc)))
                return 1
            configured = {instance.db_type for instance in inventory.instances}
        doctor_report = doctor(configured_databases=configured)
        _emit(args, "doctor", doctor_report)
        return 0 if doctor_report["overall"] in {
            RuntimeStatus.READY.value, RuntimeStatus.READY_WITH_WARNING.value
        } else 1
    if args.command == "runtime-info":
        _emit(args, "runtime-info", runtime_info())
        return 0
    if args.command == "credentials":
        injected_store = credential_store is not None
        os_store = credential_store if credential_store is not None else KeyringCredentialStore()
        store: CredentialStore = os_store
        try:
            alias = str(getattr(args, "credential_alias", ""))
            credential_output: dict[str, Any]
            session_credential: Credential | None = None
            selected = "injected" if injected_store else getattr(args, "backend", "auto")
            session_client = CredentialSessionClient()
            if selected == "encrypted" and args.credential_command in {"init", "set", "delete", "rekey"}:
                encrypted_store._deny_write()
            if args.credential_command == "migrate":
                from dba.sqlite_credentials import migrate_store
                count = migrate_store(EncryptedFileCredentialStore(args.source),
                                      SQLiteCredentialStore(args.destination), prompt_new_master_password())
                _emit(args, "credentials migrate", {"status": "VERIFIED_COPY", "records": count,
                                                     "provider_switched": False})
                return 0
            if args.credential_command == "status":
                credential_output = session_client.status()
                _emit(args, "credentials status", credential_output)
                return 0
            if args.credential_command == "lock":
                previous = session_client.status()
                session_client.lock()
                credential_output = {"status": "ALREADY_LOCKED" if previous.get("status") == "LOCKED" else "LOCKED",
                                     "cleared": previous.get("status") != "LOCKED"}
                _emit(args, "credentials lock", credential_output)
                return 0
            if args.credential_command == "unlock":
                if injected_store:
                    raise ToolkitError("CredentialBackendUnsupported",
                                       "Credential sessions require the encrypted credential store.")
                ttl_seconds = parse_ttl(args.ttl)
                existing = session_client.status()
                if existing.get("status") == "UNLOCKED" and not args.renew:
                    session_client.list_metadata(encrypted_store.path)
                    credential_output = {**existing, "status": "ALREADY_UNLOCKED"}
                    _emit(args, "credentials unlock", credential_output)
                    return 0
                encrypted_store._require_crypto()
                if not encrypted_store.exists:
                    raise ToolkitError("CredentialStoreNotInitialized",
                                       "Initialize the encrypted credential store before unlocking it.")
                _, decrypted_credentials = encrypted_store._read_container()
                store_key = encrypted_store.session_key()
                try:
                    if isinstance(encrypted_store, SQLiteCredentialStore):
                        credential_output = session_client.load(
                            decrypted_credentials, ttl_seconds, encrypted_store.path, store_key,
                            store_backend="sqlite", store_binding=encrypted_store.binding)
                    else:
                        credential_output = session_client.load(
                            decrypted_credentials, ttl_seconds, encrypted_store.path, store_key)
                finally:
                    encrypted_store.lock()
                    decrypted_credentials.clear()
                    store_key = b""
                credential_output = {**credential_output, "ttl_seconds": ttl_seconds,
                                     "scope": "Current OS user", "secrets_persisted": False}
                _emit(args, "credentials unlock", credential_output)
                return 0
            if args.credential_command == "backend":
                if injected_store:
                    credential_output = {
                        "backend": os_store.backend_name,
                        "available": os_store.available(),
                    }
                    _emit(args, "credentials backend", credential_output)
                    return 0
                from dba.credentials import credential_store_status

                credential_output = credential_store_status(os_store)
                credential_output["credential_session"] = session_client.status()
                _emit(args, "credentials backend", credential_output)
                return 0
            if args.credential_command == "init":
                if injected_store:
                    raise ToolkitError("CredentialBackendUnsupported",
                                       "Encrypted store initialization is unavailable with an injected credential store.")
                encrypted_store._require_crypto()
                if not encrypted_store.available():
                    raise ToolkitError("CredentialCryptoUnavailable",
                                       "Encrypted credential storage requires cryptography and argon2-cffi from the local wheelhouse.")
                if encrypted_store.exists:
                    raise ToolkitError("CredentialStoreExists",
                                       "Credential store already exists; it was not overwritten.")
                password = prompt_new_master_password()
                encrypted_store.initialize(password)
                encrypted_store.lock()
                credential_output = {"backend": encrypted_store.backend_name,
                                     "path": str(encrypted_store.path), "status": "READY",
                                     "cipher": "AES-256-GCM", "kdf": "Argon2id", "format": 1}
                _emit(args, "credentials init", credential_output)
                return 0
            if args.credential_command == "rekey":
                if injected_store:
                    raise ToolkitError("CredentialBackendUnsupported",
                                       "Encrypted store rekey is unavailable with an injected credential store.")
                encrypted_store._require_crypto()
                if not encrypted_store.exists:
                    raise ToolkitError("CredentialStoreNotInitialized",
                                       "No encrypted credential store exists to rekey.")
                old_password = prompt_master_password("Current master password: ")
                new_password = prompt_new_master_password()
                encrypted_store.rekey(old_password, new_password)
                encrypted_store.lock()
                session_client.lock()
                credential_output = {"backend": encrypted_store.backend_name, "status": "READY"}
                _emit(args, "credentials rekey", credential_output)
                return 0

            if injected_store:
                store = os_store
            elif selected in {"encrypted", "sqlite"}:
                store = encrypted_store
                encrypted_store._require_crypto()
                if selected == "sqlite" and session_client.status().get("status") == "UNLOCKED":
                    from dba.sqlite_credentials import SQLiteSessionStore
                    session_client.list_metadata(encrypted_store.path)
                    store = SQLiteSessionStore(encrypted_store.path, session_client)
                if args.credential_command in {"show", "test"}:
                    session_credential = session_client.get(alias, encrypted_store.path)
                if args.credential_command == "set" and not encrypted_store.exists:
                    raise ToolkitError("CredentialStoreNotInitialized",
                                       "Initialize encrypted credential storage before storing credentials.")
            elif selected == "os":
                store = os_store
                if not store.available():
                    raise ToolkitError("CredentialStoreUnavailable", "OS secure credential store is unavailable.")
            elif args.credential_command == "list":
                credential_rows: dict[str, dict[str, str]] = {}
                if os_store.available():
                    for item in os_store.aliases():
                        saved = os_store.get(item)
                        credential_rows[item] = {"alias": item,
                                                 "username": saved.username if saved else "",
                                                 "backend": os_store.backend_name}
                session_status = session_client.status()
                if session_status.get("status") == "UNLOCKED":
                    metadata_rows = session_client.list_metadata(encrypted_store.path)
                    if metadata_rows is None:
                        raise ToolkitError("CredentialSessionUnavailable", "Credential session metadata is unavailable.")
                    for metadata_row in metadata_rows:
                        credential_rows[metadata_row["alias"]] = {
                            "alias": metadata_row["alias"], "username": metadata_row["username"],
                            "backend": encrypted_store.backend_name,
                        }
                elif encrypted_store.exists:
                    for item in encrypted_store.aliases():
                        saved = encrypted_store.get(item)
                        credential_rows[item] = {"alias": item, "username": saved.username if saved else "",
                                                 "backend": encrypted_store.backend_name}
                credential_output = {"credentials": [credential_rows[key]
                                                       for key in sorted(credential_rows)]}
            elif not injected_store:
                os_credential = os_store.get(alias) if os_store.available() else None
                if os_credential is not None:
                    store = os_store
                elif args.credential_command != "set" and selected in {"auto", "encrypted"}:
                    session_credential = session_client.get(alias, encrypted_store.path)
                    if session_credential is not None:
                        store = encrypted_store
                    elif encrypted_store.exists:
                        store = encrypted_store
                    elif args.credential_command != "set":
                        raise ToolkitError("CredentialNotFound", "Credential alias was not found in secure stores.")
                elif encrypted_store.exists:
                    encrypted_credential = encrypted_store.get(alias)
                    if encrypted_credential is not None:
                        store = encrypted_store
                    elif args.credential_command != "set":
                        raise ToolkitError("CredentialNotFound", "Credential alias was not found in secure stores.")
                    elif os_store.available():
                        store = os_store
                    else:
                        store = encrypted_store
                elif args.credential_command == "set" and os_store.available():
                    store = os_store
                elif args.credential_command == "set":
                    raise ToolkitError(
                        "CredentialStoreUnavailable",
                        "No writable secure backend is available. The legacy JSON Store is read-only; explicitly initialize and select SQLite with `dba credentials init --backend sqlite`.",
                    )
                else:
                    raise ToolkitError("CredentialNotFound", "Credential alias was not found in secure stores.")

            if args.credential_command == "list":
                if selected == "injected":
                    credential_output = {"credentials": [
                        {"alias": item,
                         "username": (stored.username if (stored := store.get(item)) is not None else ""),
                         "backend": store.backend_name}
                        for item in store.aliases()
                    ]}
                elif selected in {"encrypted", "sqlite"}:
                    session_status = session_client.status()
                    if session_status.get("status") == "UNLOCKED":
                        metadata_rows = session_client.list_metadata(encrypted_store.path)
                        if metadata_rows is None:
                            raise ToolkitError("CredentialSessionUnavailable", "Credential session metadata is unavailable.")
                        credential_output = {"credentials": [
                            {"alias": item["alias"], "username": item["username"],
                             "backend": encrypted_store.backend_name}
                            for item in metadata_rows
                        ]}
                    else:
                        credential_output = {"credentials": [
                            {"alias": item, "username": (stored.username if (stored := store.get(item)) else ""),
                             "backend": store.backend_name}
                            for item in store.aliases()
                        ]}
                elif selected != "auto":
                    credential_output = {"credentials": [
                        {"alias": item,
                         "username": (stored.username if (stored := store.get(item)) is not None else ""),
                         "backend": store.backend_name}
                        for item in store.aliases()
                    ]}
            if args.credential_command == "list":
                pass
            elif args.credential_command == "show":
                stored = session_credential or store.get(alias)
                if stored is None:
                    raise ToolkitError("CredentialNotFound", "Credential alias was not found.")
                credential_output = {
                    "alias": alias,
                    "username": stored.username,
                    "backend": store.backend_name,
                    "status": "STORED",
                }
            elif args.credential_command == "test":
                if session_credential is None and store.get(alias) is None:
                    raise ToolkitError("CredentialNotFound", "Credential alias was not found.")
                credential_output = {"alias": alias, "backend": store.backend_name, "status": "READY"}
            elif args.credential_command == "delete":
                if store.get(alias) is None:
                    raise ToolkitError("CredentialNotFound", "Credential alias was not found.")
                if not confirm_action(f"Delete credential {alias}? [y/N] "):
                    raise ToolkitError("Cancelled", "Credential deletion cancelled.")
                store.delete(alias)
                if store is encrypted_store and selected != "sqlite":
                    session_client.lock()
                credential_output = {"alias": alias, "backend": store.backend_name, "deleted": True}
            else:
                exists = store.get(alias) is not None
                if exists and not confirm_action("Credential already exists. Update credential? [y/N] "):
                    raise ToolkitError("Cancelled", "Credential update cancelled.")
                store.set(alias, prompt_credential_for_storage())
                if store is encrypted_store and selected != "sqlite":
                    session_client.lock()
                credential_output = {
                    "alias": alias,
                    "backend": store.backend_name,
                    "stored": True,
                    "updated": exists,
                }
            _emit(args, f"credentials {args.credential_command}", credential_output)
            return 0
        except ToolkitError as exc:
            _emit(args, f"credentials {args.credential_command}",
                  {"success": False, "error_type": exc.error_type,
                   "error_message": str(exc),
                   "alias": getattr(args, "credential_alias", None),
                   "backend": getattr(store, "backend_name", None)})
            return 1
    logger = configure_logging()
    # Use the high-resolution monotonic clock for short HTML writes on Windows.
    started = perf_counter()
    replication_log_fields: dict[str, Any] = {}
    admission: dict[str, Any] | None = None
    account_security_credential: Credential | None = None
    instance_for_hint = None
    adapter_instance: Any | None = None
    version_profile_for_hint: ResolvedDiagnosticProfile | None = None
    diagnostic_timing: dict[str, int | None] | None = None
    triage_completed_at: str | None = None
    capture_started_at: str | None = None
    capture_finished_at: str | None = None
    slow_samples: tuple[CollectorResult, ...] = ()
    slow_report: DiagnosticReport | None = None
    diagnostic_in_progress = False
    render_failure_path: Path | None = None
    try:
        inventory = _load_cli_inventory(args.inventory)
        if args.command == "list":
            rows = [redact(asdict(instance)) for instance in
                    inventory.filter(args.type, args.env, args.group, args.tag)]
            _emit(args, "list", {"databases": rows})
        elif args.command == "show":
            shown = inventory.get(args.database_id)
            effective = public_connection_settings(
                shown.db_type, _effective_settings(shown, args.settings)
            )
            effective["host"] = shown.host
            effective["port"] = shown.port
            if shown.db_type == DatabaseType.ORACLE:
                effective["target"] = shown.service_name or shown.sid
            else:
                effective["target"] = shown.database or (
                    "master" if shown.db_type == DatabaseType.SQLSERVER else
                    "postgres" if shown.db_type == DatabaseType.POSTGRESQL else None
                )
            if shown.db_type == DatabaseType.SQLSERVER:
                effective["selected_driver"] = runtime_info()["sqlserver_odbc"]["selected"]
            _emit(args, "show", redact({**asdict(shown), "effective_connection": effective}))
        elif args.command == "validate":
            try:
                validate_diagnostic_settings(args.settings)
            except (ValidationError, OSError) as exc:
                if args.settings is None:
                    raise
                reason = file_read_reason(exc) if isinstance(exc, OSError) else str(exc)
                raise _InputFileError(args.settings, reason, "核对 --settings 路径、配置项及取值范围。") from None
            registry = SqlScriptRegistry(args.sql_root)
            scripts = registry.validate()
            profile_errors = PROFILE_RESOLVER.validate()
            if profile_errors:
                raise ValidationError("Version profile registry invalid: " + "; ".join(profile_errors))
            replication_errors = validate_replication_profiles(registry, PROFILE_RESOLVER.bindings)
            if replication_errors:
                raise ValidationError("Replication profile registry invalid: "
                                       + "; ".join(replication_errors))
            slow_errors = validate_slow_profiles(registry, PROFILE_RESOLVER.bindings)
            if slow_errors:
                raise ValidationError("Slow profile registry invalid: " + "; ".join(slow_errors))
            disk_errors = validate_disk_profiles(registry, PROFILE_RESOLVER.bindings)
            if disk_errors:
                raise ValidationError("Disk-growth profile registry invalid: " + "; ".join(disk_errors))
            plan_errors = validate_plan_profiles(registry, PROFILE_RESOLVER.bindings)
            plan_errors += validate_oracle_plan_profiles(registry, PROFILE_RESOLVER.bindings)
            if plan_errors:
                raise ValidationError("Execution-plan profile registry invalid: " + "; ".join(plan_errors))
            top_sql_errors = validate_top_sql_profiles(registry, PROFILE_RESOLVER.bindings)
            if top_sql_errors:
                raise ValidationError("Top SQL profile registry invalid: " + "; ".join(top_sql_errors))
            active_sql_errors = validate_active_sql_profiles(registry, PROFILE_RESOLVER.bindings)
            if active_sql_errors:
                raise ValidationError("Active SQL profile registry invalid: " + "; ".join(active_sql_errors))
            memory_grant_errors = validate_memory_grant_profiles(registry, PROFILE_RESOLVER.bindings)
            if memory_grant_errors:
                raise ValidationError("Memory Grant profile registry invalid: " + "; ".join(memory_grant_errors))
            warnings = inventory.version_family_warnings()
            validation_result = {"success": True, "instance_count": len(inventory.instances),
                                "sql_script_count": len(scripts), "warnings": warnings}
            if args.json:
                _emit(args, "validate", validation_result)
            else:
                print(f"校验通过：{len(inventory.instances)} 个资产，{len(scripts)} 个 SQL 脚本")
                for warning in warnings:
                    print(f"警告：{display_message(warning)}")
        elif args.command in {"test-connection", "collect", "diagnose", "check", "status"}:
            instance = inventory.get(args.database_id)
            instance_for_hint = instance
            if not instance.enabled:
                raise ToolkitError("InstanceDisabled", "Inventory instance is disabled.")
            if instance.db_type not in {DatabaseType.SQLSERVER, DatabaseType.POSTGRESQL,
                                        DatabaseType.MYSQL, DatabaseType.ORACLE}:
                raise ToolkitError("NotImplemented", "Not implemented for this database type.")
            active_provider = provider or (
                _InjectedCredentialProvider(credential_store) if credential_store is not None else
                CredentialResolver(
                    KeyringCredentialStore(), encrypted_store,
                    PromptCredentialProvider(), getattr(args, "credential_backend", "auto"),
                    database_id=instance.id,
                )
            )
            if args.command == "diagnose":
                if args.pg_heap_precision and instance.db_type != DatabaseType.POSTGRESQL:
                    raise ToolkitError("InvalidArgument", "--pg-heap-precision 仅用于 PostgreSQL disk-growth。")
                resolved_settings, configuration_evidence = resolve_diagnostics(
                    _effective_settings(instance, args.settings), instance, args.settings, top=args.explicit_top)
                mysql_disk = args.scenario == "disk-growth" and instance.db_type == DatabaseType.MYSQL
                postgres_disk = args.scenario == "disk-growth" and instance.db_type == DatabaseType.POSTGRESQL
                oracle_disk = args.scenario == "disk-growth" and instance.db_type == DatabaseType.ORACLE
                sqlserver_disk = args.scenario == "disk-growth" and instance.db_type == DatabaseType.SQLSERVER
                scoped_disk = mysql_disk or postgres_disk or oracle_disk or sqlserver_disk
                disk_settings = {MYSQL_DISK_BINLOG_BYTES, MYSQL_DISK_TRANSACTION_SECONDS, PG_DISK_TRANSACTION_SECONDS,
                                 ORACLE_DISK_TRANSACTION_SECONDS, DISK_USAGE_WARNING_PERCENT,
                                 "transactions.sqlserver_long_transaction_seconds"}
                if scoped_disk:
                    disk_settings.update({"diagnostic_sql_timeout_seconds", "max_sql_text_chars"})
                    configuration_evidence = {key: value for key, value in configuration_evidence.items()
                                              if key in disk_settings}
                else:
                    disk_settings.discard("transactions.sqlserver_long_transaction_seconds")
                    configuration_evidence = {key: value for key, value in configuration_evidence.items()
                                              if key not in disk_settings}
                args.top = resolved_settings.slow_top_n
                oracle_plan_args = (args.sql_id, args.child_number, args.inst_id,
                                    args.con_id, args.plan_hash)
                if args.scenario == "plan" and instance.db_type == DatabaseType.SQLSERVER:
                    if type(args.session) is not int or not 1 <= args.session <= 32767:
                        raise ToolkitError("InvalidSession", "SQL Server Plan diagnosis requires --session with a positive session ID.")
                    if any(value is not None for value in oracle_plan_args):
                        raise ToolkitError("InvalidPlanIdentity", "Oracle Plan identity options cannot be used with SQL Server.")
                elif args.scenario == "plan" and instance.db_type == DatabaseType.ORACLE:
                    if args.session is not None:
                        raise ToolkitError("InvalidSession", "Oracle Plan uses --sql-id and --child-number, not --session.")
                    if (not isinstance(args.sql_id, str) or not re.fullmatch(r"[A-Za-z0-9]{13}", args.sql_id)
                            or type(args.child_number) is not int or args.child_number < 0):
                        raise ToolkitError("InvalidPlanIdentity", "Oracle Plan diagnosis requires a valid --sql-id and non-negative --child-number.")
                    for name, value, minimum in (("--inst-id", args.inst_id, 1),
                                                 ("--con-id", args.con_id, 0),
                                                 ("--plan-hash", args.plan_hash, 1)):
                        if value is not None and (type(value) is not int or value < minimum):
                            raise ToolkitError("InvalidPlanIdentity", f"{name} is outside the accepted range.")
                elif args.scenario == "plan":
                    raise ToolkitError("NotImplemented", "Plan diagnosis is not implemented for this database type.")
                elif args.session is not None or any(value is not None for value in oracle_plan_args):
                    raise ToolkitError("InvalidPlanIdentity", "Plan identity options are only supported for plan diagnosis.")
                if args.scenario == "top-sql" and instance.db_type not in {
                    DatabaseType.SQLSERVER, DatabaseType.POSTGRESQL, DatabaseType.MYSQL, DatabaseType.ORACLE,
                }:
                    raise ToolkitError("NotImplemented", "Top SQL collection is not implemented for this database type.")
                if args.scenario == "active-sql" and instance.db_type != DatabaseType.SQLSERVER:
                    raise ToolkitError("NotImplemented", "Active SQL collection is not implemented for this database type.")
                if args.scenario == "memory-grant" and instance.db_type != DatabaseType.SQLSERVER:
                    raise ToolkitError("NotImplemented", "Memory Grant diagnosis is not implemented for this database type.")
                if args.scenario in {"top-sql", "active-sql"} and (
                        type(args.top) is not int or not 1 <= args.top <= TOP_LIMIT):
                    raise ToolkitError("InvalidTopN", f"Top SQL row limit must be between 1 and {TOP_LIMIT}.")
                diagnostic_in_progress = True
            if driver is None:
                runtime = database_runtime_status(instance.db_type)
                if runtime.get("status") not in {
                    RuntimeStatus.READY.value, RuntimeStatus.READY_WITH_WARNING.value
                }:
                    if instance.db_type == DatabaseType.SQLSERVER:
                        runtime_detail = (
                            "SQL Server runtime unavailable. "
                            f"pyodbc: {runtime.get('status', 'UNKNOWN')}; "
                            f"ODBC Driver 18: {runtime.get('driver18_status', 'UNKNOWN')}; "
                            f"ODBC Driver 17: {runtime.get('driver17_status', 'UNKNOWN')}. "
                            "Run `dba doctor` for details."
                        )
                    else:
                        runtime_detail = (
                            f"{instance.db_type.value} runtime unavailable: "
                            f"{runtime.get('package', 'Python driver')} "
                            f"is {runtime.get('status', 'UNKNOWN')}. "
                            "Run `dba doctor` for details."
                        )
                    raise ToolkitError(
                        "DriverUnavailable",
                        runtime_detail,
                    )
            if instance.db_type == DatabaseType.ORACLE:
                if args.command == "collect" and args.collector not in ORACLE_COLLECTORS:
                    raise ToolkitError("NotImplemented", "Collector not implemented for Oracle.")
                oracle_settings = _effective_settings(instance, args.settings)
                assert isinstance(oracle_settings, OracleSettings)
                adapter_instance = OracleAdapter(
                    instance, active_provider, SqlScriptRegistry(args.sql_root),
                    oracle_settings, driver=driver)
            elif instance.db_type == DatabaseType.MYSQL:
                if args.command == "collect" and args.collector not in MYSQL_COLLECTORS:
                    raise ToolkitError("NotImplemented", "Collector not implemented for MySQL.")
                mysql_settings = _effective_settings(instance, args.settings)
                assert isinstance(mysql_settings, MySQLSettings)
                adapter_instance = MySQLAdapter(
                    instance, active_provider, SqlScriptRegistry(args.sql_root),
                    mysql_settings, driver=driver)
            elif instance.db_type == DatabaseType.POSTGRESQL:
                if args.command == "collect" and args.collector not in PG_COLLECTORS:
                    raise ToolkitError("NotImplemented", "Collector not implemented for PostgreSQL.")
                pg_settings, ssl_source = _settings_with_ssl_source(instance, args.settings)
                assert isinstance(pg_settings, PostgreSQLSettings)
                adapter_instance = PostgreSQLAdapter(
                    instance, active_provider, SqlScriptRegistry(args.sql_root),
                    pg_settings, driver=driver)
                adapter_instance.ssl_evidence.update(
                    configured_sslmode=pg_settings.sslmode if ssl_source != "default" else None,
                    sslmode_source=ssl_source)
            else:
                if args.command == "collect" and args.collector not in COLLECTORS:
                    raise ToolkitError("NotImplemented", "Collector not implemented for SQL Server.")
                sql_settings = _effective_settings(instance, args.settings)
                assert isinstance(sql_settings, SQLServerSettings)
                adapter_instance = SQLServerAdapter(
                    instance, active_provider, SqlScriptRegistry(args.sql_root),
                    sql_settings, driver=driver)
            assert adapter_instance is not None
            if args.command in {"collect", "diagnose", "test-connection", "check", "status"}:
                account_security_credential = active_provider.get_credential(instance.credential_alias)
                adapter_instance.provider = _CachedCredentialProvider(account_security_credential)
            output: dict[str, Any] = {}
            with adapter_instance as adapter:
                admission = _account_security(adapter)
                connection_security = admission
                if isinstance(adapter, MySQLAdapter) and args.command in {"check", "test-connection"}:
                    connection_security = {**admission, "evidence": adapter.privilege_classification}
                if isinstance(adapter, SQLServerAdapter):
                    guest_warning = adapter.privilege_classification.get("master_guest_warning")
                    if guest_warning:
                        print(f"权限警告：{guest_warning}", file=sys.stderr)
                if args.command == "check":
                    detection = DEFAULT_VERSION_DETECTOR.detect(
                        instance.db_type, adapter.registry, adapter
                    )
                    version_profile = build_version_profile(
                        instance.db_type, instance.version_family, detection.detected,
                        error_type=detection.error_type,
                        error_message=detection.error_message,
                        database_error=detection.database_error,
                    )
                    runtime = database_runtime_status(instance.db_type)
                    effective = public_connection_settings(instance.db_type, adapter.settings)
                    if isinstance(adapter, PostgreSQLAdapter):
                        effective.update(adapter.ssl_evidence)
                    effective.update({
                        "host": instance.host,
                        "port": instance.port,
                        "database": instance.database,
                        "status": "CONNECTED",
                    })
                    version_status = version_profile.get("version_status", "UNKNOWN")
                    check_status = ("VERSION_MISMATCH" if version_status == VersionStatus.MISMATCH.value
                                    else "VERSION_UNAVAILABLE" if detection.error_type else "READY")
                    output = {
                        "success": check_status == "READY",
                        "status": check_status,
                        "database_id": instance.id,
                        "connection": {"status": "CONNECTED"},
                        "runtime": runtime,
                        "effective_connection": effective,
                        "version_profile": version_profile,
                        "account_security": connection_security,
                        "permissions_guide": "docs/DATABASE_PERMISSIONS.md",
                    }
                elif args.command == "status":
                    collectors = (ORACLE_COLLECTORS if isinstance(adapter, OracleAdapter)
                                  else MYSQL_COLLECTORS if isinstance(adapter, MySQLAdapter)
                                  else PG_COLLECTORS if isinstance(adapter, PostgreSQLAdapter)
                                  else COLLECTORS)
                    output = _status_snapshot(adapter, collectors, admission)
                elif args.command == "test-connection":
                    output = {
                        "database_id": instance.id,
                        "success": True,
                        "version": adapter.get_server_version(),
                        "preflight": adapter.preflight_checks,
                        "privilege_classification": connection_security,
                        "account_security": connection_security,
                        "credential": {
                            "alias": instance.credential_alias,
                            "backend": getattr(active_provider, "last_backend", None)
                            or "Provided Credential Provider",
                        },
                    }
                    effective = public_connection_settings(instance.db_type, adapter.settings)
                    effective["host"] = instance.host
                    effective["port"] = instance.port
                    if isinstance(adapter, SQLServerAdapter):
                        effective["driver"] = adapter.odbc_driver
                        effective["database"] = instance.database or "master"
                    else:
                        if instance.db_type == DatabaseType.ORACLE:
                            effective["target"] = instance.service_name or instance.sid
                        else:
                            effective["target"] = instance.database or (
                                "postgres" if instance.db_type == DatabaseType.POSTGRESQL else None
                            )
                    if isinstance(adapter, PostgreSQLAdapter):
                        effective.update(adapter.ssl_evidence)
                    output["connection"] = effective
                elif args.command == "diagnose":
                    report: DiagnosticReport
                    plan_xml: str | None = None
                    if args.scenario == "disk-growth":
                        profile, detection = resolve_profile_for_adapter(adapter, "disk-growth")
                        if profile.version_status != VersionStatus.VERIFIED:
                            raise ToolkitError(
                                "VersionVerificationRequired",
                                "Disk-growth diagnosis requires a declared version_family matching the detected server version.",
                            )
                        if profile.support_state != SupportState.SUPPORTED:
                            raise ToolkitError(
                                "FeatureUnsupported",
                                "No verified disk-growth diagnostic profile is available for this database version.",
                            )
                        cast(Any, adapter).disk_growth_profile = profile
                        stage_started = perf_counter()
                        capture_started_at = datetime.now(timezone.utc).isoformat()
                        report = collect_disk_growth_phase(adapter, emergency=True)
                        report.details.update({"capture_started_at": capture_started_at,
                                               "snapshot_consistency": "BEST_EFFORT"})
                        supplemental_expected = bool(report.details.get("supplemental_not_collected"))
                        report.details["supplemental_pending"] = supplemental_expected
                        triage_completed_at = datetime.now(timezone.utc).isoformat()
                        first_summary_monotonic: float | None = None
                        if args.format == "console" and not args.json and not args.quiet:
                            if scoped_disk:
                                core_state = "完整" if report.details["emergency_evidence_complete"] else "不完整"
                                print(f"核心采集{core_state}", flush=True)
                            else:
                                print(render_emergency_triage(report, capture_started_at=capture_started_at), flush=True)
                            first_summary_monotonic = perf_counter()
                        disk_results = cast(tuple[CollectorResult, ...],
                                            getattr(report, "_collector_results", ()))
                        if (report.details.get("emergency_evidence_complete") or oracle_disk or sqlserver_disk
                                or any(not item.success for item in disk_results)):
                            report = collect_disk_growth_phase(cast(Any, adapter), emergency=False,
                                                               existing=disk_results)
                        else:
                            report.details["full_profile_evidence_complete"] = False
                            report.details["full_profile_evidence_status"] = "INCOMPLETE"
                        if args.pg_heap_precision:
                            add_heap_precision(cast(PostgreSQLAdapter, adapter), report, profile.detected_version_family)
                        stage_finished = perf_counter()
                        report.details.update({"capture_started_at": capture_started_at,
                                               "triage_completed_at": triage_completed_at,
                                               "capture_finished_at": datetime.now(timezone.utc).isoformat(),
                                               "snapshot_consistency": "BEST_EFFORT",
                                               "supplemental_pending": False})
                        if args.format == "console" and not args.json and not args.quiet and not scoped_disk:
                            completion = ("补充证据：已完成" if report.details.get(
                                "full_profile_evidence_status") == "COMPLETE" else
                                "补充证据采集结束，仍有缺失或不完整项；详见报告") if supplemental_expected \
                                else "无额外补充查询；HTML 报告已生成"
                            print(completion, flush=True)
                        capture_finished_at = report.details["capture_finished_at"]
                        diagnostic_timing = _diagnostic_collection_timings(
                            started, stage_started, stage_finished, first_summary_monotonic)
                        output = {"success": not report.details["incomplete"], "report": asdict(report)}
                        output["version_profile"] = asdict(profile)
                    elif args.scenario == "slow":
                        profile, detection = resolve_profile_for_adapter(adapter, "slow")
                        if profile.version_status != VersionStatus.VERIFIED:
                            raise ToolkitError(
                                "VersionVerificationRequired",
                                "Slow diagnosis requires a declared version_family matching the detected server version.",
                                database_error=detection.database_error,
                            )
                        if profile.support_state != SupportState.SUPPORTED:
                            raise ToolkitError(
                                "FeatureUnsupported",
                                "No verified slow diagnostic profile is available for this database version.",
                            )
                        cast(Any, adapter).slow_profile = profile
                        stage_started = perf_counter()
                        capture_started_at = datetime.now(timezone.utc).isoformat()
                        emergency_names = emergency_collectors_for_adapter(adapter)
                        phase_collect: Any
                        phase_build: Any
                        if isinstance(adapter, OracleAdapter):
                            phase_collect = collect_oracle_slow_phase
                            phase_build = build_oracle_slow_phase_report
                        elif isinstance(adapter, MySQLAdapter):
                            phase_collect = collect_mysql_slow_phase
                            phase_build = partial(build_mysql_slow_phase_report, version=adapter.get_server_version())
                        elif isinstance(adapter, PostgreSQLAdapter):
                            phase_collect = collect_pg_slow_phase
                            phase_build = partial(build_pg_slow_phase_report, version=adapter.get_server_version())
                        else:
                            phase_collect = collect_sqlserver_slow_phase
                            phase_build = partial(build_sqlserver_slow_phase_report, version=adapter.get_server_version())
                        slow_samples = phase_collect(cast(Any, adapter), emergency_names)
                        report = slow_report = phase_build(adapter, slow_samples, emergency=True)
                        # Oracle's previous-SQL lookup is optional evidence, but it
                        # is part of the root SQL context shown in the first CLI
                        # summary. Collect it before that summary when core evidence
                        # is complete; it remains optional for the safety gate.
                        if (isinstance(adapter, OracleAdapter)
                                and cast(Any, report).details.get("emergency_evidence_complete") is True):
                            slow_samples = phase_collect(cast(Any, adapter), ("previous_sql",), slow_samples)
                            report = slow_report = phase_build(adapter, slow_samples, emergency=True)
                        supplemental_expected = bool(cast(Any, report).details.get(
                            "supplemental_not_collected"))
                        cast(Any, report).details.update({"capture_started_at": capture_started_at,
                                                          "snapshot_consistency": "BEST_EFFORT",
                                                          "supplemental_pending": supplemental_expected,
                                                          "diagnostic_profile": {
                                                              "sql_profile_id": profile.sql_profile_id,
                                                              "parser_contract_id": profile.parser_contract_id,
                                                              "runtime_variant": profile.runtime_variant,
                                                          }})
                        emergency_candidates = build_priority_candidates(
                            report, include_blocking_victims=True)
                        emergency_triage = build_performance_triage(report)
                        cast(Any, report).details.update({
                            "priority_candidates": emergency_candidates,
                            "performance_triage": emergency_triage,
                            "manual_action_decisions": manual_action_decisions(report),
                        })
                        emergency_triage_fingerprint = _triage_summary_fingerprint(
                            emergency_candidates, emergency_triage)
                        triage_completed_at = datetime.now(timezone.utc).isoformat()
                        first_summary_monotonic = None
                        if args.format == "console" and not args.json and not args.quiet:
                            threshold = getattr(adapter.settings, "long_running_seconds", 10)
                            print(render_emergency_triage(
                                report, emergency_candidates, capture_started_at=capture_started_at,
                                slow_threshold=threshold), flush=True)
                            first_summary_monotonic = perf_counter()
                        core_complete = cast(Any, report).details.get("emergency_evidence_complete") is True
                        core_interrupted = any(
                            item.collector_name in emergency_names and (not item.success or item.truncated)
                            for item in slow_samples
                        )
                        if core_complete or core_interrupted:
                            full_names = tuple(dict.fromkeys(
                                required_collectors_for_adapter(adapter, ())
                                + optional_collectors_for_adapter(adapter)))
                            slow_samples = phase_collect(cast(Any, adapter), full_names, slow_samples)
                            report = slow_report = phase_build(cast(Any, adapter), slow_samples, emergency=False)
                            if core_complete and isinstance(adapter, MySQLAdapter):
                                if args.format == "console" and not args.json and not args.quiet:
                                    print("正在采集根阻塞最近 SQL...", flush=True)
                                recent_result = collect_mysql_recent_statements(adapter, report)
                                slow_samples = (*slow_samples, recent_result)
                                report = slow_report = phase_build(cast(Any, adapter), slow_samples, emergency=False)
                                publish_mysql_recent_history(
                                    cast(Any, report), recent_result.rows, recent_result.elapsed_ms)
                                if args.format == "console" and not args.json and not args.quiet:
                                    print(render_mysql_recent_statements(
                                        cast(Any, report).details["recent_statements"],
                                        recent_result.elapsed_ms), flush=True)
                        if isinstance(adapter, PostgreSQLAdapter):
                            cast(Any, report).details["effective_connection"] = dict(adapter.ssl_evidence)
                        if not core_complete:
                            cast(Any, report).details["incomplete"] = True
                            cast(Any, report).details["full_profile_evidence_complete"] = False
                            cast(Any, report).details["full_profile_evidence_status"] = "INCOMPLETE"
                            if isinstance(adapter, MySQLAdapter):
                                cast(Any, report).details["recent_statements"] = [{
                                    "evidence_status": "NOT_COLLECTED_CORE_INCOMPLETE",
                                    "reason": "Required emergency evidence was incomplete; recent SQL was not queried.",
                                    "statements": [],
                                }]
                        stage_finished = perf_counter()
                        capture_finished_at = datetime.now(timezone.utc).isoformat()
                        final_candidates = build_priority_candidates(report, include_blocking_victims=True)
                        cast(Any, report).details.update({"priority_candidates": final_candidates,
                                               "diagnostic_profile": {
                                                   "sql_profile_id": profile.sql_profile_id,
                                                   "parser_contract_id": profile.parser_contract_id,
                                                   "runtime_variant": profile.runtime_variant,
                                               },
                                               "manual_action_decisions": manual_action_decisions(report),
                                               "capture_started_at": capture_started_at,
                                               "triage_completed_at": triage_completed_at,
                                               "capture_finished_at": capture_finished_at,
                                               "snapshot_consistency": "BEST_EFFORT",
                                               "supplemental_pending": False})
                        cast(Any, report).details["diagnostic_configuration"] = configuration_evidence
                        final_triage = build_performance_triage(report)
                        cast(Any, report).details["performance_triage"] = final_triage
                        if (args.format == "console" and not args.json and not args.quiet
                                and (_triage_summary_fingerprint(final_candidates, final_triage)
                                     != emergency_triage_fingerprint
                                     or isinstance(adapter, OracleAdapter)
                                     and any(sample.collector_name == "blocking_locks" for sample in slow_samples))):
                            threshold = getattr(adapter.settings, "long_running_seconds", 10)
                            print("【补充证据后的分诊更新】", flush=True)
                            print(render_emergency_triage(
                                report, final_candidates, capture_started_at=capture_started_at,
                                slow_threshold=threshold), flush=True)
                        elif (args.format == "console" and not args.json and not args.quiet
                              and isinstance(adapter, OracleAdapter) and supplemental_expected):
                            print(render_oracle_session_resources(cast(Any, report).details), flush=True)
                        if args.format == "console" and not args.json and not args.quiet:
                            sync = cast(Any, report).details.get("sync_rep")
                            if sync:
                                print(f"同步复制确认等待 {len(sync['waiters'])} 个会话，复制采集状态为{sync['status']}。"
                                      f"{sync['observation']}{sync['caution']}", flush=True)
                            completion = ("补充证据：已完成" if cast(Any, report).details.get(
                                "full_profile_evidence_status") == "COMPLETE" else
                                "补充证据采集结束，仍有缺失或不完整项；详见报告") if supplemental_expected \
                                else "无额外补充查询；HTML 报告已生成"
                            print(completion, flush=True)
                        diagnostic_timing = _diagnostic_collection_timings(
                            started, stage_started, stage_finished, first_summary_monotonic)
                        output = {"success": not cast(Any, report).details["incomplete"], "report": asdict(report)}
                        failed_sample = next((sample for sample in slow_samples if not sample.success), None)
                        if failed_sample is not None:
                            collection_failure = _collector_failure_payload(failed_sample)
                            if not output["success"]:
                                output.update(collection_failure)
                            # Optional Oracle resource failures are already in the scoped triage summary.
                            resource_reported = (isinstance(adapter, OracleAdapter) and output["success"]
                                                 and failed_sample.collector_name in {
                                                     "session_capacity", "session_metrics", "pdb_session_limit"})
                            if (args.format == "console" and not args.json and not args.quiet and not resource_reported
                                    and not execution_status(collection_failure)):
                                print(render_human("diagnose", collection_failure), flush=True)
                        output["version_profile"] = asdict(profile)
                    elif args.scenario == "replication":
                        report = diagnose_replication(adapter)
                        severities = {"INFO": 0, "WARNING": 1, "HIGH": 2, "CRITICAL": 3}
                        replication_log_fields = {
                            "replication_role": report.summary.local_role,
                            "replication_health": report.summary.overall,
                            "replication_issue_count": len(report.issues),
                            "replication_highest_severity": max(
                                (issue.severity for issue in report.issues),
                                key=lambda severity: severities.get(str(severity), -1),
                                default="INFO",
                            ),
                        }
                        output = {"success": report.summary.overall != "UNKNOWN",
                                  "report": asdict(report)}
                    elif args.scenario == "active-sql":
                        assert isinstance(adapter, SQLServerAdapter)
                        active_profile, _ = resolve_profile_for_adapter(adapter, "active-sql")
                        if active_profile.version_status != VersionStatus.VERIFIED:
                            raise ToolkitError("VersionVerificationRequired",
                                "Active SQL diagnosis requires a declared version family matching the detected server version.")
                        if active_profile.support_state != SupportState.SUPPORTED:
                            raise ToolkitError("FeatureSupportUnknown",
                                "No verified SQL Server Active SQL profile is available for this version.")
                        active_result = SQLServerActiveSQLCollector(adapter, active_profile).collect(
                            instance, args.sort, args.top)
                        active_data = active_result.to_dict()
                        report = ActiveSQLDiagnosticReport(instance, active_result.collection_timestamp,
                            "active-sql", (), {"version": active_profile.detected_raw_version,
                                "active_sql": active_data,
                                "samples": [{"collector": "sqlserver_active_sql",
                                    "success": active_result.collection_status == "COLLECTED",
                                    **({"error_type": active_result.error_type,
                                        "database_error": active_result.database_error} if active_result.database_error else {}),
                                    "truncated": active_result.truncated,
                                    "row_count": active_result.candidate_count,
                                    "finished_at": active_result.collection_timestamp.isoformat()}],
                                "incomplete": active_result.completeness != "COMPLETE"})
                        report_json = asdict(report)
                        report_json["details"].pop("active_sql", None)
                        output = {"success": active_result.collection_status == "COLLECTED",
                                  "report": report_json, "active_sql": active_data,
                                  "version_profile": asdict(active_profile)}
                    elif args.scenario == "memory-grant":
                        assert isinstance(adapter, SQLServerAdapter)
                        memory_profile, _ = resolve_profile_for_adapter(adapter, "memory-grant")
                        if (memory_profile.version_status != VersionStatus.VERIFIED
                                or memory_profile.support_state != SupportState.SUPPORTED):
                            raise ToolkitError("VersionVerificationRequired",
                                "A verified supported SQL Server Memory Grant profile is required.")
                        memory_result = SQLServerMemoryGrantCollector(
                            adapter, memory_profile).collect(instance)
                        memory_data = memory_result.to_dict()
                        grant_samples = [
                            {"collector": f"sqlserver_memory_grant_{item.sample_type.lower()}",
                             "success": item.success, "truncated": item.truncated,
                             "row_count": item.row_count, "error_type": item.error_type,
                             "error_message": item.error_message, "database_error": item.database_error,
                             "finished_at": item.finished_at, "elapsed_ms": item.elapsed_ms}
                            for item in (memory_result.waiting, memory_result.granted)
                            if item.elapsed_scope != "NOT_EXECUTED"
                        ]
                        if memory_result.reconnect_failure:
                            grant_samples.append(sample_evidence(memory_result.reconnect_failure))
                        report = MemoryGrantDiagnosticReport(
                            instance, datetime.now(timezone.utc), "memory-grant", (),
                            {"version": memory_result.database_version,
                             "memory_grant": memory_data, "samples": grant_samples,
                             "incomplete": memory_result.completeness != "COMPLETE",
                             "snapshot_consistency": "SEQUENTIAL_BEST_EFFORT_NOT_ATOMIC",
                             "health_assessment": "NOT_ASSESSED"})
                        record_collection_gaps(report.details, (
                            "sqlserver_memory_grant_waiting", "sqlserver_memory_grant_granted"), {})
                        report_json = asdict(report)
                        report_json["details"].pop("memory_grant", None)
                        output = {
                            "success": memory_result.success and memory_result.completeness == "COMPLETE",
                            "report": report_json,
                            "memory_grant": memory_data,
                            "version_profile": asdict(memory_profile),
                        }
                        if not memory_result.success:
                            output["error_type"] = (memory_result.waiting.error_type
                                                     or memory_result.granted.error_type or "CollectionFailed")
                            output["error_message"] = (memory_result.waiting.error_message
                                                        or memory_result.granted.error_message or "Collection failed.")
                    elif args.scenario == "top-sql":
                        assert isinstance(adapter, (SQLServerAdapter, PostgreSQLAdapter, MySQLAdapter, OracleAdapter))
                        top_profile, detection = resolve_profile_for_adapter(adapter, "top-sql")
                        if top_profile.version_status != VersionStatus.VERIFIED:
                            raise ToolkitError("VersionVerificationRequired",
                                "Top SQL diagnosis requires a declared version family matching the detected server version.")
                        if top_profile.support_state != SupportState.SUPPORTED:
                            raise ToolkitError("FeatureSupportUnknown",
                                "No verified Top SQL profile is available for this database version.")
                        top_collector: (SQLServerTopSQLCollector | PostgreSQLTopSQLCollector
                                        | MySQLTopSQLCollector | OracleTopSQLCollector)
                        if (instance.db_type == DatabaseType.SQLSERVER
                                and isinstance(adapter, SQLServerAdapter)):
                            metric = args.metric or "cpu_time"
                            top_collector = SQLServerTopSQLCollector(adapter, top_profile)
                        elif (instance.db_type == DatabaseType.POSTGRESQL
                              and isinstance(adapter, PostgreSQLAdapter)):
                            metric = args.metric or "total_exec_time"
                            top_collector = PostgreSQLTopSQLCollector(adapter, top_profile)
                        elif instance.db_type == DatabaseType.MYSQL and isinstance(adapter, MySQLAdapter):
                            metric = args.metric or "sum_timer_wait"
                            top_collector = MySQLTopSQLCollector(adapter, top_profile)
                        elif instance.db_type == DatabaseType.ORACLE and isinstance(adapter, OracleAdapter):
                            metric = args.metric or "cpu_time"
                            top_collector = OracleTopSQLCollector(adapter, top_profile)
                        else:
                            raise ToolkitError("UnsupportedTopSQLAdapter",
                                               "Top SQL is available only for SQL Server, PostgreSQL, MySQL, and Oracle.")
                        top_result = top_collector.collect(instance, metric, args.top)
                        capture_started_at = top_result.collection_timestamp.isoformat()
                        capture_finished_at = capture_started_at
                        report = TopSQLDiagnosticReport(instance, top_result.collection_timestamp, "top-sql", (), {
                            "version": top_profile.detected_raw_version,
                            "top_sql": top_result.to_dict(),
                            "samples": top_collector.samples,
                            "incomplete": top_result.completeness.value != "COMPLETE",
                        })
                        record_collection_gaps(report.details, (), {})
                        output = {"success": top_result.collection_status.value == "COLLECTED",
                                  "report": asdict(report), "top_sql": top_result.to_dict(),
                                  "version_profile": asdict(top_profile)}
                    elif isinstance(adapter, SQLServerAdapter):
                        assert isinstance(adapter, SQLServerAdapter)
                        if args.session is None:
                            raise ToolkitError("InvalidSession", "Plan diagnosis requires --session <session_id>.")
                        plan_profile, detection = resolve_profile_for_adapter(adapter, "plan")
                        version_profile_for_hint = plan_profile
                        if plan_profile.version_status != VersionStatus.VERIFIED:
                            raise ToolkitError(
                                "VersionVerificationRequired",
                                "Plan diagnosis requires a declared version_family matching the detected server version.",
                            )
                        if plan_profile.support_state != SupportState.SUPPORTED:
                            raise ToolkitError(
                                "FeatureSupportUnknown",
                                "No reviewed SQL Server Plan profile is available for this version.",
                            )
                        plan_report, plan_xml = diagnose_plan(adapter, args.session, plan_profile)
                        report = cast(DiagnosticReport, plan_report)
                        # A valid probe with no reusable plan is an ordinary diagnostic
                        # outcome, not a database/CLI failure. Availability is explicit
                        # in plan_status and plan_available.
                        output = {"success": True, "report": asdict(plan_report)}
                    elif isinstance(adapter, OracleAdapter):
                        plan_profile, detection = resolve_profile_for_adapter(adapter, "plan")
                        version_profile_for_hint = plan_profile
                        if (plan_profile.version_status != VersionStatus.VERIFIED
                                or plan_profile.support_state != SupportState.SUPPORTED):
                            raise ToolkitError("FeatureSupportUnknown",
                                "No verified Oracle cached-plan profile is available for this server version.")
                        assert args.sql_id is not None and args.child_number is not None
                        oracle_plan_report = diagnose_oracle_plan(
                            adapter, plan_profile, args.sql_id, args.child_number,
                            inst_id=args.inst_id, con_id=args.con_id,
                            plan_hash_value=args.plan_hash)
                        report = cast(DiagnosticReport, oracle_plan_report)
                        output = {"success": True, "report": asdict(oracle_plan_report)}
                    else:
                        raise ToolkitError("NotImplemented", "Plan diagnosis is not implemented for this adapter.")
                else:
                    result = (ORACLE_COLLECTORS[args.collector](adapter).collect(instance)
                              if isinstance(adapter, OracleAdapter)
                              else MYSQL_COLLECTORS[args.collector](adapter).collect(instance)
                              if isinstance(adapter, MySQLAdapter)
                              else PG_COLLECTORS[args.collector](adapter).collect(instance)
                              if isinstance(adapter, PostgreSQLAdapter)
                              else COLLECTORS[args.collector](adapter).collect(instance))
                    output = asdict(result)
            if args.command == "diagnose":
                diagnostic_in_progress = False
                report_details = cast(Any, report).details
                failed_reconnect = next((sample for sample in report_details.get("samples", ())
                                         if (sample.get("collector") or sample.get("source")) == "reconnect"
                                         and not sample["success"]), None)
                if failed_reconnect:
                    rejected = _admission(instance.db_type, failed_reconnect["error_type"] or "PreflightFailed")
                    rejected["summary"] = f"{admission['summary']}。重连时{rejected['summary']}"
                    rejected["initial"] = admission
                    admission = rejected
                if instance.db_type == DatabaseType.ORACLE and args.scenario == "slow":
                    build = report_build()
                    report_details["toolkit_build"] = build
                    output["report"].setdefault("details", {})["toolkit_build"] = build
                    if args.format == "console" and not args.json and not args.quiet:
                        print(f"Toolkit {__version__} · 构建 {build['build_id'] or '未记录'}")
                report_details["account_security"] = admission
                output["report"].setdefault("details", {})["account_security"] = admission
                output["diagnostic_configuration"] = configuration_evidence
                cast(Any, report).details["diagnostic_configuration"] = configuration_evidence
                output["report"].setdefault("details", {})["diagnostic_configuration"] = configuration_evidence
                report_path = _diagnostic_report_path(instance.id, args.scenario, args.report)
                json_path = _diagnostic_json_path(report_path, args.json_report)
                report_path.parent.mkdir(parents=True, exist_ok=True)
                incident_summary = build_incident_summary(report, str(report_path))
                cast(Any, report).details["manual_action_decisions"] = manual_action_decisions(report)
                output["incident_summary"] = asdict(incident_summary)
                output["report_path"] = str(report_path)
                plan_artifact_path: Path | None = None
                if args.scenario == "plan" and plan_xml:
                    plan_artifact_path = report_path.with_suffix(".sqlplan")
                timing_placeholders = {}
                if diagnostic_timing is not None:
                    cast(Any, report).details["diagnostic_timings_ms"] = diagnostic_timing
                    if not scoped_disk:
                        timing_placeholders = {key: uuid4().hex for key in ("report_write_duration_ms", "total_report_ms")}
                render_failure_path = report_path
                model = build_report_model(report, incident_summary,
                                           plan_artifact=(plan_artifact_path.name
                                                          if plan_artifact_path else None),
                                           timing_placeholders=timing_placeholders)
                html_error = None
                try:
                    companion = json_path.name if json_path.parent == report_path.parent else None
                    html_content = render_bounded(model, HtmlReportRenderer(companion_json=companion).render)
                except (OSError, UnicodeError) as exc:
                    if args.scenario != "top-sql":
                        raise
                    html_error = "HTML 报告模板无法读取或解码。"
                    output.pop("report_path")
                    output["incident_summary"]["report_path"] = None
                    output["html_report_error"] = {
                        "error_type": type(exc).__name__, "message": html_error,
                    }
                    html_content = ""
                if html_error is not None:
                    print(html_error, file=sys.stderr)
                elif diagnostic_timing is None:
                    _write_diagnostic_html(report_path, html_content)
                else:
                    diagnostic_timing.update(_write_timed_diagnostic_html(
                        report_path, html_content, started, timing_placeholders))
                    report_written_at = datetime.now(timezone.utc).isoformat()
                    cast(Any, report).details["report_written_at"] = report_written_at
                    output["report"] = asdict(report)
                    output["capture_started_at"] = capture_started_at
                    output["triage_completed_at"] = triage_completed_at
                    output["capture_finished_at"] = capture_finished_at
                    output["report_written_at"] = report_written_at
                    output["snapshot_consistency"] = "BEST_EFFORT"
                    output["diagnostic_timings_ms"] = diagnostic_timing
                    output["triage_time_to_first_summary_ms"] = diagnostic_timing["time_to_first_summary_ms"]
                render_failure_path = None
                if plan_artifact_path is not None and plan_xml is not None:
                    created_plan = False
                    try:
                        with plan_artifact_path.open("x", encoding="utf-8", newline="") as plan_file:
                            created_plan = True
                            plan_file.write(plan_xml)
                        output["plan_artifact_path"] = str(plan_artifact_path)
                    except Exception:
                        if created_plan:
                            plan_artifact_path.unlink(missing_ok=True)
                        report_path.unlink(missing_ok=True)
                        raise
                json_output = _redact_diagnostic_json(output)
                if instance.db_type == DatabaseType.POSTGRESQL and args.scenario == "slow":
                    compact_postgresql_evidence(json_output["report"]["details"])
                _write_diagnostic_json(json_path, json_output, overwrite=args.json_report is not None)
                if args.format == "console" and not args.json:
                    for parameter, evidence in configuration_evidence.items():
                        if not scoped_disk:
                            print(f"{parameter} = {evidence['value']} ({evidence['source']})")
                    if not args.quiet:
                        print(f"账号预检：{admission['summary']}")
                        for step in json_output["report"]["details"].get("samples", []):
                            if "derived_from" in step:
                                print(f"{step.get('collector') or step.get('source')} · 复用快照 {step['derived_from']}")
                    timeout_printed = False
                    if not args.quiet and not scoped_disk:
                        details = json_output["report"]["details"]
                        for name, gap in details.get("collection_skips", {}).items():
                            print(f"{name} · {gap['status']} · {gap['reason']}")
                        for sample in details.get("samples", details.get("collector_results", [])):
                            if (args.scenario == "slow" and isinstance(adapter, OracleAdapter)
                                    and sample.get("collector") in {"session_capacity", "session_metrics"}):
                                continue  # Already included with Oracle session resources.
                            if not sample["success"] and (status := execution_status(sample)):
                                print(f"{status} · {execution_summary(sample, instance.db_type.value, details)}")
                                timeout_printed = True
                            elif args.scenario == "top-sql":
                                step_status = (sample["collection_status"] if not sample["success"] else
                                               "TRUNCATED" if sample["truncated"] else "COMPLETE")
                                print(f"{sample['collector']} · {step_status}")
                            elif not sample["success"] and (args.scenario == "replication"
                                                           or sample.get("collector") == "reconnect"):
                                print(f"{sample['collector']} · {sample['collection_status']} · "
                                      f"{execution_summary(sample, instance.db_type.value, details)}")
                    if args.scenario == "active-sql":
                        print(render_active_sql_human(output["active_sql"], str(report_path)))
                    elif args.scenario == "memory-grant":
                        print(render_memory_grant_human(output["memory_grant"], str(report_path)))
                    elif args.scenario == "top-sql":
                        print(render_top_sql_human(output["top_sql"], include_timeout=not timeout_printed))
                    elif args.scenario == "replication":
                        from dba.presentation import render_replication_summary

                        print(render_replication_summary(report, report_path=str(report_path),
                                                         verbose=args.verbose))
                    elif args.scenario == "plan" and instance.db_type == DatabaseType.ORACLE:
                        print(render_oracle_plan_human(report, str(report_path)))
                    elif args.scenario in {"slow", "disk-growth"}:
                        if not args.quiet:
                            recovery = next((s for s in cast(Any, report).details.get("samples", ())
                                             if s.get("collector", s.get("source")) == "reconnect"), None)
                            if recovery:
                                print(f"重连或预检失败，后续采集停止。{recovery['error_message']}", flush=True)
                        if scoped_disk and not args.quiet:
                            from dba.reporting.disk_sections import render_disk_console

                            print(render_disk_console(model, verbose=args.verbose))
                        if args.quiet:
                            status = "READY" if output.get("success") else "PARTIAL"
                            print(f"{display_value(status)}  {report_path}", flush=True)
                        else:
                            print(f"\n详细中文报告已写入：{report_path}", flush=True)
                            if scoped_disk:
                                print(f"JSON 证据：{json_path}", flush=True)
                    else:
                        print(render_incident_summary(incident_summary, verbose=args.verbose))
                else:
                    _emit(args, "diagnose", json_output)
                if html_error is not None:
                    return 1
            else:
                _emit(args, args.command, redact(output))
            if not output["success"]:
                return 1
        logger.info(
            "event",
            extra={
                "event": {
                    "module": "cli",
                    "result": "ok",
                    "elapsed_time": perf_counter() - started,
                    "database_id": getattr(args, "database_id", None),
                    **replication_log_fields,
                }
            },
        )
        return 0
    except KeyboardInterrupt:
        interrupted = {
                    "success": False,
                    "error_type": "Interrupted",
                    "error_message": "Operation interrupted.",
                }
        _emit(args, args.command or "help", interrupted)
        return 130
    except (OSError, ValidationError, UnicodeError, ToolkitError) as exc:
        # YAML/OS exceptions may contain supplied content: emit only safe categories.
        detail = (
            str(exc)
            if isinstance(exc, (ValidationError, ToolkitError))
            else "File could not be read"
        )
        failure: dict[str, Any] = {
                    "success": False,
                    "error_type": exc.error_type
                    if isinstance(exc, ToolkitError)
                    else type(exc).__name__,
                    "error_message": detail,
                }
        if isinstance(exc, _InputFileError):
            failure.update(_input_file_payload(exc))
        elif isinstance(exc, ValidationError):
            failure["guidance"] = "检查参数和值；用 --help 查看示例。"
            if detail == "Database ID not found":
                failure["input_path"] = str(args.inventory)
                failure["guidance"] = "运行 dba list，确认所选 Inventory 中的数据库 ID。"
        if isinstance(exc, ToolkitError) and exc.error_category is not None:
            failure["error_category"] = exc.error_category
        if version_profile_for_hint is not None:
            failure["version_profile"] = asdict(version_profile_for_hint)
        if isinstance(exc, ToolkitError) and exc.trigger_reason is not None:
            failure["trigger_reason"] = exc.trigger_reason
        vendor_payload = exc.database_error_payload() if isinstance(exc, ToolkitError) else None
        first_slow_failure = next((sample for sample in slow_samples
                                   if not sample.success and sample.collector_name != LOCK_COLLECTOR), None)
        if first_slow_failure is not None:
            failure["report_error"] = {"error_type": failure["error_type"], "error_message": detail}
            failure.update(_collector_failure_payload(first_slow_failure))
            vendor_payload = first_slow_failure.database_error
            if slow_report is not None:
                failure["report"] = asdict(slow_report)
            else:
                failure["samples"] = [asdict(sample) for sample in slow_samples]
        if vendor_payload is not None:
            failure["error"] = vendor_payload
            failure["database_type"] = vendor_payload.get("database_type")
            if diagnostic_in_progress and vendor_payload.get("timeout"):
                failure["diagnostic_configuration"] = configuration_evidence
                if "version_detection_error" in failure.get("trigger_reason", {}):
                    failure["collector_name"] = "version_detect"
            failure["driver"] = vendor_payload.get("driver")
        if instance_for_hint is not None:
            failure["database_id"] = instance_for_hint.id
            failure["target"] = f"{instance_for_hint.host}:{instance_for_hint.port}"
            failure["alias"] = instance_for_hint.credential_alias
            try:
                selected_driver = database_runtime_status(
                    instance_for_hint.db_type
                ).get("selected_native_driver")
                if selected_driver:
                    failure.setdefault("driver", selected_driver)
                safe_settings = (public_connection_settings(
                    instance_for_hint.db_type,
                    adapter_instance.settings if adapter_instance is not None else
                    _effective_settings(instance_for_hint, getattr(args, "settings", None)),
                ) if instance_for_hint.db_type in {DatabaseType.SQLSERVER, DatabaseType.POSTGRESQL,
                                                   DatabaseType.MYSQL, DatabaseType.ORACLE} else {})
                if vendor_payload is not None and safe_settings:
                    failure["effective_connection"] = {
                        "host": instance_for_hint.host,
                        "port": instance_for_hint.port,
                        "database": instance_for_hint.database or "NOT_SET",
                        "connect_timeout": safe_settings.get("connect_timeout"),
                        "ssl": ("DISABLED" if safe_settings.get("ssl_disabled") is True else
                                "ENABLED" if safe_settings.get("ssl_disabled") is False else "DEFAULT"),
                    }
                    if isinstance(adapter_instance, PostgreSQLAdapter):
                        failure["effective_connection"].update(
                            adapter_instance.ssl_evidence, ssl=adapter_instance.settings.sslmode,
                            sslmode=adapter_instance.settings.sslmode,
                            database=instance_for_hint.database or "postgres")
                if "encrypt" in safe_settings:
                    failure["tls"] = (
                        f"Encrypt={'yes' if safe_settings.get('encrypt') else 'no'}; "
                        f"TrustServerCertificate={'yes' if safe_settings.get('trust_server_certificate') else 'no'}"
                    )
            except (ToolkitError, ValueError):
                pass
            if adapter_instance is not None and instance_for_hint.db_type in _PREFLIGHT_SCOPES:
                failure["account_security"] = admission or _admission(
                    instance_for_hint.db_type, failure["error_type"])
            if isinstance(exc, ToolkitError) and exc.error_type == "PrivilegedAccount":
                failure["account"] = (
                    account_security_credential.username if account_security_credential else None
                )
                failure["privilege_classification"] = {
                    "classification": "PRIVILEGED",
                    "trigger_reason": exc.trigger_reason,
                }
            elif isinstance(exc, ToolkitError) and exc.error_type == "PrivilegeClassificationUnknown":
                failure["privilege_classification"] = {
                    "classification": "UNKNOWN", "trigger_reason": exc.trigger_reason,
                }
            elif isinstance(exc, ToolkitError) and exc.error_type == "UnsafeMonitoringAccount":
                failure["account_security"]["write_capability_detected"] = exc.trigger_reason
        if render_failure_path is not None and not isinstance(exc, FileExistsError):
            if "report" not in failure:
                failure["report"] = asdict(report)
            try:
                _publish_diagnostic_failure(args, _redact_diagnostic_json(failure), render_failure_path)
            except (OSError, ToolkitError):
                print("诊断失败 JSON 报告无法写入。", file=sys.stderr)
        elif diagnostic_in_progress:
            try:
                _publish_diagnostic_failure(args, _redact_diagnostic_json(failure), None)
            except (OSError, ToolkitError):
                print("诊断失败报告无法写入。", file=sys.stderr)
        _emit(args, args.command or "help", _redact_diagnostic_json(failure))
        logger.error(
            "event",
            extra={
                "event": {
                    "module": "cli",
                    "result": "failed",
                    "elapsed_time": perf_counter() - started,
                    "error_type": failure["error_type"],
                    "database_id": instance_for_hint.id if instance_for_hint else None,
                    "target": (f"{instance_for_hint.host}:{instance_for_hint.port}"
                               if instance_for_hint else None),
                    **database_error_log_fields(vendor_payload),
                }
            },
        )
        return 1
