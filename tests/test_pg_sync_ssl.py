import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml
from test_postgresql import (
    INSTANCE,
    ROOT,
    FakeDriver,
    MemoryCredentialProvider,
    adapter,
    result,
    session,
)

from dba.cli import main
from dba.database_errors import normalize_postgresql_error
from dba.incident import build_incident_summary
from dba.postgresql_slow import build_slow_report, diagnose_slow
from dba.postgresql_sync import policy
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.settings import PostgreSQLSettings


class Driver(FakeDriver):
    calls = 0

    def connect(self, **kwargs: Any) -> Any:
        self.calls += 1
        self.options = kwargs
        return super().connect(**kwargs)


def run(path: Path, driver: Driver, mode: str | None, default: str | None = None) -> int:
    inventory = path / "demo.yaml"
    inventory.write_text(yaml.safe_dump({"databases": [
        {"id": "pg", "name": "PG", "db_type": "postgresql", "host": "test.invalid",
         "port": 5432, "credential_alias": "monitor", "database": "postgres",
         "connection": {"sslmode": mode} if mode else {},
         "environment": "development", "version_family": "16"}]}), encoding="utf-8")
    args = ["--inventory", str(inventory), "--sql-root", str(ROOT / "sql")]
    if default:
        settings = path / "runtime.yaml"
        settings.write_text(yaml.safe_dump({"postgresql": {"sslmode": default}}), encoding="utf-8")
        args.extend(["--settings", str(settings)])
    return main([*args, "diagnose", "pg", "slow", "--format", "json", "--report", str(path / "slow.html")],
                provider=MemoryCredentialProvider(), driver=driver)


@pytest.mark.parametrize("mode", ["disable", "allow", "prefer", "require", "verify-ca", "verify-full", None])
def test_ssl(tmp_path: Path, mode: str | None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PGSSLMODE", "allow")
    driver = Driver()
    used = mode != "disable"
    setattr(driver.connection, "pgconn", SimpleNamespace(ssl_in_use=used))
    assert run(tmp_path, driver, mode, "prefer" if mode else None) == 0
    assert driver.calls == 1 and driver.options["sslmode"] == (mode or "verify-full")
    evidence = json.loads((tmp_path / "slow.json").read_text("utf8"))["report"]["details"]["effective_connection"]
    assert evidence["configured_sslmode"] == mode and evidence["ssl_in_use"] is used
    assert evidence["sslmode_source"] == ("inventory" if mode else "default")
    assert evidence["driver_sslmode"] == driver.options["sslmode"]
    assert "实际使用 SSL" in (tmp_path / "slow.html").read_text("utf8")
    assert "sync_rep" not in driver.connection.executed


def test_invalid(tmp_path: Path) -> None:
    driver = Driver()
    assert run(tmp_path, driver, "invalid") != 0 and not driver.calls


def test_rejected(tmp_path: Path) -> None:
    driver = Driver()
    driver.failure = Exception("server does not support SSL, but SSL was required")
    assert run(tmp_path, driver, None, "verify-full") != 0
    assert driver.calls == 1 and driver.options["sslmode"] == "verify-full"
    data = json.loads((tmp_path / "slow.json").read_text("utf8"))
    assert data["error_category"] == data["error"]["error_category"] == "CONNECTION_FAILED"
    assert data["error"]["classification"] == "SSL_UNSUPPORTED"
    assert data["effective_connection"]["sslmode_source"] == "settings"
    assert data["effective_connection"]["ssl_in_use"] is None
    html = (tmp_path / "slow.html").read_text("utf8")
    assert "verify-full" in html and "服务端不支持 SSL" in html


@pytest.mark.parametrize(("text", "code"), [
    ("certificate verify failed", "SSL_CERTIFICATE_INVALID"),
    ("root certificate file does not exist", "SSL_ROOT_CERTIFICATE"),
    ("server certificate does not match host name", "SSL_HOST_MISMATCH"),
    ("SSL error: handshake failure", "TLS_HANDSHAKE_FAILED"),
    ("timeout expired", "TIMEOUT"), ("Connection refused", "CONNECTION_REFUSED"),
    ("password authentication failed", "AUTHENTICATION_FAILED"),
    ("no pg_hba.conf entry for host, SSL encryption", "HBA_REJECTED"),
    ('database "demo" does not exist', "DATABASE_NOT_FOUND"),
])
def test_stage(text: str, code: str) -> None:
    assert normalize_postgresql_error(Exception(text), connecting=True).classification == code
    assert normalize_postgresql_error(Exception(text)).error_category == "SQL_EXECUTION_ERROR"


@pytest.mark.parametrize(("names", "expected"), [
    ("", ("未配置", None)), ("*", ("FIRST", 1)), ('FIRST 2 ("a,b", *)', ("FIRST", 2)),
    ('ANY 1 ("a""b")', ("ANY", 1)), ("2 (a,b)", ("FIRST", 2)), ("ANY ? (*)", ("未解析", None))])
def test_policy(names: str, expected: tuple[str, int | None]) -> None:
    assert policy(names) == expected


def waiter(pid: int) -> dict[str, Any]:
    return session(pid, wait_event_type="IPC", wait_event="SyncRep", duration_ms=120)


def sender(**kw: Any) -> dict[str, Any]:
    return {"pid": 22, "state": "streaming", "sync_state": "quorum", "synchronous_commit": "on",
            "synchronous_standby_names": "ANY 2 (*)", "in_recovery": False, "write_lag": None,
            "send_bytes": "15", "write_bytes": "-8", "flush_bytes": "0", "replay_bytes": None, **kw}


def test_chain() -> None:
    samples = (result("active_sessions", [waiter(1), waiter(2), session(3)]),
               result("transactions", []), result("long_running", []),
               result("blocking", [{"blocker_pid": 1, "blocked_pid": 2}, {"blocker_pid": 2, "blocked_pid": 3}]),
               result("sync_rep", [sender()]))
    report = build_slow_report(INSTANCE, samples, PostgreSQLSettings(), "160011")
    sync = report.details["sync_rep"]
    assert sync["affected_pids"] == [2, 3] and sync["waiters"][0]["indirect_count"] == 1
    assert sync["waiters"][0]["is_root"] and not report.details["roots"][0]["manual_action"]["commands"]
    assert "可能满足不了确认条件" in sync["observation"]
    assert sync["senders"][0]["write_bytes"] is None and sync["senders"][0]["flush_bytes"] == 0
    html = HtmlReportRenderer().render(build_report_model(report, build_incident_summary(report)))
    assert "IPC · SyncRep" in html and "同步复制确认等待" in html and "pg_cancel_backend(1)" not in html


@pytest.mark.parametrize("major", range(14, 19))
def test_staged(tmp_path: Path, major: int) -> None:
    driver = Driver()
    driver.connection.results["active_sessions"] = [waiter(1), waiter(2)]
    driver.connection.results["sync_rep"] = [sender(pid=None)]
    driver.connection.results["preflight"][0]["server_version_num"] = major * 10000
    assert run(tmp_path, driver, "require") == 0
    assert driver.connection.executed.count("sync_rep") == 1
    report = json.loads((tmp_path / "slow.json").read_text("utf8"))["report"]
    sync = report["details"]["sync_rep"]
    assert not sync["attention"] and not sync["affected_pids"]
    assert "没看到已连接的 WAL sender" in sync["observation"]
    assert sync["target_synchronous_commit"] is None and sync["waiters"][0]["wait_ms"] is None
    assert not any(f["severity"] == "CRITICAL" for f in report["findings"])


@pytest.mark.parametrize("error", [TimeoutError(), RuntimeError("failure"), None])
def test_isolation(error: Exception | None) -> None:
    pg, fake = adapter()
    fake.connection.results["active_sessions"] = [waiter(1)]
    if error:
        fake.connection.failures["sync_rep"] = error
    with pg:
        report = diagnose_slow(pg)
    assert report.details["sessions"] and report.details["data_visibility"] == "PARTIAL"
    assert not report.details["sync_rep"]["complete"] and "没看到已连接的 WAL sender" not in report.details["sync_rep"]["observation"]


@pytest.mark.parametrize(("fields", "expected"), [
    ({"in_recovery": True}, "备库（恢复中）"),
    ({"state": "catchup", "sync_state": "potential", "synchronous_standby_names": "FIRST 1 (*)"}, "可能满足不了确认条件"),
    ({"sync_state": "async", "synchronous_standby_names": ""}, "具体原因待查"),
    ({"sync_state": "sync", "synchronous_standby_names": "*"}, "WAL 落后"),
    ({"sync_state": None}, "复制信息不完整"),
])
def test_sender(fields: dict[str, Any], expected: str) -> None:
    samples = (result("active_sessions", [waiter(1)]), result("blocking", []),
               result("sync_rep", [sender(**fields)]))
    sync = build_slow_report(INSTANCE, samples, PostgreSQLSettings(), "160011").details["sync_rep"]
    assert expected in sync["observation"]
    assert sync["senders"][0]["write_lag"] is None
    if fields.get("in_recovery"):
        assert sync["senders"][0]["send_bytes"] is None
    if fields.get("state") != "catchup":
        assert "可能无法满足" not in sync["observation"]


def test_denied(tmp_path: Path) -> None:
    driver = Driver()
    driver.connection.results["active_sessions"] = [waiter(1)]
    exc = RuntimeError("permission denied")
    setattr(exc, "sqlstate", "42501")
    driver.connection.failures["sync_rep"] = exc
    assert run(tmp_path, driver, "require") == 0
    details = json.loads((tmp_path / "slow.json").read_text("utf8"))["report"]["details"]
    assert details["sync_rep"]["status"] == "功能受限"
    assert details["samples"][-1]["database_error"]["sqlstate"] == "42501"
    assert "功能受限" in (tmp_path / "slow.html").read_text("utf8")


def test_chain_state() -> None:
    exc = RuntimeError("connection failed")
    cause = RuntimeError("bad password")
    setattr(cause, "sqlstate", "28P01")
    exc.__cause__ = cause
    assert normalize_postgresql_error(exc, connecting=True).classification == "AUTHENTICATION_FAILED"
