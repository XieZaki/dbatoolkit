"""Offline only. Deny transport even when a test double is missing."""
import datetime as dt
import json
import logging
import secrets
import subprocess
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

import psycopg
import pytest
from cryptography import x509
from integration import verify_pg1611 as entry
from integration.pg16_lab import cluster as c
from integration.pg16_lab import exercise as e
from integration.pg16_lab import reports as r
from test_postgresql import FakeDriver, result, session

IMAGE = "postgres:16.11-bookworm@sha256:" + "a"*64
TOKEN = "01"*8


@pytest.fixture(autouse=True)
def lab(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> c.Cluster:
    deny = Mock(side_effect=AssertionError("offline only"))
    for module, attribute in [(c, "docker"), (entry, "docker"), (r, "_connect_with_deadline_wait"),
                              (psycopg, "connect"), (subprocess, "Popen")]:
        monkeypatch.setattr(module, attribute, deny)
    monkeypatch.setattr(c, "ROOT", tmp_path)
    path = tmp_path / "reports" / ("pg1611-" + TOKEN)
    path.mkdir(parents=True)
    return c.Cluster(path, "chain", IMAGE, TOKEN)


@pytest.mark.parametrize("case", c.CASES)
def test_topology(lab: c.Cluster, case: str) -> None:
    batch = c.Cluster(lab.path, case, IMAGE, TOKEN)
    assert batch.plan() == json.loads(json.dumps(batch.plan()))
    batch.ids.update(client="c"*64, stream="d"*64)
    for node in batch.nodes:
        cmd = batch.create_args(node)
        assert "--pull=never" in cmd and "--read-only" in cmd and "--privileged" not in cmd
        assert ("--publish" in cmd) == (node == "p")
        assert ("127.0.0.1:" + str(batch.port) + ":5432" in cmd) == (node == "p")
    trial = r.Trial("before")
    path = lab.path / "inventory.yaml"
    c.write(path, r.asset(batch, trial))
    assert r.check_asset(path, batch, trial) == "pg1611_" + case
    forged = r.asset(batch, trial)
    forged["databases"][0]["environment"] = "production"
    path.write_text(json.dumps(forged))
    with pytest.raises(c.Stop, match="inventory_changed"):
        r.check_asset(path, batch, trial)


def test_invalid_batch(lab: c.Cluster) -> None:
    for image, token in [(IMAGE, "../"), ("postgres:latest", TOKEN), (IMAGE, "ab"*8)]:
        with pytest.raises(c.Stop):
            c.Cluster(lab.path, "chain", image, token)
    with pytest.raises(c.Stop):
        entry.desktop()


@pytest.mark.parametrize("mismatch", [False, True])
def test_certs(mismatch: bool) -> None:
    ca, pairs = c.certificates("example-p", mismatch)
    assert b"PRIVATE" not in ca and len(set(key for _, key in pairs.values())) == 3
    cert = x509.load_pem_x509_certificate(pairs["p"][0])
    cert.verify_directly_issued_by(x509.load_pem_x509_certificate(ca))
    san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert bool(san.get_values_for_type(x509.IPAddress)) != mismatch
    assert san.get_values_for_type(x509.DNSName) == ["example-p"]


def test_init(lab: c.Cluster, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[tuple[str, ...], bytes]] = []

    def fake(*args: str, data: bytes = b"", **kwargs: Any) -> str:
        calls.append((args, data))
        if "create" in args:
            return f"{len(calls):064x}"
        if "inspect" in args and args[0] != "image":
            name, = [k for k, v in lab.ids.items() if v == args[-1]]
            nets = {lab.prefix+"-"+k: {"NetworkID": lab.ids[k]} for k in ["stream"]}
            ports = {"5432/tcp": [{"HostIp": r.HOST, "HostPort": str(lab.port)}]} if name == "p" else {}
            return json.dumps([lab.prefix+"-"+name, {c.LABEL: TOKEN}, IMAGE, nets, ports, True])
        if "--version" in args:
            return "postgres (PostgreSQL) 16.11"
        if b"pg_is_in_recovery()" in data:
            return "f" if lab.ids["p"] in args else "t"
        if b"server_version_num" in data:
            return "160011"
        return "1"

    monkeypatch.setattr(c, "docker", fake)
    lab.initialize()
    assert len(lab.ids) == 5
    argv = repr([a for a, _ in calls])
    assert argv.count("pg_basebackup") == 2 and "sslmode=verify-full" in argv
    sql = b"".join(d for _, d in calls if b"CREATE ROLE" in d)
    assert b"GRANT pg_monitor TO lab_monitor, lab_observe" in sql
    assert b"SUPERUSER" not in sql and b"lab_repl LOGIN REPLICATION" in sql
    for password in lab.access.values():
        assert password.encode() in sql and password not in argv and password not in repr(lab)
        assert all(password.encode() not in p.read_bytes() for p in lab.path.iterdir())
    c.write(lab.path / "plan.json", lab.plan())
    entry.reopen(c.Cluster(lab.path, lab.case, IMAGE, TOKEN))


@pytest.mark.parametrize("case", c.FAULTS)
def test_network(lab: c.Cluster, case: str, monkeypatch: pytest.MonkeyPatch) -> None:
    lab.case = case
    node = c.FAULTS[case]
    lab.ids.update(stream="a"*64, **{node: "b"*64})
    attached = {lab.prefix+"-stream": {"NetworkID": lab.ids["stream"]}}
    operations = []

    def transport(*args: str) -> str:
        if args[1] == "inspect":
            name = "stream" if args[0] == "network" else node
            return json.dumps([lab.prefix+"-"+name, {c.LABEL: TOKEN}, IMAGE, attached, {}, True])
        operations.append(args)
        return ""

    monkeypatch.setattr(c, "docker", transport)
    lab.disturb(False)
    attached.clear()
    lab.disturb(True)
    assert operations == [("network", verb, lab.ids["stream"], lab.ids[node]) for verb in ("disconnect", "connect")]
    attached[lab.prefix+"-stream"] = {"NetworkID": "e"*64}
    with pytest.raises(c.Stop, match="foreign_network"):
        lab.disturb(False)
    assert len(operations) == 2


@pytest.mark.parametrize("trigger", ["wal_limit", "storage_limit", "requested", "deadline"])
def test_watch(lab: c.Cluster, trigger: str, monkeypatch: pytest.MonkeyPatch) -> None:
    release = threading.Event()

    def query(node: str, sql: str) -> str:
        if "diff" not in sql:
            return "0/AB"
        if trigger in {"requested", "deadline"}:
            release.wait(3)
        return str(256*1024**2 if trigger == "wal_limit" else 0)

    monkeypatch.setattr(lab, "sql", query)
    monkeypatch.setattr(lab, "run", Mock(return_value="fs 1 1 1 75% /lab"))
    restored = Mock()
    monkeypatch.setattr(lab, "disturb", restored)
    if trigger == "requested":
        (lab.path/"restore.request").touch()
    try:
        e.watch(lab, time.monotonic()+0.5)
    finally:
        release.set()
    restored.assert_called_once_with(True)
    assert json.loads((lab.path/"restored.json").read_text())["reason"] == trigger


def test_early_exit(lab: c.Cluster, monkeypatch: pytest.MonkeyPatch) -> None:
    (lab.path/"armed.json").touch()
    child = Mock()
    child.poll.return_value = None
    child.wait.return_value = 1
    monkeypatch.setattr(subprocess, "Popen", Mock(return_value=child))
    actions: list[bool] = []
    monkeypatch.setattr(lab, "disturb", actions.append)
    with pytest.raises(c.Stop, match="watchdog_failed"), e.disturbance(lab):
        raise RuntimeError("sampling failed")
    assert actions == [False, True] and (lab.path/"restore.request").exists()


def test_lock_chain() -> None:
    rows: dict[int, dict[str, Any]] = {1: dict(blockers=[], wait_event_type="IPC", wait_event="SyncRep"),
            2: dict(blockers=[1], wait_event_type="Lock"), 3: dict(blockers=[2], wait_event_type="Lock")}
    assert e.matches(rows, [1, 2, 3], True)
    rows[3]["blockers"] = [1]
    assert not e.matches(rows, [1, 2, 3], True)
    db = Mock()
    locks = [dict(pid=p, relname=n, granted=g) for p, n, g in
             [(1, "x", True), (2, "x", False), (2, "y", True), (3, "y", False)]]
    db.execute.return_value.fetchall.return_value = locks
    assert e.lock_truth(db, [1, 2, 3]) == locks
    locks.pop()
    with pytest.raises(c.Stop):
        e.lock_truth(db, [1, 2, 3])


def test_cleanup(lab: c.Cluster, monkeypatch: pytest.MonkeyPatch) -> None:
    lab.ids = {k: f"{i:064x}" for i, k in enumerate(["client", "stream", *lab.nodes])}
    with pytest.raises(c.Stop):
        lab.cleanup()
    for name in ("verified", "reviewed", "identity"):
        c.write(lab.path/(name+".json"), {})
    with pytest.raises(c.Stop):
        lab.discard_uninitialized()
    transport = Mock()
    monkeypatch.setattr(c, "docker", transport)
    monkeypatch.setattr(lab, "owned", Mock(return_value={"running": True}))
    monkeypatch.setattr(lab, "sql", Mock(return_value="1"))
    with pytest.raises(c.Stop, match="sessions_remain"):
        lab.cleanup()
    transport.assert_not_called()
    monkeypatch.setattr(lab, "sql", Mock(side_effect=["0", ""]))
    lab.cleanup()
    assert [a.args[1] for a in transport.call_args_list if a.args[0] == "rm"] == [
        lab.ids[n] for n in ("s2", "s1", "p")]


@pytest.mark.parametrize("case", ["tls", "plain", "mismatch"])
def test_cli_matrix(lab: c.Cluster, case: str, monkeypatch: pytest.MonkeyPatch) -> None:
    lab.case = case
    lab.access["lab_monitor"] = secrets.token_hex(24)
    monkeypatch.setattr(lab, "owned", Mock(return_value={"running": True}))
    monkeypatch.setattr(logging.getLogger("dba"), "handlers", [])
    messages = dict(SSL_UNSUPPORTED="server does not support SSL, but SSL was required",
                    SSL_ROOT_CERTIFICATE="root certificate file does not exist",
                    SSL_HOST_MISMATCH="certificate does not match host name",
                    SSL_CERTIFICATE_INVALID="certificate verify failed", AUTHENTICATION_FAILED="authentication failed",
                    HBA_REJECTED="pg_hba.conf rejects connection", DATABASE_NOT_FOUND='database "lab" does not exist',
                    TLS_HANDSHAKE_FAILED="SSL error: handshake failure")
    for trial in r.ssl_cases(case):
        driver = FakeDriver()
        used = case != "plain" and trial.effective not in ("disable", "allow")
        setattr(driver.connection, "info", SimpleNamespace(backend_pid=123))
        setattr(driver.connection, "pgconn", SimpleNamespace(ssl_in_use=used))
        if trial.error:
            driver.failure = Exception(messages[trial.error])
        monkeypatch.setattr(r, "_connect_with_deadline_wait", lambda _, **opts: driver.connect(**opts))
        observation = dict(pid=123, backend_start="now", ssl=used, bits=256, version="TLS", cipher="example")
        monkeypatch.setattr(lab, "sql", Mock(return_value=json.dumps(observation)))
        r.diagnose(lab, trial)
        assert driver.options.get("sslmode", trial.effective) == trial.effective


@pytest.mark.parametrize("case", ["chain", "none", "quorum", "two"])
def test_real_report_with_fake_transport(lab: c.Cluster, case: str, monkeypatch: pytest.MonkeyPatch) -> None:
    lab.case = case
    lab.access["lab_monitor"] = secrets.token_hex(24)
    monkeypatch.setattr(lab, "owned", Mock(return_value={"running": True}))
    monkeypatch.setattr(logging.getLogger("dba"), "handlers", [])
    driver = FakeDriver()
    setattr(driver.connection, "info", SimpleNamespace(backend_pid=123))
    setattr(driver.connection, "pgconn", SimpleNamespace(ssl_in_use=True))
    monkeypatch.setattr(r, "_connect_with_deadline_wait", lambda _, **opts: driver.connect(**opts))
    observation = dict(pid=123, backend_start="now", ssl=True, bits=256, version="TLS", cipher="example")
    monkeypatch.setattr(lab, "sql", Mock(return_value=json.dumps(observation)))
    results = driver.connection.results
    sessions = [session(1, wait_event_type="IPC", wait_event="SyncRep")]
    if case == "two":
        sessions.append(session(2, wait_event_type="IPC", wait_event="SyncRep"))
    if case == "chain":
        sessions.extend(session(i, wait_event_type="Lock", wait_event="relation") for i in (2, 3))
        results["blocking"] = list(result("blocking", [dict(blocker_pid=1, blocked_pid=2),
                                                       dict(blocker_pid=2, blocked_pid=3)]).rows)
    results["active_sessions"] = sessions
    config = dict(in_recovery=False, synchronous_standby_names=c.POLICIES[case], synchronous_commit="on",
                  current_lsn="1/20", standby_source="configuration file", commit_source="default")
    senders = [dict(config, pid=i, state="streaming", sync_state=state, application_name=app, client_addr="example",
                    sync_priority=1, reply_time="now", sent_lsn="1/20", write_lsn="1/20", flush_lsn="1/20",
                    replay_lsn="1/10", send_bytes=0, write_bytes=0, flush_bytes=0, replay_bytes=16)
               for i, (app, state) in enumerate(e.expected_roles(lab, True).items(), 30)]
    results["sync_rep"] = senders or [dict(config, pid=None)]
    details = r.diagnose(lab, r.Trial("during"))
    pids = [s["pid"] for s in sessions]
    before = {s["pid"]: dict(s, backend_start=dt.datetime.fromisoformat(s["backend_start"])) for s in sessions}
    folder = lab.path / "during"
    flags = json.loads((folder / "channels.json").read_text())
    print(case, flags)
    if not flags["cli"]:
        with pytest.raises(c.Stop, match="slow_cli_summary_missing"):
            r.check_channels(lab)
    else:
        r.check_channels(lab)
    (folder / "cli.txt").write_text("同步复制确认等待", "utf8")
    r.check_channels(lab)
    (folder / "cli.txt").write_text("missing", "utf8")
    with pytest.raises(c.Stop, match="slow_cli_summary_missing"):
        r.check_channels(lab)
    e.validate(lab, details, pids, senders)
    e.verify_sessions(details, before)
    before[1]["datid"] += 1
    with pytest.raises(c.Stop, match="session_drift"):
        e.verify_sessions(details, before)
    details["sync_rep"]["target_synchronous_commit"] = "on"
    with pytest.raises(c.Stop, match="incorrect_wait"):
        e.validate(lab, details, pids, senders)
