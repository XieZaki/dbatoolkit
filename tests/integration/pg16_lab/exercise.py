"""Bounded fixture transactions and independent recovery control."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from datetime import datetime
from typing import Any, Iterator

from .cluster import FAULTS, POLICIES, Cluster, require, until, write
from .reports import Trial, connection, diagnose

SENDERS = """SELECT pid, application_name, state, sync_state, sync_priority, client_addr::text,
 sent_lsn::text, write_lsn::text, flush_lsn::text, replay_lsn::text, reply_time
 FROM pg_stat_replication ORDER BY application_name"""
ACTIVITY = """SELECT pid, datid, backend_start, state, wait_event_type, wait_event,
 pg_blocking_pids(pid) AS blockers FROM pg_stat_activity WHERE pid=ANY(%s) ORDER BY pid"""
STATIC = {"async", "healthy"}
WAITING = {"single", "none", "quorum", "apply", "chain", "two", "race"}


def peers(db: Any) -> list[dict[str, Any]]:
    return list(db.execute(SENDERS).fetchall())


def roles(rows: list[dict[str, Any]]) -> dict[str, str]:
    return {r["application_name"]: r["sync_state"] for r in rows if r["state"] == "streaming"}


def expected_roles(lab: Cluster, fault: bool) -> dict[str, str]:
    result = {"lab_" + n: "async" for n in lab.nodes[1:]}
    if lab.case == "quorum":
        result = dict.fromkeys(result, "quorum")
    elif lab.case != "async":
        result["lab_s1"] = "sync"
        if lab.case in {"healthy", "switch"}:
            result["lab_s2"] = "potential"
    if fault and lab.case in FAULTS:
        del result["lab_" + FAULTS[lab.case]]
        if lab.case == "switch":
            result["lab_s2"] = "sync"
    return result


def ready(db: Any, lab: Cluster, fault: bool) -> bool:
    rows = peers(db)
    target = expected_roles(lab, fault)
    return len(rows) == len(target) and roles(rows) == target


def watch(lab: Cluster, deadline: float) -> None:
    """Separate Windows child. A lost parent cannot disarm the automatic restoration."""
    require(0 < deadline - time.monotonic() <= 45, "bad_deadline")
    start = lab.sql("p", "SELECT pg_current_wal_lsn()")
    require(re.fullmatch(r"[0-9A-F]+/[0-9A-F]+", start), "wal_position")
    stop = threading.Event()
    reasons: list[str] = []

    def sample() -> None:
        try:
            while not stop.is_set():
                used = int(lab.sql("p", f"SELECT pg_wal_lsn_diff(pg_current_wal_lsn(),'{start}')::bigint"))
                if used >= 256 * 1024**2:
                    reasons.append("wal_limit")
                    return
                for node in lab.nodes:
                    usage = lab.run(node, "df", "-Pk", "/lab").splitlines()[-1].split()[4]
                    if int(usage.rstrip("%")) >= 75:
                        reasons.append("storage_limit")
                        return
                stop.wait(1)
        finally:
            stop.set()

    threading.Thread(target=sample, daemon=True).start()
    try:
        write(lab.path / "armed.json", {"deadline": deadline})
        while time.monotonic() < deadline and not stop.wait(0.15):
            if (lab.path / "restore.request").exists():
                reasons.append("requested")
                break
    finally:
        stop.set()
        triggered = time.monotonic()
        lab.disturb(True)
        reason = reasons[0] if reasons else "deadline" if triggered >= deadline else "sampling_failed"
        write(lab.path / "restored.json", {"reason": reason, "trigger": triggered, "time": time.time()})


@contextmanager
def disturbance(lab: Cluster) -> Iterator[None]:
    if lab.case in STATIC:
        yield
        return
    # Start before injection, reserving headroom for independent Docker checks.
    deadline = time.monotonic() + 40
    args = [sys.executable, "-B", "-X", "utf8", sys.argv[0], "watch", "--token", lab.token,
            "--case", lab.case, "--image", lab.image, "--deadline", str(deadline)]
    child = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=0x08000000)
    try:
        until(lambda: (lab.path / "armed.json").exists(), 14)
        require(child.poll() is None and time.monotonic() < deadline - 15, "watchdog_not_ready")
        write(lab.path / "injection.json", dict(start=time.time(), case=lab.case, deadline=deadline))
        lab.disturb(False)
        require(child.poll() is None, "early_restore")
        yield
    finally:
        (lab.path / "restore.request").touch(exist_ok=True)
        try:
            status = child.wait(timeout=16)
        except subprocess.TimeoutExpired:
            status = -1
        if status != 0:
            lab.disturb(True)
        require(status == 0, "watchdog_failed")
        receipt = json.loads((lab.path / "restored.json").read_text("utf8"))
        if receipt["reason"] != "requested":
            lab.disturb(True)
            require(False, "safety_cutoff")


def commit(db: Any, number: int, mode: str, lock: bool, lab: Cluster) -> None:
    require(mode in {"remote_apply", "remote_write", "on"}, "bad_commit_level")
    require(not (lab.path / "restored.json").exists(), "fault_expired")
    db.execute("BEGIN")
    db.execute(f"SET LOCAL synchronous_commit = '{mode}'")
    require(db.execute("SHOW synchronous_commit").fetchone()["synchronous_commit"] == mode, "commit_level")
    if lock:
        db.execute("LOCK TABLE fixture.x IN ACCESS EXCLUSIVE MODE")
    db.execute("INSERT INTO fixture.marks VALUES (%s)", (number,))
    write(lab.path / f"commit-{number}.json", dict(mode=mode, requested=time.time(), pid=db.info.backend_pid))
    db.execute("COMMIT")
    write(lab.path / f"ack-{number}.json", dict(received=time.time(), pid=db.info.backend_pid))


def waiter(db: Any, middle: bool) -> None:
    db.execute("BEGIN")
    try:
        if middle:
            db.execute("LOCK TABLE fixture.y IN ACCESS EXCLUSIVE MODE")
            db.execute("LOCK TABLE fixture.x IN ACCESS EXCLUSIVE MODE")
        else:
            db.execute("LOCK TABLE fixture.y IN ACCESS EXCLUSIVE MODE")
    finally:
        db.execute("ROLLBACK")


def activity(db: Any, pids: list[int]) -> dict[int, dict[str, Any]]:
    return {row["pid"]: row for row in db.execute(ACTIVITY, (pids,)).fetchall()}


def matches(rows: dict[int, dict[str, Any]], pids: list[int], chain: bool) -> bool:
    for i, pid in enumerate(pids):
        row = rows.get(pid)
        if not row:
            return False
        if chain and i:
            if row["blockers"] != [pids[i-1]] or row["wait_event_type"] != "Lock":
                return False
        elif row["wait_event_type"] != "IPC" or row["wait_event"] != "SyncRep" or row["blockers"]:
            return False
    return True


def validate(lab: Cluster, details: dict[str, Any], pids: list[int], truth: list[dict[str, Any]]) -> None:
    if lab.case not in WAITING:
        require(not details.get("sync_rep"), "stale_wait")
        return
    sync = details["sync_rep"]
    require((sync["strategy"], sync["required"]) == (("ANY", 2) if lab.case == "quorum" else ("FIRST", 1))
            and sync["settings"]["standby_source"] and sync["settings"]["commit_source"]
            and "依次采集" in sync["caution"], "strategy_or_source")
    waiters = {w["pid"]: w for w in sync["waiters"]}
    require(set(waiters) == set(pids[:2 if lab.case == "two" else 1]) and
            len(sync["waiters"]) == len(waiters) and all(w["wait_ms"] is None for w in waiters.values()) and sync["target_synchronous_commit"] is None,
            "incorrect_wait")
    if lab.case == "chain":
        root = waiters[pids[0]]
        require(sync["lock_complete"] and root["is_root"] and root["direct_count"] == root["indirect_count"] == 1
                and sync["affected_pids"] == sorted(pids[1:]), "wrong_chain")
        require(all(not r["manual_action"]["commands"] for r in details["roots"]), "unsafe_reference")
    else:
        require(not sync["affected_pids"] and not any(w["is_root"] for w in waiters.values()), "false_root")
    cfg = sync["settings"]
    require(sync["complete"] and cfg["in_recovery"] is False and
            cfg["synchronous_standby_names"] == POLICIES[lab.case], "missing_replication")
    senders = sync["senders"]
    require({r["pid"] for r in senders} == {r["pid"] for r in truth}
            and roles(senders) == roles(truth), "sender_disagreement")
    for row in senders:
        original = next(r for r in truth if r["pid"] == row["pid"])
        require(all(row[k] == original[k] for k in ("application_name", "client_addr", "sync_priority",
                                                     "state", "sync_state")), "sender_drift")
        require(all(row[k] is not None for k in ("client_addr", "sync_priority", "reply_time", "sent_lsn",
                                                  "write_lsn", "flush_lsn", "replay_lsn")), "visibility_gap")
        positions = [cfg["current_lsn"], *(row[k + "_lsn"] for k in ("sent", "write", "flush", "replay"))]
        values = [(int(a, 16) << 32) + int(b, 16) for a, b in (v.split("/") for v in positions)]
        for i, key in enumerate(("send_bytes", "write_bytes", "flush_bytes", "replay_bytes")):
            diff = values[i] - values[i+1]
            require(row[key] == (diff if diff >= 0 else None), "lsn_difference")
    if lab.case in {"apply", "chain", "two"}:
        require(any(r["application_name"] == "lab_s1" and (r["replay_bytes"] or 0) > 0 for r in senders),
                "no_replay_gap")
    if lab.case == "none":
        require(not senders and "没看到已连接的 WAL sender" in sync["observation"], "empty_sender")
    if lab.case in {"single", "quorum"}:
        require("可能满足不了确认条件" in sync["observation"], "missing_shortage")


def verify_sessions(details: dict[str, Any], before: dict[int, dict[str, Any]]) -> None:
    for pid, original in before.items():
        row, = [r for r in details["sessions"] if r["pid"] == pid]
        require(row["datid"] == original["datid"] and
                datetime.fromisoformat(row["backend_start"]) == original["backend_start"] and
                (row["wait_event_type"], row["wait_event"]) ==
                (original["wait_event_type"], original["wait_event"]), "session_drift")


def lock_truth(db: Any, pids: list[int]) -> list[dict[str, Any]]:
    rows = list(db.execute("""SELECT l.pid, c.relname, l.granted FROM pg_locks l
        JOIN pg_class c ON l.relation=c.oid JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='fixture' AND l.mode='AccessExclusiveLock' AND l.pid=ANY(%s)""", (pids,)).fetchall())
    a, b, c = pids
    require({(r["pid"], r["relname"], r["granted"]) for r in rows} ==
            {(a, "x", True), (b, "x", False), (b, "y", True), (c, "y", False)}, "lock_drift")
    return rows


def recovered(lab: Cluster, count: int, deadline: float) -> None:
    # Use a fixed watermark. Do not chase the moving current WAL position.
    lsn = lab.sql("p", "SELECT pg_current_wal_lsn()")
    require(re.fullmatch(r"[0-9A-F]+/[0-9A-F]+", lsn), "bad_watermark")
    end = deadline
    for node in lab.nodes:
        if node != "p":
            require(lab.sql(node, "SELECT pg_get_wal_replay_pause_state()") == "not paused", "still_paused")
            until(lambda: lab.sql(node, f"SELECT pg_last_wal_replay_lsn()>='{lsn}'::pg_lsn") == "t",
                  end - time.monotonic())
        require(lab.sql(node, "SELECT string_agg(id::text,',' ORDER BY id) FROM fixture.marks") ==
                ("1,2" if count == 2 else "1"), "commit_not_verified")
    require(lab.sql("p", "SELECT count(*) FROM pg_stat_activity WHERE usename='lab_worker'") == "0", "busy_worker")
    require(time.monotonic() <= end, "recovery_window_exceeded")
    write(lab.path / "watermark.json", dict(lsn=lsn, marks=count, nodes=lab.nodes))


def exercise(lab: Cluster) -> None:
    count = 2 if lab.case == "two" else 1
    chain = lab.case == "chain"
    mode = {"write": "remote_write", "flush": "on"}.get(lab.case, "remote_apply")
    lab.policy(POLICIES[lab.case])
    with connection(lab, "lab_observe") as observer:
        until(lambda: ready(observer, lab, False))
        baseline = peers(observer)
        addresses = {lab.owned(node)["networks"][lab.prefix + "-stream"]["IPAddress"] for node in lab.nodes[1:]}
        require({r["client_addr"] for r in baseline} == addresses and
                lab.sql("p", "SELECT count(*) FROM pg_stat_replication r JOIN pg_stat_ssl s USING(pid) "
                        "WHERE s.ssl AND r.usename='lab_repl'") == str(len(baseline)), "replica_identity")
        write(lab.path / "healthy.json", baseline)
        if lab.case not in STATIC:
            lab.disturb(True)
        require(not diagnose(lab, Trial("before")).get("sync_rep"), "dirty_baseline")
        with ExitStack() as stack:
            clients = [stack.enter_context(connection(lab, "lab_worker")) for _ in range(3 if chain else count)]
            pids = [c.info.backend_pid for c in clients]
            futures: list[Future[None]] = []
            pool = stack.enter_context(ThreadPoolExecutor(max_workers=3))
            with disturbance(lab):
                until(lambda: ready(observer, lab, lab.case in FAULTS))
                require(not (lab.path / "restored.json").exists(), "fault_expired")
                for i in range(count):
                    futures.append(pool.submit(commit, clients[i], i+1, mode, chain, lab))
                if lab.case in WAITING:
                    until(lambda: matches(activity(observer, pids), pids[:count], False))
                    if chain:
                        for i in (1, 2):
                            futures.append(pool.submit(waiter, clients[i], i == 1))
                            until(lambda: matches(activity(observer, pids), pids[:i+1], True), 5)
                else:
                    futures[0].result(timeout=10)
                truth = peers(observer)
                require(roles(truth) == expected_roles(lab, lab.case in FAULTS), "role_drift")
                before = activity(observer, pids)
                if chain:
                    write(lab.path / "locks.json", lock_truth(observer, pids))
                write(lab.path / "truth.json", dict(senders=truth, sessions=before, pids=pids, commit=mode))
                require(not (lab.path / "restored.json").exists(), "fault_expired")
                details = diagnose(lab, Trial("during"))
                if lab.case in WAITING and lab.case != "race":
                    require(matches(before, pids, chain) and matches(activity(observer, pids), pids, chain),
                            "sample_window_changed")
                if lab.case in WAITING:
                    verify_sessions(details, before)
                validate(lab, details, pids, truth)
            deadline = time.monotonic() + 60
            for job in futures:
                job.result(timeout=max(0, deadline - time.monotonic()))
        until(lambda: ready(observer, lab, False), deadline - time.monotonic())
        write(lab.path / "reconnected.json", peers(observer))
    recovered(lab, count, deadline)
    lab.policy("")
    snapshot = lab.snapshot()
    write(lab.path / "final.json", snapshot)
    require(snapshot == json.loads((lab.path / "identity.json").read_text("utf8"))["initial"], "restore_drift")
    require(not diagnose(lab, Trial("after")).get("sync_rep"), "residual_wait")
