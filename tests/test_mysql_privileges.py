from __future__ import annotations

import pytest

from dba.mysql_privileges import classify_mysql_grants, mysql_grant_risk, parse_mysql_grant

ACCOUNT = "dba_monitor@%"


def classify(*grants: str, roles: str = "NONE") -> dict[str, object]:
    return classify_mysql_grants(grants, ACCOUNT, roles)


@pytest.mark.regression
def test_read_only_grants_are_not_misclassified_as_admin() -> None:
    result = classify(
        "GRANT SELECT ON *.* TO `dba_monitor`@`%`",
        "GRANT PROCESS ON *.* TO `dba_monitor`@`%`",
    )
    assert result["classification"] == "NON_PRIVILEGED"
    assert result["write_privileges"] == []


@pytest.mark.parametrize("grant", [
    "GRANT ALL PRIVILEGES ON *.* TO `dba_monitor`@`%`",
    "GRANT SUPER ON *.* TO `dba_monitor`@`%`",
    "GRANT SYSTEM_USER ON *.* TO `dba_monitor`@`%`",
    "GRANT CONNECTION_ADMIN ON *.* TO `dba_monitor`@`%`",
    "GRANT CREATE USER ON *.* TO `dba_monitor`@`%`",
    "GRANT SELECT ON *.* TO `dba_monitor`@`%` WITH GRANT OPTION",
])
def test_high_risk_privileges_are_explicitly_classified(grant: str) -> None:
    result = classify(grant)
    assert result["classification"] == "PRIVILEGED"
    assert result["high_risk_privileges"]


@pytest.mark.parametrize("name", [
    "LOCK TABLES", "CREATE ROLE", "DROP ROLE", "CREATE TABLESPACE", "PROXY",
    "FLUSH_TABLES", "FLUSH_STATUS", "REPLICATION SLAVE", "REPLICATION_APPLIER",
    "INNODB_REDO_LOG_ENABLE", "AUDIT_ADMIN", "RESOURCE_GROUP_USER", "SET_ANY_DEFINER",
])
def test_operational_grants_are_not_monitoring_privileges(name: str) -> None:
    scope = "'other'@'%'" if name == "PROXY" else "*.*"
    statement = f"GRANT {name} ON {scope} TO 'monitor'@'localhost'"
    result = classify(statement)
    assert result["classification"] == "PRIVILEGED"
    assert result["high_risk_privileges"] == [
        {"privilege": name, "scope": scope, "source": "explicit", "principal": ACCOUNT},
    ]
    assert mysql_grant_risk(parse_mysql_grant(statement)) == "PRIVILEGED"


@pytest.mark.parametrize("privileges", [
    "USAGE", "PROCESS, REPLICATION CLIENT, SHOW DATABASES", "SHOW_ROUTINE",
    "SELECT, SHOW VIEW", "SELECT (`LOCK TABLES`, `x, UPDATE, y`, `a ON b`, `c``)`)",
])
def test_readonly_privilege_names_and_quoted_columns(privileges: str) -> None:
    statement = f"GRANT {privileges} ON `db`.`t` TO 'monitor'@'localhost'"
    assert mysql_grant_risk(parse_mysql_grant(statement)) is None
    assert classify(statement)["classification"] == "NON_PRIVILEGED"
    assert classify(statement)["write_privileges"] == []


def test_write_capability_is_reported_separately_from_admin_classification() -> None:
    result = classify("GRANT INSERT ON `app`.* TO `dba_monitor`@`%`")
    assert result["classification"] == "NON_PRIVILEGED"
    writes = result["write_privileges"]
    assert isinstance(writes, list)
    assert writes[0]["privilege"] == "INSERT"
    assert writes[0]["scope"] == "`app`.*"


def test_role_grants_and_unknown_active_roles_fail_closed() -> None:
    result = classify("GRANT `monitor_role` TO `dba_monitor`@`%`", roles="monitor_role")
    assert result["classification"] == "UNKNOWN"
    assert result["role_grants_present"] is True


def test_unknown_dynamic_privilege_is_not_assumed_safe() -> None:
    result = classify("GRANT FUTURE_DYNAMIC_PRIVILEGE TO `dba_monitor`@`%`")
    assert result["classification"] == "UNKNOWN"
    assert result["unclassified_dynamic_privileges"] == ["FUTURE_DYNAMIC_PRIVILEGE"]


def test_partial_read_is_not_whole_table_evidence() -> None:
    grant = parse_mysql_grant("GRANT SELECT (`a`, `b`) ON `db`.`t` TO `monitor`@`%`")
    assert grant.scope_type == "COLUMN"
    assert grant.privileges == ("SELECT",)
    assert parse_mysql_grant("GRANT SELECT ON `db`.`t` TO `monitor`@`%`").scope_type == "TABLE"


def test_partial_revokes_do_not_hide_writes_or_create_false_risk() -> None:
    restriction = "REVOKE SELECT ON `private`.* FROM `monitor`@`%`"
    assert classify(restriction)["classification"] == "UNKNOWN"
    assert classify("GRANT SELECT ON *.* TO `monitor`@`%`", restriction)[
        "classification"
    ] == "NON_PRIVILEGED"
    result = classify("GRANT UPDATE ON *.* TO `monitor`@`%`",
                      "REVOKE UPDATE ON `private`.* FROM `monitor`@`%`")
    assert result["write_privileges"] == [
        {"privilege": "UPDATE", "scope": "*.*", "source": "explicit", "principal": ACCOUNT},
    ]


def test_grant_parser_retains_scope_and_grant_option_for_account_safety() -> None:
    grant = parse_mysql_grant("GRANT SELECT ON *.* TO `dba_monitor`@`%` WITH GRANT OPTION")
    assert grant.privileges == ("SELECT",)
    assert grant.scope == "*.*"
    assert grant.grant_option is True


@pytest.mark.parametrize("grant", [
    "GRANT SELECT ON broken TO m", "GRANT SELECT ON db.t TO m WITH GARBAGE",
    "GRANT SELECT ON *.t TO m", "GRANT SELECT ON db..t TO m", "GRANT SELECT ON .t TO m",
    "GRANT SELECT ON db.t.extra TO m", "GRANT SELECT ON db.t TO m@",
    "GRANT SELECT ON db.t TO @host", "GRANT SELECT ON db.t TO a@b@c",
    "GRANT SELECT ON db.t TO 'broken", "GRANT SELECT ON db.t TO 'm'@'h' trailing",
    "GRANT SELECT ON db.t TO m, n", "GRANT SELECT ON db.t TO m; GRANT UPDATE ON db.t TO m",
    "GRANT SELECT ON `bad.db.t TO m", "GRANT SELECT (a,) ON db.t TO m",
    "GRANT SELECT (a) ON broken TO m", "GRANT SELECT (a) ON db.* TO m",
    "GRANT SELECT, ON db.t TO m", "GRANT SELECT TO m", "GRANT FUTURE_ADMIN ON *.* TO m",
    "GRANT INSERT TO m", "GRANT LOCK TABLES TO m",
    "GRANT SELECT ON db.t TO m WITH GRANT OPTION trailing",
    "GRANT `r`@`%` TO `m`@`%` WITH ADMIN OPTION", "REVOKE invalid",
])
def test_invalid_grant_is_never_read_evidence(grant: str) -> None:
    assert classify("GRANT USAGE ON *.* TO m", grant)["classification"] == "UNKNOWN"
    assert mysql_grant_risk(parse_mysql_grant(grant)) == "UNKNOWN"


@pytest.mark.parametrize("statement,kind,db,obj", [
    ("GRANT SELECT ON `db.a`.`t``b` TO `m``n`@`%`", "TABLE", "db.a", "t`b"),
    ("GRANT SELECT ON `d  b`.`ON TO WITH GRANT OPTION` TO 'O''Brien'@'localhost'",
     "TABLE", "d  b", "ON TO WITH GRANT OPTION"),
    ("GRANT SELECT ON `监控库`.`会话, 详情` TO '用户'@'10.%'", "TABLE", "监控库", "会话, 详情"),
    (r"GRANT SELECT ON `performance\_schema`.* TO 'm'@'%'", "DATABASE", r"performance\_schema", "*"),
    ("GRANT SELECT ON `*`.`*` TO 'm'@'h'", "TABLE", "*", "*"),
    ("GRANT SELECT ON TABLE db.t TO m;", "TABLE", "db", "t"),
    ('GRANT SELECT ON "my.db"."t""x" TO "m"@"localhost"', "TABLE", "my.db", 't"x'),
    ("GRANT PROCESS, REPLICATION CLIENT ON *.* TO `monitor`@`%`", "GLOBAL", "*", "*"),
    ("GRANT SELECT (`x TO y`,`z`) ON `db`.`t` TO m", "COLUMN", "db", "t"),
])
def test_complete_mysql_grant_preserves_identifiers(
    statement: str, kind: str, db: str, obj: str,
) -> None:
    grant = parse_mysql_grant(statement)
    assert (grant.scope_type, grant.database, grant.object) == (kind, db, obj)
    assert classify(statement)["classification"] == "NON_PRIVILEGED"
    assert mysql_grant_risk(grant) is None
