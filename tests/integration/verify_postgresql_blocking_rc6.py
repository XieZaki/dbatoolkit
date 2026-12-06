"""Bounded PostgreSQL lock acceptance on the existing pg16 Docker lab."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psycopg

from dba.cli import _effective_settings
from dba.cli import main as cli
from dba.core import DatabaseInstance, DatabaseType, Finding, ReferenceCommand, Severity
from dba.credentials import (
    KeyringCredentialStore,
    PromptCredentialProvider,
    validate_monitoring_credential,
)
from dba.encrypted_credentials import CredentialResolver, EncryptedFileCredentialStore
from dba.incident import build_incident_summary
from dba.inventory import Inventory
from dba.lab_config import (
    LabDatabaseConfig,
    connect_with_lab_secret,
    read_lab_connection_profile,
    read_lab_database_config,
)
from dba.logging import redact
from dba.postgresql import PostgreSQLAdapter, _connect_with_deadline_wait
from dba.postgresql_slow import PostgreSQLSlowReport
from dba.registry import SqlScriptRegistry
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.sql_timeout import SqlDeadline

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / "config/inventory/postgressql/postgresql.test.yaml"
ASSET = "pg16"
LOAD_PROFILE = ROOT / "DBAToolkit-LoadTest/local_config.py"
MONITOR = "dba_monitor"
VERSION = "160015"
APP = "DBAToolkit-RC6-P03"
ROW = "SELECT actor_id FROM public.actor WHERE actor_id = 1 FOR UPDATE"
RELATION_LOCK = "LOCK TABLE ONLY public.actor IN ACCESS EXCLUSIVE MODE"
RELATION_WAIT = "SELECT actor_id FROM public.actor WHERE actor_id = 1"
OBSERVE = """
SELECT pid, backend_start, xact_start, query_start, datid, datname, state, wait_event_type, wait_event,
       client_addr::text AS client_addr, client_port, usename, application_name, backend_xid::text AS backend_xid,
       pg_catalog.pg_blocking_pids(pid) AS blockers
FROM pg_catalog.pg_stat_activity WHERE pid = %s
"""
IDENTITY = """
SELECT current_user AS role_name, session_user = current_user AS original_role,
       current_database() AS database, current_setting('server_version_num') AS version,
       inet_server_addr()::text AS server_addr, inet_server_port() AS server_port,
       pg_postmaster_start_time() AS server_started, current_setting('transaction_read_only') = 'on' AS read_only
"""
LOCKS = """
SELECT COALESCE(jsonb_agg(to_jsonb(scoped)), '[]'::jsonb) AS rows
FROM (
    SELECT pid, locktype, database::bigint AS database, relation::bigint AS relation,
           transactionid::text AS transactionid, mode, granted, waitstart
    FROM pg_catalog.pg_locks WHERE pid = ANY(%s::int[]) AND locktype IN ('transactionid', 'relation')
    ORDER BY pid, locktype, mode LIMIT 101
) AS scoped
"""
CLEAN = """
SELECT count(*) AS sessions, count(*) FILTER (WHERE state = 'active') AS requests,
       count(*) FILTER (WHERE xact_start IS NOT NULL) AS transactions,
       (SELECT count(*) FROM pg_catalog.pg_locks WHERE pid = ANY(%s::int[])) AS locks
FROM pg_catalog.pg_stat_activity WHERE pid = ANY(%s::int[])
"""


def check(value: Any, label: str) -> None:
    if not value:
        raise AssertionError(label)


def save(output: Path, name: str, data: Any) -> None:
    with (output / name).open("x", encoding="utf-8") as stream:
        json.dump(redact(data), stream, ensure_ascii=False, indent=2, default=str)


def query(connection: Any, sql: str, bindings: tuple[Any, ...] = (),
          *, timeout: int = 4) -> dict[str, Any] | None:
    connection._dba_sql_deadline = SqlDeadline.start(timeout)
    with connection.cursor() as cursor:
        cursor.execute(sql, bindings or None)
        if not cursor.description:
            return None
        row = cursor.fetchone()
        return dict(zip((column.name for column in cursor.description), row, strict=True)) if row else None


def refuse_enrollment(*_: Any) -> None:
    raise AssertionError("Existing secure credential entry required")


def verify_identity(connection: Any, role: str, database: str, *, read_only: bool) -> dict[str, Any]:
    identity = query(connection, IDENTITY)
    check(identity and identity.pop("role_name") == role and identity["original_role"]
          and identity["database"] == database and identity["version"] == VERSION
          and identity["server_addr"] and identity["server_port"] == 5432
          and identity["read_only"] is read_only
          and connection.info.host in {"127.0.0.1", "localhost"} and connection.info.port == 5432,
          "database, role, version or connection target mismatch")
    assert identity is not None
    return identity


def rollback(connection: Any) -> None:
    connection._dba_sql_deadline = SqlDeadline.start(4)
    connection.rollback()


def verify(output: Path, kind: str, native: dict[str, Any]) -> None:
    doc = json.loads((output / "slow.json").read_text(encoding="utf-8"))
    raw = doc["report"]
    details = raw["details"]
    owner, waiter = native["owner"], native["waiter"]
    lock_kind = "transactionid" if kind == "transactionid" else "relation"
    root = next(row for row in details["roots"] if row["pid"] == owner["pid"])
    evidence = details["pg_blocking_evidence"]
    for observed in [*native["owners"], waiter]:
        sampled = evidence["session_identities"][str(observed["pid"])]
        check(all(sampled[key] == observed[key] for key in
                  ("pid", "datid", "datname", "usename", "application_name", "client_addr", "client_port"))
              and sampled["backend_start"] == observed["backend_start"].isoformat()
              and sampled["xact_start"] == observed["xact_start"].isoformat()
              and observed["application_name"] == APP, "workload source identity")
    for observed in native["owners"]:
        counts = next(row for row in details["roots"] if row["pid"] == observed["pid"])
        check((counts["direct_blocked_count"], counts["indirect_blocked_count"], counts["blocked_count"])
              == (1, 0, 1), "fixture direct, indirect and total impact")
    check(root["backend_start"] == owner["backend_start"].isoformat()
          and root["xact_start"] == owner["xact_start"].isoformat()
          and root["datid"] == owner["datid"] and root["client_addr"] == owner["client_addr"]
          and root["client_port"] == owner["client_port"] and root["client_port"] > 0
          and root["state"] == "idle in transaction" and root["wait_event"] == "ClientRead"
          and root["unfinished_transaction_confirmed"] is True
          and root["transaction_age_seconds"] >= 1, "root identity, ClientRead or transaction age")
    edge = next(row for row in evidence["edges"] if row["blocked_pid"] == waiter["pid"]
                and row["blocker_pid"] == owner["pid"])
    requested = edge["waiting_lock"]
    check(evidence["status"] == "AVAILABLE" and edge["relation_type"] == "HARD"
          and edge["blocked_backend_start"] == waiter["backend_start"].isoformat()
          and requested["locktype"] == lock_kind and requested["granted"] is False
          and edge["blocking_lock"]["granted"] is True
          and requested["waitstart"] and requested["lock_wait_ms"] >= 1000, "native conflict or wait time")
    for proof in (requested, edge["blocking_lock"]):
        fields = ("pid", "locktype", "database", "relation", "transactionid", "mode", "granted")
        check(any(all(proof.get(key) == exact.get(key) for key in fields)
                  and (not proof.get("waitstart") or (exact.get("waitstart")
                       and datetime.fromisoformat(proof["waitstart"]) == datetime.fromisoformat(exact["waitstart"])))
                  for exact in native["lock_rows"]), "independent native lock identity, mode or waitstart mismatch")
    wait_start = datetime.fromisoformat(requested["waitstart"])
    lock_sample = datetime.fromisoformat(requested["lock_sampled_at"])
    check(abs((lock_sample - wait_start).total_seconds() * 1000 - requested["lock_wait_ms"]) <= 1,
          "lock wait duration differs from native timestamps")
    if lock_kind == "relation":
        check(requested["database"] == waiter["datid"] and requested["relation"] == native["actor_oid"]
              and requested["object_name"] is None and requested["object_resolution"] == "CROSS_DATABASE"
              and requested["lock_database_name"] == waiter["datname"], "cross-database relation OID evidence")
    if kind == "multi_parent":
        blockers = {row["pid"] for row in native["owners"]}
        check(blockers.issubset(details["blocking_graph"]["parents"][str(waiter["pid"])]), "multi-parent edges")
        hard = {row["blocker_pid"] for row in evidence["edges"]
                if row["blocked_pid"] == waiter["pid"] and row["relation_type"] == "HARD"}
        check(blockers.issubset(hard), "both holders must have independent hard-lock evidence")
    check(evidence["wait_summary"]["longest_ms"] >= requested["lock_wait_ms"],
          "Incident source lost the independently matched lock wait")
    instance = DatabaseInstance(**{**raw["instance"], "db_type": DatabaseType.POSTGRESQL})
    findings = tuple(Finding(**{**row, "severity": Severity(row["severity"]),
                                "reference_commands": tuple(ReferenceCommand(cmd["text"], cmd["description"])
                                                            for cmd in row["reference_commands"])})
                     for row in raw["findings"])
    report = PostgreSQLSlowReport(instance, datetime.fromisoformat(raw["diagnosed_at"]), raw["scenario"],
                                  findings, details)
    replay = HtmlReportRenderer().render(build_report_model(report, build_incident_summary(report)))
    with (output / "replay.html").open("x", encoding="utf-8") as stream:
        stream.write(replay)
    lock_id = requested["transactionid"] if lock_kind == "transactionid" else requested["relation"]
    tokens = ("硬阻塞", "ClientRead", f"{lock_kind}={lock_id}", f"{requested['lock_wait_ms']:,} ms",
              str(owner["client_port"]), APP, owner["datname"], owner["usename"], requested["mode"])
    for page in (replay, (output / "slow.html").read_text(encoding="utf-8")):
        check(all(token in page for token in tokens), "paired HTML, replay and JSON mismatch")
    terminal = (output / "slow-cli.txt").read_text(encoding="utf-8")
    check(f"PID {waiter['pid']} ← {owner['pid']} · 硬阻塞" in terminal
          and f"锁等待 {requested['lock_wait_ms']} ms" in terminal
          and APP in terminal and str(owner["client_port"]) in terminal
          and "直接影响：1；间接影响：0；总影响：1" in terminal, "CLI and JSON mismatch")
    check(raw["instance"]["credential_alias"] == "[REDACTED]", "credential alias not redacted")
    save(output, "verification.json", {"scope": "WINDOWS_LOCAL_REAL_E2E", "locktype": kind,
                                      "capture_started_at": doc["capture_started_at"],
                                      "root": root["pid"], "waiter": waiter["pid"], "wait_ms": requested["lock_wait_ms"],
                                      "root_impact": {"direct": 1, "indirect": 0, "total": 1},
                                      "transaction_age_seconds": root["transaction_age_seconds"],
                                      "object_resolution": "CROSS_DATABASE_OID" if lock_kind == "relation" else "NOT_APPLICABLE"})


def run_scenario(output: Path, kind: str, monitor: Any, connect: Any, args: list[str], resolver: Any) -> None:
    output.mkdir()
    native: dict[str, Any] = {}
    prepared_sql = "SELECT count(*) AS count FROM pg_catalog.pg_prepared_xacts WHERE database = %s"
    prepared_before = query(monitor, prepared_sql, ("pagila",))
    with contextlib.ExitStack() as stack:
        owners = [stack.enter_context(contextlib.closing(connect())) for _ in range(2 if kind == "multi_parent" else 1)]
        owner = owners[0]
        waiter = stack.enter_context(contextlib.closing(connect()))
        owner_pids = [conn.info.backend_pid for conn in owners]
        pids = [*owner_pids, waiter.info.backend_pid]
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                if kind != "transactionid":
                    identity = query(owner, "SELECT 'public.actor'::regclass::oid AS oid")
                    check(identity, "fixture OID unavailable")
                    native["actor_oid"] = identity["oid"]
                    owner_lock = ("LOCK TABLE ONLY public.actor IN ACCESS SHARE MODE"
                                  if kind == "multi_parent" else RELATION_LOCK)
                    for connection in owners:
                        query(connection, owner_lock)
                else:
                    check(query(owner, ROW) == {"actor_id": 1}, "fixture row unavailable")
                waiter_sql = {"transactionid": ROW, "relation": RELATION_WAIT, "multi_parent": RELATION_LOCK}[kind]
                pending = pool.submit(query, waiter, waiter_sql, timeout=17)
                try:
                    until = time.monotonic() + 3
                    while True:
                        observed = query(monitor, OBSERVE, (pids[-1],))
                        if observed and set(owner_pids).issubset(observed["blockers"]):
                            break
                        check(time.monotonic() < until and not pending.done(), "lock wait not observed")
                        time.sleep(0.1)
                    time.sleep(1.2)
                    observed_owners = [query(monitor, OBSERVE, (pid,)) for pid in owner_pids]
                    native_locks = query(monitor, LOCKS, (pids,))
                    check(native_locks and len(native_locks["rows"]) <= 100, "native lock evidence missing or over limit")
                    native.update(owner=observed_owners[0], owners=observed_owners,
                                  waiter=query(monitor, OBSERVE, (pids[-1],)), lock_rows=native_locks["rows"],
                                  diagnostic_role=MONITOR, fixture="pagila.public.actor")
                    save(output, "native.json", native)
                    expected_wait = "transactionid" if kind == "transactionid" else "relation"
                    check(all(item and item["wait_event"] == "ClientRead" for item in observed_owners)
                          and native["waiter"]["wait_event"] == expected_wait, "expected client/lock waits")
                    with ((output / "slow-cli.txt").open("x", encoding="utf-8") as capture,
                          contextlib.redirect_stdout(capture)):
                        code = cli([*args, "diagnose", ASSET, "slow", "--report", str(output / "slow.html")],
                                   provider=resolver)
                    check(code == 0 and not pending.done(), "formal capture missed the bounded wait")
                finally:
                    for connection in owners:
                        rollback(connection)
        finally:
            rollback_errors = 0
            for connection in [*owners, waiter]:
                try:
                    rollback(connection)
                except (psycopg.Error, TimeoutError):
                    rollback_errors += 1
                finally:
                    connection.close()
            until = time.monotonic() + 3
            cleared = query(monitor, CLEAN, (pids, pids))
            while cleared and any(cleared.values()) and time.monotonic() < until:
                time.sleep(0.1)
                cleared = query(monitor, CLEAN, (pids, pids))
            prepared_after = query(monitor, prepared_sql, ("pagila",))
            save(output, "cleanup.json", {"scoped": cleared, "prepared_before": prepared_before,
                                          "prepared_after": prepared_after, "rollback_errors": rollback_errors})
            check(cleared == {"sessions": 0, "requests": 0, "transactions": 0, "locks": 0}
                  and prepared_before is not None and prepared_before == prepared_after and not rollback_errors,
                  "fixture cleanup not independently observed")
    verify(output, kind, native)


def run(output: Path, load_credential_alias: str | None = None, *, confirmed_profile: bool = False) -> int:
    stage = "host gate"
    try:
        check(sys.platform == "win32" and Path.cwd() == ROOT
              and Path(sys.executable).resolve() == (ROOT / ".venv/Scripts/python.exe").resolve()
              and os.environ.get("RC6_PG_HOST_GATE") == "VerifiedDesktopDocker", stage)
        inventory = Inventory.load(INVENTORY)
        asset = inventory.get(ASSET)
        check(len(inventory.instances) == 1 and asset.enabled
              and (asset.db_type, asset.host, asset.port, asset.database, asset.environment) ==
              (DatabaseType.POSTGRESQL, "127.0.0.1", 5432, "postgres", "test"), "asset gate")
        stage = "credential gate"
        os_store, encrypted_store = KeyringCredentialStore(), EncryptedFileCredentialStore()
        resolver = CredentialResolver(os_store, encrypted_store, PromptCredentialProvider(), database_id=asset.id,
                                      credential_prompt=refuse_enrollment)
        credential = resolver.get_credential(asset.credential_alias)
        validate_monitoring_credential(credential)
        profile = read_lab_database_config(LOAD_PROFILE, "pg")
        check(profile.host in {"localhost", "127.0.0.1"} and profile.port == 5432
              and profile.database == "pagila" and credential.username == MONITOR
              and profile.user != MONITOR, "workload or monitoring profile mismatch")
        args = ["--inventory", str(INVENTORY), "--sql-root", str(ROOT / "sql")]
        stage = "formal preflight"
        with contextlib.redirect_stdout(io.StringIO()) as capture:
            code = cli([*args, "test-connection", ASSET, "--json"], provider=resolver)
        preflight = json.loads(capture.getvalue())
        if isinstance(preflight.get("credential"), dict):
            preflight["credential"].pop("alias", None)
        save(output, "preflight-redacted.json", preflight)
        check(code == 0 and preflight.get("success") is True and str(preflight.get("version")) == VERSION
              and preflight.get("account_security", {}).get("classification") == "NON_PRIVILEGED", stage)
        settings = _effective_settings(asset, None)
        stage = "scoped observer"
        with PostgreSQLAdapter(asset, resolver, SqlScriptRegistry(ROOT / "sql"), settings) as observer:
            monitor_identity = verify_identity(observer._connection, MONITOR, "postgres", read_only=True)
            save(output, "monitor-identity.json", {"role": MONITOR, **monitor_identity})
            stage = "load credential lookup"
            if load_credential_alias is not None:
                check(load_credential_alias != asset.credential_alias, "load and monitor credentials must be separate")
                load_resolver = CredentialResolver(os_store, encrypted_store, PromptCredentialProvider(),
                                                   credential_prompt=refuse_enrollment)
                loaded = load_resolver.get_credential(load_credential_alias)
                check(loaded.username == profile.user, "stored load identity differs from the approved lab profile")
                load_secret = None
                credential_source = "existing secure credential entry"
            else:
                check(confirmed_profile, "confirmed local lab credential source required")
                entered, load_secret = read_lab_connection_profile(LOAD_PROFILE, "pg")
                check(entered == profile, "lab profile changed during validation")
                loaded = None
                credential_source = "user-confirmed existing local lab profile"

            def open_workload(config: LabDatabaseConfig, password: str) -> Any:
                check(password and password != credential.password and config == profile,
                      "load and monitor credentials must be separate")
                connection = _connect_with_deadline_wait(
                    psycopg, host=asset.host, port=config.port, dbname=config.database, user=config.user,
                    password=password, sslmode=settings.sslmode, connect_timeout=5, autocommit=False,
                    application_name=APP,
                    options="-c statement_timeout=14000 -c lock_timeout=12000 -c idle_in_transaction_session_timeout=20000",
                )
                try:
                    identity = verify_identity(connection, config.user, "pagila", read_only=False)
                    check(all(identity[key] == monitor_identity[key] for key in
                              ("server_addr", "server_port", "server_started")), "load and monitor servers differ")
                    rollback(connection)
                except BaseException:
                    connection.close()
                    raise
                return connection

            def workload() -> Any:
                if loaded is not None:
                    return open_workload(profile, loaded.password)
                assert load_secret is not None
                return connect_with_lab_secret(load_secret, open_workload, profile)

            stage = "workload identity and role"
            with contextlib.closing(workload()) as control:
                role = query(control, "SELECT rolsuper FROM pg_catalog.pg_roles WHERE rolname = current_user")
                check(role == {"rolsuper": True}, "configured load role is not the approved lab superuser")
                identity = verify_identity(control, profile.user, "pagila", read_only=False)
                save(output, "workload-identity.json", {"separate_login_verified": True, "source": credential_source,
                                                        "superuser": True, **identity})
                rollback(control)
            for kind in ("transactionid", "relation", "multi_parent"):
                stage = kind
                run_scenario(output / kind, kind, observer._connection, workload, args, resolver)
        return 0
    except Exception as exc:
        save(output, "verification-failed.json", {"stage": stage, "error_type": type(exc).__name__,
                                                "sqlstate": getattr(exc, "sqlstate", None),
                                                "assertion": str(exc) if isinstance(exc, AssertionError) else None,
                                                "time": datetime.now(timezone.utc).isoformat()})
        print(f"Stopped at {stage}. See restricted evidence.")
        return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--load-credential-alias")
    source.add_argument("--confirmed-lab-load-profile", action="store_true")
    options = parser.parse_args()
    target = options.output.resolve()
    check(target.is_relative_to(ROOT / "reports"), "invalid evidence directory")
    target.mkdir()
    raise SystemExit(run(target, options.load_credential_alias, confirmed_profile=options.confirmed_lab_load_profile))
