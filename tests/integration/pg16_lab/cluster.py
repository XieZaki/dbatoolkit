"""Single-use, ID-bound Docker Desktop lab. No shell or Compose interpolation."""
from __future__ import annotations

import datetime as dt
import ipaddress
import json
import os
import re
import secrets
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

ROOT = Path(__file__).resolve().parents[3]
LABEL = "dbatoolkit.pg1611"
PORTS = {"plain": 56432, "mismatch": 56433, "tls": 56434}
POLICIES = {
    "async": "", "healthy": "FIRST 1 (lab_s1, lab_s2)",
    "single": "FIRST 1 (lab_s1)", "none": "FIRST 1 (lab_s1)",
    "quorum": "ANY 2 (lab_s1, lab_s2)", "switch": "FIRST 1 (lab_s1, lab_s2)",
    **dict.fromkeys(("apply", "chain", "two", "race", "flush", "write"), "FIRST 1 (lab_s1)"),
}
CASES = (*PORTS, *POLICIES)
FAULTS = {"single": "s1", "none": "s1", "switch": "s1", "quorum": "s2"}
IMAGE = r"postgres:16\.11-bookworm@sha256:[a-f0-9]{64}"
ID = r"[0-9a-f]{64}"


class Stop(RuntimeError):
    """Only static reason codes cross the lab boundary."""


def require(ok: object, reason: str) -> None:
    if not ok:
        raise Stop(reason)


def write(path: Path, data: Any) -> None:
    with path.open("x", encoding="utf8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)


def until(check: Any, seconds: float = 15) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return
        time.sleep(1)
    raise Stop("observation_timeout")


def docker(*args: str, data: bytes = b"", timeout: int = 8) -> str:
    exe = Path(os.environ["ProgramFiles"]) / "Docker/Docker/resources/bin/docker.exe"
    try:
        proc = subprocess.run([str(exe), "--context", "desktop-linux", *args], input=data,
                              capture_output=True, timeout=timeout, creationflags=0x08000000)
    except subprocess.TimeoutExpired:
        raise Stop("docker_timeout") from None
    require(proc.returncode == 0, "docker_" + args[0])
    return proc.stdout.decode("utf8").strip()


def certificates(host: str, mismatch: bool) -> tuple[bytes, dict[str, tuple[bytes, bytes]]]:
    """CA key stays in memory. Only the public CA certificate goes to the host filesystem."""
    now = dt.datetime.now(dt.timezone.utc)
    ca_key = rsa.generate_private_key(65537, 2048)
    issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "pg1611-" + host)])
    pem = serialization.Encoding.PEM

    def base(name: x509.Name, key: rsa.RSAPrivateKey) -> x509.CertificateBuilder:
        return (x509.CertificateBuilder().issuer_name(issuer).subject_name(name).public_key(key.public_key())
                .serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(minutes=5))
                .not_valid_after(now + dt.timedelta(hours=4)))

    ca = base(issuer, ca_key).add_extension(x509.BasicConstraints(True, 0), True).sign(ca_key, hashes.SHA256())
    pairs = {}
    for role in ("p", "s1", "s2"):
        key = rsa.generate_private_key(65537, 2048)
        name = host if role == "p" else "lab_repl"
        cert = base(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)]), key)
        if role == "p":
            san: list[x509.GeneralName] = [x509.DNSName(host)]
            if not mismatch:
                san.append(x509.IPAddress(ipaddress.ip_address("127.0.0.1")))
            cert = cert.add_extension(x509.SubjectAlternativeName(san), False)
        pairs[role] = (cert.sign(ca_key, hashes.SHA256()).public_bytes(pem),
                       key.private_bytes(pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return ca.public_bytes(pem), pairs


@dataclass
class Cluster:
    path: Path
    case: str
    image: str
    token: str
    ids: dict[str, str] = field(default_factory=dict)
    access: dict[str, str] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        require(self.case in CASES and re.fullmatch(IMAGE, self.image)
                and re.fullmatch(r"[a-f0-9]{16}", self.token), "invalid_batch")
        require(self.path.resolve() == ROOT / "reports" / self.prefix, "unsafe_path")
        require(set(self.ids) <= {"client", "stream", *self.nodes}
                and all(re.fullmatch(ID, v) for v in self.ids.values()), "invalid_ids")

    @property
    def prefix(self) -> str:
        return "pg1611-" + self.token

    @property
    def nodes(self) -> tuple[str, ...]:
        return ("p",) if self.case in PORTS else ("p", "s1") if self.case == "none" else ("p", "s1", "s2")

    @property
    def port(self) -> int:
        return PORTS.get(self.case, 56431)

    @property
    def primary(self) -> str:
        return self.prefix + "-p"

    def plan(self) -> dict[str, Any]:
        return dict(case=self.case, image=self.image, token=self.token, nodes=list(self.nodes),
                    host="127.0.0.1", port=self.port, policy=POLICIES.get(self.case, ""),
                    version=160011, database="lab", environment="test")

    def remember(self, name: str, uid: str) -> None:
        require(re.fullmatch(ID, uid), "invalid_resource_id")
        write(self.path / (name + ".id.json"), uid)
        self.ids[name] = uid

    def owned(self, name: str) -> dict[str, Any]:
        is_network = name in {"client", "stream"}
        kind = "network" if is_network else "container"
        fmt = ('[{{json .Name}},{{json .Labels}}]' if is_network else
               '[{{json .Name}},{{json .Config.Labels}},{{json .Config.Image}},'
               '{{json .NetworkSettings.Networks}},{{json .HostConfig.PortBindings}},{{json .State.Running}}]')
        values = json.loads(docker(kind, "inspect", "--format", fmt, self.ids[name]))
        require(values[0].lstrip("/") == self.prefix + "-" + name and
                values[1].get(LABEL) == self.token, "ownership_mismatch")
        if is_network:
            return {}
        require(values[2] == self.image, "image_mismatch")
        expected = {"5432/tcp": [{"HostIp": "127.0.0.1", "HostPort": str(self.port)}]} if name == "p" else {}
        require((values[4] or {}) == expected, "port_mismatch")
        for network, info in (values[3] or {}).items():
            key = network.removeprefix(self.prefix + "-")
            require(network == self.prefix + "-" + key and key in {"client", "stream"} and
                    (name == "p" or key == "stream") and
                    (not values[5] or info["NetworkID"] == self.ids[key]), "foreign_network")
        return {"networks": values[3] or {}, "running": values[5]}

    def run(self, node: str, *args: str, data: bytes = b"", timeout: int = 8) -> str:
        require(self.owned(node)["running"], "not_running")
        return docker("exec", "-i", self.ids[node], *args, data=data, timeout=timeout)

    def sql(self, node: str, statement: str, database: str = "lab") -> str:
        return self.run(node, "psql", "-XqAt", "-v", "ON_ERROR_STOP=1", "-h", "/lab", "-U", "postgres",
                        "-d", database, data=(statement + "\n").encode())

    def create_args(self, node: str) -> list[str]:
        require(node in self.nodes, "wrong_node")
        net = "client" if node == "p" else "stream"
        return ["create", "--pull=never", "--name", self.prefix + "-" + node, "--label", LABEL + "=" + self.token,
                "--network", self.ids[net], "--read-only", "--user", "postgres",
                "--tmpfs", "/lab:rw,size=1g,mode=1777", "--tmpfs", "/tmp:rw,size=16m,mode=1777",
                "--tmpfs", "/var/lib/postgresql/data:rw,size=1m", "--shm-size", "128m",
                "--memory", "2g", "--memory-swap", "2g", "--cpus", "2" if node == "p" else "1",
                "--pids-limit", "100", "--security-opt", "no-new-privileges", "--cap-drop", "ALL",
                *(["--publish", f"127.0.0.1:{self.port}:5432"] if node == "p" else []),
                "--entrypoint", "/bin/sleep", self.image, "infinity"]

    def send(self, node: str, target: str, content: bytes) -> None:
        self.run(node, "sh", "-ec", 'umask 077; cat > "$1"', "lab", target, data=content)

    def start_pg(self, node: str) -> None:
        self.run(node, "pg_ctl", "-D", "/lab/data", "-l", "/lab/pg.log", "-w", "-t", "20", "start", timeout=25)

    def initialize(self) -> None:
        require(not self.ids, "not_fresh")
        docker("image", "inspect", "--format", "{{.Id}}", self.image)
        ca, pairs = certificates(self.primary, self.case == "mismatch")
        (self.path / "ca.pem").write_bytes(ca)
        self.access = {role: secrets.token_hex(24) for role in ("lab_monitor", "lab_observe", "lab_worker")}
        for net in (["client"] if len(self.nodes) == 1 else ["client", "stream"]):
            self.remember(net, docker("network", "create", "--label", LABEL + "=" + self.token,
                                      *(["--internal"] if net == "stream" else []), self.prefix + "-" + net))
        for node in self.nodes:
            self.owned("client" if node == "p" else "stream")
            self.remember(node, docker(*self.create_args(node)))
            docker("start", self.ids[node], timeout=20)
            if node == "p" and "stream" in self.ids:
                self.owned("stream")
                self.owned("p")
                docker("network", "connect", self.ids["stream"], self.ids[node])
            require(self.run(node, "postgres", "--version").split()[2] == "16.11", "wrong_version")
            for file, body in zip(("ca.pem", "node.crt", "node.key"), (ca, *pairs[node]), strict=True):
                self.send(node, "/lab/" + file, body)
            if node == "p":
                self.init_primary()
            else:
                info = (f"host={self.primary} user=lab_repl application_name=lab_{node} sslmode=verify-full "
                        "sslrootcert=/lab/ca.pem sslcert=/lab/node.crt sslkey=/lab/node.key connect_timeout=5")
                self.run(node, "pg_basebackup", "-D", "/lab/data", "-d", info, "-X", "stream",
                         "-R", "-w", "--checkpoint=fast", timeout=60)
                self.run(node, "sh", "-ec", "cat >> /lab/data/postgresql.conf",
                         data=b"\nssl=off\nlisten_addresses=''\n")
                self.start_pg(node)
        require(self.sql("p", "SHOW server_version_num") == "160011", "wrong_server")
        timeline = self.sql("p", "SELECT timeline_id FROM pg_control_checkpoint()")
        identity = self.sql("p", "SELECT system_identifier FROM pg_control_system()")
        for node in self.nodes:
            require(self.sql(node, "SELECT timeline_id FROM pg_control_checkpoint()") == timeline and
                    self.sql(node, "SELECT system_identifier FROM pg_control_system()") == identity and
                    self.sql(node, "SELECT pg_is_in_recovery()") == ("f" if node == "p" else "t"), "role_mismatch")
        write(self.path / "identity.json", {"system_identifier": identity, "ids": self.ids,
                                            "timeline": timeline, "initial": self.snapshot()})

    def snapshot(self) -> dict[str, Any]:
        return {"networks": {n: sorted(self.owned(n)["networks"]) for n in self.nodes},
                "policy": self.sql("p", "SHOW synchronous_standby_names"),
                "hba": self.sql("p", "SELECT md5(pg_read_file('pg_hba.conf'))")}

    def init_primary(self) -> None:
        self.run("p", "initdb", "-D", "/lab/data", "--auth-local=peer", "--auth-host=scram-sha-256",
                 "--no-locale", "-E", "UTF8", timeout=35)
        cfg = """listen_addresses='*'
unix_socket_directories='/lab'
wal_level=replica
max_wal_senders=6
wal_keep_size='128MB'
max_wal_size='256MB'
wal_sender_timeout='6s'
wal_receiver_status_interval='1s'
hot_standby=on
log_statement=none
log_min_error_statement=panic
ssl_cert_file='/lab/node.crt'
ssl_key_file='/lab/node.key'
ssl_ca_file='/lab/ca.pem'
"""
        if self.case == "tls":
            cfg += "ssl_max_protocol_version='TLSv1.2'\n"
        self.send("p", "/lab/data/postgresql.conf", (cfg + ("ssl=off\n" if self.case == "plain" else "ssl=on\n")).encode())
        hba = "local all postgres peer\nhostssl replication lab_repl samenet cert\n"
        transport = "hostnossl" if self.case == "plain" else "hostssl"
        if self.case == "tls":
            hba += "hostnossl lab lab_monitor all scram-sha-256\n"
            hba += "host lab lab_denied all reject\nhostssl lab_absent lab_monitor all scram-sha-256\n"
        hba += f"{transport} lab lab_monitor,lab_worker,lab_observe all scram-sha-256\n"
        self.send("p", "/lab/data/pg_hba.conf", hba.encode())
        self.start_pg("p")
        self.sql("p", "CREATE DATABASE lab;", "postgres")
        roles = "\n".join(f"CREATE ROLE {user} LOGIN PASSWORD '{value}';" for user, value in self.access.items())
        self.sql("p", roles + """
CREATE ROLE lab_repl LOGIN REPLICATION;
REVOKE ALL ON DATABASE lab FROM PUBLIC;
GRANT CONNECT ON DATABASE lab TO lab_monitor, lab_observe, lab_worker;
GRANT pg_monitor TO lab_monitor, lab_observe;
ALTER ROLE lab_monitor SET default_transaction_read_only=on;
ALTER ROLE lab_observe SET default_transaction_read_only=on;
CREATE SCHEMA fixture AUTHORIZATION lab_worker;
SET ROLE lab_worker;
CREATE TABLE fixture.x (id integer PRIMARY KEY);
CREATE TABLE fixture.y (id integer PRIMARY KEY);
CREATE TABLE fixture.marks (id integer PRIMARY KEY);
RESET ROLE;
""")

    def policy(self, value: str) -> None:
        require(value in ("", POLICIES.get(self.case, "")), "invalid_policy")
        command = f"SET synchronous_standby_names = '{value}'" if value else "RESET synchronous_standby_names"
        self.sql("p", f"ALTER SYSTEM {command};\nSELECT pg_reload_conf();")
        until(lambda: self.sql("p", "SHOW synchronous_standby_names;") == value)

    def disturb(self, restore: bool) -> None:
        if self.case in FAULTS:
            node = FAULTS[self.case]
            self.owned("stream")
            attached = self.prefix + "-stream" in self.owned(node)["networks"]
            if attached != restore:
                docker("network", "connect" if restore else "disconnect", self.ids["stream"], self.ids[node])
            return
        require(self.case in {"apply", "chain", "two", "race", "flush", "write"}, "invalid_fault")
        require(self.sql("s1", "SELECT pg_is_in_recovery()") == "t", "not_standby")
        self.sql("s1", "SELECT pg_wal_replay_resume();" if restore else "SELECT pg_wal_replay_pause();")
        until(lambda: self.sql("s1", "SELECT pg_get_wal_replay_pause_state()") ==
              ("not paused" if restore else "paused"), 6)

    def discard_uninitialized(self) -> None:
        require(not (self.path / "identity.json").exists() and (self.path / "reviewed.json").is_file(),
                "initialized_or_unreviewed")
        inventory = {key: self.owned(key) for key in self.ids}
        for node in reversed(self.nodes):
            if node in inventory:
                if inventory[node]["running"]:
                    docker("stop", "--time", "5", self.ids[node], timeout=15)
                docker("rm", self.ids[node])
        self.remove_networks()

    def cleanup(self) -> None:
        require(((self.path / "verified.json").is_file() or (self.path / "recovery-verified.json").is_file())
                and (self.path / "reviewed.json").is_file(), "not_verified")
        require(set(self.ids) == {"client", *self.nodes} | ({"stream"} if len(self.nodes) > 1 else set()),
                "incomplete_inventory")
        for name in self.ids:
            self.owned(name)
        require(self.sql("p", "SELECT count(*) FROM pg_stat_activity WHERE usename LIKE 'lab_%' "
                              "AND backend_type='client backend'") == "0", "sessions_remain")
        require(not self.sql("p", "SHOW synchronous_standby_names;"), "sync_not_restored")
        for node in reversed(self.nodes):
            self.run(node, "pg_ctl", "-D", "/lab/data", "-m", "smart", "-t", "12", "-w", "stop", timeout=16)
            docker("stop", "--time", "5", self.ids[node], timeout=15)
            docker("rm", self.ids[node])
        self.remove_networks()

    def remove_networks(self) -> None:
        for name in ("stream", "client"):
            if name in self.ids:
                docker("network", "rm", self.ids[name])
