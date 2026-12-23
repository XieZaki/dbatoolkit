"""PowerShell-launched PostgreSQL isolation harness. Default action is pure offline planning."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT))

from integration.pg16_lab.cluster import (  # noqa: E402
    CASES,
    PORTS,
    Cluster,
    Stop,
    docker,
    require,
    write,
)
from integration.pg16_lab.exercise import exercise, watch  # noqa: E402
from integration.pg16_lab.reports import (  # noqa: E402
    Trial,
    asset,
    check_asset,
    check_channels,
    diagnose,
    ssl_cases,
    ssl_matrix,
)

BASELINE_244 = "81826c99fce03f3214b739730b98e6b1f037954a39e5b59766b6908979f78e43"
BASELINE_246 = "83942a4df3b71f4837a56b4590707ac93d99adb5431a2dc081536915dd09bbd0"
GATES = {"scripts/acceptance/verify_postgresql_timeout.py", "tests/test_postgresql_timeout_acceptance.py",
         "tests/test_repository_safety.py"}


def unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    values = dict(pairs)
    require(len(values) == len(pairs), "duplicate_baseline_key")
    return values


def baseline(batch: str, approved: str) -> dict[str, str]:
    path = ROOT / "reports" / batch / "after.json"
    sources = json.loads(path.read_text("utf-8-sig"), object_pairs_hook=unique_keys)["sources"]
    expected = {k: v for k, v in sources.items() if k.startswith(("dba/", "sql/")) or k in GATES}
    digest = hashlib.sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest()
    require(len(expected) == 430 and GATES <= expected.keys() and digest == approved, "baseline_drift")
    return expected


def frozen() -> None:
    previous = baseline("pg-gate-audit-20261218", BASELINE_244)
    expected = baseline("pg-slow-cli-20261218", BASELINE_246)
    require(previous.keys() == expected.keys() and
            {k for k in previous if previous[k] != expected[k]} == {"dba/cli.py"}, "unexpected_delta")
    files = {p.relative_to(ROOT).as_posix() for folder in ("dba", "sql") for p in (ROOT / folder).rglob("*")
             if p.is_file() and not ("__pycache__" in p.parts and p.suffix == ".pyc")}
    require(files | GATES == expected.keys(), "scope_drift")
    for name, value in expected.items():
        path = ROOT / name
        require(path.is_file() and path.resolve() == path and
                hashlib.sha256(path.read_bytes()).hexdigest() == value, "source_drift")


def desktop() -> None:
    require(sys.platform == "win32" and os.environ.get("DBA_PG1611_GATE") == "Desktop-Approved"
            and Path.cwd() == ROOT and Path(sys.executable) == ROOT / ".venv/Scripts/python.exe", "host_gate")
    require(not any(k.startswith(("PG", "DOCKER_")) for k in os.environ), "inherited_connection_settings")
    endpoint = docker("context", "inspect", "desktop-linux", "--format", "{{.Endpoints.docker.Host}}")
    require(endpoint == "npipe:////./pipe/dockerDesktopLinuxEngine", "nonlocal_engine")
    require(docker("info", "--format", "{{.OSType}}") == "linux", "not_linux")


def reopen(lab: Cluster, partial: bool = False) -> None:
    require(not lab.path.is_symlink() and lab.path.is_dir(), "invalid_batch_path")
    require(lab.plan() == json.loads((lab.path / "plan.json").read_text("utf8")), "wrong_batch")
    for key in ("client", "stream", *lab.nodes):
        path = lab.path / (key + ".id.json")
        if path.exists():
            uid = json.loads(path.read_text("utf8"))
            require(re.fullmatch(r"[a-f0-9]{64}", uid), "invalid_id")
            lab.ids[key] = uid
    if partial:
        require(not (lab.path / "identity.json").exists() and
                json.loads((lab.path / "incomplete.json").read_text("utf8"))["retain"] == lab.ids, "unsafe_discard")
        return
    identity = json.loads((lab.path / "identity.json").read_text("utf8"))
    require(identity["ids"] == lab.ids, "id_drift")
    for name in lab.ids:
        lab.owned(name)
    for node in lab.nodes:
        require(lab.sql(node, "SELECT system_identifier FROM pg_control_system()") == identity["system_identifier"]
                and lab.sql(node, "SELECT pg_is_in_recovery()") == ("f" if node == "p" else "t"), "cluster_drift")


def evidence(lab: Cluster) -> dict[str, str]:
    return {p.relative_to(lab.path).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in lab.path.rglob("*") if p.is_file()}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("plan", "run", "watch", "restore", "cleanup", "discard", "trial"), nargs="?", default="plan")
    parser.add_argument("--case", choices=CASES, default="chain")
    parser.add_argument("--image", required=True)
    parser.add_argument("--token", required=True)
    parser.add_argument("--deadline", type=float, default=0)
    parser.add_argument("--receipt", default="")
    parser.add_argument("--trial")
    args = parser.parse_args()
    lab = Cluster(ROOT / "reports" / ("pg1611-" + args.token), args.case, args.image, args.token)
    if args.action == "plan":
        print(json.dumps(dict(plan=lab.plan(), asset=asset(lab, Trial("before")), live=False)))
        return
    if args.action == "run":
        frozen()
    desktop()
    # Do not inherit the Windows user's libpq client certificate or password file.
    os.environ["APPDATA"] = str(lab.path / "isolated-profile")
    require(not Path(os.environ["APPDATA"]).exists(), "profile_collision")
    if args.action != "run":
        partial = args.action == "discard"
        reopen(lab, partial)
        if args.action == "trial":
            trial, = [t for t in ssl_cases(lab.case) if t.name == args.trial]
            credential = sys.stdin.buffer.read(49).decode("ascii")
            require(re.fullmatch(r"[a-f0-9]{48}", credential), "invalid_session")
            lab.access["lab_monitor"] = credential
            diagnose(lab, trial)
        elif args.action == "watch":
            watch(lab, args.deadline)
        elif args.action == "restore":
            lab.disturb(True)
            print("Recovery requested. Verify WAL, locks and business markers independently.")
        else:
            receipt_file = lab.path / "verified.json"
            if partial or not receipt_file.exists():
                require(partial or json.loads((lab.path / "recovery-verified.json").read_text("utf8"))["ids"]
                        == lab.ids, "recovery_not_verified")
                receipt_file = lab.path / "incomplete.json"
            verified = receipt_file.read_bytes()
            require(args.receipt == hashlib.sha256(verified).hexdigest(), "receipt_mismatch")
            for name, expected in json.loads(verified)["files"].items():
                path = lab.path / name
                require(path.resolve().is_relative_to(lab.path) and hashlib.sha256(path.read_bytes()).hexdigest()
                        == expected, "evidence_drift")
            reviewed = lab.path / "reviewed.json"
            if not reviewed.exists():
                write(reviewed, {"receipt": args.receipt})
            require(json.loads(reviewed.read_text("utf8"))["receipt"] == args.receipt, "review_drift")
            if partial:
                lab.discard_uninitialized()
            else:
                lab.cleanup()
            write(lab.path / "cleanup.json", {"ids": lab.ids, "time": time.time()})
        return
    lab.path.mkdir(exist_ok=False)
    write(lab.path / "plan.json", lab.plan())
    write(lab.path / "host.json", dict(os=sys.getwindowsversion()[:3], python=sys.executable,
                                       version=sys.version, cli=str(ROOT / "dba/cli.py"), cwd=str(ROOT),
                                       start=time.time(), context="desktop-linux"))
    try:
        inventory = lab.path / "target.yaml"
        write(inventory, asset(lab, Trial("before")))
        check_asset(inventory, lab, Trial("before"))
        lab.initialize()
        if lab.case in PORTS:
            try:
                ssl_matrix(lab)
            finally:
                if lab.snapshot() == json.loads((lab.path / "identity.json").read_text("utf8"))["initial"]:
                    write(lab.path / "recovery-verified.json", {"time": time.time(), "ids": lab.ids})
            require((lab.path / "recovery-verified.json").exists(), "ssl_restore_drift")
        else:
            exercise(lab)
            write(lab.path / "recovery-verified.json", {"time": time.time(), "ids": lab.ids})
            check_channels(lab)
        hashes = evidence(lab)
        receipt = lab.path / "verified.json"
        write(receipt, {"scope": "WINDOWS_LOCAL_REAL_E2E", "case": args.case, "files": hashes,
                        "cleanup": "pending separate approval", "time": time.time()})
        print(lab.prefix, "REVIEW_REQUIRED", hashlib.sha256(receipt.read_bytes()).hexdigest())
    finally:
        if not (lab.path / "verified.json").exists():
            write(lab.path / "incomplete.json", {"retain": lab.ids, "files": evidence(lab), "time": time.time(),
                                                 "instruction": "Verify recovery and markers. Do not retry commits."})


if __name__ == "__main__":
    # Never print a driver's exception, SQL statement, stdin or container stderr.
    def safe_error(kind: type[BaseException], value: BaseException, trace: object) -> None:
        print("STOP", str(value) if isinstance(value, Stop) else kind.__name__, file=sys.stderr)

    sys.excepthook = safe_error
    main()
