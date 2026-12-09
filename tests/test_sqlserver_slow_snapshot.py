"""Exercise the actual embedded comparator without running a live snapshot."""

import json
import os
import subprocess
import sys
from collections.abc import Callable
from html import escape
from pathlib import Path
from typing import Any

import pytest

from dba.reporting.normalizers import (
    display_label,
    display_request_status,
    display_slow_label,
    display_slow_value,
)
from dba.slow import sqlserver_request_counts

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/acceptance/verify_sqlserver_slow_snapshot.ps1"
STATEMENT = "SELECT \"列\"\r\nWHERE x < 2 AND y = 'a&b'"
TRUNCATED = "<dd>当前语句文本已截断。</dd>"
CARD = (
    f'<article id="current-request-001"><code>{escape(STATEMENT.replace(chr(13), ""))}</code>'
    f'<button data-copy="{escape(STATEMENT.replace(chr(13), ""))}"></button>{TRUNCATED}</article>'
)
BLOCKING = '<section id="blocking-chain"></section>'


@pytest.fixture
def compare_pair(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[..., None]:
    source = SCRIPT.read_text(encoding="utf-8").split("$pairVerifier = @'\n", 1)[1].split("\n'@", 1)[0]
    verifier = compile(source, str(SCRIPT), "exec")

    def compare(markup: str, request_count: int, *, statuses: list[Any] | None = None,
                stored_counts: dict[str, int] | None = None,
                summary_values: dict[str, str] | None = None,
                displayed_status: str | None = None, displayed_severity: str | None = None,
                snapshot_note: str = "", duplicate_status: bool = False, archive_replay: bool = False) -> None:
        requests = [{"statement_sql_text": STATEMENT, "statement_sql_text_truncated": True}] * request_count
        if statuses is not None:
            requests = [{**row, "status": status} for row, status in zip(requests, statuses, strict=True)]
        summary = {
            "status": "OK", "severity": "INFO", "primary_problem": "正常",
            "observed_now": "空闲", "data_completeness": "COMPLETE",
            "impact": {"active_requests": len(requests)},
        }
        summary.update(summary_values or {})
        snapshot = {
            "incident_summary": summary, "snapshot_consistency": "BEST_EFFORT",
            "report": {"details": {"all_requests": requests}},
        }
        if stored_counts is not None:
            snapshot["report"]["details"]["concurrency"] = {"request_status_counts": stored_counts}
        status_label = displayed_status if displayed_status is not None else display_label(summary["status"])
        severity_label = displayed_severity if displayed_severity is not None else display_label(summary["severity"])
        status = (status_label if status_label == severity_label and not duplicate_status else
                  " · ".join((status_label, severity_label)))
        description = " · ".join(f"字段：{escape(value)}" for value in (
            display_label("正常"), display_label("空闲"),
            display_slow_value("采集完整性", summary["data_completeness"]), display_slow_label("BEST_EFFORT"),
        ))
        header = (
            f'<span class="status-pill good"><i></i>{escape(status)}</span>'
            f'<p class="hero-description">{description}</p>\n'
            f'<p class="note">{escape(snapshot_note)}</p>\n'
        )
        snapshot_path = tmp_path / "Baseline.json"
        page_path = tmp_path / "Baseline.html"
        snapshot_path.write_text(json.dumps(snapshot), encoding="utf-8")
        page_path.write_text(header + markup, encoding="utf-8")
        original_json = snapshot_path.read_bytes()
        argv = ["-", str(snapshot_path), str(page_path), "A" if statuses is not None else "Baseline"]
        if archive_replay:
            argv.append("--archive-replay")
        monkeypatch.setattr(sys, "argv", argv)
        exec(verifier, {})
        assert snapshot_path.read_bytes() == original_json

    return compare


SNAPSHOT_NOTE = ("仅表示本次采样未观察到明显活动异常，"
                 "不代表数据库整体健康状况已经评估。")
EMPTY_REQUESTS = '<section id="current-requests"></section>' + BLOCKING


@pytest.mark.parametrize("status,completeness,severity,expected,note", [
    ("HEALTHY", "COMPLETE", "INFO", "未发现当前活动异常", SNAPSHOT_NOTE),
    ("HEALTHY", "COMPLETE", "OK", "未发现当前活动异常", SNAPSHOT_NOTE),
    ("HEALTHY", "PARTIAL", "INFO", "健康", ""),
    ("HEALTHY", "COMPLETE", "WARNING", "健康", ""),
    ("UNKNOWN", "COMPLETE", "INFO", "未知", ""),
    ("CRITICAL", "COMPLETE", "CRITICAL", "严重", ""),
])
def test_snapshot_status_contract_boundaries(
    compare_pair: Callable[..., None], status: str, completeness: str, severity: str,
    expected: str, note: str,
) -> None:
    compare_pair(EMPTY_REQUESTS, 0, summary_values={
        "status": status, "data_completeness": completeness, "severity": severity,
    }, displayed_status=expected, snapshot_note=note)


@pytest.mark.parametrize("note", ["", SNAPSHOT_NOTE[:-1], SNAPSHOT_NOTE[:20]])
@pytest.mark.parametrize("severity", ["INFO", "OK"])
def test_snapshot_requires_complete_scope_explanation(
    compare_pair: Callable[..., None], note: str, severity: str,
) -> None:
    with pytest.raises(AssertionError, match="Missing complete snapshot scope explanation"):
        compare_pair(EMPTY_REQUESTS, 0, summary_values={"status": "HEALTHY", "severity": severity},
                     displayed_status="未发现当前活动异常", snapshot_note=note)


@pytest.mark.parametrize("status,completeness,severity,wrong", [
    ("HEALTHY", "COMPLETE", "INFO", "健康"),
    ("HEALTHY", "COMPLETE", "OK", "健康"),
    ("HEALTHY", "PARTIAL", "INFO", "未发现当前活动异常"),
    ("HEALTHY", "COMPLETE", "WARNING", "未发现当前活动异常"),
    ("UNKNOWN", "COMPLETE", "INFO", "未发现当前活动异常"),
    ("CRITICAL", "COMPLETE", "CRITICAL", "未发现当前活动异常"),
])
def test_wrong_status_mapping_is_rejected(
    compare_pair: Callable[..., None], status: str, completeness: str, severity: str, wrong: str,
) -> None:
    with pytest.raises(AssertionError, match="HTML status or severity differs"):
        compare_pair(EMPTY_REQUESTS, 0, summary_values={
            "status": status, "data_completeness": completeness, "severity": severity,
        }, displayed_status=wrong, snapshot_note=SNAPSHOT_NOTE)


def test_snapshot_does_not_relax_severity_comparison(compare_pair: Callable[..., None]) -> None:
    with pytest.raises(AssertionError, match="HTML status or severity differs"):
        compare_pair(EMPTY_REQUESTS, 0, summary_values={"status": "HEALTHY"},
                     displayed_status="未发现当前活动异常", displayed_severity="警告",
                     snapshot_note=SNAPSHOT_NOTE)


def test_duplicate_critical_header_is_accepted_only_for_historical_replay(compare_pair: Callable[..., None]) -> None:
    summary = {"status": "CRITICAL", "severity": "CRITICAL"}
    compare_pair(EMPTY_REQUESTS, 0, summary_values=summary)
    compare_pair(EMPTY_REQUESTS, 0, summary_values=summary, duplicate_status=True, archive_replay=True)
    with pytest.raises(AssertionError, match="HTML status or severity differs"):
        compare_pair(EMPTY_REQUESTS, 0, summary_values=summary, duplicate_status=True)


@pytest.mark.parametrize("attributes", [
    'class="panel-group" id="current-requests"',
    'class="panel-group" id="current-requests" aria-label="选中 SQL 详情"',
])
@pytest.mark.parametrize("cards", ["", CARD])
def test_request_card_parity(compare_pair: Callable[..., None], attributes: str, cards: str) -> None:
    compare_pair(f"<section {attributes}>{cards}</section>" + BLOCKING, int(bool(cards)))


@pytest.mark.parametrize(("markup", "error"), [
    ('<!-- <section id="current-requests"> -->' + BLOCKING, "id current-requests"),
    ('<section id="current-requests"></section>', "id blocking-chain"),
    (BLOCKING + '<section id="current-requests"></section>', "must precede"),
])
def test_invalid_request_regions(compare_pair: Callable[..., None], markup: str, error: str) -> None:
    with pytest.raises(AssertionError, match=error):
        compare_pair(markup, 0)


@pytest.mark.parametrize(("cards", "request_count", "error"), [
    ("", 1, "card count differs"),
    (CARD, 0, "card count differs"),
    (CARD.replace("current-request-001", "current-request-002"), 1, "order differs"),
    (CARD.replace("<code>", "<code>x"), 1, "HTML SQL differs"),
    (CARD.replace('data-copy="', 'data-copy="x'), 1, "SQL copy differs"),
    (CARD.replace(TRUNCATED, ""), 1, "SQL truncation flag differs"),
])
def test_request_mismatches_fail(
    compare_pair: Callable[..., None], cards: str, request_count: int, error: str,
) -> None:
    with pytest.raises(AssertionError, match=error):
        compare_pair(f'<section id="current-requests">{cards}</section>' + BLOCKING, request_count)


@pytest.mark.parametrize("statuses", [[], ["running"], ["runnable", "running", "runnable"],
                                      ["suspended", None, "unexpected"], ["sleeping", "background"]])
def test_chinese_status_counts(compare_pair: Callable[..., None], statuses: list[Any]) -> None:
    counts = sqlserver_request_counts([{"status": status} for status in statuses])["request_status_counts"]
    names = ["RUNNABLE", "RUNNING", "SUSPENDED",
             *(name for name in ("SLEEPING", "BACKGROUND") if counts[name]), "UNKNOWN"]
    labels = [("状态未知" if name == "UNKNOWN" else display_request_status(name), counts[name]) for name in names]
    text = "请求状态：" + "，".join(f"{label} {count} 条" for label, count in labels) + "。"
    cards = "".join(CARD.replace("001", f"{i:03}") for i in range(1, len(statuses) + 1))
    markup = (f'<section id="diagnosis-sql-concurrency"><p>{text}</p></section>'
              f'<section id="current-requests">{cards}</section>' + BLOCKING)
    compare_pair(markup, len(statuses), statuses=statuses, stored_counts=counts)


@pytest.mark.parametrize("bad_text", [
    "请求状态：可运行 1 条，运行中 0 条，挂起 0 条，状态未知 0 条。",
    "请求状态：可运行 0 条，运行中 10 条，挂起 0 条，状态未知 0 条。",
    "请求状态：RUNNABLE 0 条，RUNNING 1 条，挂起 0 条，状态未知 0 条。",
    "请求状态：可运行 0 条，运行中 1 条，挂起 1 条，状态未知 0 条。",
    "请求状态：可运行 0 条，运行中 1 条，挂起 0 条。",
])
def test_status_count_mismatches_fail(compare_pair: Callable[..., None], bad_text: str) -> None:
    markup = (f'<section id="diagnosis-sql-concurrency"><p>{bad_text}</p></section>'
              f'<section id="current-requests">{CARD}</section>' + BLOCKING)
    with pytest.raises(AssertionError, match="HTML status"):
        compare_pair(markup, 1, statuses=["running"])


def test_stored_json_status_count_mismatch_fails(compare_pair: Callable[..., None]) -> None:
    markup = '<section id="current-requests"></section>' + BLOCKING + '<section id="diagnosis-sql-concurrency"></section>'
    with pytest.raises(AssertionError, match="Stored JSON status counts"):
        compare_pair(markup, 0, statuses=[], stored_counts={"RUNNING": 1})


@pytest.mark.parametrize("region", ["", '<section id="diagnosis-sql-concurrency"></section>' * 2])
def test_missing_or_duplicate_concurrency_region_fails(compare_pair: Callable[..., None], region: str) -> None:
    with pytest.raises(AssertionError, match="concurrency section"):
        compare_pair('<section id="current-requests"></section>' + BLOCKING + region, 0, statuses=[])


@pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell Desktop acceptance entry point")
def test_archive_replay_does_not_write_reports_or_access_credentials(
    tmp_path: Path, compare_pair: Callable[..., None],
) -> None:
    compare_pair('<section id="current-requests"></section>' + BLOCKING, 0)
    path = tmp_path / "Baseline.json"
    snapshot = json.loads(path.read_text(encoding="utf8"))
    snapshot["report"]["instance"] = {"id": "sqlserver2022", "credential_alias": "[REDACTED]"}
    details = snapshot["report"]["details"]
    details.update(all_sessions=[], transactions=[], sources=[])
    details["samples"] = [{"collector": name, "success": True, "truncated": False, "row_count": 0}
                          for name in ("active_requests", "active_sessions", "transactions", "connections")]
    path.write_text(json.dumps(snapshot), encoding="utf8")
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    host = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    base = [str(host), "-NoLogo", "-NoProfile", "-NonInteractive", "-File", str(SCRIPT),
            "-Scenario", "Baseline", "-ReplayDirectory", str(tmp_path), "-ReplayPython", sys.executable]
    result = subprocess.run(base, capture_output=True, timeout=30, check=False)
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    assert b"ISOLATED_OFFLINE_TEST" in result.stdout and b"PASSED" in result.stdout
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before
    # These inputs must be rejected before any Inventory or credential lookup.
    rejected = subprocess.run([*base, "-Inventory", str(tmp_path / "missing.yaml")],
                              capture_output=True, timeout=30, check=False)
    assert rejected.returncode != 0
    assert b"cannot be combined" in rejected.stderr
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before
