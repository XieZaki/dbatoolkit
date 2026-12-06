"""Opt-in Windows-local Oracle blocking acceptance against the single reviewed lab fixture."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from dba.cli import main as cli
from dba.core import DatabaseType
from dba.credentials import KeyringCredentialStore, PromptCredentialProvider
from dba.encrypted_credentials import CredentialResolver, EncryptedFileCredentialStore
from dba.inventory import Inventory
from dba.oracle import OracleAdapter
from dba.presentation import render_json
from dba.registry import SqlScriptRegistry

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / "config/inventory/oracle/oracle.test.yaml"
TABLE = "SH.DBA_TOOLKIT_BLOCKING_FIXTURE"
OWNER = "SH"
ASSET = "oraclefree"
SQLPLUS = ("docker.exe", "exec", "-i", ASSET, "sqlplus", "-s", "-L", "/", "as", "sysdba")
VERSION = "23.26.3.0.0"


class VerificationError(RuntimeError):
    pass


def require(ok: Any, stage: str) -> None:
    if not ok:
        raise VerificationError(stage)


def refuse_enrollment(*_: Any) -> None:
    raise RuntimeError("Existing secure monitor credential required")


def save(output: Path, name: str, data: Any) -> None:
    with (output / name).open("x", encoding="utf-8") as handle:
        handle.write(render_json(data) + "\n")


def monitor_select(observer: OracleAdapter, sql: str, **binds: Any) -> list[tuple[Any, ...]]:
    conn = observer._connection
    require(conn, "observer unavailable")
    assert conn is not None
    cursor = conn.cursor()
    try:
        cursor.execute(sql, binds)
        rows = list(cursor.fetchmany(11))
        require(len(rows) <= 10, "observer row limit")
        return rows
    finally:
        cursor.close()


def load_sql(body: str) -> str:
    return (
        "whenever oserror exit 8 rollback\nwhenever sqlerror exit 9 rollback\n"
        "set heading off feedback off pagesize 0 verify off echo off\n"
        "alter session set container=FREEPDB1;\n"
        "declare begin if sys_context('USERENV','SESSION_USER') <> 'SYS' or "
        "sys_context('USERENV','CON_NAME') <> 'FREEPDB1' or "
        "sys_context('USERENV','INSTANCE_NAME') <> 'FREE' then "
        "raise_application_error(-20001, 'fixture identity mismatch'); end if; end;\n/\n"
        + body + "\nrollback;\nexit\n"
    )


def open_load(tag: str, statement: str, holder: bool) -> subprocess.Popen[str]:
    require(re.fullmatch(r"[A-Z0-9_]{1,48}", tag), "invalid load tag")
    body = f"exec dbms_application_info.set_module('{tag}', null)\n{statement}"
    if holder:
        body += "\nhost sleep 18"
    process = subprocess.Popen(SQLPLUS, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    assert process.stdin is not None
    process.stdin.write(load_sql(body))
    process.stdin.close()
    process.stdin = None
    return process


def sessions(observer: OracleAdapter, tag: str) -> list[tuple[Any, ...]]:
    return monitor_select(observer, """
        select sid, serial#, logon_time, module, username, con_id, state, event,
               blocking_session_status, blocking_instance, blocking_session,
               case when state = 'WAITING' then wait_time_micro end, seq#, p1, p2, p3
        from v$session where module in (:rootmod, :w1, :w2)
        order by sid
    """, rootmod=tag + "_H", w1=tag + "_W1", w2=tag + "_W2")


def await_sessions(observer: OracleAdapter, tag: str, match: Any) -> list[tuple[Any, ...]]:
    deadline = time.monotonic() + 7
    while True:
        rows = sessions(observer, tag)
        if match(rows):
            return rows
        require(time.monotonic() < deadline, "required native session state not observed")
        time.sleep(0.18)


def verify_fixture(observer: OracleAdapter, output: Path) -> int:
    probe = f"select 'RC6_FIXTURE|' || object_id || '|' || (select count(*) from {TABLE} where id=1) " \
        f"from all_objects where owner='{OWNER}' and object_name='DBA_TOOLKIT_BLOCKING_FIXTURE' and object_type='TABLE';"
    result = subprocess.run(SQLPLUS, text=True, input=load_sql(probe), encoding="utf-8",
                            errors="replace", capture_output=True, timeout=8, check=False)
    match = re.search(r"^RC6_FIXTURE\|(\d+)\|1\s*$", result.stdout, re.MULTILINE)
    require(result.returncode == 0 and match and not re.search(r"(?:ORA|SP2)-\d+", result.stdout),
            "reviewed SH fixture unavailable or not exactly one test row")
    assert match is not None
    oid = int(match.group(1))
    visible = monitor_select(observer, "select object_id from all_objects where object_id=:oid "
                             "and owner='SH' and object_name='DBA_TOOLKIT_BLOCKING_FIXTURE'", oid=oid)
    save(output, "fixture.json", {"object_id": oid, "monitor_directory_visible": bool(visible),
                                  "load_role": "SYS", "container": "FREEPDB1", "object": TABLE})
    return oid


def collect_scene(observer: OracleAdapter, resolver: CredentialResolver, output: Path,
                  base: list[str], name: str, oid: int) -> dict[str, Any]:
    output.mkdir()
    tag = "RC6O_" + uuid4().hex[:10].upper()
    holder_stmt = (f"select id from {TABLE} where id=1 for update wait 1;" if name == "tx"
                   else f"lock table {TABLE} in exclusive mode wait 1;")
    wait_stmt = (f"select id from {TABLE} where id=1 for update wait 15;" if name == "tx"
                 else f"lock table {TABLE} in row share mode wait 15;")
    waiter_count = 2 if name == "tx" else 1
    workers: list[subprocess.Popen[str]] = []
    identities: list[tuple[Any, ...]] = []
    save(output, "load-plan.json", {"module_prefix": tag, "holder": holder_stmt, "waiter": wait_stmt,
                                    "waiter_connections": waiter_count, "hold_seconds": 18})
    try:
        workers.append(open_load(tag + "_H", holder_stmt, True))
        identities = await_sessions(observer, tag, lambda rows: any(
            r[3] == tag + "_H" and r[4:8] == ("SYS", 3, "WAITING", "SQL*Net message from client") for r in rows))
        holder = next(r for r in identities if r[3] == tag + "_H")
        workers.extend(open_load(tag + f"_W{n}", wait_stmt, False) for n in range(1, waiter_count + 1))
        identities = await_sessions(observer, tag, lambda rows: sum(
            r[3] != tag + "_H" and r[4:7] == ("SYS", 3, "WAITING")
            and r[8:11] == ("VALID", 1, holder[0]) for r in rows) == waiter_count)
        waiter_ids = {r[0] for r in identities if r[3] != tag + "_H"}
        save(output, "native-before.json", identities)
        native_locks = monitor_select(observer, """
            select s.sid, l.type, l.id1, l.id2, l.lmode, l.request, l.block, l.con_id
            from v$lock l join v$session s on s.sid=l.sid
            where s.module in (:rootmod,:w1,:w2) and l.type=:kind
        """, rootmod=tag + "_H", w1=tag + "_W1", w2=tag + "_W2", kind=name.upper())
        save(output, "native-locks.json", native_locks)
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = cli([*base, "diagnose", ASSET, "slow", "--report", str(output / "slow.html"),
                        "--json-report", str(output / "slow.json")], provider=resolver)
        (output / "slow.cli.txt").write_text(stdout.getvalue(), encoding="utf-8")
        save(output, "native-after.json", sessions(observer, tag))
        require(code == 0, "formal sample did not finish successfully")
        details = json.loads((output / "slow.json").read_text(encoding="utf-8"))["report"]["details"]
        roots = [r for r in details["roots"] if (r["sid"], r["serial_number"]) == holder[:2]]
        require(len(roots) == 1, "root identity missing or ambiguous")
        root = roots[0]
        require(root["event"] == "SQL*Net message from client", "holder current client wait missing")
        require(root["blocked_count"] == waiter_count and root["direct_blocked_count"] == waiter_count,
                "waiter count mismatch")
        if name == "tx":
            require(root["transaction_identity_verified"] is True and root["transaction_age_seconds"] >= 0,
                    "transaction identity or age unavailable")
        matching = [r for r in details["oracle_lock_resources"] if r["blocker_sid"] == holder[0]
                    and r["blocked_sid"] in waiter_ids and r["lock_type"] == name.upper()]
        require({r["blocked_sid"] for r in matching} == waiter_ids, "expected native locks unavailable")
        for row in matching:
            require(any(lock[0] == row["blocked_sid"] and lock[1:4] == (
                row["lock_type"], row["lock_id1"], row["lock_id2"]) and lock[5] == row["request_mode"]
                for lock in native_locks), "native request mode mismatch")
            require(any(lock[0] == row["blocker_sid"] and lock[1:5] == (
                row["lock_type"], row["lock_id1"], row["lock_id2"], row["held_mode"])
                for lock in native_locks), "native holder mode mismatch")
            if row["object_name"]:
                require(row["object_id"] == oid and row["object_name"] == TABLE.split(".")[1],
                        "object resolved to a different table")
        victims = [r for r in details["blocked_victims"] if r["sid"] in waiter_ids]
        require(len(victims) == waiter_count and all(type(r["lock_wait_us"]) is int for r in victims),
                "time not attributable to native waiter")
        if name == "tx":
            require(not root["current_sql"] and root["previous_sql"] and TABLE in root["previous_sql"].upper(),
                    "previous SQL missing or different from fixture query")
        html = (output / "slow.html").read_text(encoding="utf-8")
        require(f'{name.upper()} (' in html
                and f'{name.upper()} (' in stdout.getvalue(), "lock type absent from HTML or CLI")
        for victim in victims:
            require(f"{victim['lock_wait_us'] / 1000:,.3f} ms" in html,
                    "wait duration missing from HTML")
        return {"scene": name, "root": holder[:2], "waiters": sorted(waiter_ids),
                "object_resolved": all(row["object_name"] for row in matching),
                "object_unresolved": any(not row["object_name"] for row in matching),
                "previous_sql_present": bool(root["previous_sql"])}
    finally:
        worker_states = []
        for worker in workers:
            try:
                log, _ = worker.communicate(timeout=25)
                worker_states.append({"exit_code": worker.returncode,
                                      "native_codes": sorted(set(re.findall(r"(?:ORA|SP2)-\d+", log)))})
            except subprocess.TimeoutExpired:
                worker_states.append({"exit_code": None, "native_codes": [], "client_exit_unconfirmed": True})
        residual = sessions(observer, tag)
        residual_locks = []
        for row in identities:
            residual_locks.extend(monitor_select(observer, """
                select l.sid, l.type, l.id1, l.id2 from v$lock l join v$session s on s.sid=l.sid and s.con_id=l.con_id
                where s.sid=:sid and s.serial#=:serial and s.logon_time=:logon and s.module=:mod
            """, sid=row[0], serial=row[1], logon=row[2], mod=row[3]))
        residual_tx = monitor_select(observer, """
            select s.sid from v$session s join v$transaction t on s.taddr=t.addr
            where s.module in (:rootmod,:w1,:w2)
        """, rootmod=tag + "_H", w1=tag + "_W1", w2=tag + "_W2")
        save(output, "cleanup.json", {"sessions": residual, "locks": residual_locks, "transactions": residual_tx,
                                       "workload_clients": worker_states})
        require(not residual and not residual_locks and not residual_tx
                and all(row["exit_code"] is not None for row in worker_states), "cleanup unconfirmed")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--scene", choices=("all", "tx", "tm"), default="all")
    args = parser.parse_args()
    output = args.output.resolve()
    require(sys.platform == "win32" and Path.cwd() == ROOT and sys.executable.lower() ==
            str(ROOT / ".venv/Scripts/python.exe").lower()
            and os.environ.get("RC6_ORACLE_HOST_GATE") == "DesktopDockerOraclefree", "host gate failed")
    require(output.parent == (ROOT / "reports").resolve(), "output must be a new reports child")
    output.mkdir()
    stage = "inventory"
    try:
        inventory = Inventory.load(INVENTORY)
        asset = inventory.get(ASSET)
        require(len(inventory.instances) == 1 and asset.enabled
                and (asset.db_type, asset.host, asset.port, (asset.service_name or "").lower(), asset.environment)
                == (DatabaseType.ORACLE, "127.0.0.1", 1521, "freepdb1", "test"), "Oracle lab inventory mismatch")
        stage = "existing monitor credential"
        resolver = CredentialResolver(KeyringCredentialStore(), EncryptedFileCredentialStore(),
                                      PromptCredentialProvider(), database_id=asset.id,
                                      credential_prompt=refuse_enrollment)
        credential = resolver.get_credential(asset.credential_alias)
        require(credential.username.upper() == "DBA_MONITOR", "monitor identity mismatch")
        del credential
        base = ["--inventory", str(INVENTORY), "--sql-root", str(ROOT / "sql")]
        stage = "formal preflight"
        capture = io.StringIO()
        with contextlib.redirect_stdout(capture):
            code = cli([*base, "test-connection", ASSET, "--json"], provider=resolver)
        preflight = json.loads(capture.getvalue())
        if isinstance(preflight.get("credential"), dict):
            preflight["credential"].pop("alias", None)
        save(output, "preflight.json", preflight)
        require(code == 0 and preflight.get("success") is True
                and preflight.get("account_security", {}).get("classification") == "NON_PRIVILEGED",
                "formal preflight failed")
        stage = "monitor target validation"
        with OracleAdapter(asset, resolver, SqlScriptRegistry(ROOT / "sql")) as observer:
            identity = monitor_select(observer, """
                select sys_context('USERENV','SESSION_USER'), sys_context('USERENV','CON_NAME'),
                       sys_context('USERENV','INSTANCE_NAME'), sys_context('USERENV','CON_ID'),
                       version_full from v$instance where rownum=1
            """)
            save(output, "observer-identity.json", identity)
            require(identity == [("DBA_MONITOR", "FREEPDB1", "FREE", "3", VERSION)],
                    "Oracle laboratory or server version mismatch")
            if args.preflight_only:
                return 0
            stage = "existing lab fixture"
            oid = verify_fixture(observer, output)
            scenes = []
            for name in (("tx", "tm") if args.scene == "all" else (args.scene,)):
                stage = name.upper()
                scenes.append(collect_scene(observer, resolver, output / name, base, name, oid))
            if args.scene == "all":
                require(any(scene["object_unresolved"] for scene in scenes),
                        "unresolved object live scene was not observed")
            save(output, "result.json", {"status": "PASS", "scenes": scenes, "version": VERSION})
        return 0
    except Exception as exc:
        save(output, "stopped.json", {"stage": stage, "error_type": type(exc).__name__,
                                      "reason": str(exc) if isinstance(exc, VerificationError) else None,
                                      "status": "NOT_EXECUTED" if stage in {
                                          "inventory", "existing monitor credential", "formal preflight",
                                          "monitor target validation", "existing lab fixture",
                                      } else "INCOMPLETE"})
        print(f"Oracle acceptance stopped at {stage} ({type(exc).__name__}).")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
