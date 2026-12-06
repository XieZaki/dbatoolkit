"""Bounded RC6 lock-wait acceptance. Invoke using the reviewed Windows host gate."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

import pymysql

from dba.cli import _effective_settings
from dba.cli import main as cli
from dba.core import DatabaseInstance, DatabaseType, Finding, ReferenceCommand, Severity
from dba.credentials import KeyringCredentialStore, PromptCredentialProvider
from dba.encrypted_credentials import CredentialResolver, EncryptedFileCredentialStore
from dba.incident import build_incident_summary
from dba.inventory import Inventory
from dba.lab_config import connect_with_lab_secret, read_lab_connection_profile
from dba.mysql import MySQLAdapter
from dba.mysql_slow import MySQLSlowReport
from dba.registry import SqlScriptRegistry
from dba.reporting import HtmlReportRenderer, build_report_model

ROOT = Path(__file__).resolve().parents[2]
ASSET = "mysql84"
INVENTORY = ROOT / "config/inventory/mysql/mysql.test.yaml"
VERSION = "8.4.11"
LOCK_SQL = "SELECT language_id FROM sakila.language WHERE language_id = 1 FOR UPDATE"
WAIT_SQL = """
SELECT 1 FROM performance_schema.data_lock_waits
WHERE requesting_thread_id = %s AND blocking_thread_id = %s LIMIT 1
"""
CLEAN_SQL = """
SELECT
 (SELECT COUNT(*) FROM performance_schema.threads WHERE thread_id IN (%s,%s)) AS threads,
 (SELECT COUNT(*) FROM information_schema.innodb_trx WHERE trx_mysql_thread_id IN (%s,%s)) AS transactions,
 (SELECT COUNT(*) FROM performance_schema.data_locks WHERE thread_id IN (%s,%s)) AS locks
"""


def require(condition: bool, label: str) -> None:
    if not condition:
        raise AssertionError(label)


def save(output: Path, name: str, payload: Any) -> None:
    with (output / name).open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2, default=str)


def sample(connection: Any, query: str, parameters: tuple = ()) -> Any:
    with connection.cursor() as cursor:
        cursor.execute(query, parameters) if parameters else cursor.execute(query)
        return cursor.fetchone()


def refuse_enrollment(*_: Any) -> None:
    raise RuntimeError("Existing monitor credential session required")


def replay(document: dict[str, Any], output: Path) -> str:
    raw = document["report"]
    instance = DatabaseInstance(**{**raw["instance"], "db_type": DatabaseType.MYSQL})
    findings = tuple(Finding(**{**row, "severity": Severity(row["severity"]),
                                "reference_commands": tuple(ReferenceCommand(c["text"], c["description"])
                                                            for c in row["reference_commands"])})
                     for row in raw["findings"])
    report = MySQLSlowReport(instance, datetime.fromisoformat(raw["diagnosed_at"]), raw["scenario"],
                             findings, raw["details"])
    page = HtmlReportRenderer().render(build_report_model(report, build_incident_summary(report)))
    with (output / "replay.html").open("x", encoding="utf-8") as stream:
        stream.write(page)
    return page


def run(output: Path) -> int:
    stage = "host"
    try:
        require(sys.platform == "win32" and Path.cwd() == ROOT
                and Path(sys.executable).resolve() == (ROOT / ".venv/Scripts/python.exe").resolve()
                and os.environ.get("RC6_MYSQL_HOST_GATE") == "VerifiedDesktopDocker", "host gate")
        inventory = Inventory.load(INVENTORY)
        asset = inventory.get(ASSET)
        require(len(inventory.instances) == 1 and asset.enabled and
                (asset.db_type, asset.host, asset.port, asset.database, asset.environment) ==
                (DatabaseType.MYSQL, "127.0.0.1", 3306, "mysql", "test"), "asset gate")
        stage = "credential"
        resolver = CredentialResolver(KeyringCredentialStore(), EncryptedFileCredentialStore(),
                                      PromptCredentialProvider(), database_id=asset.id,
                                      credential_prompt=refuse_enrollment)
        credential = resolver.get_credential(asset.credential_alias)
        cfg, secret = read_lab_connection_profile(ROOT / "DBAToolkit-LoadTest/local_config.py", "mysql")
        require((cfg.host, cfg.port, cfg.database) == ("127.0.0.1", 3306, "sakila")
                and cfg.user.casefold() != credential.username.casefold(), "workload identity")
        settings = _effective_settings(asset, None)
        registry = SqlScriptRegistry(ROOT / "sql")
        connection_args = ["--inventory", str(INVENTORY), "--sql-root", str(ROOT / "sql")]
        stage = "monitor_preflight"
        with (output / "preflight.json").open("x", encoding="utf-8") as capture, contextlib.redirect_stdout(capture):
            code = cli([*connection_args, "test-connection", ASSET, "--json"], provider=resolver)
        preflight = json.loads((output / "preflight.json").read_text(encoding="utf-8"))
        require(code == 0 and preflight.get("success") is True and preflight.get("version") == VERSION
                and preflight.get("account_security", {}).get("classification") == "NON_PRIVILEGED",
                "monitored asset was not ready")

        def workload(_: Any, password: str) -> Any:
            return pymysql.connect(host=cfg.host, port=cfg.port, database=cfg.database, user=cfg.user,
                                   password=password, autocommit=False, connect_timeout=5, read_timeout=20,
                                   write_timeout=5, local_infile=False, program_name="DBAToolkit-RC6-p02")

        stage = "lock_fixture"
        with MySQLAdapter(asset, resolver, registry, settings) as observer:
            connection = observer._connection
            with contextlib.ExitStack() as stack:
                owner = stack.enter_context(connect_with_lab_secret(secret, workload, cfg))
                waiter = stack.enter_context(connect_with_lab_secret(secret, workload, cfg))
                pids = tuple(sample(conn, "SELECT CONNECTION_ID(), DATABASE(), @@version") for conn in (owner, waiter))
                require(all(row[1:] == ("sakila", VERSION) for row in pids), "workload server identity")
                ids = tuple(row[0] for row in pids)
                tids = tuple(sample(connection, "SELECT THREAD_ID FROM performance_schema.threads "
                                    "WHERE PROCESSLIST_ID=%s", (pid,))[0] for pid in ids)
                pool = ThreadPoolExecutor(max_workers=1)
                try:
                    require(sample(owner, LOCK_SQL) == (1,), "owner fixture row missing")
                    pending = pool.submit(sample, waiter, LOCK_SQL)
                    end = time.monotonic() + 5
                    while not sample(connection, WAIT_SQL, (tids[1], tids[0])):
                        require(time.monotonic() < end and not pending.done(), "native wait not observed")
                        time.sleep(0.10)
                    # Allow a positive whole-second transaction age to be sampled.
                    time.sleep(1.2)
                    stage = "capture"
                    html = output / "slow.html"
                    with (output / "slow-cli.txt").open("x", encoding="utf-8") as capture, contextlib.redirect_stdout(capture):
                        code = cli([*connection_args, "diagnose", ASSET, "slow", "--report", str(html), "--quiet"],
                                   provider=resolver)
                    require(code == 0 and html.is_file() and html.with_suffix(".json").is_file(), "paired capture failed")
                finally:
                    try:
                        owner.rollback()
                    finally:
                        pool.shutdown(wait=True)
                        waiter.rollback()
            stage_after_cleanup = stage
            stage = "cleanup"
            end = time.monotonic() + 5
            remaining = sample(connection, CLEAN_SQL, (*tids, *ids, *tids))
            while remaining != (0, 0, 0) and time.monotonic() < end:
                time.sleep(0.10)
                remaining = sample(connection, CLEAN_SQL, (*tids, *ids, *tids))
            save(output, "cleanup.json", dict(zip(("threads", "transactions", "locks"), remaining, strict=True)))
            require(remaining == (0, 0, 0), "fixture cleanup not independently observed")
            stage = stage_after_cleanup
        stage = "parity"
        document = json.loads((output / "slow.json").read_text(encoding="utf-8"))
        details = document["report"]["details"]
        root = next(r for r in details["roots"] if r["processlist_id"] == ids[0])
        evidence = details["mysql_blocking_evidence"]
        matched = [edge for edge in evidence["edges"]
                   if (edge["blocker_pid"], edge["blocked_pid"]) == ids]
        require(root["command_name"] == "Sleep" and root["transaction_identity_quality"] == "VERIFIED"
                and root["current_sql"] is None and type(root["transaction_age_seconds"]) is int
                and root["transaction_age_seconds"] >= 1,
                "Sleep root and transaction identity")
        require(any(edge["requested"]["object_name"] == "language" and edge["requested"]["index_name"] == "PRIMARY"
                    and edge["held"]["lock_mode"] for edge in matched), "native object and mode")
        tx = details["mysql_session_transactions"][str(ids[1])]
        require(tx["trx_state"] == "LOCK WAIT" and tx["trx_wait_started"] is not None
                and type(tx["innodb_lock_wait_ms"]) is int and tx["innodb_lock_wait_ms"] >= 1000, "InnoDB lock time")
        history = next((row for row in details["recent_statements"] if row.get("session_id") == ids[0]), {})
        if history.get("evidence_status") == "AVAILABLE":
            require(history["thread_id"] == tids[0] and bool(history["statements"])
                    and all(row["session_id"] == ids[0] and row["thread_id"] == tids[0]
                            and type(row["event_id"]) is int and row["event_id"] > 0
                            for row in history["statements"]), "history connection/thread/event identity")
        rendered = replay(document, output)
        for page in (html.read_text(encoding="utf-8"), rendered):
            require(all(token in page for token in ("Sleep", "sakila.language", "PRIMARY", "InnoDB 锁等待",
                                                    f"{tx['innodb_lock_wait_ms']:,} ms（InnoDB）")), "HTML/JSON mismatch")
            if history.get("evidence_status") == "AVAILABLE":
                require("事务归属未证实" in page, "history context label absent")
        save(output, "verification.json", {"scope": "WINDOWS_LOCAL_REAL_E2E", "asset": ASSET, "version": VERSION,
                                            "blocker": ids[0], "waiter": ids[1], "lock_count": len(matched),
                                            "wait_ms": tx["innodb_lock_wait_ms"], "graph_status": evidence["status"],
                                            "root_transaction_age_seconds": root["transaction_age_seconds"],
                                            "history_evidence_status": history.get("evidence_status"),
                                            "history_event_count": len(history.get("statements", ())),
                                            "stmt_wait_visibility": details.get("wait_detail_status"),
                                            "history_scope": "Completed thread history is not transaction causality",
                                            "cleanup": "threads, transactions and locks independently zero"})
        return 0
    except Exception as exc:
        save(output, "verification-failed.json", {"stage": stage, "error_type": getattr(exc, "error_type",
             type(exc).__name__), "assertion": str(exc) if type(exc) is AssertionError else None})
        return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir()
    raise SystemExit(run(args.output))
