"""Offline comparisons for the bounded preflight queries. No live database access."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from test_oracle import adapter_for_test
from test_permission_batch_one import run_command
from test_sql_timeout_recovery import make_driver
from test_sqlserver import adapter, driver, instance  # noqa: F401

from dba.errors import ToolkitError

SQL = Path(__file__).resolve().parents[1] / "sql"


@pytest.mark.parametrize("count", [0, 1, 499, 500, 501, 5000])
@pytest.mark.parametrize("last", [("READ", "NO"), ("UPDATE", "NO"), ("SELECT", "YES"),
                                  ("SELECT", None), (None, "NO")])
def test_oracle_grant_decision(count, last):
    text = (SQL / "oracle/preflight_object_grants.sql").read_text("utf8")
    assert "WHERE ROWNUM <= 500" in text
    rows = [("SELECT", "NO")] * count
    if rows:
        rows[-1] = last
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE user_tab_privs_recd(privilege, grantable, owner, table_name)")
        db.executemany("INSERT INTO user_tab_privs_recd(privilege, grantable) VALUES (?, ?)", rows)
        bounded = db.execute(text.replace("WHERE ROWNUM <=", "LIMIT")).fetchall()
    assert bounded == [(p, g, None) for p, g in rows[:500]]

    expected = ("PreflightFailed" if count >= 500 else
                "PrivilegedAccount" if any(p not in ("READ", "SELECT") or g != "NO" for p, g in rows)
                else None)
    for grants in (
        [{"owner": "SYS", "table_name": "V_TEST", "privilege": p, "grantable": g} for p, g in rows],
        [{"privilege": p, "grantable": g, "slow_view": v} for p, g, v in bounded],
    ):
        target, fake = adapter_for_test()
        fake.connection.data["preflight_object_grants"] = grants
        if expected:
            with pytest.raises(ToolkitError) as caught:
                target.connect()
            assert caught.value.error_type == expected and fake.connection.closed
        else:
            with target:
                assert target.preflight_checks["least_privilege"]


@pytest.mark.parametrize("count", [0, 1, 25000])
def test_oracle_owned_object_stopkey(count):
    text = (SQL / "oracle/preflight_owned_objects.sql").read_text("utf8")
    assert "WHERE ROWNUM = 1" in text
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE user_objects(ROWNUM INTEGER)")
        db.executemany("INSERT INTO user_objects VALUES (?)", ((i + 1,) for i in range(count)))
        assert db.execute(text).fetchone() == (int(count > 0),)


@pytest.mark.parametrize("states", [(), ("YES",), ("NO", "YES", "NO"), ("YES", "YES", "YES"),
                                    ("YES", None, "YES", "YES")])
def test_mysql_consumer_aggregation(states):
    query = (SQL / "mysql/preflight.sql").read_text("utf8")
    assert query.count("performance_schema.setup_consumers") == 1
    names = ["events_statements_current", "events_waits_current", "events_statements_history"]
    rows = list(zip(names + names[:1], states)) + [("statements_digest", "YES")]
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("ATTACH DATABASE ':memory:' AS performance_schema;"
                         "CREATE TABLE performance_schema.setup_consumers(name,enabled);")
        db.executemany("INSERT INTO performance_schema.setup_consumers VALUES (?,?)", rows)
        old = tuple(db.execute("SELECT COUNT(*) FROM performance_schema.setup_consumers "
                               "WHERE name=? AND enabled='YES'", (name,)).fetchone()[0] for name in names)
        sql = query.replace("@@performance_schema", "1").replace("@@version_comment", "'community'")
        for key, value in (("VERSION", "8.0.36"), ("CURRENT_USER", "fixture@localhost"), ("CONNECTION_ID", 7)):
            db.create_function(key, 0, lambda v=value: v)
        assert db.execute(sql).fetchall() == [("8.0.36", "fixture@localhost", "community", 1, 7, *old)]


def test_postgresql_parameter_membership_only_for_acl_recipients():
    text = (SQL / "postgresql/preflight_parameters.sql").read_text("utf8")
    # Expand the synthetic parameter ACL into one row per grant, preserving all joins and predicates.
    query = text.replace("p.parname", "a.parname").replace(
        "pg_catalog.pg_parameter_acl p\n    CROSS JOIN LATERAL pg_catalog.aclexplode(p.paracl) a",
        "pg_catalog.pg_parameter_acl a").replace("current_user", "'monitor'").replace(
        "pg_catalog.pg_has_role", "pg_has_role")
    probes = []
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("ATTACH DATABASE ':memory:' AS pg_catalog;"
                         "CREATE TABLE pg_catalog.pg_roles(oid INTEGER PRIMARY KEY,rolname);"
                         "CREATE TABLE pg_catalog.pg_parameter_acl(parname,grantee,privilege_type,is_grantable);"
                         "CREATE TABLE pg_catalog.pg_settings(name,context);"
                         "INSERT INTO pg_catalog.pg_settings VALUES ('normal','user'),('unsafe','superuser');")
        db.executemany("INSERT INTO pg_catalog.pg_roles VALUES (?,?)",
                       [(1, "monitor")] + [(i, str(i)) for i in range(2, 10001)])
        db.create_function("pg_has_role", 2, lambda oid, mode: probes.append((oid, mode)) or oid == 10000)
        assert db.execute(query).fetchall() == [] and not probes
        grants = [("normal", 0, "SET", 0), ("normal", 1, "SET", 0), ("normal", 2, "ALTER SYSTEM", 0),
                  ("missing", 10000, "SET", 1), ("UNSAFE", 10000, "ALTER SYSTEM", 0)]
        db.executemany("INSERT INTO pg_catalog.pg_parameter_acl VALUES (?,?,?,?)", grants * 3)
        actual = set(db.execute(query))
        assert {p[0] for p in probes} <= {1, 2, 10000} and len(probes) <= 3
        assert actual == {("SET", 0, "user", "PUBLIC"), ("SET", 0, "user", "DIRECT"),
                          ("SET", 1, None, "MEMBER"), ("ALTER SYSTEM", 0, "superuser", "MEMBER")}
        original = query.replace("FROM recipients r", "FROM pg_catalog.pg_roles r")
        assert actual == set(db.execute(original))


@pytest.mark.parametrize("grantee", [0, 1, 2, 3])
@pytest.mark.parametrize("right,grantable,dropped", [
    ("SELECT", 0, 0), ("SELECT", 1, 0), ("UPDATE", 0, 0), ("UPDATE", 0, 1),
])
def test_pg_column_acl_matches_correlated_exists(grantee, right, grantable, dropped):
    text = (SQL / "postgresql/preflight.sql").read_text("utf8")
    column = text.split("THEN 'RELATION_RISK'")[1].split("THEN 'PARTIAL_WRITE_OR_DELEGATION'")[0]
    query = "SELECT " + column.strip().removeprefix("WHEN ").replace(
        "pg_catalog.pg_attribute", "attributes").replace(
        "CROSS JOIN LATERAL pg_catalog.aclexplode(t.attacl) a", "JOIN acl a ON a.id=t.attacl")
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("CREATE TABLE attributes(attacl,attisdropped); CREATE TABLE grantees(oid);"
                         "INSERT INTO grantees VALUES (0),(1),(2);"
                         "CREATE TABLE acl(id,grantee,privilege_type,is_grantable);")
        db.executemany("INSERT INTO attributes VALUES (?,0)", [(None,)] * 2000)
        db.execute("INSERT INTO attributes VALUES (1,?)", (dropped,))
        db.execute("INSERT INTO acl VALUES (1,?,?,?)", (grantee, right, grantable))
        reference = db.execute("SELECT EXISTS (SELECT 1 FROM attributes t WHERE NOT t.attisdropped "
                               "AND t.attacl IS NOT NULL AND EXISTS (SELECT 1 FROM acl a WHERE a.id=t.attacl "
                               "AND a.grantee IN (SELECT oid FROM grantees) AND "
                               "(a.privilege_type <> 'SELECT' OR a.is_grantable)))").fetchone()
        assert db.execute(query).fetchone() == reference


@pytest.mark.parametrize("last", ["SELECT", "UPDATE", "CONTROL"])
def test_sqlserver_effective_object_equivalence(request, last):
    text = (SQL / "sqlserver/monitor_permissions.sql").read_text("utf8")
    parts = text.split("\nUNION ALL\n")
    assert len(parts) == 6 and all(p.count("SELECT DISTINCT") == 1 for p in parts)
    assert [p.split("'")[1] for p in parts[:4]] == ["SERVER", "DATABASE", "SCHEMA", "OBJECT"]
    assert all("'EFFECTIVE'" in p for p in parts[:4])
    assert all("'EXPLICIT'" in p and "'INHERITED'" in p and "'DELEGATION'" in p for p in parts[4:])
    query = parts[3].replace(" COLLATE DATABASE_DEFAULT", "").replace(
        "CROSS APPLY sys.fn_my_permissions(QUOTENAME(s.name) + '.' + QUOTENAME(o.name), 'OBJECT') AS p",
        "JOIN effective p ON p.object_id=o.object_id")
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("ATTACH DATABASE ':memory:' AS sys;"
                         "CREATE TABLE sys.objects(object_id INTEGER PRIMARY KEY,schema_id,is_ms_shipped);"
                         "CREATE TABLE sys.schemas(schema_id); INSERT INTO sys.schemas VALUES(1);"
                         "CREATE TABLE effective(object_id,permission_name);")
        db.executemany("INSERT INTO sys.objects VALUES (?,1,?)", ((i, int(i == 0)) for i in range(5001)))
        db.executemany("INSERT INTO effective VALUES (?,?)", [(0, "DELETE")] +
                       [(i, "SELECT") for i in range(1, 5001)] + [(5000, last)])
        cursor = db.execute(query)
        cols = [c[0] for c in cursor.description]
        rows = cursor.fetchall()
        original = query.split("FROM (")[0].replace("SELECT ", "SELECT DISTINCT ").replace(
            "rights.permission_name", "p.permission_name") + query[query.index("FROM sys.objects"):].split(") AS rights")[0]
        assert sorted(rows) == sorted(db.execute(original))
        assert {r[1] for r in rows} == {"SELECT", last}
    target = request.getfixturevalue("adapter")
    conn = request.getfixturevalue("driver").connection
    conn.results["monitor_permissions"] = [dict(zip(cols, row)) for row in rows]
    if last == "SELECT":
        with target:
            assert target.preflight_server_info.success
        assert target.preflight_server_info is None
    else:
        with pytest.raises(ToolkitError) as caught:
            target.connect()
        assert caught.value.error_type == "PrivilegedAccount" and conn.closed
        assert "server_info" not in conn.executed


def test_status_sqlserver_one_version_probe_per_connection(tmp_path, capsys, monkeypatch):
    fake = make_driver("sqlserver")
    first = fake.connection
    fresh = make_driver("sqlserver").connection
    pool = iter((first, fresh))
    monkeypatch.setattr(fake, "connect", lambda *args, **kwargs: next(pool))
    first.failures["active_sessions"] = TimeoutError("timeout")
    doc = run_command(tmp_path, capsys, "sqlserver", fake, expected=1)
    assert doc["status"] == "PARTIAL"
    sample = next(s for s in doc["samples"] if s["collector"] == "server-info")
    assert sample["derived_from"] == "preflight.server_info" and sample["success"]
    for conn in (first, fresh):
        assert conn.closed
        assert conn.executed.count("server_info") == conn.executed.count("monitor_permissions") == 1


def test_status_sqlserver_rejects_truncated_snapshot(tmp_path, capsys):
    fake = make_driver("sqlserver")
    fake.connection.results["server_info"] *= 3
    doc = run_command(tmp_path, capsys, "sqlserver", fake, expected=1)
    sample = next(s for s in doc["samples"] if s["collector"] == "server-info")
    assert "derived_from" not in sample and doc["status"] == "PARTIAL"
    assert fake.connection.executed.count("server_info") == 2
