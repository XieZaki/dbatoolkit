"""Interpret the current MySQL account grants without treating broad SELECT as admin."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

# Recognized reads are not a recommendation to grant every one of them.
READ_PRIVILEGES = frozenset({
    "USAGE", "SELECT", "SHOW VIEW", "SHOW DATABASES", "PROCESS", "REPLICATION CLIENT",
    "SHOW_ROUTINE", "SENSITIVE_VARIABLES_OBSERVER",
})
HIGH_RISK_PRIVILEGES = frozenset({
    "ALL", "ALL PRIVILEGES", "SUPER", "SYSTEM_USER", "CONNECTION_ADMIN", "CREATE USER",
    "GRANT OPTION", "SHUTDOWN", "FILE", "RELOAD", "SYSTEM_VARIABLES_ADMIN",
    "SESSION_VARIABLES_ADMIN", "ROLE_ADMIN", "BACKUP_ADMIN", "BINLOG_ADMIN",
    "CLONE_ADMIN", "ENCRYPTION_KEY_ADMIN", "PERSIST_RO_VARIABLES_ADMIN",
    "REPLICATION_SLAVE_ADMIN", "RESOURCE_GROUP_ADMIN", "SET_USER_ID",
    "XA_RECOVER_ADMIN", "APPLICATION_PASSWORD_ADMIN", "AUTHENTICATION_POLICY_ADMIN",
    "GROUP_REPLICATION_ADMIN", "TABLE_ENCRYPTION_ADMIN", "TELEMETRY_LOG_ADMIN",
    "LOCK TABLES", "PROXY", "CREATE ROLE", "DROP ROLE", "CREATE TABLESPACE",
    "REPLICATION SLAVE", "REPLICATION_APPLIER", "GROUP_REPLICATION_STREAM",
    "INNODB_REDO_LOG_ARCHIVE", "INNODB_REDO_LOG_ENABLE", "BINLOG_ENCRYPTION_ADMIN",
    "FLUSH_OPTIMIZER_COSTS", "FLUSH_PRIVILEGES", "FLUSH_STATUS", "FLUSH_TABLES",
    "FLUSH_USER_RESOURCES", "OPTIMIZE_LOCAL_TABLE", "RESOURCE_GROUP_USER",
    "AUDIT_ADMIN", "AUDIT_ABORT_EXEMPT", "FIREWALL_ADMIN", "FIREWALL_EXEMPT",
    "FIREWALL_USER", "MASKING_DICTIONARIES_ADMIN", "PASSWORDLESS_USER_ADMIN",
    "SET_ANY_DEFINER", "ALLOW_NONEXISTENT_DEFINER", "NDB_STORED_USER",
    "TP_CONNECTION_ADMIN", "VERSION_TOKEN_ADMIN", "TRANSACTION_GTID_TAG", "SKIP_QUERY_REWRITE",
})
WRITE_PRIVILEGES = frozenset({
    "INSERT", "UPDATE", "DELETE", "CREATE", "DROP", "ALTER", "EXECUTE", "TRIGGER",
    "INDEX", "CREATE ROUTINE", "ALTER ROUTINE", "EVENT", "CREATE TEMPORARY TABLES",
    "CREATE VIEW",
})


@dataclass(frozen=True)
class MySQLGrant:
    privileges: tuple[str, ...]
    scope: str
    grant_option: bool
    role_grant: bool
    dynamic_privilege: bool = False
    scope_type: str = "UNKNOWN"
    database: str | None = None
    object: str | None = None


# SHOW GRANTS quotes identifiers independently. Never split inside a quoted
# identifier, account or column list (including names containing ON and TO).
_IDENTIFIER = r'(?:`(?:``|[^`])+`|"(?:""|[^"])+"|(?![0-9]+\b)[\w$]+)'
_ACCOUNT_PART = rf"""(?:{_IDENTIFIER}|'(?:''|\\.|[^'\\])+')"""
_ACCOUNT = rf"{_ACCOUNT_PART}(?:\s*@\s*{_ACCOUNT_PART})?"
_ITEM = re.compile(
    rf"(?P<name>[A-Z][A-Z_0-9]*(?:\s+(?!ON\b|TO\b)[A-Z][A-Z_0-9]*)*)"
    rf"(?:\s*\(\s*(?P<columns>{_IDENTIFIER}(?:\s*,\s*{_IDENTIFIER})*)\s*\))?"
    r"(?:\s*(?P<more>,)\s*|\s+(?P<end>ON|TO)\s+)", re.I,
)
_TARGET = re.compile(
    rf"(?:(?P<kind>TABLE|PROCEDURE|FUNCTION)\s+)?"
    rf"(?P<scope>(?P<db>{_IDENTIFIER}|\*)\s*\.\s*(?P<obj>{_IDENTIFIER}|\*))\s+TO\s+",
    re.I,
)
_RECIPIENT = re.compile(rf"(?P<user>{_ACCOUNT})(?P<option>\s+WITH\s+GRANT\s+OPTION)?", re.I)
_ROLE = re.compile(
    rf"{_ACCOUNT}(?:\s*,\s*{_ACCOUNT})*\s+TO\s+{_ACCOUNT}(?:\s+WITH\s+ADMIN\s+OPTION)?", re.I,
)
_RESTRICTION = re.compile(
    rf"REVOKE\s+[A-Z_]+(?:\s+[A-Z_]+)*(?:\s*,\s*[A-Z_]+(?:\s+[A-Z_]+)*)*"
    rf"\s+ON\s+{_IDENTIFIER}\s*\.\s*\*\s+FROM\s+{_ACCOUNT}\s*;?", re.I,
)
_INVALID_GRANT = MySQLGrant((), "unknown", False, False)


def _identifier_value(token: str) -> str:
    if token[0] in '`"':
        return token[1:-1].replace(token[0] * 2, token[0])
    return token


def parse_mysql_grant(statement: str) -> MySQLGrant:
    """Consume exactly one server grant. Unsupported syntax is not read evidence."""
    line = statement.strip().removesuffix(";").rstrip()
    start = re.match(r"GRANT\s+", line, re.I)
    if not start or "\x00" in line:
        return _INVALID_GRANT
    pos = start.end()
    names: list[str] = []
    columns = False
    while True:
        item = _ITEM.match(line, pos)
        if not item:
            if not names and _ROLE.fullmatch(line, pos):
                return MySQLGrant((), "role", False, True)
            return _INVALID_GRANT
        name = " ".join(item["name"].upper().split())
        if item["columns"]:
            if name not in {"SELECT", "UPDATE", "INSERT", "REFERENCES"}:
                return _INVALID_GRANT
            columns = True
        names.append(name)
        pos = item.end()
        if not item["more"]:
            break

    dynamic = item["end"].upper() == "TO"
    database = object_name = None
    if dynamic:
        scope, scope_type = "global", "UNKNOWN"
    elif names == ["PROXY"]:
        proxy = re.match(rf"({_ACCOUNT})\s+TO\s+", line[pos:], re.I)
        if not proxy:
            return _INVALID_GRANT
        scope, scope_type = proxy[1], "PROXY"
        pos += proxy.end()
    else:
        target = _TARGET.match(line, pos)
        if not target:
            return _INVALID_GRANT
        scope = target["scope"]
        database = _identifier_value(target["db"])
        object_name = _identifier_value(target["obj"])
        pos = target.end()
        if target["db"] == "*":
            if target["obj"] != "*":
                return _INVALID_GRANT
            scope_type = "GLOBAL"
        elif target["obj"] == "*":
            scope_type = "DATABASE"
        else:
            scope_type = "TABLE"
        if columns:
            if scope_type != "TABLE":
                return _INVALID_GRANT
            scope_type = "COLUMN"
        if (target["kind"] or "").upper() in {"FUNCTION", "PROCEDURE"}:
            if scope_type != "TABLE" or not set(names) <= {"ALTER ROUTINE", "EXECUTE"}:
                return _INVALID_GRANT
            scope_type = "ROUTINE"

    recipient = _RECIPIENT.fullmatch(line, pos)
    if not recipient:
        return _INVALID_GRANT
    return MySQLGrant(tuple(dict.fromkeys(names)), scope, bool(recipient["option"]), False,
                      dynamic, scope_type, database, object_name)


def classify_mysql_grants(
    statements: Iterable[str], current_user: str, active_roles: str | None,
) -> dict[str, object]:
    """Classify account safety; this does not assess diagnostic feature readiness."""
    high_risk: list[dict[str, str]] = []
    write_grants: list[dict[str, str]] = []
    has_role = False
    unknown_dynamic: list[str] = []
    inspected = False
    for statement in statements:
        # MySQL partial revokes only restrict a global grant. Never subtract a
        # write privilege from the account's risk outside the restricted schema.
        if _RESTRICTION.fullmatch(statement.strip()):
            continue
        inspected = True
        grant = parse_mysql_grant(statement)
        if grant.role_grant:
            has_role = True
            continue
        if grant.scope_type == "UNKNOWN":
            unknown_dynamic.extend(grant.privileges or ("UNPARSED_GRANT",))
            continue
        for privilege in grant.privileges:
            if privilege in HIGH_RISK_PRIVILEGES:
                high_risk.append({"privilege": privilege, "scope": grant.scope,
                                  "source": "explicit", "principal": current_user})
            elif privilege in WRITE_PRIVILEGES:
                write_grants.append({"privilege": privilege, "scope": grant.scope,
                                     "source": "explicit", "principal": current_user})
            elif privilege not in READ_PRIVILEGES:
                # SHOW GRANTS can also return dynamic privileges with ON *.*.
                unknown_dynamic.append(privilege)

        if grant.grant_option:
            high_risk.append({"privilege": "GRANT OPTION", "scope": grant.scope,
                              "source": "explicit", "principal": current_user})

    if not inspected:
        unknown_dynamic.append("NO_GRANT_EVIDENCE")
    active = (active_roles or "NONE").strip().upper()
    unknown_roles = has_role or active not in {"", "NONE"}
    classification = ("PRIVILEGED" if high_risk else "UNKNOWN"
                      if unknown_roles or unknown_dynamic else "NON_PRIVILEGED")
    return {"classification": classification,
            "high_risk_privileges": high_risk,
            "write_privileges": write_grants,
            "active_roles": active_roles or "NONE",
            "role_grants_present": has_role,
            "unclassified_dynamic_privileges": unknown_dynamic,
            "current_user": current_user}


def mysql_grant_risk(grant: MySQLGrant) -> str | None:
    if grant.scope_type == "UNKNOWN":
        return "UNKNOWN"
    if grant.grant_option or any(privilege in HIGH_RISK_PRIVILEGES for privilege in grant.privileges):
        return "PRIVILEGED"
    if any(privilege in WRITE_PRIVILEGES for privilege in grant.privileges):
        return "WRITE_CAPABILITY"
    if not grant.privileges or not READ_PRIVILEGES.issuperset(grant.privileges):
        return "UNKNOWN"
    return None


def split_current_user(current_user: str) -> tuple[str, str] | None:
    """Split the canonical CURRENT_USER() user@host identity."""
    if "@" not in current_user:
        return None
    username, host = current_user.split("@", 1)
    username = username.strip(" `'")
    host = host.strip(" `'")
    if not username or not host or "\x00" in username + host:
        return None
    return username, host
