"""Shared, database-neutral presentation of CLI domain results."""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from dba.blocking import shared_impact
from dba.core import DiagnosticReport
from dba.incident import IncidentSummary, manual_action_decisions
from dba.logging import redact
from dba.postgresql_blocking import verified_lock_wait
from dba.reporting.normalizers import (
    blocking_counts_summary,
    display_database_type,
    display_error_message,
    display_error_title,
    display_label,
    display_message,
    display_value,
    execution_status,
    execution_summary,
    oracle_capacity_fields,
    oracle_lock_resolution_summary,
    oracle_pdb_fields,
    oracle_pdb_summary,
    oracle_session_label,
    postgresql_client_source,
)
from dba.sql_text_evidence import plan_reference_skip_reason, sql_text_evidence_label
from dba.sqlserver_locks import root_lock_fields
from dba.top_sql_report import top_sql_error_fields


class OutputMode(StrEnum):
    HUMAN = "human"
    JSON = "json"


@dataclass(frozen=True)
class CheckResult:
    database: dict[str, Any]
    runtime: dict[str, Any]
    credential: dict[str, Any]
    connection: dict[str, Any]
    status: str
    warnings: tuple[str, ...] = ()
    account_security: dict[str, Any] | None = None
    version_profile: dict[str, Any] | None = None


@dataclass(frozen=True)
class StatusResult:
    database: dict[str, Any]
    version: str | None
    connection: str
    active_sessions: int | None
    active_requests: int | None
    long_running: int | None
    database_states: dict[str, int]
    status: str
    warnings: tuple[str, ...] = ()


def render_json(value: Any, *, allow_nan: bool = True) -> str:
    payload = asdict(value) if hasattr(value, "__dataclass_fields__") else value
    safe_payload = redact(payload)
    return json.dumps(_localize_json_messages(safe_payload), ensure_ascii=False, indent=2, default=str,
                      allow_nan=allow_nan)


def write_json_report(path: Path, value: Any, *, overwrite: bool = True) -> None:
    """Publish a validated, BOM-free UTF-8 report without passing through stdout."""
    text = render_json(value, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=path.parent, prefix=".report-", suffix=".tmp",
                                         delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(text)
        with temporary.open(encoding="utf-8") as staged:
            json.load(staged)
        if overwrite:
            os.replace(temporary, path)
        elif os.name == "nt":
            temporary.rename(path)
        else:
            os.link(temporary, path)
        with path.open(encoding="utf-8") as published:
            json.load(published)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _localize_json_messages(value: Any, *, vendor_evidence: bool = False) -> Any:
    """Translate exact fixed prose fields while preserving enums and vendor evidence."""
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in value.items():
            is_vendor = vendor_evidence or key in {"error", "database_error", "vendor_error"}
            if (not is_vendor and key in {"error_message", "message", "reason", "hint", "guidance",
                                          "recommendation", "action", "impact", "interpretation"}
                    and isinstance(item, str)):
                result[key] = display_message(item)
            else:
                result[key] = _localize_json_messages(item, vendor_evidence=is_vendor)
        return result
    if isinstance(value, list):
        return [_localize_json_messages(item, vendor_evidence=vendor_evidence) for item in value]
    if isinstance(value, tuple):
        return tuple(_localize_json_messages(item, vendor_evidence=vendor_evidence) for item in value)
    return value


def _line(label: str, value: Any) -> str:
    safe = redact(value)
    shown = (display_database_type(str(safe))
             if label.casefold() in {"type", "database type", "database engine"} and safe is not None
             else display_value(safe))
    if isinstance(shown, str):
        shown = display_message(shown)
    return f"  {display_label(label):<24}{shown if shown not in (None, '') else '未知'}"


def _first(row: dict[str, Any], *names: str) -> Any:
    return next((row[name] for name in names if row.get(name) is not None), None)


def _render_human(command: str, value: Any) -> str:
    """Render common results without coupling domain modules to the terminal."""
    data = asdict(value) if hasattr(value, "__dataclass_fields__") else value
    if isinstance(data, dict) and data.get("error_type"):
        return _render_error(data)
    if command == "top-sql":
        return render_top_sql_human(data)
    if command == "check":
        database = data.get("database", {})
        connection = data.get("connection", {})
        effective = data.get("effective_connection", {})
        if not isinstance(database, dict):
            database = {}
        if not isinstance(connection, dict):
            connection = {}
        if not isinstance(effective, dict):
            effective = {}
        version_profile = data.get("version_profile") or {}
        if not isinstance(version_profile, dict):
            version_profile = {}
        database_id = database.get("id", data.get("database_id"))
        database_type = database.get("db_type", data.get("db_type"))
        target = connection.get("target")
        if target is None and effective.get("host") is not None:
            port = effective.get("port")
            target = f"{effective['host']}:{port}" if port is not None else effective["host"]
        database_name = effective.get("database", connection.get("database"))
        lines = ["DBA Toolkit Check", "-" * 42, "", "Database",
                 _line("ID", database_id), _line("Type", database_type),
                 _line("Target", target), _line("Database", database_name), "", "Runtime",
                 _line("Python", data["runtime"].get("python")),
                 _line("Status", data["runtime"].get("status")),
                 _line("Driver", data["runtime"].get("driver")),
                 _line("Driver Version", data["runtime"].get("driver_version"))]
        credential = data.get("credential")
        if isinstance(credential, dict):
            lines.extend(["", "Credential", _line("Alias", credential.get("alias")),
                          _line("Backend", credential.get("backend")),
                          _line("Status", credential.get("status"))])
        lines.extend(["", "Connection", _line("Status", connection.get("status")),
                      _line("TLS", connection.get("tls", effective.get("encrypt"))),
                      "", "Account Security",
                 _line("Classification", (data.get("account_security") or {}).get("classification")),
                 "", "Version",
                 _line("Declared Family", version_profile.get("declared_version_family")
                       or "AUTO_DETECTED"),
                 _line("Detected Version", version_profile.get("detected_version")),
                 _line("Detected Family", version_profile.get("detected_version_family")),
                 _line("Version Status", version_profile.get("version_status"))])
        lines.extend(["", "Overall", _line("Status", data["status"])])
        if data.get("warnings"):
            lines.extend(["", "Warnings"])
            lines.extend(f"  {i}. {warning}" for i, warning in enumerate(data["warnings"], 1))
        detection_error = version_profile.get("version_detection_error")
        if detection_error:
            lines.extend(["", "Version Detection", _line("Error", detection_error.get("error_type")),
                          _line("Detail", detection_error.get("message"))])
        return "\n".join(lines)
    if command == "status":
        database = data["database"]
        lines = ["Database Status", "-" * 42, "", "Database",
                 _line("ID", database.get("id")), _line("Type", database.get("db_type")),
                 _line("Version", data.get("version")),
                 _line("Target", database.get("target")), "", "Connection",
                 _line("Status", data["connection"]), "", "Sessions",
                 _line("Active Sessions", data.get("active_sessions")),
                 _line("Active Requests", data.get("active_requests")),
                 _line("Long Running", data.get("long_running")), "", "Database States"]
        lines.extend(_line(state, count) for state, count in data["database_states"].items())
        lines.extend(["", "Current Health",
                      _line("Status", data["status"]),
                      ("  No obvious active issue detected." if data["status"] == "READY" else
                       "  Some snapshot data is incomplete; review warnings below.")])
        lines.extend(["", "Suggested Next Step", "  Business reports slow:",
                      f"    dba diagnose {database.get('id')} slow", "",
                      "  Disk/log growth:", f"    dba diagnose {database.get('id')} disk-growth"])
        if data.get("warnings"):
            lines.extend(["", "Warnings", *[f"  - {item}" for item in data["warnings"]]])
        return "\n".join(lines)
    if command == "doctor":
        lines = ["DBA Toolkit Doctor", "-" * 42, "", "Core Runtime",
                 _line("Python", data.get("python", {}).get("status")),
                 _line("Toolkit", data.get("toolkit")),
                 _line("Credential", data.get("credential_store", {}).get("status")),
                 "", "Database Runtimes"]
        credential = data.get("credential_store", {})
        session = credential.get("session", credential.get("credential_session", {}))
        if session:
            lines.extend(["", "Credential Session",
                          _line("Status", session.get("status", "UNKNOWN"))])
        providers = credential.get("providers", {})
        if providers:
            lines.extend(["", "Credential Security"])
            for name, provider in providers.items():
                lines.append(f"  {name:<28} {provider.get('status', 'UNKNOWN')}")
                if name == "Encrypted Local Store":
                    for key, label in (("cipher", "Encryption"), ("kdf", "KDF"),
                                       ("format", "Format"), ("permission_check", "Permission Check")):
                        if key in provider:
                            lines.append(_line(label, provider[key]))
            crypto_packages = credential.get("crypto_packages", {})
            if crypto_packages:
                lines.extend(["", "Credential Crypto Dependencies"])
                for name, package in crypto_packages.items():
                    lines.append(_line(package.get("package", name),
                                       f"{package.get('status')} {package.get('version') or ''}".strip()))
            lines.append(_line("Selected Provider", credential.get("backend")))
        for name, component in data.get("components", {}).items():
            status = component.get("status", "UNKNOWN")
            lines.append(_line(name, status))
            if component.get("selected_native_driver"):
                lines.append(_line("Driver", component["selected_native_driver"]))
        lines.extend(["", "Overall", _line("Status", data.get("overall"))])
        return "\n".join(lines)
    if command == "runtime-info":
        lines = ["DBA Toolkit Runtime", "-" * 42,
                 _line("Toolkit", data.get("toolkit_version")),
                 _line("Python", data.get("python", {}).get("version")),
                 _line("Executable", data.get("python", {}).get("executable")),
                 _line("Platform", data.get("platform", {}).get("platform"))]
        for name, component in data.get("drivers", {}).items():
            lines.append(_line(name, f"{component.get('status')} {component.get('version') or ''}".strip()))
        for name, component in data.get("credential_crypto_packages", {}).items():
            lines.append(_line(name, f"{component.get('status')} {component.get('version') or ''}".strip()))
        store_package = data.get("credential_store_package", {})
        lines.append(_line("keyring", f"{store_package.get('status')} {store_package.get('version') or ''}".strip()))
        selected = data.get("sqlserver_odbc", {}).get("selected")
        lines.append(_line("SQL Server ODBC", selected or "MISSING"))
        if data.get("oracle_mode"):
            lines.append(_line("Oracle Mode", data["oracle_mode"]))
        if data.get("credential_session"):
            lines.append(_line("Credential Session",
                               data["credential_session"].get("transport", "Supported")))
        return "\n".join(lines)
    if command == "driver-info":
        return "Driver Information\n" + "-" * 42 + "\n" + "\n".join(
            _line(str(key), value) for key, value in data.items()
        )
    if command == "driver":
        if isinstance(data.get("checks"), list):
            lines = ["Database Drivers", "-" * 42]
            for item in data["checks"]:
                lines.append(f"{item.get('database')}: {item.get('status')}  "
                             f"{item.get('driver_name')} {item.get('driver_version') or ''}".rstrip())
                if item.get("selected_native_driver"):
                    lines.append(f"  Native: {item['selected_native_driver']}")
                elif item.get("database") == "sqlserver":
                    lines.append("  Native: Microsoft ODBC Driver 18/17 required separately")
                if item.get("supported_database_versions"):
                    lines.append("  Driver database range: "
                                 + ", ".join(item["supported_database_versions"]))
                lines.append("  Toolkit server profile: not checked without a database connection")
            return "\n".join(lines)
        if isinstance(data.get("drivers"), list):
            lines = ["Managed Driver Versions", "-" * 42]
            for item in data["drivers"]:
                active = item.get("active") or {}
                backup = item.get("backup") or {}
                lines.append(f"{item.get('database')}: active {active.get('driver_version') or 'none'}; "
                             f"backup {backup.get('driver_version') or 'none'}")
            return "\n".join(lines)
        return "Driver Package\n" + "-" * 42 + "\n" + "\n".join(
            _line(str(key).replace("_", " ").title(), value) for key, value in data.items()
            if key != "network_accessed"
        )
    if command == "incident-summary" and isinstance(data, dict):
        return render_incident_summary(data)
    if command == "list":
        lines = ["Databases", "-" * 64, "ID                   TYPE          ENVIRONMENT   NAME"]
        lines.extend(f"{row.get('id', ''):<21}{row.get('db_type', ''):<14}"
                     f"{row.get('environment', ''):<14}{row.get('name', '')}"
                     for row in data.get("databases", []))
        if not data.get("databases"):
            lines.append("No databases matched.")
        return "\n".join(lines)
    if command == "show":
        return "Inventory Entry\n" + "-" * 42 + "\n" + "\n".join(
            _line(key.replace("_", " ").title(), value)
            for key, value in data.items() if key not in {"connection"}
        ) + "\n\nEffective Connection\n" + "\n".join(
            _line(key.replace("_", " ").title(), value)
            for key, value in data.get("effective_connection", {}).items()
        )
    if command.startswith("credentials"):
        if command in {"credentials status", "credentials unlock", "credentials lock"}:
            session = data.get("session", {}) if isinstance(data.get("session"), dict) else {}
            status = data.get("status", "LOCKED")
            lines = ["Credential Session", "-" * 42, f"Status\n  {status}"]
            for key, label in (("backend", "Backend"), ("created_at", "Created"),
                               ("expires_at", "Expires"), ("expires_in", "Expires In"),
                               ("agent_pid", "Agent PID"), ("scope", "Scope"),
                               ("ttl_seconds", "TTL Seconds"),
                               ("secrets_persisted", "Secrets Persisted")):
                value = data.get(key, session.get(key))
                if value is not None:
                    if key == "expires_in":
                        value = f"{int(value) // 60}m {int(value) % 60}s"
                    lines.extend(["", label, f"  {value}"])
            if command == "credentials lock":
                lines.extend(["", "Already locked." if status == "ALREADY_LOCKED" else
                              "In-memory credentials cleared."])
            return "\n".join(lines)
        if command == "credentials test":
            return "Credential Store Test\n" + "-" * 42 + "\n" + "\n".join(
                _line(label, value) for label, value in
                (("Alias", data.get("alias")), ("Backend", data.get("backend")),
                 ("Status", "READY" if data.get("status") == "READY" else "FAILED"))
            )
        if "credentials" in data:
            return ("Alias".ljust(32) + "Username".ljust(24) + "Backend\n" + "-" * 76 + "\n" +
                    "\n".join(f"{item['alias']:<32}{item.get('username', ''):<24}{item['backend']}"
                              for item in data["credentials"]))
        if command == "credentials backend":
            providers = data.get("providers", {})
            lines = ["Credential Backends", "-" * 42]
            for name, provider in providers.items():
                lines.extend([name, f"  Status  {provider.get('status', 'UNKNOWN')}"])
                for key in ("path", "cipher", "kdf", "format", "permission_check",
                            "dependency_status", "required_packages"):
                    if key in provider:
                        label = {"path": "Path", "cipher": "Encryption", "kdf": "KDF",
                                 "format": "Format", "permission_check": "Permission Check"}.get(key, "")
                        if key == "dependency_status":
                            label = "Dependencies"
                        elif key == "required_packages":
                            label = "Packages"
                        value = ", ".join(provider[key]) if key == "required_packages" else provider[key]
                        lines.append(f"  {label:<16} {value}")
                lines.append("")
            lines.extend([f"Selected Provider  {data.get('backend')}",
                          f"Overall            {data.get('status')}"])
            session = data.get("credential_session", {})
            if isinstance(session, dict):
                lines.extend(["", "Credential Session",
                              f"  {session.get('status', 'LOCKED')}"])
                detail = session.get("session", {})
                if isinstance(detail, dict) and "expires_in" in detail:
                    seconds = int(detail["expires_in"])
                    lines.append(f"  Remaining {seconds // 60}m {seconds % 60}s")
            return "\n".join(lines)
        return "Credential\n" + "-" * 42 + "\n" + "\n".join(
            _line(key.title(), value) for key, value in data.items()
            if key not in {"stored", "updated", "deleted", "readable", "password", "providers",
                           "package", "crypto_packages", "fallback", "stored_aliases"}
        )
    if command == "test-connection":
        connection = data.get("connection", {})
        tls = []
        for key in ("encrypt", "trust_server_certificate"):
            if key in connection:
                value = "yes" if connection[key] is True else "no" if connection[key] is False else connection[key]
                tls.append(f"{key.replace('_', '').title()}={value}")
        lines = ["Connection Successful" if data.get("success") else "Connection Failed",
                 "-" * 42, _line("Database", data.get("database_id")),
                 _line("Version", data.get("version")), _line("Target", connection.get("host")),
                 _line("Port", connection.get("port")), _line("Database", connection.get("database")),
                 _line("Driver", connection.get("driver"))]
        if tls:
            lines.extend(["TLS", "  " + "\n  ".join(tls)])
        cred = data.get("credential", {})
        if cred:
            lines.extend(["", "Credential", _line("Alias", cred.get("alias")),
                          _line("Backend", cred.get("backend"))])
        return "\n".join(lines)
    return _render_error(data) if isinstance(data, dict) and data.get("error_type") else _render_generic(command, data)


def render_human(command: str, value: Any) -> str:
    """Render common CLI results with Chinese interface labels and headings."""
    text = _localize_console_text(_render_human(command, value))
    if isinstance(value, dict) and (summary := (value.get("account_security") or {}).get("summary")):
        text += f"\n账号预检：{summary}"
    return text


def _localize_console_text(value: str) -> str:
    """Translate only known UI text/labels; retain SQL, identifiers, and vendor evidence."""
    localized: list[str] = []
    for line in value.splitlines():
        leading = line[:len(line) - len(line.lstrip())]
        body = line[len(leading):]
        exact = display_message(body)
        if exact != body:
            localized.append(leading + exact)
            continue
        delimiter = next((item for item in (": ", "：") if item in body), None)
        if delimiter is not None:
            label, separator, content = body.partition(delimiter)
            shown_label = display_label(label)
            shown_value = display_message(str(display_value(content)))
            localized.append(f"{leading}{shown_label}{separator}{shown_value}")
            continue
        aligned = re.match(r"^(?P<label>[^\s].*?)(?P<separator>\s{2,})(?P<content>\S.*)$", body)
        if aligned is not None:
            label = aligned.group("label").strip()
            content = aligned.group("content").strip()
            shown_label = display_label(label)
            shown_value = display_message(str(display_value(content)))
            if shown_label != label or shown_value != content:
                localized.append(f"{leading}{shown_label}{aligned.group('separator')}{shown_value}")
                continue
        localized.append(leading + display_label(body))
    return "\n".join(localized)


def render_incident_summary(value: IncidentSummary | dict[str, Any], verbose: bool = False) -> str:
    """Render the compact DBA response view; full evidence remains in reports."""
    data = asdict(value) if isinstance(value, IncidentSummary) else value
    snapshot = data.get("snapshot_time")
    if isinstance(snapshot, str):
        try:
            snapshot = datetime.fromisoformat(snapshot).astimezone().isoformat(
                sep=" ", timespec="seconds"
            )
        except ValueError:
            pass
    lines = ["Incident Summary", "-" * 42, "", "Snapshot",
             _line("Time", snapshot),
             _line("Data Completeness", data.get("data_completeness"))]
    if data.get("required_evidence_status") != "NOT_APPLICABLE":
        lines.extend([_line("Required Evidence", data.get("required_evidence_status")),
                      _line("Optional Evidence", data.get("optional_evidence_status"))])
        if data.get("unavailable_optional_evidence"):
            lines.append(_line("Unavailable Optional Evidence",
                               ", ".join(data["unavailable_optional_evidence"])))
    if data.get("missing_evidence"):
        lines.append(_line("Missing Evidence", ", ".join(data["missing_evidence"])))
    lines.extend(["", "Overall", _line("Status", data.get("status")),
                  _line("Severity", data.get("severity")),
                  _line("Primary Problem", data.get("primary_problem")),
                  _line("Observed Now", data.get("observed_now"))])
    if data.get("blocking_evidence_completeness") not in (None, "NOT_APPLICABLE"):
        lines.append(_line("Blocking Evidence Completeness", data["blocking_evidence_completeness"]))
    if isinstance(counts := data.get("blocking_counts"), dict):
        lines.append(blocking_counts_summary(counts))
    elif (data.get("blocking_evidence_completeness") in {"FAILED", "PARTIAL", "UNKNOWN"}
          and "blocked_requests" not in data.get("impact", {})):
        lines.append("阻塞会话总数：未知")
    if data.get("impact"):
        lines.extend(["", "Impact"])
        lines.extend(_line(label.replace("_", " ").title(), count)
                     for label, count in data["impact"].items())
    if data.get("timing"):
        lines.extend(["", "Timing"])
        lines.extend(_line(label.replace("_", " ").title(), value)
                     for label, value in data["timing"].items())
    if data.get("wait"):
        lines.extend(["", "Wait", _line("Category", data["wait"].get("category")),
                      _line("Event", data["wait"].get("event"))])
    root = data.get("root_cause_candidate")
    if root:
        lines.extend(["", "Root Cause Candidate",
                      _line("Session", root.get("session")),
                      _line("Reason", root.get("reason")),
                      _line("Status", root.get("status")),
                      _line("Blocked Sessions", root.get("blocked_sessions")),
                      _line("Open Transaction", root.get("open_transaction"))])
        if root.get("transaction_age_seconds") is not None:
            duration = root["transaction_age_seconds"]
            hours, remainder = divmod(duration, 3600)
            minutes, seconds = divmod(remainder, 60)
            lines.append(_line("Transaction Age", f"{hours:02d}:{minutes:02d}:{seconds:02d}"))
    if data.get("source"):
        lines.append("\nSource")
        lines.extend(_line(label.replace("_", " ").title(), val)
                     for label, val in data["source"].items())
    if data.get("immediate_action"):
        action = data["immediate_action"]
        lines.extend(["", "Immediate Action", _line("Priority", action.get("priority")),
                      _line("Action", action.get("action")),
                      _line("DBA Approval Required", "YES" if action.get("approval_required") else "NO")])
    actions = data.get("recovery_actions", [])
    lines.extend(["", "Recovery Action"])
    if actions:
        for action in actions:
            lines.extend([_line("Action", action.get("action_type")),
                          _line("Target Session", action.get("target_session")),
                          _line("Reason", action.get("reason")),
                          "  Reference Command", f"    {action.get('reference_command')}",
                          _line("Toolkit Executed", "NO"),
                          _line("DBA Approval Required", "YES")])
        risk = data.get("termination_risk") or {}
        lines.extend(["", "Termination Risk",
                      _line("Open Transaction", risk.get("open_transaction")),
                      _line("Rollback Risk", risk.get("rollback_risk")),
                      _line("Rollback Duration", risk.get("rollback_duration")),
                      "", "Safety", "  Toolkit did NOT execute this command.",
                      "  DBA approval is required."])
    else:
        if data.get("required_evidence_status") != "NOT_APPLICABLE":
            lines.append("  No automatic or destructive remediation generated.")
        else:
            lines.append("  No session termination command generated.")
        if data.get("required_evidence_status") == "INCOMPLETE":
            lines.append("  Reason: required evidence is incomplete.")
        elif data.get("required_evidence_status") == "NOT_APPLICABLE" \
                and data.get("data_completeness") != "COMPLETE":
            lines.append("  Reason: evidence incomplete.")
        elif data.get("primary_problem") == "LONG_RUNNING_SQL":
            lines.extend(["  No session termination recommended from current evidence.",
                          "  Review SQL and execution-plan evidence in the detailed report."])
        else:
            lines.append("  No confirmed blocking root eligible for a reference command.")
    if verbose:
        lines.extend(["", "Secondary Signals"])
        lines.extend(_line(label.replace("_", " ").title(), count)
                     for label, count in data.get("secondary_signals", {}).items())
        if data.get("collector_summary"):
            lines.extend(["", "Collector Summary"])
            for item in data["collector_summary"]:
                lines.append(f"  {item.get('collector')}: success={item.get('success')}, "
                             f"truncated={item.get('truncated')}, rows={item.get('row_count')}")
    lines.extend(["", "Detailed Report", f"  {data.get('report_path') or 'Unavailable'}"])
    return _localize_console_text("\n".join(lines))


def render_oracle_plan_human(report: Any, report_path: str) -> str:
    """Render bounded Oracle cached-plan evidence for an interactive terminal."""
    details = getattr(report, "details", {})
    request = details.get("request", {}) if isinstance(details, dict) else {}
    if not isinstance(request, dict):
        request = {}
    lines = ["Oracle Cached Execution Plan", "=" * 72,
             f"Database: {report.instance.id}",
             f"Version: {_line_value(details.get('version'))}",
             f"Source: {_line_value(details.get('source'))}",
             f"Status: {_line_value(details.get('plan_status'))}",
             (f"Identity: SQL_ID={_line_value(request.get('sql_id'))} "
              f"CHILD_NUMBER={_line_value(request.get('child_number'))} "
              f"INST_ID={_line_value(request.get('inst_id'))} "
              f"CON_ID={_line_value(request.get('con_id'))} "
              f"PLAN_HASH_VALUE={_line_value(request.get('current_plan_hash_value'))}"),
             f"Identity validation: {_line_value(details.get('identity_validation'))}",
             f"Completeness: {_line_value(details.get('completeness'))}",
             f"Limitations: {_line_value(details.get('limitations'))}"]
    if details.get("note"):
        lines.extend(("", f"Note: {redact(details['note'])}"))
    nodes = details.get("top_operators", [])
    if isinstance(nodes, list) and nodes:
        lines.extend(("", "Plan Tree (optimizer estimates; no actual row-source statistics):"))
        lines.append(f"{'ID':>4} {'PARENT':>6} {'CARDINALITY':>13} {'COST':>10} OPERATION")
        for node in nodes[:500]:
            if not isinstance(node, dict):
                continue
            object_name = ".".join(str(node[key]) for key in ("object_owner", "object_name")
                                   if node.get(key) is not None)
            operation = " ".join(str(value) for value in (node.get("operation"), node.get("options"),
                                                              object_name) if value)
            depth = node.get("depth", 0)
            indent = " " * min(depth * 2, 40) if type(depth) is int else ""
            lines.append(f"{node.get('id'):>4} {_line_value(node.get('parent_id')):>6} "
                         f"{_line_value(node.get('estimated_rows')):>13} "
                         f"{_line_value(node.get('estimated_cost')):>10} {indent}{redact(operation)}")
    else:
        lines.extend(("", "No complete cached plan tree is available."))
    lines.extend(("", f"HTML report: {report_path}",
                  "Plan is read from the current shared pool; cursor load generation is not captured.",
                  "Adaptive plan candidate/final branches are not classified."))
    return _localize_console_text("\n".join(lines))


def _line_value(value: Any) -> str:
    safe = redact(value)
    return "—" if safe in (None, "") else str(safe)


def render_top_sql_human(data: Any, *, include_timeout: bool = True) -> str:
    """Render only ranked native identities and contract status, never SQL text."""
    if hasattr(data, "to_dict"):
        data = data.to_dict()
    if not isinstance(data, dict):
        return "Top SQL\n" + "-" * 42 + "\n  Status                 UNKNOWN"
    lines = ["Top SQL", "-" * 42]
    for label, key in (("Database", "database_engine"), ("Version", "database_version"),
                       ("Profile", "profile_id"), ("Collection", "collection_status"),
                       ("Completeness", "completeness"),
                       ("Visibility", "data_visibility"), ("Metric", "metric_name"),
                       ("Unit", "metric_unit"), ("Semantics", "metric_semantics"),
                       ("Item Scope", "metric_scope"), ("Collection Scope", "collection_scope"),
                       ("Direction", "ranking_direction"),
                       ("Evidence Source", "evidence_source"), ("Collected At", "collection_timestamp")):
        display_value = data.get(key)
        if isinstance(display_value, str):
            display_value = display_value[:256]
        lines.append(_line(label, display_value))
    lines.extend(_line(label, value) for label, value in top_sql_error_fields(data, include_timeout=include_timeout))
    items: list[Any] = data.get("items", [])
    if not isinstance(items, list):
        items = []
    ranked = [item for item in items if isinstance(item, dict) and item.get("rank") is not None]
    lines.extend(["", "Ranked SQL", "  Rank  Native identity                                      Metric"])
    for item in ranked[:10]:
        identity = item.get("sql_identity") or {}
        fields = identity.get("fields", {}) if isinstance(identity, dict) else {}
        allowed = {"sql_handle", "plan_handle", "query_hash", "query_plan_hash", "statement_start_offset",
                   "statement_end_offset", "database_id", "queryid", "dbid", "userid", "pid",
                   "backend_start", "digest", "schema_name", "processlist_id", "thread_id", "sql_id",
                   "child_number", "inst_id", "plan_hash_value", "plan_generation_num", "toplevel"}
        identity_text = ", ".join(f"{key}={redact(value)}" for key, value in fields.items() if key in allowed)
        safe = (redact(identity_text) or "identity unavailable")[:240]
        metric_value = redact(item.get("metric_value"))
        lines.append(f"  {item['rank']:<5} {safe:<50} {metric_value if metric_value is not None else '—'}")
    if len(ranked) > 10:
        lines.append(f"  Showing 10 of {len(ranked)} ranked rows; {len(ranked) - 10} omitted. JSON contains the full requested Top N.")
    if data.get("collection_status") == "COLLECTED" and not items:
        lines.append("  Collection succeeded; no matching rows. No ranking is available.")
    elif not ranked:
        lines.append("  No ranked observations; unavailable values are not treated as zero.")
    limitations = data.get("limitations")
    if not isinstance(limitations, (list, tuple)):
        limitations = []
    if limitations:
        lines.extend(["", "Limitations", "  " + ", ".join(str(redact(item)) for item in limitations)])
    source_metadata = data.get("source_metadata")
    if isinstance(source_metadata, dict) and source_metadata:
        allowed_metadata = {"stats_reset", "dealloc", "extension_version", "compute_query_id", "tracking_mode",
                            "planning_time_included", "identity_unavailable_rows", "queryid_stability"}
        summary = ", ".join(f"{key}={redact(value)}" for key, value in source_metadata.items()
                             if key in allowed_metadata)
        if summary:
            lines.extend(["", "Source Metadata", "  " + summary[:512]])
    return _localize_console_text("\n".join(lines))


def render_oracle_session_resources(details: dict[str, Any]) -> str:
    capacity = details["session_capacity"]
    fields = oracle_capacity_fields(capacity)
    lines: list[str] = []
    if "pdb_overview" in capacity:
        lines.extend(f"{label}：{value}（{scope}）" for label, value, scope in oracle_pdb_fields(capacity))
        lines.append("容量详情" + (f" · {summary}" if (summary := oracle_pdb_summary(capacity)) else ""))
        fields = tuple(item for item in fields if item[0] != "已观测用户会话数")
    lines.extend(f"{label}：{value}（{scope}）" for label, value, scope in fields)
    for sample in details.get("samples", []):
        if sample.get("collector") not in {"session_capacity", "session_metrics", "pdb_session_limit"} or sample.get("success"):
            continue
        error = sample.get("database_error") or {}
        status = {"PERMISSION_DENIED": "功能受限", "TIMEOUT": "采集超时", "CANCELLED_CONFIRMED": "查询已取消"}.get(
            str(error.get("error_category")), "采集失败")
        if error.get("classification") == "MONITORING_OBJECT_UNAVAILABLE":
            status = "监控视图不可见"
        message = redact(error.get("message") or sample.get("error_message") or sample.get("error_type") or "")
        code = str(error.get("vendor_code") or "")
        label = {"session_capacity": "会话容量", "session_metrics": "会话资源",
                 "pdb_session_limit": "PDB 上限"}[sample["collector"]]
        if execution := execution_status(sample):
            lines.append(f"{label}：{execution} · {execution_summary(sample, 'oracle', details)}")
            continue
        if code and code not in message:
            message = f"{code} · {message}"
        lines.append(f"{label}：{status} · {message}".rstrip(" ·"))
        for key, field in (("sqlstate", "SQLSTATE"), ("detail", "详情"), ("hint", "提示"),
                           ("context", "上下文"), ("guidance", "核查")):
            if error.get(key):
                lines.append(f"  {field} {redact(error[key])}")
        timeout = error.get("timeout")
        if isinstance(timeout, dict):
            lines.append("  " + " · ".join(
                f"{field} {redact(timeout[key])}" for key, field in (
                    ("script_path", "SQL"), ("execution_phase", "阶段"), ("elapsed_ms", "耗时 ms"),
                    ("timeout_seconds", "上限 s"), ("effective_timeout_seconds", "有效超时 s"),
                    ("cancellation_status", "取消状态"), ("connection_status", "连接状态"),
                    ("mechanism", "取消机制"), ("cancellation_reason", "取消原因"),
                ) if timeout.get(key) is not None
            ))
    for lock in details.get("oracle_lock_resources", ()):
        wait = lock.get("current_wait_us")
        duration = f"{wait / 1000:,.3f} ms" if type(wait) is int else "未核验"
        lines.append(f"锁等待 {lock['inst_id']}:{lock['blocked_sid']} → {lock['blocker_sid']} · {duration}")
    if resolution := oracle_lock_resolution_summary(details.get("oracle_lock_resources", [])):
        lines.append(f"表名解析：{resolution}")
    resolved = dict.fromkeys(
        (row["object_id"], row["object_schema"], row["object_name"])
        for row in details.get("oracle_lock_resources", ())
        if row.get("object_name") and row.get("object_schema") and row.get("object_id") is not None)
    for oid, owner, table in resolved:
        lines.append(f"字典对象 {owner}.{table} · 对象 ID {oid}")
    candidates = dict.fromkeys(
        (row["object_id"], row["candidate_schema"], row["candidate_table"])
        for row in details.get("oracle_lock_resources", ()) if row.get("candidate_table"))
    for oid, owner, table in candidates:
        lines.append(f"等待 SQL 候选（未核验） {owner}.{table} · 对象 ID {oid}")
    for row in details.get("active_requests", ()):
        if "session_cpu_ms" not in row:
            continue
        counters = " · ".join(
            f"{label} {row[key]:,} {unit}" if row[key] is not None else f"{label} NULL"
            for key, label, unit in (("session_cpu_ms", "会话累计 CPU", "ms"),
                                     ("session_pga_bytes", "会话 PGA", "B"),
                                     ("session_physical_reads", "会话累计物理读", "块"),
                                     ("session_logical_reads", "会话累计逻辑读", "块")))
        lines.append(f"会话 {row['inst_id']}:{row['sid']}:{row['serial_number']} · {counters}")
    return "\n".join(lines)


def render_emergency_triage(report: DiagnosticReport, candidates: tuple[dict[str, Any], ...] = (),
                           *, capture_started_at: str, slow_threshold: int = 10) -> str:
    """Render the bounded Chinese first-pass response from current evidence."""
    details = getattr(report, "details", {})
    shared_counts = shared_impact(details)
    shared = details.get("shared_blocking_graph")
    title = "数据库性能应急诊断" if report.scenario == "slow" else "数据库空间应急诊断"
    candidate_labels = {
        "ROOT_BLOCKER": "根阻塞", "IDLE_OPEN_TRANSACTION": "未结束事务",
        "BLOCKED_VICTIM": "被阻塞会话", "LONG_RUNNING_SQL": "长运行 SQL",
        "WAITING_SQL": "需关注的请求等待",
        "ACTIVE_WAIT": "主动等待语句", "INTERMEDIATE_BLOCKER": "中间阻塞者",
    }
    finding_labels = {
        "SQLSERVER_DATAFILE_NEAR_LIMIT": "SQL Server 数据文件接近容量上限",
        "SQLSERVER_TEMPDB_HIGH_USAGE": "SQL Server TempDB 使用率较高",
        "SQLSERVER_LOG_HIGH_USAGE": "SQL Server 事务日志使用率较高",
        "SQLSERVER_LOG_REUSE_BLOCKED": "SQL Server 事务日志复用受阻",
        "SQLSERVER_OLD_ACTIVE_TRANSACTION": "SQL Server 存在长期活动事务",
        "PG_WAL_RETENTION_SLOT": "PostgreSQL 复制槽保留 WAL",
        "PG_ARCHIVE_FAILURE": "PostgreSQL WAL 归档失败线索",
        "PG_LONG_TRANSACTION": "PostgreSQL 存在长期事务",
        "BINLOG_TOTAL_SIZE_HIGH": "MySQL Binlog 总量较大",
        "REPLICA_RELAY_LOG_RISK": "MySQL 复制中继日志风险",
        "MYSQL_RELAY_LOG_PURGE_DISABLED": "MySQL Relay Log 自动清理关闭",
        "LONG_TRANSACTION": "MySQL 存在长期事务",
        "ORACLE_UNDO_HIGH_USAGE": "Oracle Undo 使用率较高",
        "ORACLE_TEMP_HIGH_USAGE": "Oracle 临时空间使用率较高",
        "ORACLE_TABLESPACE_HIGH_USAGE": "Oracle 表空间使用率较高",
        "ORACLE_FRA_HIGH_USAGE": "Oracle FRA 使用率较高",
        "ORACLE_FLASHBACK_HIGH_USAGE": "Oracle Flashback 日志使用率较高",
        "ORACLE_ARCHIVE_DEST_FAILURE": "Oracle 归档目标异常",
        "ORACLE_ARCHIVE_ACCUMULATION": "Oracle 归档量较大",
    }
    version_label = (f"Oracle Profile 路由版本：{details.get('version', 'UNKNOWN')}"
                     "（来源 V$INSTANCE.VERSION；产品发行名称未独立核实）"
                     if report.instance.db_type.value == "oracle" else
                     f"数据库版本：{details.get('version', 'UNKNOWN')}")
    lines = [title, "=" * 52, f"实例：{report.instance.id}",
             version_label, f"采集开始：{capture_started_at}"]
    if report.scenario == "slow":
        lines.append(f"慢 SQL 阈值：{slow_threshold} 秒")
        for key, label in (("oracle_lock_evidence_reason", "Oracle 锁明细采集"),
                           ("wait_detail_reason", "MySQL 等待明细采集")):
            if isinstance(reason := details.get(key), str) and reason:
                lines.append(f"{label}：{redact(reason)}")
        engine = report.instance.db_type.value
        if engine in {"mysql", "postgresql"}:
            rows = details.get("active_requests")
            requests = [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
            for row in requests[:5]:
                sid = row.get("processlist_id", row.get("pid"))
                session = f"会话 {sid if sid is not None else '未知'}"
                if status_text := sql_text_evidence_label(row):
                    lines.append(f"{session} SQL 文本完整性：{status_text}")
                if skip_reason := plan_reference_skip_reason(row):
                    lines.append(f"{session} {skip_reason}")
            if len(requests) > 5:
                lines.append(f"另有 {len(requests) - 5} 条 SQL 文本完整性记录，详见报告。")
        if isinstance(shared, dict):
            lines.append(f"阻塞证据完整性：{shared['completeness']}（仅已观察子图）")
            if isinstance(counts := shared.get("blocking_counts"), dict):
                lines.append(blocking_counts_summary(counts))
            if report.instance.db_type.value == "oracle":
                oracle_native_only = [row for row in shared["native_edges"] if row["status"] != "OBSERVED"]
                for row in oracle_native_only[:5]:
                    waiter = oracle_session_label(str(row["blocked"]), row["native"], side="blocked")
                    holder = oracle_session_label(str(row["blocker"]), row["native"], side="blocker")
                    lines.append(f"原生阻塞观察（待核验）：{waiter} ← {holder} · {row['status']}")
            if report.instance.db_type.value == "mysql":
                unbound = [row for row in details.get("active_requests", ())
                           if row.get("request_session_identity") not in (None, "MATCHED")]
                for row in unbound[:5]:
                    lines.append(f"原生请求归属（待核验）：连接 {row.get('processlist_id')} · "
                                 f"线程 {row.get('thread_id')} · {row['request_session_identity']}")
            if report.instance.db_type.value == "sqlserver":
                native_only = [row for row in details.get("all_requests", ())
                               if row.get("blocking_attribution_status") not in (None, "OBSERVED", "CYCLE")]
                for row in native_only[:5]:
                    lines.append(f"原生阻塞观察（待核验）：SID {row['session_id']} ← "
                                 f"{row['blocking_session_id']} · {row['blocking_attribution_status']}")
        longest_oracle_wait = details.get("oracle_longest_lock_wait_us")
        if report.instance.db_type.value == "oracle" and type(longest_oracle_wait) is int:
            lines.append(f"已观察最长锁等待：{longest_oracle_wait / 1000:,.3f} ms")
        concurrency = details.get("concurrency", {})
        capacity = details.get("session_capacity")
        if engine == "oracle" and isinstance(capacity, dict) and "status" in capacity:
            if not details.get("supplemental_pending"):
                lines.append(render_oracle_session_resources(details))
        elif isinstance(capacity, dict):
            total_label = "总会话数" if engine == "oracle" else "已观测总会话数"
            total = capacity.get("total")
            maximum = capacity.get("maximum")
            scope = capacity.get("scope", "")
            partial = "，采样截断" if capacity.get("total_partial") else ""
            lines.append(f"{total_label}：{total if total is not None else '未知'}（{scope}{partial}）")
            lines.append(f"数据库最大会话数：{maximum if maximum is not None else '未知'}（{capacity.get('source', '')}）")
        if isinstance(concurrency, dict):
            count = next((concurrency[key] for key in
                          ("connected_sessions", "total_connections", "total_sessions") if key in concurrency), None)
            blocked = next((concurrency[key] for key in
                            ("blocked_requests", "blocked_sessions", "blocked_statements") if key in concurrency), None)
            tx = next((concurrency[key] for key in
                       ("open_transactions", "active_transactions", "idle_transactions") if key in concurrency), None)
            if count is not None and not isinstance(capacity, dict):
                lines.append(f"活动/连接会话：{count}")
            if blocked is not None:
                lines.append(f"阻塞会话/请求：{blocked}")
            elif report.instance.db_type.value in {"mysql", "postgresql"} and "blocked_sessions" in concurrency:
                lines.append("阻塞会话：未知")
            if (lock_waits := concurrency.get("innodb_lock_wait_sessions")):
                lines.append(f"InnoDB LOCK WAIT：{lock_waits} 个已核验会话")
            if pg_lock_waits := concurrency.get("lock_wait_sessions"):
                events = "、".join(f"{event} {count}" for event, count in details["pg_lock_wait_events"].items())
                lines.append(f"PostgreSQL 锁等待：{pg_lock_waits} 个已观测会话（{events}）")
            if tx is not None:
                lines.append(f"事务相关计数：{tx}")
        lines.extend(("", "【现场初步判断】"))
        if details.get("emergency_evidence_complete") is not True:
            lines.append("应急核心证据不完整；当前结论未知，不能据此判断无阻塞或数据库健康。")
        elif details.get("roots"):
            lines.append(f"观测到 {len(details['roots'])} 个阻塞根候选，请核对会话身份及事务上下文。")
        elif details.get("idle_transactions"):
            lines.append("观测到与未结束事务关联的会话，请核对事务归属和持续时间。")
        else:
            lines.append("本次应急采样未观察到阻塞根或已确认的空闲事务；结论仅适用于当前快照。")
        performance_triage = details.get("performance_triage")
        if isinstance(performance_triage, dict):
            lines.extend((
                "【性能分诊证据状态】",
                f"总体状态：{performance_triage.get('status', 'UNKNOWN')}；"
                f"数据可见性：{details.get('data_visibility', 'UNKNOWN')}；"
                f"根因状态：{performance_triage.get('root_cause_status', 'NOT_ESTABLISHED')}",
            ))
            for reason in performance_triage.get("unknown_reasons", [])[:5]:
                lines.append(f"证据限制：{reason}")
        lines.extend(("", "【优先核查对象】"))
        if not candidates:
            lines.append("当前证据没有可列出的会话候选。")
        for item in candidates:
            category_values = item.get("categories", [item.get("category")])
            root_status = shared_counts.get(str(item.get("session_key") or item.get("session_id")), {}).get("root_status")
            category = " / ".join("根阻塞候选" if value == "ROOT_BLOCKER" and root_status == "ROOT_CANDIDATE"
                                  else candidate_labels.get(str(value), "待核查会话") for value in category_values)
            lines.append(f"{item['rank']}. 会话 {item['session_id']}｜{category}")
            labels = item.get("classification_labels", [])
            if labels:
                rule_ids = {
                    "ROOT_BLOCKER": "TRIAGE-ROOT-01",
                    "BLOCKING_VICTIM": "TRIAGE-VICTIM-01",
                    "INTERMEDIATE_BLOCKER": "TRIAGE-INTERMEDIATE-01",
                    "INDEPENDENT_SLOW_SQL": "TRIAGE-INDEPENDENT-SLOW-01",
                    "LONG_RUNNING_TRANSACTION": "TRIAGE-LONG-TX-01",
                }
                rules = [rule_ids[label] for label in labels if label in rule_ids]
                lines.append(f"   分诊标签：{' / '.join(str(label) for label in labels)}；"
                             f"结论状态：{item.get('classification_status', 'UNKNOWN')}；"
                             f"规则：{' / '.join(rules) if rules else 'UNKNOWN'}")
                classification_evidence = item.get("classification_evidence", {})
                if isinstance(classification_evidence, dict):
                    for label in labels[:5]:
                        evidence = classification_evidence.get(label, {})
                        if not isinstance(evidence, dict):
                            continue
                        reference = next((value for value in evidence.get("evidence_references", [])
                                          if isinstance(value, dict)), {})
                        lines.append(f"   依据 {label} [{evidence.get('status', 'UNKNOWN')}]："
                                     f"{reference.get('collector', 'UNKNOWN')} / "
                                     f"{reference.get('source_path', 'UNKNOWN')} / "
                                     f"{reference.get('integrity', 'UNKNOWN')} / "
                                     f"{reference.get('observed_at') or '时间未知'}")
            lines.append(f"   原因：{item['reason']}")
            for evidence in item.get("evidence_references", [])[:3]:
                if isinstance(evidence, dict):
                    lines.append("   证据："
                                 f"{evidence.get('collector', 'UNKNOWN')} / "
                                 f"{evidence.get('source_path', 'UNKNOWN')} / "
                                 f"{evidence.get('integrity', 'UNKNOWN')} / "
                                 f"{evidence.get('observed_at') or '时间未知'}")
            for uncertainty in item.get("uncertainty_reasons", [])[:2]:
                lines.append(f"   不确定性：{uncertainty}")
            if report.instance.db_type.value == "oracle":
                lines.append(f"   INST_ID / SID / SERIAL#：{item.get('oracle_inst_id') or '未知'} / {str(item['session_id']).split(':')[-1]} / {item.get('oracle_serial_number') or '未知'}")
                if item.get("transaction_start_time") is not None:
                    lines.append(f"   事务开始时间：{item['transaction_start_time']}")
                else:
                    lines.append("   事务开始时间：未知（V$TRANSACTION.START_DATE 未提供有效值）")
                if item.get("transaction_start_time_text"):
                    lines.append("   V$TRANSACTION.START_TIME 原始值（不作为完整开始时间）："
                                 f"{item['transaction_start_time_text']}")
                if item.get("transaction_start_time_source"):
                    lines.append(f"   时间来源：{item['transaction_start_time_source']}")
            pg_source = item.get("session_source")
            if report.instance.db_type.value == "postgresql" and isinstance(pg_source, dict):
                _, _, endpoint, hostname = postgresql_client_source(pg_source)
                host_label = f"主机：{hostname}；" if hostname else ""
                lines.append(f"   用户：{pg_source.get('usename') or '未知'}；{host_label}数据库观测对端：{endpoint}；"
                             f"应用：{pg_source.get('application_name') or '未知'}；状态：{item.get('state') or '未知'}")
            else:
                lines.append(f"   用户：{item.get('username') or 'N/A'}；主机：{item.get('host') or 'N/A'}；IP：{item.get('client_ip') or 'N/A'}；应用：{item.get('application') or 'N/A'}；状态：{item.get('state') or 'N/A'}")
            if item.get("mysql_connection_id") is not None:
                candidate_identity = (
                    f"MySQL 连接 ID：{item['mysql_connection_id']}；"
                    f"Performance Schema THREAD_ID：{item.get('performance_schema_thread_id') or 'N/A'}；"
                    f"InnoDB 事务 ID：{item.get('transaction_id') or 'N/A'}"
                )
            else:
                sql_label = "SQL 标识" + (f"（{item.get('sql_id_type')}）" if item.get("sql_id_type") else "")
                candidate_identity = (f"{sql_label}：{item.get('sql_id') or 'N/A'}；"
                                      f"事务标识：{item.get('transaction_id') or 'N/A'}")
            running_seconds = item.get("running_seconds")
            lines.append(f"   {candidate_identity}；运行秒数：{running_seconds if running_seconds is not None else 'N/A'}")
            lines.append(f"   登录时间：{item.get('login_time') or 'N/A'}；事务时长：{item.get('transaction_age_seconds') if item.get('transaction_age_seconds') is not None else 'N/A'} 秒；影响会话：{item.get('blocked_session_count', 0)}")
            sqlserver_root = next((root for root in details.get("roots", [])
                                   if isinstance(root, dict) and str(root.get("session_id"))
                                   == str(item.get("session_id"))), None) \
                if report.instance.db_type.value == "sqlserver" else None
            if sqlserver_root is not None:
                for label, value in root_lock_fields(details.get("lock_resources"), sqlserver_root,
                                                     item.get("session_id")):
                    lines.append(f"   {label}：{value}")
            impact_row = shared_counts.get(str(item.get("session_id")))
            if item.get("mysql_connection_id") is not None and impact_row and impact_row["root_status"]:
                lines.append(f"   直接影响：{impact_row['direct']}；间接影响：{impact_row['indirect']}；"
                             f"总影响：{impact_row['total']}")
            elif item.get("mysql_connection_id") is not None and "shared_blocking_graph" not in details:
                root_evidence = next((root for root in details.get("roots", [])
                                      if isinstance(root, dict) and str(root.get("processlist_id"))
                                      == str(item["mysql_connection_id"])), {})
                if root_evidence:
                    lines.append(f"   直接影响：{root_evidence.get('direct_blocked_count', 0)}；间接影响：{root_evidence.get('indirect_blocked_count', 0)}；总影响：{root_evidence.get('blocked_count', 0)}")
            if report.instance.db_type.value == "oracle":
                sample_identity = item.get("identity_quality", "UNKNOWN")
                if sample_identity == "VERIFIED_AT_SAMPLE":
                    sample_identity = "采样时核验通过"
                transaction_identity = {
                    "VERIFIED": "核验通过", "UNVERIFIED": "未核验",
                    "UNCONFIRMED": "未确认",
                }.get(str(item.get("transaction_identity_quality")), "未知")
                action_status = {"AVAILABLE": "允许生成", "SUPPRESSED": "未生成"}.get(
                    str(item.get("manual_action_status")), "未核定")
                lines.append(f"   采样会话身份：{sample_identity}；"
                             f"事务归属：{transaction_identity}；"
                             f"人工处置参考：{action_status}")
                lines.append(f"   {item.get('identity_reuse_note')} 执行前必须实时复核。")
            else:
                lines.append(f"   身份质量：{item.get('identity_quality', 'UNKNOWN')}；{item.get('identity_reuse_note')}")
        victims = details.get("blocked_victims", [])
        if isinstance(victims, list) and victims:
            lines.extend(("", "【被阻塞会话】"))
            for rank, victim in enumerate(victims, 1):
                if not isinstance(victim, dict):
                    continue
                elapsed = victim.get("duration_ms")
                if elapsed is None and type(victim.get("duration_seconds")) in (int, float):
                    elapsed = float(victim["duration_seconds"]) * 1000
                elapsed_text = f"{float(elapsed) / 1000:g} 秒" \
                    if isinstance(elapsed, (int, float)) and not isinstance(elapsed, bool) else "未知"
                if report.instance.db_type.value == "oracle":
                    victim_name = f"{victim.get('inst_id') or '未知'}:{victim.get('sid') or '未知'}"
                    lines.append(f"{rank}. 会话 {victim_name}；直接阻塞者：{victim.get('direct_blocker_id') or '未知'}；根阻塞者：{victim.get('root_blocker_id') or '未知'}；状态：{victim.get('status') or '未知'}；等待事件：{victim.get('event') or '未知'}")
                else:
                    lines.append(f"{rank}. 会话{victim.get('processlist_id')}；直接阻塞者：{victim.get('direct_blocker_id') or '未知'}；根阻塞者：{victim.get('root_blocker_id') or '未知'}；当前请求时长：{elapsed_text}")
        active_waits = details.get("active_waits", [])
        if isinstance(active_waits, list) and active_waits:
            lines.extend(("", "【主动等待语句】"))
            for wait in active_waits:
                if isinstance(wait, dict):
                    if report.instance.db_type.value == "oracle" and wait.get("duration_seconds") is not None:
                        seconds = wait.get("duration_seconds")
                        duration_text = (f"{float(seconds):g}"
                                         if isinstance(seconds, (int, float))
                                         and not isinstance(seconds, bool) else "未知")
                    else:
                        duration = wait.get("duration_ms")
                        if duration is not None:
                            duration_text = (f"{float(duration) / 1000:g}"
                                             if isinstance(duration, (int, float))
                                             and not isinstance(duration, bool) else "未知")
                        else:
                            seconds = wait.get("duration_seconds")
                            duration_text = (f"{float(seconds):g}"
                                             if isinstance(seconds, (int, float))
                                             and not isinstance(seconds, bool) else "未知")
                    pid = (f"{wait.get('inst_id')}:{wait.get('sid')}"
                           if report.instance.db_type.value == "oracle" else
                           _first(wait, "pid", "processlist_id"))
                    state = _first(wait, "state", "state_name") or "未知"
                    event = _first(wait, "wait_event", "wait_event_type")
                    lines.append(f"PID {pid}；状态：{state}；运行时间：{duration_text} 秒；等待事件：{event or '未知'}；未观察到锁阻塞。")
                    if report.instance.db_type.value == "postgresql" and isinstance(wait.get("sql"), str):
                        safe_sql = " ".join(wait["sql"].split())
                        lines.append(f"   SQL：{safe_sql[:200]}{'…（已截断）' if len(safe_sql) > 200 else ''}")
                        lines.append("   说明：明确的主动等待，不代表数据库资源瓶颈。")
                    elif wait.get("request_interpretation"):
                        lines.append(f"   说明：{wait['request_interpretation']}")
                    if engine == "postgresql":
                        session = f"会话 {pid if pid is not None else '未知'}"
                        status_text = sql_text_evidence_label(wait) or "未知（未采集 SQL 文本完整性证据）"
                        lines.append(f"   {session} SQL 文本完整性：{status_text}")
                        if skip_reason := plan_reference_skip_reason(wait):
                            lines.append(f"   {session} {skip_reason}")
        pg_locks = details.get("pg_blocking_evidence") if report.instance.db_type.value == "postgresql" else None
        if isinstance(pg_locks, dict) and pg_locks.get("waitstart_supported") is False and not pg_locks.get("edges"):
            lines.append("锁采集限制：PG13 无 waitstart。")
        if isinstance(pg_locks, dict) and pg_locks.get("edges"):
            lines.extend(("", f"【PostgreSQL 原生锁证据】{pg_locks.get('status', 'UNKNOWN')}"))
            wait_summary = pg_locks.get("wait_summary", {})
            longest = wait_summary.get("longest_ms")
            if type(longest) is int:
                scope = "部分采样" if wait_summary.get("status") == "PARTIAL" else "本次采样"
                lines.append(f"最长锁等待：{longest:,} ms（{scope}）")
            elif pg_locks.get("waitstart_supported") is False:
                lines.append("采集限制：PG13 无 waitstart。")
            else:
                lines.append(f"最长锁等待：未知（{wait_summary.get('status', 'UNKNOWN')}）")
            if pg_locks.get("reason"):
                lines.append(f"锁采集说明：{pg_locks['reason']}")
            identities = pg_locks.get("session_identities", {})
            for edge in list({(edge["blocked_pid"], edge["blocker_pid"]): edge
                              for edge in pg_locks["edges"]}.values())[:5]:
                lock = edge.get("waiting_lock") or {}
                verified = verified_lock_wait(edge, identities.get(str(edge["blocked_pid"]), {}))
                duration = verified[1] if verified else None
                resource = ".".join(str(lock[key]) for key in ("object_schema", "object_name") if lock.get(key))
                if not resource and lock.get("transactionid") is not None:
                    resource = f"transactionid={lock['transactionid']}"
                if not resource and lock.get("relation") is not None:
                    resource = f"database={lock.get('database')} · relation={lock['relation']}"
                label = {"HARD": "硬阻塞", "SOFT": "软阻塞", "UNKNOWN": "未知"}.get(edge.get("relation_type"), "未知")
                wait_text = f"{duration} ms" if type(duration) is int else "未知"
                blocker = "0（预备事务）" if edge.get("prepared_transaction") else edge["blocker_pid"]
                wait_suffix = f" · 锁等待 {wait_text}" if verified else ""
                edge_identity_status = next((str(edge[key])
                                             for key in ("blocker_identity_status", "blocked_identity_status")
                                             if edge.get(key) == "IDENTITY_CONFLICT"), "")
                label = f"{edge_identity_status}（原生阻塞观察，待核验）" if edge_identity_status else label
                lines.append(f"PID {edge['blocked_pid']} ← {blocker} · {label} · "
                             f"{resource or lock.get('locktype') or '资源未知'}{wait_suffix}")
            lines.append("终端展示前五条唯一关系，完整原生证据见同次 JSON。")
        lines.extend(("", "【处置提示】",
                      "人工操作前重新核对会话 ID、登录时间、用户、主机、应用及事务身份。",
                      "终止可能触发回滚、额外 I/O、日志/Undo 压力和应用错误；终止不保证立即恢复。Toolkit 未执行任何处置命令。"))
        decisions = (manual_action_decisions(report) if "shared_blocking_graph" in details
                     else details.get("manual_action_decisions", []))
        if isinstance(decisions, (list, tuple)) and decisions:
            lines.extend(("", "【人工处置参考】"))
            for decision in decisions:
                if not isinstance(decision, dict):
                    continue
                target = decision.get("target_session")
                root = next((item for item in details.get("roots", [])
                             if isinstance(item, dict) and str(
                                 item.get("session_key") if report.instance.db_type.value == "oracle"
                                 else _first(item, "session_id", "pid", "processlist_id", "sid"))
                             == str(target)), {})
                impact = shared_counts.get(str(target))
                if "shared_blocking_graph" in details and (not impact or not impact["root_status"]):
                    continue
                blocked = impact["total"] if impact else _first(root, "blocked_count", "blocked_session_count")
                status = _first(root, "status", "command_name", "state", "state_name")
                manual_action = root.get("manual_action", {})
                transaction = (root.get("unfinished_transaction_confirmed") is True
                               or _first(root, "trx_id", "transaction_id") not in (None, ""))
                root_label = "根阻塞候选" if impact and impact["root_status"] == "ROOT_CANDIDATE" else "根阻塞会话"
                lines.append(f"{root_label}：{target if target is not None else 'UNKNOWN'}")
                if report.instance.db_type.value == "oracle":
                    lines.append(f"INST_ID / SID / SERIAL#：{root.get('inst_id') or '未知'} / {root.get('sid') or '未知'} / {root.get('serial_number') or '未知'}")
                    age = root.get("transaction_age_seconds")
                    if type(age) is int:
                        lines.append(f"未结束事务年龄：{age} 秒")
                    source = " · ".join(str(root[key]) for key in (
                        "username", "machine", "client_port", "program", "module") if root.get(key))
                    if source:
                        lines.append(f"会话来源：{source}")
                lines.append(f"影响会话：{blocked if blocked is not None else 0}")
                if impact:
                    lines.append(f"直接影响：{impact['direct']}；间接影响：{impact['indirect']}；总影响：{impact['total']}")
                elif root.get("direct_blocked_count") is not None:
                    lines.append(f"直接影响：{root['direct_blocked_count']}；间接影响：{root.get('indirect_blocked_count', 0)}；总影响：{blocked or 0}")
                lines.append(f"状态：{status or 'UNKNOWN'}")
                if report.instance.db_type.value == "oracle":
                    transaction_text = (
                        "已确认" if root.get("transaction_identity_verified") is True else
                        "已观测，身份未核验" if root.get("transaction_observed") is True else
                        "否" if root.get("unfinished_transaction_confirmed") is False else
                        "未确认")
                else:
                    transaction_text = ("是" if transaction else
                                        "否" if root.get("unfinished_transaction_confirmed") is False else
                                        "未确认")
                transaction_prefix = "采样时未结束事务" if report.instance.db_type.value == "postgresql" else "未结束事务"
                lines.append(f"{transaction_prefix}：{transaction_text}")
                if report.instance.db_type.value == "oracle":
                    manual_action = root.get("manual_action", {})
                    current, previous = root.get("current_sql"), root.get("previous_sql")
                    if current or previous:
                        summary_text = " ".join(str(current or previous).split())
                        truncated = root.get("current_sql_truncated" if current else "previous_sql_truncated")
                        excerpt = summary_text[:500] + ("…（已截断）" if truncated or len(summary_text) > 500 else "")
                        if current:
                            lines.extend((f"当前 SQL_ID：{root.get('current_sql_id')}", f"当前 SQL：{excerpt}"))
                        else:
                            lines.extend((f"PREV_SQL_ID：{root.get('prev_sql_id')}", f"上一条 SQL：{excerpt}",
                                          root.get("previous_sql_cause_note") or
                                          "上一条 SQL 不等于一定是持锁 SQL。"))
                    for lock in details.get("oracle_lock_resources", []):
                        if not isinstance(lock, dict) or f"{lock.get('inst_id')}:{lock.get('blocker_sid')}" != target:
                            continue
                        obj = ".".join(str(lock[field]) for field in
                                       ("database_name", "object_schema", "object_name") if lock.get(field))
                        object_suffix = f" · {obj}" if lock.get("object_name") else ""
                        lines.append(
                            f"等待者 {lock['inst_id']}:{lock['blocked_sid']} · {lock['lock_type']} "
                            f"({lock['lock_id1']}, {lock['lock_id2']}) · "
                            f"持有模式 {lock['held_mode']} / 请求模式 {lock['request_mode']}{object_suffix}")
                    checks = manual_action.get("identity_evidence", {}).get("session_checks", {}) \
                        if isinstance(manual_action, dict) and isinstance(
                            manual_action.get("identity_evidence"), dict) else {}
                    transaction_checks = manual_action.get("identity_evidence", {}).get(
                        "transaction_checks", {}) if isinstance(manual_action, dict) and isinstance(
                            manual_action.get("identity_evidence"), dict) else {}
                    if checks:
                        lines.append("会话身份检查：" + "；".join(
                            f"{name}={'通过' if passed else '缺失'}" for name, passed in checks.items()))
                    if transaction_checks:
                        lines.append("事务检查：" + "；".join(
                            f"{name}={'通过' if passed else '未通过'}"
                            for name, passed in transaction_checks.items()))
                    if root.get("transaction_start_time") is not None:
                        lines.append("事务开始时间（V$TRANSACTION.START_DATE）："
                                     f"{root['transaction_start_time']}")
                    else:
                        lines.append("事务开始时间：未知（V$TRANSACTION.START_DATE 未提供有效值）")
                    if root.get("transaction_start_time_text"):
                        lines.append("V$TRANSACTION.START_TIME 原始值（不作为完整开始时间）："
                                     f"{root['transaction_start_time_text']}")
                    if root.get("transaction_age_seconds") is not None:
                        lines.append(f"事务持续：{root['transaction_age_seconds']} 秒")
                    lines.append(f"事务身份质量：{root.get('transaction_identity_quality') or 'UNKNOWN'}")
                elif report.instance.db_type.value == "postgresql":
                    address, port, endpoint, hostname = postgresql_client_source(root)
                    host_label = f"；客户端主机：{hostname}" if hostname else ""
                    lines.append(f"数据库观测对端：{endpoint}；客户端 IP：{address}；客户端源端口：{port}{host_label}")
                    lines.append(f"数据库：{root.get('datname') or '未知'}；用户：{root.get('usename') or '未知'}；"
                                 f"应用程序：{root.get('application_name') or '未知'}")
                    lines.append("对端地址可能经过 NAT、代理或连接池。")
                    lines.append(f"backend_start：{root.get('backend_start') or '未采集'}；xact_start：{root.get('xact_start') or '未采集'}")
                if _first(root, "transaction_id", "trx_id") is not None:
                    if report.instance.db_type.value == "mysql":
                        lines.append(f"InnoDB 事务 ID：{_first(root, 'transaction_id', 'trx_id')}")
                        lines.append(f"MySQL 连接 ID：{root.get('processlist_id', target)}；Performance Schema THREAD_ID：{root.get('thread_id') or 'N/A'}")
                    else:
                        lines.append(f"事务标识：{_first(root, 'transaction_id', 'trx_id')}")
                if report.instance.db_type.value == "mysql":
                    lines.append(f"会话状态：{root.get('command_name') or '未知'}")
                    current_sql = root.get("current_sql")
                    last_sql = root.get("last_sql")
                    if current_sql:
                        lines.append(f"当前 SQL：{current_sql}")
                    if last_sql:
                        lines.append("上一条 SQL（历史记录，不是当前执行语句；事务归属未证实）："
                                     f"{last_sql}")
                        source = root.get("last_sql_source") or "matched_request"
                        thread_id = root.get("last_sql_thread_id")
                        event_id = root.get("last_sql_event_id")
                        lines.append(
                            f"历史来源：{source} · THREAD_ID {thread_id if thread_id is not None else 'N/A'}"
                            + (f" · EVENT_ID {event_id}" if type(event_id) is int else ""))
                        lines.append(str(root.get("last_sql_reason") or
                                         "事务归属未确认，不能据此认定持锁语句。"))
                    elif root.get("last_sql_identity_status") == "AMBIGUOUS_EVENT_ID":
                        if not current_sql:
                            lines.append("当前 SQL：无")
                        lines.append("历史 SQL：无法唯一确定")
                        if root.get("last_sql_reason"):
                            lines.append(str(root["last_sql_reason"]))
                    elif not current_sql:
                        lines.append("当前 SQL：无")
                        if root.get("command_name") == "Sleep":
                            lines.append("历史 SQL：未采集")
                            reason = root.get("last_sql_reason")
                            if isinstance(reason, str) and reason != "未采集历史记录":
                                lines.append(reason)
                identity_quality = _first(root, "identity_quality", "transaction_identity_quality") or "需要人工重新核对"
                lines.append(f"身份状态：{identity_quality}")
                if decision.get("status") == "AVAILABLE":
                    lines.extend(("建议：", "1. 重新核对当前会话身份及未结束事务。",
                                  "2. 确认是否属于需要中断的业务。",
                                  "3. 评估回滚和日志压力。",
                                  "4. DBA 确认后自行决定是否终止。",
                                  "参考 SQL（仅供人工复制，不会自动执行）："))
                    lines.extend(str(command) for command in decision.get("commands", ()))
                else:
                    lines.extend(("具体命令：暂不生成",
                                  f"原因：{decision.get('reason') or '关键身份字段不足'}",
                                  "需要核查：当前会话 ID、登录身份及事务归属。"))
                    if report.instance.db_type.value == "postgresql":
                        lines.append("PostgreSQL 复核：查询 pg_stat_activity，核对 PID、backend_start、xact_start、用户和客户端来源。")
                    elif report.instance.db_type.value == "oracle":
                        lines.append("Oracle 复核：核对当前 INST_ID/SID/SERIAL#/LOGON_TIME、USERNAME、MACHINE、PROGRAM、事务 XID 和开始时间，并确认 RAC 实例范围。")
                        identity = manual_action.get("identity_evidence", {}) \
                            if isinstance(manual_action, dict) else {}
                        target_template = ("<经实时复核的 SID,SERIAL#,@INST_ID>"
                                           if isinstance(identity, dict)
                                           and identity.get("rac_enabled") else
                                           "<经实时复核的 SID,SERIAL#>")
                        lines.append(f"参考模板：ALTER SYSTEM KILL SESSION '{target_template}' IMMEDIATE;")
                    else:
                        lines.append("参考模板：KILL <经实时复核的会话ID>")
                lines.extend(("命令基于历史采样；Toolkit 未实时锁定会话身份；会话标识可能复用。",
                              "执行可能触发回滚且不保证立即结束。"))
    else:
        findings = [finding_labels.get(finding.title, "未分类空间或日志线索")
                    for finding in report.findings[:5]]
        category_names = {"TRANSACTION_LOG": "事务日志", "WAL": "WAL", "BINLOG": "Binlog",
                          "REDO": "Redo", "ARCHIVE": "归档", "FRA": "FRA", "UNDO": "Undo",
                          "TEMP": "临时空间", "DATA": "数据文件", "TABLE": "表", "INDEX": "索引"}
        space = details.get("space", [])
        categories = sorted({category_names.get(str(row.get("category")), str(row.get("category")))
                             for row in space if isinstance(row, dict) and row.get("category")}) \
            if isinstance(space, list) else []
        lines.extend(("", "【当前主要线索】",
                      "；".join(findings) if findings else
                      "本次未观察到已确认空间风险。" if details.get("emergency_evidence_complete") else
                      "应急必需空间证据不完整，当前结论未知。",
                      f"已观测资源类别：{'、'.join(categories) if categories else 'N/A'}",
                      f"空间记录：{len(space) if isinstance(space, list) else 0} 项",
                      "增长率：无法确定（本次为当前状态采样，无历史快照）。",
                      "当前证据可提示保留因素，但不能单独证明具体会话导致空间增长。",
                      "不得未经人工验证删除复制槽、日志文件或修改数据库配置。Toolkit 未执行任何处置命令。"))
        log = details.get("log", {})
        if isinstance(log, dict) and log:
            reason = log.get("log_reuse_wait_desc", log.get("archive_mode", log.get("last_failed_time")))
            if reason is not None:
                lines.insert(-4, f"日志/归档保留线索：{reason}")
        other = details.get("other", {})
        if isinstance(other, dict):
            slots = other.get("slots")
            if isinstance(slots, list) and slots:
                lines.insert(-4, f"复制槽记录：{len(slots)} 项；需人工确认用途和下游消费状态。")
    pending = bool(details.get("supplemental_pending"))
    lines.extend(("", "【证据状态】",
                  f"应急核心证据：{'完整' if details.get('emergency_evidence_complete') else '不完整 / 未知'}"))
    resources_collected = (report.scenario == "slow" and report.instance.db_type.value == "oracle"
                           and any(row.get("collector") == "session_capacity" for row in details.get("samples", ())))
    if not resources_collected:
        lines.append("补充证据：待采集" if pending else "补充证据：无额外查询")
    lines.extend(("采样为串行 BEST-EFFORT 快照，不是原子快照。", "=" * 52))
    if not resources_collected:
        lines.append("正在采集补充证据…" if pending else "无额外补充查询，正在生成 HTML 报告…")
    return _localize_console_text("\n".join(lines))


def render_replication_summary(report: Any, report_path: str, verbose: bool = False) -> str:
    """Render a compact DBA-facing replication incident panel."""
    data = asdict(report) if hasattr(report, "__dataclass_fields__") else report
    summary = data.get("summary", {})
    members = data.get("members", [])
    lags = data.get("lag", [])
    issues = data.get("issues", [])
    actions = data.get("recommendations", [])
    candidate = next((item for item in issues if item.get("candidate", True)), None)
    lines = ["Replication Health", "-" * 42,
             _line("Snapshot", summary.get("snapshot_time")),
             _line("Database", summary.get("database_id")),
             _line("Platform", summary.get("platform")),
             _line("Version", summary.get("version")),
             _line("Local Role", summary.get("local_role")),
             _line("Vendor Role", summary.get("vendor_role")),
             _line("Replication Mode", summary.get("replication_mode")),
             _line("Overall", summary.get("overall")),
             _line("Status", summary.get("status")),
             _line("Data Completeness", summary.get("data_completeness")),
             _line("Transport", summary.get("transport_status")),
             _line("Apply / Replay", summary.get("apply_status")),
             _line("Members", len(members)), _line("Issues", len(issues)), "", "Lag / Backlog"]
    lines.extend(["", "Root Cause Candidate",
                  f"  {candidate.get('code')}: {candidate.get('message')}" if candidate else
                  "  No fault candidate in the available snapshot.",
                  "  Candidate only; validate against database and application evidence."])
    for item in lags[:6 if not verbose else 15]:
        lines.append(f"  {item.get('kind', 'lag')}: {item.get('value')} {item.get('unit')} "
                     f"[{item.get('severity', 'UNKNOWN')}] — {item.get('source', 'source unknown')}")
    if not lags:
        lines.append("  Not applicable because replication is not configured."
                     if summary.get("status") == "NOT_CONFIGURED"
                     else "  No lag metric was returned.")
    lines.extend(["", "Issues"])
    for issue in issues[:5 if not verbose else 15]:
        lines.append(f"  {issue.get('severity', 'UNKNOWN')} {issue.get('code', 'UNKNOWN')}: "
                     f"{redact(issue.get('message', ''))}")
        if issue.get("vendor_message"):
            lines.append(f"    Vendor: {redact(issue['vendor_message'])}")
    if not issues:
        lines.append("  No replication issue was observed in this snapshot.")
    lines.extend(["", "Recommended DBA Review"])
    for action in actions[:3 if not verbose else 10]:
        lines.append(f"  - {redact(action.get('message', ''))}")
    if not actions:
        lines.append("  No additional action is indicated by this snapshot.")
    lines.extend(["", "Toolkit Executed  NO", "Reference Commands  None",
                  f"HTML Report  {report_path}"])
    if verbose:
        lines.extend(["", "Topology Members"])
        for member in members[:15]:
            lines.append(f"  {member.get('name')}: {member.get('role')} / {member.get('status')} "
                         f"({member.get('vendor_status')})")
    return _localize_console_text("\n".join(lines))


def _render_error(data: dict[str, Any]) -> str:
    kind = str(data.get("error_type", "Operation Failed"))
    title = display_error_title(kind)
    lines = [title, "-" * 42]
    for key, label in (("database_id", "Database"), ("collector_name", "Collector"),
                       ("account", "Account"),
                       ("target", "Target"),
                       ("driver", "Driver"), ("backend", "Backend"),
                       ("tls", "TLS"), ("alias", "Alias"), ("feature", "Feature"),
                       ("input_path", "输入文件"), ("error_message", "Reason"), ("guidance", "Toolkit Guidance")):
        if data.get(key) is not None:
            detail = (display_error_message(kind, str(data[key])) if key == "error_message" and kind != "ValidationError"
                      else data[key])
            lines.extend(["", label, f"  {detail}"])
    if data.get("error_category"):
        lines.extend(["", "Error Category", f"  {data['error_category']}"])
    vendor = data.get("error", data.get("database_error"))
    if isinstance(vendor, dict):
        lines.extend(["", "Vendor Error"])
        if vendor.get("vendor_code") is not None:
            lines.append(f"  Code      {vendor['vendor_code']}")
        if vendor.get("sqlstate") is not None:
            lines.append(f"  SQLSTATE  {vendor['sqlstate']}")
        if vendor.get("message"):
            lines.append(f"  Message   {vendor['message']}")
        if vendor.get("error_category"):
            lines.extend(["", "Error Category", f"  {vendor['error_category']}"])
        lines.extend(["", "Toolkit Classification", f"  {vendor.get('classification', 'UNKNOWN')}"])
        for label, key in (("Detail", "detail"), ("Hint", "hint"), ("Context", "context")):
            if vendor.get(key):
                lines.extend(["", label, f"  {vendor[key]}"])
        if vendor.get("guidance"):
            lines.extend(["", "Toolkit Guidance", f"  {vendor['guidance']}"])
        timeout = vendor.get("timeout")
        if isinstance(timeout, dict):
            lines.extend(["", "Execution and Cancellation"])
            if "diagnostic_configuration" in data:
                lines.append(_line("数据库", vendor.get("database_type")))
                lines.append(_line("版本", data.get("version_profile", {}).get("detected_raw_version") or "未核验"))
                if timeout.get("execution_phase") != "Connection":
                    configured = data["diagnostic_configuration"].get("diagnostic_sql_timeout_seconds", {})
                    lines.append(_line("全局配置 s", configured.get("value")))
            lines.extend(_line(label, timeout.get(key)) for key, label in (
                ("execution_phase", "Phase"), ("script_path", "SQL Script"),
                ("elapsed_ms", "Elapsed ms"), ("timeout_seconds", "Applied Timeout s"),
                ("script_timeout_seconds", "脚本上限 s"), ("effective_timeout_seconds", "Effective Timeout s"),
                ("cancellation_status", "Cancellation Status"),
                ("connection_status", "Connection Status"),
                ("mechanism", "Mechanism"), ("cancellation_reason", "Cancellation Reason"),
            ))
    effective = data.get("effective_connection")
    if isinstance(effective, dict):
        lines.extend(["", "Effective Connection"])
        lines.extend(_line(label, effective.get(key)) for key, label in (
            ("host", "Host"), ("port", "Port"), ("database", "Database"),
            ("ssl", "SSL"), ("connect_timeout", "Connect Timeout")))
        if "driver_sslmode" in effective:
            lines.extend(_line(label, effective[key] if effective[key] is not None else "未确认")
                         for key, label in (("configured_sslmode", "配置 sslmode"), ("sslmode_source", "来源"),
                                            ("driver_sslmode", "驱动 sslmode"), ("ssl_in_use", "实际 SSL")))
    guidance = data.get("permission_guidance")
    if guidance:
        lines.extend(["", "Database Permission Guidance", f"  {guidance}"])
    reason = data.get("trigger_reason")
    if isinstance(reason, dict):
        lines.extend(["", "Privilege Trigger"])
        lines.extend(_line(label, reason.get(key)) for key, label in
                     (("name", "Permission"), ("source", "Source"), ("principal", "Principal"),
                      ("scope", "Scope"), ("object", "Object")))
    if kind == "CredentialNotFound":
        lines.extend(["", "Fix", "  dba credentials set <credential_alias>"])
    elif kind in {"CredentialStoreUnavailable", "CredentialStoreFailed"}:
        lines.extend(["", "Suggested Steps", "  dba credentials test <credential_alias>",
                      "  dba credentials set <credential_alias>"])
    elif kind == "PrivilegedAccount":
        lines.extend(["", "Action", "  请改用专用最小权限监控账号。",
                      "  Toolkit 不会使用高权限监控账号。"])
    elif kind in {"ConnectionFailed", "ConnectionTLSFailed", "ConnectionTimeout"}:
        lines.extend(["", "What To Check", "  1. 核对已选监控凭据别名。",
                      "  2. 核对 SQL 登录和已批准的身份验证方式。",
                      "  3. 核对目标地址、防火墙、驱动和证书设置。"])
        if data.get("alias"):
            lines.extend(["", "Credential", f"  dba credentials show {data['alias']}"])
    return _localize_console_text("\n".join(lines))


def _render_generic(command: str, data: Any) -> str:
    if not isinstance(data, dict):
        return str(data)
    if command == "collect":
        return "\n".join(["Collection Result", "-" * 42,
                          _line("Collector", data.get("collector_name")),
                          _line("Status", "READY" if data.get("success") else "FAILED"),
                          _line("Rows", data.get("row_count")),
                          _line("Truncated", data.get("truncated")),
                          _line("Elapsed", data.get("elapsed_ms"))])
    if command == "diagnose":
        report = data.get("report", {})
        details = report.get("details", {}) if isinstance(report, dict) else {}
        report_instance = report.get("instance", {}) if isinstance(report, dict) else {}
        return "\n".join(["Diagnosis", "-" * 42,
                          _line("Database", report_instance.get("id")
                                if isinstance(report_instance, dict) else None),
                          _line("Result", "READY" if data.get("success") else "PARTIAL"),
                          _line("Incomplete", details.get("incomplete")),
                          _line("Findings", len(report.get("findings", [])) if isinstance(report, dict) else 0)])
    return json.dumps(redact(data), ensure_ascii=False, indent=2, default=str)

