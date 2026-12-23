"""Exercise the real Slow CLI and its paired report exports with offline PostgreSQL rows."""
import json
from pathlib import Path
from typing import Any

import pytest
from test_pg_sync_ssl import Driver, sender, waiter
from test_postgresql import result, session
from test_sqlserver import ROOT, MemoryCredentialProvider

from dba.cli import main

TITLE = "同步复制确认等待"


def capture(folder: Path, capsys: pytest.CaptureFixture[str], driver: Driver,
            *options: str) -> tuple[str, dict[str, Any], str]:
    inventory = folder / "pg.yaml"
    inventory.write_text(json.dumps({"databases": [
        dict(id="pg", name="PG", db_type="postgresql", host="test.invalid", port=5432,
             database="postgres", environment="test", version_family="16", credential_alias="monitor")
    ]}), encoding="utf8")
    page = folder / "slow.html"
    code = main(["--inventory", str(inventory), "--sql-root", str(ROOT / "sql"),
                 "diagnose", "pg", "slow", "--report", str(page), *options],
                provider=MemoryCredentialProvider(), driver=driver)
    assert code == 0
    console = capsys.readouterr().out
    (folder / "console.txt").write_text(console, encoding="utf8")
    report = json.loads(page.with_suffix(".json").read_text("utf8"))["report"]
    assert report["instance"]["credential_alias"] == "[REDACTED]"
    return console, report["details"], page.read_text("utf8")


@pytest.mark.parametrize("case", ["chain", "none", "quorum", "two", "denied", "timeout", "failed"])
def test_slow_sync_channels(tmp_path: Path, capsys: pytest.CaptureFixture[str], case: str) -> None:
    driver = Driver()
    rows = driver.connection.results
    rows["active_sessions"] = [waiter(1)]
    rows["sync_rep"] = [sender()]
    if case == "chain":
        rows["active_sessions"].extend(session(i, wait_event_type="Lock", wait_event="relation") for i in (2, 3))
        rows["blocking"] = list(result("blocking", [dict(blocker_pid=1, blocked_pid=2),
                                                   dict(blocker_pid=2, blocked_pid=3)]).rows)
    elif case == "none":
        rows["sync_rep"] = [sender(pid=None)]
    elif case == "two":
        rows["active_sessions"].append(waiter(2))
    elif case == "denied":
        error = RuntimeError("permission denied")
        setattr(error, "sqlstate", "42501")
        driver.connection.failures["sync_rep"] = error
    elif case == "timeout":
        driver.connection.failures["sync_rep"] = TimeoutError()
    elif case == "failed":
        driver.connection.failures["sync_rep"] = RuntimeError("query failed")

    console, details, html = capture(tmp_path, capsys, driver)
    sync = details["sync_rep"]
    count = 2 if case == "two" else 1
    status = {"denied": "功能受限", "timeout": "执行超时", "failed": "采集失败"}.get(case, "完整")
    assert driver.connection.executed.count("sync_rep") == 1
    assert [row["pid"] for row in sync["waiters"]] == list(range(1, count + 1))
    assert sync["status"] == status and sync["complete"] is (status == "完整")
    assert all(w["wait_ms"] is None for w in sync["waiters"]) and sync["target_synchronous_commit"] is None
    assert sync["affected_pids"] == ([2, 3] if case == "chain" else [])
    if case == "none":
        assert "没看到已连接的 WAL sender" in sync["observation"]
    elif status != "完整":
        assert "复制信息不完整" in sync["observation"] and "没看到已连接的 WAL sender" not in sync["observation"]
    else:
        assert "可能满足不了确认条件" in sync["observation"]
    assert 'id="wb-sync-rep"' in html and f"复制采集</dt><dd>{status}</dd>" in html
    assert sync["observation"] in html and sync["caution"] in html
    line = f"{TITLE} {count} 个会话，复制采集状态为{status}。{sync['observation']}{sync['caution']}"
    assert [s for s in console.splitlines() if s.startswith(TITLE)] == [line]
    assert console.index("数据库性能应急诊断") < console.index(line)


@pytest.mark.parametrize("event", [("IPC", "Other"), ("Lock", "SyncRep"), (None, None)])
def test_no_false_summary(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                          event: tuple[str | None, str | None]) -> None:
    driver = Driver()
    driver.connection.results["active_sessions"] = [session(1, wait_event_type=event[0], wait_event=event[1])]
    console, details, html = capture(tmp_path, capsys, driver)
    assert "sync_rep" not in driver.connection.executed and "sync_rep" not in details
    assert TITLE not in console and 'id="wb-sync-rep"' not in html and 'id="wb-sync-overview"' not in html


@pytest.mark.parametrize("options", [("--quiet",), ("--json",), ("--format", "json")])
def test_non_console(tmp_path: Path, capsys: pytest.CaptureFixture[str], options: tuple[str, ...]) -> None:
    driver = Driver()
    driver.connection.results.update(active_sessions=[waiter(1)], sync_rep=[sender()])
    console, details, html = capture(tmp_path, capsys, driver, *options)
    assert details["sync_rep"]["observation"] in html and TITLE in html
    if "--quiet" in options:
        assert TITLE not in console and details["sync_rep"]["caution"] not in console
    else:
        assert json.loads(console)["report"]["details"]["sync_rep"] == details["sync_rep"]
