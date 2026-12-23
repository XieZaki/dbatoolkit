"""Oracle Slow regression. Synthetic identities, a single TX row-lock target, no live service."""
import re
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from test_permission_batch_one import run_command
from test_sql_timeout_recovery import make_driver
from test_sql_timeout_report import capture

from dba.oracle_slow import _waiting_target

ROOT = Path(__file__).resolve().parents[1]
VIEWS = ("V_$RESOURCE_LIMIT", "V_$SESSION", "V_$SESSTAT", "V_$STATNAME")
WAIT = "enq: TX - row lock contention"
SQL = "/* fixture */ SELECT ID FROM SH.DBA_TOOLKIT_BLOCKING_FIXTURE WHERE ID = :1 FOR UPDATE WAIT 60"
LOCK = dict(lock_type="TX", object_id=79485, row_wait_obj=79485, object_id_source="V$SESSION.ROW_WAIT_OBJ#",
            inst_id=1, blocker_sid=59, object_schema=None, object_name=None)
REQUEST = dict(event=WAIT, state="WAITING", blocking_session=59, blocking_session_status="VALID",
               blocking_instance=1, sql_text=SQL, sql_text_truncated=0)


def inventory(driver, names):
    driver.connection.data["preflight_object_grants"] = [
        {"privilege": "READ", "grantable": "NO", "slow_view": name} for name in names
    ]


@pytest.mark.parametrize("missing", [*VIEWS, None])
def test_advisory_on_current_connection(tmp_path, capsys, missing):
    driver = make_driver("oracle")
    inventory(driver, [v for v in VIEWS if v != missing])
    doc = run_command(tmp_path, capsys, "oracle", driver, "test-connection")
    account = doc["account_security"]
    facts = account["slow_unobserved_direct_grants"]
    assert account["admission_status"] == "ALLOWED"
    assert facts["session_capacity"] == (["SYS." + missing] if missing == VIEWS[0] else [])
    assert facts["session_metrics"] == (["SYS." + missing] if missing in VIEWS[1:] else [])
    assert ("未观察到直授" in account["summary"]) == bool(missing)
    assert not any(name in {"session_metrics", "session_capacity"} for name, _ in driver.connection.calls)


def test_grant_generator_and_inventory_scope():
    source = (ROOT / "scripts/oracle_slow_grants.sql").read_text("utf8")
    assert not re.search(r"(?im)^\s*(grant|revoke|execute|begin|declare|alter|create)\b", source)
    assert "DBA_OBJECTS" not in source and "ALL_OBJECTS" not in source
    statement = source.split("-- Check each")[0]
    probe = (ROOT / "sql/oracle/preflight_object_grants.sql").read_text("utf8")
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("CREATE TABLE dual(dummy); INSERT INTO dual VALUES(1);"
                         "CREATE TABLE user_tab_privs_recd(owner,table_name,privilege,grantable);"
                         "INSERT INTO user_tab_privs_recd VALUES ('SYS','V_$SESSION','READ','NO'),"
                         "('OTHER','V_$SESSTAT','SELECT','NO'),('SYS','V_$STATNAME','SELECT','NO');")
        db.create_function("REGEXP_LIKE", 3, lambda name, pattern, flags: bool(re.fullmatch(pattern, name)))
        db.create_function("SYS_CONTEXT", 2, lambda *args: "MONITOR")
        rows = db.execute(statement).fetchall()
        assert {row[2] for row in rows} == {"V_$SESSTAT", "V_$RESOURCE_LIMIT"}
        for _, _, name, grant, revoke in rows:
            assert grant == f'GRANT SELECT ON SYS.{name} TO "MONITOR";'
            assert revoke == f'REVOKE SELECT ON SYS.{name} FROM "MONITOR";'
        for unsafe in ("PUBLIC", "SYS", "SYSTEM", 'bad";--'):
            db.create_function("SYS_CONTEXT", 2, lambda *args: unsafe)
            assert not db.execute(statement).fetchall()
        assert [r[2] for r in db.execute(probe.replace("WHERE ROWNUM <=", "LIMIT"))] == [
            "V_$SESSION", None, "V_$STATNAME"]


@pytest.mark.parametrize("change", [
    dict(sql_text_truncated=1), dict(state="WAITED KNOWN TIME"), dict(blocking_instance=2),
    dict(blocking_session=9), dict(blocking_session_status="UNKNOWN"),
    dict(sql_text="SELECT ID FROM A.B JOIN X.Y ON 1=1 FOR UPDATE"),
    dict(sql_text="SELECT ID FROM A.B@REMOTE FOR UPDATE"),
    dict(sql_text="SELECT ID FROM A.B WHERE ID IN (SELECT ID FROM C.D) FOR UPDATE"),
    dict(sql_text="SELECT ID FROM T FOR UPDATE"), dict(sql_text="SELECT ID FROM A.B"),
    dict(sql_text="/* SELECT ID FROM A.B FOR UPDATE */ SELECT 1 FROM DUAL"),
    dict(sql_text="UPDATE A.B SET ID=1; DELETE FROM C.D"),
])
def test_no_speculative_table_name(change):
    lock = dict(LOCK)
    _waiting_target(lock, {**REQUEST, **change})
    assert lock == LOCK


@pytest.mark.parametrize("case", ["candidate", "dictionary", "reused_sid", "changed_child", "duplicate", "duplicate_metric"])
def test_slow_surfaces(tmp_path, capsys, case):
    driver = make_driver("oracle")
    inventory(driver, VIEWS)
    data = driver.connection.data
    identity = dict(inst_id=1, sid=16, serial_number=77, logon_time="2026-12-22 19:10:00")
    waiter = dict(**identity, **REQUEST, status="ACTIVE", sql_id="abc", sql_child_number=0, username="APP")
    root = dict(waiter, sid=59, serial_number=99, status="INACTIVE", blocking_session=None,
                blocking_session_status="NOT IN WAIT", sql_id=None)
    edge = dict(inst_id=1, blocked_sid=16, blocked_serial_number=77, blocked_logon_time=identity["logon_time"],
                blocker_inst_id=1, blocker_sid=59, blocker_serial_number=99, blocker_logon_time=root["logon_time"],
                event=WAIT, state="WAITING", wait_sequence=42, blocking_session_status="VALID", current_wait_us=4755268)
    lock = {**edge, **LOCK, "con_id": 3, "lock_id1": 52, "lock_id2": 2, "held_mode": 6, "request_mode": 6}
    if case == "dictionary":
        lock.update(object_schema="REAL_OWNER", object_name="BASE_TABLE", object_type="TABLE PARTITION")
    request = dict(waiter, child_number=int(case == "changed_child"), session_status="ACTIVE",
                   serial_number=78 if case == "reused_sid" else 77)
    data.update(active_sessions=[waiter, root], active_requests=[request] * (2 if case == "duplicate" else 1),
                blocking_basic=[edge], blocking=[lock], transactions=[],
                session_capacity=[dict(inst_id=1, con_id=3, current_con_id=3,
                                       current_utilization=120, limit_value="400")],
                session_metrics=[dict(**identity, session_cpu_ms=345, session_pga_bytes=1024,
                                      session_logical_reads=71, session_physical_reads=0)])
    if case == "duplicate_metric":
        data["session_metrics"].append({**data["session_metrics"][0], "session_cpu_ms": 999})
    details, page, console = capture(tmp_path, capsys, "oracle", "slow", driver)
    assert details["session_capacity"]["total"] == 120 and details["session_capacity"]["maximum"] == "400"
    row = details["oracle_lock_resources"][0]
    assert row["current_wait_us"] == 4755268
    assert "4,755.268 ms" in page and "4,755.268 ms" in console
    if case in {"candidate", "duplicate_metric"}:
        assert row["candidate_schema"] == "SH" and row["candidate_table"] == "DBA_TOOLKIT_BLOCKING_FIXTURE"
        assert row["object_name"] is None and row["object_resolution"] == "SQL_CANDIDATE_UNVERIFIED"
        for text in (page, console):
            assert "等待 SQL 候选（未核验）" in text and "DBA_TOOLKIT_BLOCKING_FIXTURE" in text
    else:
        assert "candidate_table" not in row and "等待 SQL 候选（未核验）" not in page + console
        if case == "dictionary":
            assert row["object_name"] == "BASE_TABLE" and row["object_resolution"] == "RESOLVED"
            assert "REAL_OWNER.BASE_TABLE" in console and "BASE_TABLE" in page
    if case in {"reused_sid", "duplicate_metric"}:
        assert "session_cpu_ms" not in details["active_requests"][0]
    else:
        assert details["active_requests"][0]["session_physical_reads"] == 0
        for text in (page, console):
            assert all(token in text for token in ("345 ms", "1,024 B", "0 块", "71 块"))


@pytest.mark.parametrize("view", ["V_$RESOURCE_LIMIT", "V_$SESSTAT", "V_$STATNAME"])
def test_real_failure_shape(tmp_path, capsys, view):
    driver = make_driver("oracle")
    inventory(driver, ["V_$SESSION"])
    module = "session_capacity" if view == VIEWS[0] else "session_metrics"
    driver.connection.fail[module] = RuntimeError(f'ORA-00942: table or view "SYS"."{view}" does not exist')
    details, page, console = capture(tmp_path, capsys, "oracle", "slow", driver)
    error = next(s["database_error"] for s in details["samples"] if s["collector"] == module)
    assert error["classification"] == "MONITORING_OBJECT_UNAVAILABLE"
    assert details["data_visibility"] == "PARTIAL"
    for text in (page, console, str(error)):
        assert "ORA-00942" in text and view in text and "oracle_slow_grants.sql" in text
    assert "监控视图不可见" in page and "监控视图不可见" in console
