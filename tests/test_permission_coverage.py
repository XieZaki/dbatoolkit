"""Offline permission contract. Historical evidence is not a current grant list."""

import csv
import hashlib
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest

from dba.database_errors import normalize_oracle_error
from dba.mysql_privileges import classify_mysql_grants
from dba.oracle import _driver_error
from dba.slow_profiles import SLOW_SQL_PROFILES
from dba.sqlserver_disk_growth import sqlserver_vlf_supported

ROOT = Path(__file__).resolve().parents[1]
GUIDE = (ROOT / "docs/DATABASE_PERMISSIONS.md").read_text(encoding="utf-8")
CURRENT, HISTORY = GUIDE.split("## 历史验收原文")


def test_matrix_covers_exact_registry_pairs_and_slow_routes() -> None:
    with (ROOT / "docs/PERMISSION_MATRIX.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    index = {(row["数据库"], row["脚本"]): row for row in rows}
    assert len(index) == len(rows)
    for suffix in ("sql", "yaml"):
        files = list((ROOT / "sql").glob(f"*/*.{suffix}"))
        assert set(index) == {(file.parent.name, file.stem) for file in files}
        for file in files:
            row = index[file.parent.name, file.stem]
            assert row[f"{suffix.upper()}_SHA256"] == hashlib.sha256(file.read_bytes()).hexdigest()
            assert row["采集入口"] and row["SQL_Profile"] and row["执行条件"]
    for profile, routes in SLOW_SQL_PROFILES.items():
        engine = next(db for db in ("mysql", "oracle", "postgresql", "sqlserver")
                      if profile.startswith("pg" if db == "postgresql" else db))
        for script in routes.values():
            assert profile in index[engine, script]["SQL_Profile"].split(" / ")
    assert index["sqlserver", "version_probe"]["采集类别"] == "验收专用"
    assert "oracle11gr2_slow" not in index["oracle", "blocking"]["SQL_Profile"]
    assert index["oracle", "blocking_basic"]["直接对象或语句"] == "v$session"


def test_oracle_current_read_scope_and_historical_grants() -> None:
    assert "V_$LOCKED_OBJECT" in HISTORY and "ORA-00942" in HISTORY
    assert "V_$LOCKED_OBJECT" not in CURRENT and "V$LOCKED_OBJECT" not in CURRENT
    scripts = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "sql/oracle").glob("*.sql"))
    views = {name.upper().replace("V$", "V_$") for name in
             re.findall(r"\b(?:v_?\$|dba_)[a-z_]+\b", scripts, re.I) if name.lower() != "dba_text_chars"}
    assert set(re.findall(r"^GRANT SELECT ON SYS\.(\S+) TO dba_monitor;", CURRENT, re.M)) == views
    for name in views:
        assert f"FROM SYS.{name} " in CURRENT
        assert f"REVOKE SELECT ON SYS.{name} FROM dba_monitor;" in CURRENT
    assert "ALL_OBJECTS" in CURRENT and "GRANT SELECT ON SYS.DBA_OBJECTS" not in CURRENT


@pytest.mark.parametrize("name", [
    '"SYS"."V_$RESOURCE_LIMIT"', "V$SESSTAT", "SYS.V_$STATNAME", "SYS.DBA_EXTENTS",
    "DBA_FREE_SPACE", "V_$TEMPSEG_USAGE", "V_$DATAGUARD_PROCESS", "SYS.V_$LOCK",
])
def test_oracle_named_view_unavailable_is_not_proof_of_denial(name: str) -> None:
    message = f"ORA-00942: table or view {name} does not exist"
    detail = normalize_oracle_error(RuntimeError(message))
    assert detail.vendor_code == "ORA-00942" and name in detail.message
    assert detail.classification == "MONITORING_OBJECT_UNAVAILABLE"
    assert detail.error_category == "SQL_EXECUTION_ERROR"
    assert detail.guidance and all(term in detail.guidance for term in ("版本", "存在", "权限"))


@pytest.mark.parametrize("name", [
    "", "APP.V_$SESSTAT", '"OTHER"."DBA_EXTENTS"', "DBA_EXTENTS_EXTRA", "SYS.V_$LOCKED_OBJECT",
    "\nORA-06512: at SYS.V_$SESSION",
])
def test_oracle_ambiguous_00942_does_not_suggest_an_object_grant(name: str) -> None:
    detail = normalize_oracle_error(RuntimeError(f"ORA-00942: table or view does not exist {name}"))
    assert detail.classification == "UNKNOWN" and detail.guidance is None
    assert detail.error_category == "SQL_EXECUTION_ERROR"


@pytest.mark.parametrize("name", ["", ' "SYS"."V_$RESOURCE_LIMIT"'])
def test_oracle_numeric_942_preserves_message_without_assuming_denial(name: str) -> None:
    message = f"ORA-00942: table or view{name} does not exist"
    error = _driver_error(RuntimeError(SimpleNamespace(code=942, message=message)), "Query")
    assert error.error_type == "CapabilityUnavailable" and error.error_category == "SQL_EXECUTION_ERROR"
    assert message in str(error) and "denied operation" not in str(error)
    if name:
        assert "docs/DATABASE_PERMISSIONS.md" in str(error)
    else:
        assert str(error) == message


def test_vlf_permission_templates_are_version_scoped() -> None:
    assert not sqlserver_vlf_supported("13.0.5025.0")
    assert not sqlserver_vlf_supported("12.0.6000.0")
    assert all(sqlserver_vlf_supported(v) for v in ("13.0.5026.0", "14.0", "15.0", "16.0"))
    legacy, modern = CURRENT.split("#### SQL Server 2022")
    assert "VIEW DATABASE PERFORMANCE STATE" not in legacy
    assert "HAS_PERMS_BY_NAME(NULL, NULL, 'VIEW SERVER STATE')" in legacy
    assert "REVOKE VIEW SERVER STATE FROM" in legacy
    assert "HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DATABASE PERFORMANCE STATE')" in modern
    assert "REVOKE VIEW DATABASE PERFORMANCE STATE FROM" in modern
    batch = modern.split("DBA 批量审查模板")[1].split("</details>")[0]
    assert "VIEW DATABASE PERFORMANCE STATE" not in batch and batch.count("AND name IN (") == 2


def test_mysql_observer_is_separate_from_production_table_allowlist() -> None:
    production, observer = CURRENT.split("### MySQL 8.4 SELECT 超时验收观察账号")
    observer = observer.split("### 会话超时")[0]
    required = {"threads", "events_statements_current", "events_statements_history",
                "setup_consumers", "setup_instruments"}
    tables = {table for p in (ROOT / "sql/mysql").glob("*.sql")
              for table in re.findall(r"performance_schema\.(\w+)", p.read_text(encoding="utf-8").lower())}
    for section, expected in ((production, tables), (observer, required)):
        for action in ("GRANT", "REVOKE"):
            assert set(re.findall(rf"^{action} SELECT ON performance_schema\.(\S+)", section, re.M)) == expected
        assert all(f"SELECT 1 FROM performance_schema.{table} LIMIT 0;" in section for table in expected)
    assert "history_long" in observer and "GRANT PROCESS" not in observer
    assert "GRANT REPLICATION CLIENT" not in observer


def test_mysql_monitor_schema_is_literal_select_only_and_not_for_observers() -> None:
    mysql = CURRENT.split("## MySQL\n")[1].split("## PostgreSQL\n")[0]
    observer = mysql.split("### MySQL 8.4 SELECT 超时验收观察账号")[1]
    account = "'dba_monitor'@'<toolkit_client_host>';"
    target = r"`performance\_schema`.*"
    for action, direction in (("GRANT", "TO"), ("REVOKE", "FROM")):
        line = f"{action} SELECT ON {target} {direction} {account}"
        assert line in mysql and line not in observer
    grants = [line for line in mysql.splitlines() if line.startswith("GRANT ")]
    assert [line for line in grants if ".* " in line] == [
        f"GRANT PROCESS ON *.* TO {account}",
        f"GRANT REPLICATION CLIENT ON *.* TO {account}",
        f"GRANT SELECT ON {target} TO {account}",
    ]
    summary = classify_mysql_grants(grants, "dba_monitor@host", "NONE")
    assert summary["classification"] == "NON_PRIVILEGED"
    assert summary["write_privileges"] == [] and summary["high_risk_privileges"] == []
    assert "WITH GRANT OPTION" not in mysql.upper()
    assert "LOCK TABLES" in mysql
    assert all(line.startswith(("GRANT SELECT ON ", "GRANT PROCESS ON ", "GRANT REPLICATION CLIENT ON "))
               for line in grants)


def test_effective_read_roles_do_not_introduce_management_grants() -> None:
    sqlserver, remainder = CURRENT.split("## SQL Server\n")[1].split("## Oracle\n")
    oracle = remainder.split("## MySQL\n")[0]
    pg = remainder.split("## PostgreSQL\n")[1].split("## Registry 以外")[0]
    assert "IS_SRVROLEMEMBER('##MS_ServerPerformanceStateReader##')" in sqlserver
    assert "##MS_ServerPerformanceStateReader##" not in sqlserver.split("#### SQL Server 2022")[0]
    assert "SELECT_CATALOG_ROLE" in oracle and "GRANT SELECT_CATALOG_ROLE" not in oracle
    for role in ("pg_monitor", "pg_read_all_stats"):
        assert f"pg_has_role(current_user,'{role}','USAGE')" in pg
        assert f"GRANT {role} TO dba_monitor;" in pg
        assert f"REVOKE {role} FROM dba_monitor;" in pg
    assert "AS can_create_temp" in pg and "AS can_create_schema" in pg
    for block in re.findall(r"```sql\n(.*?)```", pg, re.S):
        assert not ("GRANT pg_monitor " in block and "GRANT pg_read_all_stats " in block)
    allowed = (
        r"VIEW (?:ANY DATABASE|(?:SERVER|DATABASE)(?: PERFORMANCE)? STATE|DEFINITION)|CONNECT"
        r"|CREATE SESSION|SELECT ON SYS\.[A-Z_$]+|SELECT ON OBJECT::\[dbo\]\.\[backupset\]"
        r"|CONNECT ON DATABASE <database_name>|pg_monitor|pg_read_all_stats"
        r'|USAGE ON SCHEMA (?:public|"实际扩展模式")|SELECT ON public\.pg_stat_statements(?:_info)?'
        r'|EXECUTE ON FUNCTION "实际扩展模式"\.pgstattuple_approx\(regclass\)'
    )
    for grant in re.findall(r"^GRANT .+$", sqlserver + oracle + pg, re.M):
        assert re.fullmatch(rf"GRANT (?:{allowed}) TO (?:dba_monitor|\[dba_monitor\]);", grant), grant


def test_preflight_uses_existing_read_only_sources_and_preserves_monitor_roles() -> None:
    pg = (ROOT / "sql/postgresql/preflight.sql").read_text(encoding="utf-8")
    assert "pg_catalog.pg_has_role(r.oid, 'MEMBER')" in pg
    assert all(f"'{role}'" in pg for role in (
        "pg_write_all_data", "pg_execute_server_program", "pg_signal_backend", "pg_maintain",
    ))
    assert "pg_monitor" not in pg and "pg_read_all_stats" not in pg
    assert "grantee = 0 AND privilege_type = 'TEMPORARY'" in pg
    assert "privilege_type = 'TEMPORARY' AND grantee <> 0" in pg
    assert "pg_catalog.acldefault('d', datdba)" in pg
    for source in ("n.nspacl", "c.relacl", "t.attacl"):
        assert f"pg_catalog.aclexplode({source})" in pg
    assert "a.privilege_type <> 'SELECT' OR a.is_grantable" in pg
    assert "c.relowner IN" in pg and "n.nspowner IN" in pg
    assert "UNION ALL SELECT 0::oid" in pg and "admin_option" in pg
    assert "public." not in pg.lower()
    oracle = (ROOT / "sql/oracle/preflight_privileges.sql").read_text(encoding="utf-8")
    assert "FROM user_sys_privs WHERE admin_option = 'YES'" in oracle
    assert "FROM user_col_privs_recd" in oracle and "grantable = 'YES'" in oracle
    assert "s.sequence_owner = p.owner AND s.sequence_name = p.table_name" in oracle
    assert "nextval" not in oracle.lower() and not oracle.rstrip().endswith(";")
    server = (ROOT / "sql/sqlserver/monitor_capabilities.sql").read_text(encoding="utf-8")
    assert all(token in server for token in (
        "sys.login_token", "sys.user_token", "'db_datawriter'", "'bulkadmin'", "'db_ddladmin'",
    ))
    assert server.count("NOT IN ('DENY ONLY', 'AUTHENTICATOR')") == 2
    assert "##MS_ServerPerformanceStateReader##" not in server and "db_datareader" not in server


def test_read_templates_stop_at_whole_tables_or_views() -> None:
    assert "整表、整视图读取权限" in CURRENT
    for line in CURRENT.splitlines():
        if line.startswith(("GRANT ", "REVOKE ")):
            assert not re.search(r"\b(?:SELECT|READ)\s*\(", line, re.I)
            assert not re.search(r"\b(?:SELECT|READ) ON [^\s(]+\s*\(", line, re.I)
            assert not re.search(r"\b(?:INSERT|UPDATE|DELETE|TRUNCATE|ALTER|DROP)\b", line, re.I)
    assert "has_table_privilege(c.oid,'SELECT')" in CURRENT
    assert "has_any_column_privilege(c.oid, 'INSERT,UPDATE')" in CURRENT
    assert "has_sequence_privilege(c.oid, 'UPDATE,USAGE')" in CURRENT
    assert "FROM user_sys_privs WHERE admin_option = 'YES'" in CURRENT
    assert "JOIN all_sequences" in CURRENT
    assert "'db_backupoperator','db_datawriter'" in CURRENT
    assert "sys.fn_my_permissions" in CURRENT


def test_permission_matrix_distinguishes_reuse_from_separate_checks() -> None:
    with (ROOT / "docs/PERMISSION_MATRIX.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        db, name, path = row["数据库"], row["脚本"], row["只读覆盖路径"]
        assert path
        if db == "mysql":
            sql = (ROOT / "sql/mysql" / f"{name}.sql").read_text(encoding="utf-8").lower()
            assert ("performance_schema." in sql) == ("performance_schema 库级 SELECT" in path)
        if db == "postgresql" and name.startswith("disk_heap_"):
            assert "pg_monitor" in path and "模式" in path and "函数" in path
        if db == "oracle":
            assert "不授角色" in path
        if db == "sqlserver" and name in ("disk_log_backup", "lock_metadata"):
            assert "ServerPerformanceStateReader" not in path


@pytest.mark.parametrize("name", [
    '"APP"."DBA_EXTENTS"', '"APP" . "DBA_EXTENTS"', '"SYS"."dba_extents"',
    '"DBA_EXTENTS"."ORDERS"', '"sys".DBA_EXTENTS', 'app . DBA_EXTENTS',
    '"SYS.DBA_EXTENTS"', 'SYS."V_$session"', 'SYS.V$SESSION_EXTRA',
    '"SYS"."DBA_EXTENTS""OTHER"', "SYS.DBA_EXTENTS.OTHER", "DBA_EXTENTS#2",
])
def test_oracle_942_preserves_owner_case_and_identifier_boundaries(name: str) -> None:
    msg = f"ORA-00942: table or view {name} does not exist"
    detail = normalize_oracle_error(RuntimeError(msg))
    assert detail.classification == "UNKNOWN" and detail.guidance is None
    assert detail.error_category == "SQL_EXECUTION_ERROR"


@pytest.mark.parametrize("msg", [
    "ORA-00942: table or view does not exist",
    "ORA-00942: table or view does not exist; see SYS.DBA_EXTENTS",
    "ORA-00942: table or view APP.ORDERS does not exist\nSQL: SELECT * FROM SYS.V$SESSION",
    "ORA-00942: SQL on SYS.DBA_EXTENTS failed",
    "ORA-00942: table or view SYS.DBA_EXTENTS does not exist in a hint",
])
def test_oracle_942_only_recognizes_primary_error_object(msg: str) -> None:
    assert normalize_oracle_error(RuntimeError(msg)).classification == "UNKNOWN"


@pytest.mark.parametrize("name", ['"SYS"."DBA_EXTENTS"', 'sys . dba_extents', 'SYS . "V$SESSION"',
                                  'v_$session', '"SYS" . V$LOCK', 'SYS.V_$LOCK'])
def test_oracle_942_confirmed_monitor_identifiers(name: str) -> None:
    msg = f"ORA-00942: table or view {name} does not exist\nORA-06512: at line 2"
    detail = normalize_oracle_error(RuntimeError(msg))
    assert detail.classification == "MONITORING_OBJECT_UNAVAILABLE"
    assert detail.error_category == "SQL_EXECUTION_ERROR"
    assert detail.guidance and all(x in detail.guidance for x in ("版本", "容器", "存在", "权限"))


def test_pg_preflight_settings_exception_is_bound_to_the_initial_public_acl() -> None:
    sql = (ROOT / "sql/postgresql/preflight.sql").read_text(encoding="utf-8")
    initial, rest = sql.split("settings_default AS MATERIALIZED (")[1].split("), grantees AS (")
    assert "JOIN pg_catalog.pg_init_privs i ON i.objoid = c.oid" in initial
    assert "i.classoid = 'pg_catalog.pg_class'::pg_catalog.regclass" in initial
    assert "i.objsubid = 0 AND i.privtype = 'i'" in initial
    assert "pg_catalog.aclexplode(i.initprivs)" in initial
    assert "c.oid = 'pg_catalog.pg_settings'::pg_catalog.regclass AND c.relkind = 'v'" in initial
    assert "a.grantee = 0 AND a.grantor = c.relowner" in initial
    assert "a.privilege_type = %s::text AND NOT a.is_grantable" in initial
    assert "w.ev_class = c.oid AND w.ev_type = '2'" in initial
    assert "count(*) = 2 AND bool_and(w.ev_enabled = 'O')" in initial
    assert "bool_or(w.rulename = 'pg_settings_n' AND w.is_instead)" in initial
    assert "bool_or(w.rulename = 'pg_settings_u' AND NOT w.is_instead)" in initial
    relation, columns = rest.split("THEN 'RELATION_RISK'")
    assert "AND NOT EXISTS (" in relation and "FROM settings_default d" in relation
    assert "settings_default" not in columns and "PARTIAL_WRITE_OR_DELEGATION" in columns


@pytest.mark.parametrize("oid,grantor,grantee,right,grantable,has_default,risk", [
    (1, 10, 0, "UPDATE", False, True, False),
    (1, 10, 0, "UPDATE", False, False, True),
    (2, 10, 0, "UPDATE", False, True, True),
    (1, 11, 0, "UPDATE", False, True, True),
    (1, 10, 42, "UPDATE", False, True, True),
    (1, 10, 0, "UPDATE", True, True, True),
    (1, 10, 0, "DELETE", False, True, True),
    (1, 10, 0, "SELECT", True, True, True),
    (1, 10, 42, "SELECT", False, True, False),
])
def test_pg_preflight_relation_acl_predicate(
    oid: int, grantor: int, grantee: int, right: str, grantable: bool, has_default: bool, risk: bool,
) -> None:
    # Run the actual portable predicate, with one synthetic row per input catalog.
    sql = (ROOT / "sql/postgresql/preflight.sql").read_text(encoding="utf-8")
    relation = sql.split("pg_catalog.aclexplode(c.relacl) a")[1].split("THEN 'RELATION_RISK'")[0]
    predicate = relation.split("WHERE a.grantee IN (SELECT oid FROM grantees)")[1]
    predicate = re.sub(r"(?:\s*\)){4}\s*$", "", predicate)
    query = """
        WITH settings_default(oid, grantor, privilege_type) AS (SELECT 1, 10, 'UPDATE' WHERE ?),
             c(oid) AS (VALUES (?)),
             a(grantor, grantee, privilege_type, is_grantable) AS (VALUES (?, ?, ?, ?))
        SELECT EXISTS (SELECT 1 FROM c CROSS JOIN a WHERE 1
    """ + predicate + ")"
    with closing(sqlite3.connect(":memory:")) as db:
        row = db.execute(query, (has_default, oid, grantor, grantee, right, grantable)).fetchone()
    assert row == (int(risk),)


def test_pg_preflight_roles_and_parameter_registry_routes() -> None:
    pg = ROOT / "sql/postgresql"
    base = (pg / "preflight.sql").read_text(encoding="utf8")
    extra = (pg / "preflight_parameters.sql").read_text(encoding="utf8")
    assert all(f"'{role}'" in base for role in (
        "pg_read_server_files", "pg_write_server_files", "pg_write_all_data",
        "pg_signal_autovacuum_worker", "pg_signal_backend", "pg_create_subscription",
        "pg_use_reserved_connections", "pg_maintain", "pg_checkpoint", "pg_execute_server_program",
    ))
    assert not any(f"'{role}'" in base for role in (
        "pg_monitor", "pg_read_all_stats", "pg_read_all_settings", "pg_stat_scan_tables",
    ))
    assert "'pg_read_all_data') AS broad_read_member" in base
    assert "'USAGE') AS inherited_now" in base and "AS can_switch" in base
    assert ">= 160000 THEN %s::text" in base and "ELSE 'MEMBER'" in base
    assert "m.member = me.oid AND m.roleid = r.oid" in base
    assert "pg_parameter_acl" not in base and "pg_catalog.pg_parameter_acl" in extra
    assert "pg_catalog.aclexplode(p.paracl)" in extra and "a.is_grantable" in extra
    assert "a.grantee = 0" in extra and "pg_has_role(r.oid, 'MEMBER')" in extra
    assert "LEFT JOIN pg_catalog.pg_settings" in extra


def test_postgresql_minimum_version_messages_match_admission() -> None:
    for module in ("postgresql", "postgresql_collectors"):
        source = (ROOT / "dba" / f"{module}.py").read_text(encoding="utf8")
        assert "PostgreSQL 14 through 18 is required." in source
        assert "PostgreSQL 12 or newer is required." not in source
