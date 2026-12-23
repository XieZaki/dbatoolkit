from typing import TYPE_CHECKING

from dba.capabilities import ServerCapabilities
from dba.errors import ToolkitError

if TYPE_CHECKING:
    from dba.collectors import CollectorResult
    from dba.sqlserver import SQLServerAdapter


class SQLServerMonitorPreflight:
    """Reject unsafe monitoring principals and verify basic instance identity.

    This cannot certify rights in every other database. DBA provisioning must
    enforce a dedicated monitoring login across the instance.
    """

    def check(self, adapter: "SQLServerAdapter") -> "CollectorResult":
        def probe(name: str) -> "CollectorResult":
            result = adapter._run(adapter.script_for(name))
            adapter.preflight_checks[name] = result.success
            if not result.success:
                raise ToolkitError(
                    result.error_type or "PreflightFailed",
                    f"Preflight capability failed: {name}. {result.error_message}",
                    database_error=result.database_error,
                )
            if name.startswith("monitor_") and result.truncated:
                raise ToolkitError(
                    "PreflightIncomplete", "Account preflight results reached the row limit."
                )
            return result

        capabilities = probe("monitor_capabilities").rows
        if len(capabilities) != 1:
            raise ToolkitError(
                "PreflightIncomplete", "Account capability probe returned invalid data."
            )
        account = capabilities[0]
        high_role_fields = (
            ("is_sysadmin", "sysadmin", "server_role"),
            ("is_securityadmin", "securityadmin", "server_role"),
            ("is_serveradmin", "serveradmin", "server_role"),
            ("is_db_owner", "db_owner", "database_role"),
            ("is_database_owner", "current database owner", "database_ownership"),
        )
        unknown_roles: list[str] = []
        for field, name, reason_type in high_role_fields:
            value = account.get(field)
            if value == 1:
                raise ToolkitError(
                    "PrivilegedAccount",
                    f"High-risk membership detected: {name}.",
                    trigger_reason={"type": reason_type, "name": name},
                )
            if value not in (0, 1):
                unknown_roles.append(name)
        for role_type in ("server_role", "database_role"):
            role = account.get(f"unsafe_{role_type}")
            if not isinstance(role, str):
                raise ToolkitError("PreflightIncomplete", "SQL Server role evidence is incomplete.")
            if role:
                raise ToolkitError(
                    "PrivilegedAccount", f"High-risk membership detected: {role}.",
                    trigger_reason={"type": role_type, "name": role},
                )
        permissions = probe("monitor_permissions").rows
        if not permissions:
            raise ToolkitError("PreflightIncomplete", "SQL Server permission evidence is empty.")
        high_risk = {
            ("SERVER", "CONTROL SERVER"): "CONTROL SERVER",
            ("SERVER", "ALTER ANY LOGIN"): "ALTER ANY LOGIN",
            ("SERVER", "IMPERSONATE ANY LOGIN"): "IMPERSONATE ANY LOGIN",
            ("SERVER", "TAKE OWNERSHIP"): "TAKE OWNERSHIP",
            ("DATABASE", "CONTROL"): "CONTROL DATABASE",
            ("DATABASE", "CONTROL DATABASE"): "CONTROL DATABASE",
            ("DATABASE", "TAKE OWNERSHIP"): "TAKE OWNERSHIP",
            ("DATABASE", "IMPERSONATE"): "IMPERSONATE",
        }
        # Require a positive database capability from the same untruncated result.
        # CREATE TABLE and all other CREATE rights are rejected below at database scope.
        database_connect = any(
            row.get("scope") == "DATABASE" and row.get("source_type") == "EFFECTIVE"
            and row.get("permission_name") == "CONNECT"
            for row in permissions
        )
        guest_rights: list[str] = []
        # Prefer attributable grants when the same right also appears via fn_my_permissions.
        for row in sorted(permissions, key=lambda r: r.get("source_type") == "EFFECTIVE"):
            scope = str(row.get("scope", "")).upper()
            name = str(row.get("permission_name", "")).upper()
            source_type = str(row.get("source_type", "")).upper()
            if source_type not in {"EXPLICIT", "INHERITED", "EFFECTIVE"} or not (
                row.get("scope") and row.get("permission_name")
            ):
                raise ToolkitError("PreflightIncomplete", "Invalid SQL Server permission evidence.")
            # Only the built-in owner's effective rights on the empty master.guest schema.
            # Other schemas and token grants remain separate rows in monitor_permissions.
            if (
                scope == "SCHEMA" and source_type == "EFFECTIVE"
                and row.get("object_name") == "[guest]"
                and row.get("empty_master_guest_owner") == 1
                and database_connect and not unknown_roles
                and name in {
                    "INSERT", "UPDATE", "DELETE", "ALTER", "CONTROL", "TAKE OWNERSHIP",
                    "CREATE SEQUENCE",
                }
            ):
                guest_rights.append(name)
                continue
            source_name = str(row.get("source_name", "unknown source"))
            object_name = str(row.get("object_name") or "")
            object_type = str(row.get("object_type") or "")
            principal = source_name.casefold()
            object_key = object_name.replace("[", "").replace("]", "").casefold()
            public_inherited = source_type == "INHERITED" and principal == "public"
            execute_risk = False
            if name == "EXECUTE" and source_type in {"EXPLICIT", "INHERITED"}:
                execute_risk = scope in {"DATABASE", "SCHEMA"} and not public_inherited
                if scope == "OBJECT":
                    dangerous_modules = {
                        "sys.sp_addsrvrolemember", "sys.sp_droprolemember",
                        "sys.sp_dropsrvrolemember", "sys.sp_addrolemember",
                        "sys.sp_addlogin", "sys.sp_droplogin",
                        "sys.sp_adduser", "sys.sp_grantdbaccess",
                    }
                    execute_as = row.get("execute_as_principal_id")
                    execute_risk = (
                        (object_key in dangerous_modules and not public_inherited)
                        or execute_as is not None
                        or (not object_key.startswith("sys.") and not public_inherited)
                    )
            clearly_risky = (
                name in {
                    "INSERT", "UPDATE", "DELETE", "ALTER", "DELEGATION",
                    "CONTROL", "TAKE OWNERSHIP", "IMPERSONATE", "SHUTDOWN",
                    "BACKUP DATABASE", "BACKUP LOG", "CHECKPOINT", "KILL DATABASE CONNECTION",
                    "ADMINISTER BULK OPERATIONS", "ADMINISTER DATABASE BULK OPERATIONS",
                    "EXTERNAL ACCESS ASSEMBLY", "UNSAFE ASSEMBLY", "SEND", "RECEIVE",
                    "EXECUTE ANY EXTERNAL SCRIPT", "EXECUTE ANY EXTERNAL ENDPOINT", "ENABLE LEDGER",
                }
                or name.startswith(("ALTER ", "CREATE ", "DROP "))
            )
            if (scope, name) in high_risk or clearly_risky or execute_risk:
                display_name = high_risk.get((scope, name), name)
                trigger_reason = {
                    "type": "server_permission" if scope == "SERVER" else "database_permission",
                    "name": display_name,
                    "source": source_type.lower(),
                    "principal": "unknown" if source_type == "EFFECTIVE" else source_name,
                    "scope": scope,
                }
                if object_name:
                    trigger_reason["object"] = object_name
                if object_type:
                    trigger_reason["object_type"] = object_type
                raise ToolkitError(
                    "PrivilegedAccount",
                    f"{source_type.title()} high-risk permission detected: {display_name}.",
                    trigger_reason=trigger_reason,
                )
        if unknown_roles:
            adapter.privilege_classification = {
                "classification": "UNKNOWN", "unknown_membership_checks": unknown_roles,
            }
            raise ToolkitError(
                "PrivilegeClassificationUnknown",
                "SQL Server 关键角色或所有权未能核实，已停止准入。",
                trigger_reason={"type": "membership_unknown", "name": ", ".join(unknown_roles)},
            )
        explicit = sorted({str(row.get("permission_name")) for row in permissions
                           if row.get("source_type") == "EXPLICIT"})
        adapter.privilege_classification = {
            "high_risk_server_roles": [],
            "high_risk_server_permissions": [],
            "high_risk_database_roles": [],
            "database_ownership": [],
            "explicit_permissions": explicit,
            "unknown_membership_checks": unknown_roles,
            "classification": "MONITORING_ACCOUNT",
            "warning": bool(guest_rights),
        }
        if guest_rights:
            message = "已按例外允许 master 的共享 guest 身份访问空 [guest] 架构。"
            if "CREATE SEQUENCE" in guest_rights:
                message += "该身份可创建持久序列。"
            adapter.privilege_classification.update(
                master_guest_rights=sorted(guest_rights),
                master_guest_warning=message + "请保持该架构为空，勿存放业务对象。",
            )
        major = account.get("major_version")
        if not isinstance(major, int) or major < 10:
            raise ToolkitError("UnsupportedVersion", "SQL Server 2008 R2 or later is required.")
        server_info = probe("server_info")
        info = server_info.rows
        if not info or not isinstance(info[0].get("product_version"), str):
            raise ToolkitError("PreflightIncomplete", "Basic instance information is unavailable.")
        adapter._version = str(info[0]["product_version"])
        for field in ("sessions_database_id", "sessions_open_transaction_count"):
            if account.get(field) not in (0, 1):
                raise ToolkitError(
                    "PreflightIncomplete", "Session column capability information is unavailable."
                )
        adapter.capabilities = ServerCapabilities(
            adapter._version,
            bool(account["sessions_database_id"]),
            bool(account["sessions_open_transaction_count"]),
        )
        return server_info
