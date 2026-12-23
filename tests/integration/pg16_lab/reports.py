"""Real Toolkit CLI with a one-asset file and ephemeral monitor-only provider."""
from __future__ import annotations

import contextlib
import io
import json
import logging
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

from dba.cli import main as cli
from dba.credentials import Credential, CredentialProvider, validate_monitoring_credential
from dba.inventory import Inventory
from dba.logging import SafeFormatter
from dba.postgresql import _connect_with_deadline_wait

from .cluster import ROOT, Cluster, certificates, require, until, write

ALIAS = "pg1611_ephemeral"
HOST = "127.0.0.1"


@dataclass(frozen=True)
class Trial:
    name: str
    mode: str | None = "verify-full"
    error: str = ""
    ca: str = "ca.pem"
    settings: str | None = None

    @property
    def effective(self) -> str:
        return self.mode or self.settings or "verify-full"


def ssl_cases(case: str) -> list[Trial]:
    if case == "plain":
        return [Trial(mode, mode, "SSL_UNSUPPORTED") for mode in ("require", "verify-ca", "verify-full")] + [
            Trial(mode, mode) for mode in ("allow", "prefer", "disable")]
    if case == "mismatch":
        return [Trial("name", error="SSL_HOST_MISMATCH"), Trial("chain", "verify-ca")]
    require(case == "tls", "invalid_matrix")
    return [Trial(mode, mode) for mode in ("disable", "allow", "prefer", "require", "verify-ca", "verify-full")] + [
        Trial("default", None), Trial("global", None, settings="verify-ca"),
        Trial("override", settings="disable"), Trial("missing", error="SSL_ROOT_CERTIFICATE", ca="absent.pem"),
        Trial("missing-ca", "verify-ca", "SSL_ROOT_CERTIFICATE", "absent.pem"),
        Trial("wrong-ca", "verify-ca", "SSL_CERTIFICATE_INVALID", "wrong.pem"),
        Trial("wrong", error="SSL_CERTIFICATE_INVALID", ca="wrong.pem"),
        Trial("require-no-ca", "require", ca="absent.pem"),
        Trial("require-wrong-ca", "require", "SSL_CERTIFICATE_INVALID", "wrong.pem"),
        Trial("bad-login", error="AUTHENTICATION_FAILED"), Trial("hba", error="HBA_REJECTED"),
        Trial("missing-db", error="DATABASE_NOT_FOUND"), Trial("protocol", error="TLS_HANDSHAKE_FAILED")]


class Monitor(CredentialProvider):
    def __init__(self, lab: Cluster, trial: Trial):
        self.credential = Credential("lab_denied" if trial.name == "hba" else "lab_monitor",
                                     lab.access["lab_monitor"] + ("x" if trial.name == "bad-login" else ""))
        validate_monitoring_credential(self.credential)

    def get_credential(self, alias: str) -> Credential:
        require(alias == ALIAS, "unexpected_alias")
        return self.credential


def asset(lab: Cluster, trial: Trial) -> dict[str, Any]:
    return {"databases": [dict(id="pg1611_" + lab.case, name="PG1611 isolated", host=HOST, port=lab.port,
                               database="lab_absent" if trial.name == "missing-db" else "lab", db_type="postgresql",
                               enabled=True, environment="test", version_family="16", credential_alias=ALIAS,
                               connection={"sslmode": trial.mode} if trial.mode else {})]}


def check_asset(path: Path, lab: Cluster, trial: Trial) -> str:
    require(not path.is_symlink() and json.loads(path.read_text("utf8")) == asset(lab, trial), "inventory_changed")
    item, = Inventory.load(path).instances
    require((item.host, item.port, item.environment, item.enabled, item.db_type.value) ==
            (HOST, lab.port, "test", True, "postgresql"), "wrong_asset")
    return item.id


def connection(lab: Cluster, role: str) -> Any:
    require(role in {"lab_worker", "lab_observe"} and lab.case not in {"plain", "mismatch"}, "control_role")
    require(lab.owned("p")["running"], "primary_stopped")
    return psycopg.connect(host=HOST, port=lab.port, dbname="lab", connect_timeout=4,
                           application_name="fixture_" + role, sslmode="verify-full",
                           sslrootcert=str(lab.path / "ca.pem"), user=role, password=lab.access[role],
                           options="-c statement_timeout=3000" if role == "lab_observe" else "-c lock_timeout=30000",
                           row_factory=dict_row, autocommit=True)


class ObservedDriver:
    """Delegate to the existing psycopg deadline factory, counting actual dispatches."""

    def __init__(self, lab: Cluster, trial: Trial, monitor: Monitor):
        self.lab, self.trial, self.monitor = lab, trial, monitor
        self.calls = 0
        self.tls: dict[str, Any] = {}

    def connect(self, **options: Any) -> Any:
        self.calls += 1
        expected = asset(self.lab, self.trial)["databases"][0]
        require(self.calls == 1 and options["host"] == HOST and options["port"] == self.lab.port
                and options["dbname"] == expected["database"] and options["sslmode"] == self.trial.effective
                and options["user"] == self.monitor.credential.username
                and options["password"] == self.monitor.credential.password, "dispatch_changed")
        require(self.lab.owned("p")["running"], "wrong_primary")
        actual = _connect_with_deadline_wait(psycopg, **options)
        with contextlib.ExitStack() as stack:
            stack.callback(actual.close)
            self.observe(int(actual.info.backend_pid))
            stack.pop_all()
        return actual

    def observe(self, pid: int) -> None:
        # Separate, read-only server observation of that exact, still-open connection.
        raw = self.lab.sql("p", f"""SET ROLE lab_observe;
          SET default_transaction_read_only=on;
          SELECT row_to_json(t) FROM (
          SELECT s.pid, a.backend_start, a.application_name, s.ssl, s.version, s.cipher, s.bits
          FROM pg_stat_ssl s JOIN pg_stat_activity a USING(pid)
          WHERE s.pid={pid} AND a.usename='lab_monitor' AND a.application_name='dba-toolkit') t;""")
        self.tls = json.loads(raw)
        require(self.tls["pid"] == pid and self.tls["backend_start"], "tls_identity")


def verify_ssl(trial: Trial, lab: Cluster, data: dict[str, Any], driver: ObservedDriver, page: str) -> None:
    require(driver.calls == 1, "retry_or_no_dispatch")
    if trial.error:
        error = data["error"]
        require(not data["success"] and error["classification"] == trial.error
                and error["error_category"] == data["error_category"]
                and data["error_category"] in {"CONNECTION_FAILED", "AUTHENTICATION_FAILED"}
                and error["guidance"] and trial.effective in page, "wrong_connection_error")
        evidence = data["effective_connection"]
        require(evidence["ssl_in_use"] is None and not driver.tls, "false_tls_claim")
    else:
        require(data["success"] and data["report"]["instance"]["credential_alias"] == "[REDACTED]",
                "diagnosis_failed")
        evidence = data["report"]["details"]["effective_connection"]
        expected = lab.case != "plain" and trial.effective not in {"allow", "disable"}
        require(driver.tls["ssl"] is expected and evidence["ssl_in_use"] is expected
                and "实际使用 SSL" in page, "tls_disagreement")
        if expected:
            require(driver.tls["cipher"] and driver.tls["version"] and driver.tls["bits"], "missing_tls")
    source = "inventory" if trial.mode else "settings" if trial.settings else "default"
    require(evidence["sslmode_source"] == source and evidence["driver_sslmode"] == trial.effective
            and evidence["configured_sslmode"] == (trial.mode or trial.settings), "ssl_provenance")


def diagnose(lab: Cluster, trial: Trial) -> dict[str, Any]:
    folder = lab.path / trial.name
    folder.mkdir()
    inventory = folder / "inventory.yaml"
    write(inventory, asset(lab, trial))
    ident = check_asset(inventory, lab, trial)
    monitor = Monitor(lab, trial)
    driver = ObservedDriver(lab, trial, monitor)
    args = ["--inventory", str(inventory), "--sql-root", str(ROOT / "sql")]
    if trial.settings:
        settings = folder / "settings.yaml"
        write(settings, {"postgresql": {"sslmode": trial.settings}})
        args.extend(["--settings", str(settings)])
    page = folder / "slow.html"
    console, audit = io.StringIO(), io.StringIO()
    if lab.case == "race" and trial.name == "during":
        class ReleaseAfterSnapshot(logging.Filter):
            def filter(self, record: logging.LogRecord) -> bool:
                event = getattr(record, "event", {})
                if event.get("sql_script") == "active_sessions" and event.get("result") == "ok":
                    (lab.path / "restore.request").touch(exist_ok=True)
                    until(lambda: (lab.path / "restored.json").exists() and (lab.path / "ack-1.json").exists(), 8)
                    write(lab.path / "race.json", {"released_after_sessions": time.time()})
                return True

    handler = logging.StreamHandler(audit)
    if lab.case == "race" and trial.name == "during":
        handler.addFilter(ReleaseAfterSnapshot())
    handler.setFormatter(SafeFormatter())
    logger = logging.getLogger("dba")
    require(not logger.handlers, "unisolated_logger")
    logger.addHandler(handler)
    env = {"PGSSLROOTCERT": str(lab.path / trial.ca), "PGSSLMODE": "allow", "PGGSSENCMODE": "disable"}
    if trial.name == "protocol":
        env["PGSSLMINPROTOCOLVERSION"] = "TLSv1.3"
    require(not env.keys() & os.environ.keys(), "unexpected_pg_environment")
    os.environ.update(env)
    started = time.monotonic()
    try:
        with contextlib.redirect_stdout(console), contextlib.redirect_stderr(console):
            code = cli([*args, "diagnose", ident, "slow", "--report", str(page)], provider=monitor, driver=driver)
    finally:
        for name in env:
            del os.environ[name]
        logger.removeHandler(handler)
    text = console.getvalue()
    markup = page.read_text("utf8")
    raw = page.with_suffix(".json").read_text("utf8")
    combined = text + audit.getvalue() + markup + raw
    require(not any(v in combined for v in lab.access.values()) and "PRIVATE KEY" not in combined
            and "postgresql://" not in combined, "sensitive_output")
    (folder / "cli.txt").write_text(text, "utf8")
    (folder / "audit.jsonl").write_text(audit.getvalue(), "utf8")
    events = [json.loads(line) for line in audit.getvalue().splitlines()]
    queries = [e for e in events if e.get("sql_script") == "sync_rep"]
    if lab.case == "race" and trial.name == "during":
        require((lab.path / "race.json").exists(), "race_not_controlled")
    write(folder / "observation.json", dict(seconds=time.monotonic() - started, exit=code, calls=driver.calls,
                                          tls=driver.tls, json_bytes=len(raw.encode()),
                                          statements=sum(bool(e.get("sql_sha256")) for e in events),
                                          sync_queries=len(queries), html_bytes=page.stat().st_size))
    data = json.loads(raw)
    require((code != 0) == bool(trial.error), "cli_exit")
    verify_ssl(trial, lab, data, driver, markup)
    if trial.error:
        return {}
    details: dict[str, Any] = data["report"]["details"]
    sync = details.get("sync_rep")
    require(len(queries) == int(bool(sync)), "query_count")
    if sync:
        require(queries[0]["result"] == "ok" and 0 < queries[0]["timeout_seconds"] <= 10
                and queries[0]["max_rows"] == 100 and not queries[0]["truncated"]
                and "同步复制确认等待" in markup, "missing_evidence")
        write(folder / "channels.json", dict(cli="同步复制确认等待" in text, html=True, json=True))
    return details


def ssl_matrix(lab: Cluster) -> None:
    if lab.case == "tls":
        other, _ = certificates("wrong", False)
        (lab.path / "wrong.pem").write_bytes(other)
    for trial in ssl_cases(lab.case):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", sys.argv[0], "trial", "--case", lab.case, "--token", lab.token,
             "--image", lab.image, "--trial", trial.name], input=lab.access["lab_monitor"].encode(),
            capture_output=True, timeout=120, creationflags=0x08000000)
        require(result.returncode == 0, "ssl_trial_" + trial.name)


def check_channels(lab: Cluster) -> None:
    """A missing console summary must fail acceptance after recovery has been checked."""
    folder = lab.path / "during"
    raw = json.loads((folder / "slow.json").read_text("utf8"))
    if raw["report"]["details"].get("sync_rep"):
        require("同步复制确认等待" in (folder / "cli.txt").read_text("utf8"), "slow_cli_summary_missing")
