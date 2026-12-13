"""Windows desktop Slow presentation and SQL Server client-port regression."""

import json
import re
from dataclasses import asdict, replace
from html import unescape
from html.parser import HTMLParser
from types import SimpleNamespace
from typing import Any

import pytest
from test_slow import FIXTURE_LOGIN, INSTANCE, edge, report, sample
from test_sqlserver import ROOT

from dba.cli import _redact_diagnostic_json
from dba.core import DatabaseType
from dba.incident import build_incident_summary, build_priority_candidates
from dba.presentation import render_json
from dba.registry import SqlScriptRegistry
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.settings import SQLServerSettings
from dba.slow import SlowReport, build_slow_report
from dba.slow_profiles import script_for_slow
from dba.versioning import PROFILE_RESOLVER, DetectedDatabaseVersion, SupportState


def _page(value: SlowReport) -> str:
    return HtmlReportRenderer().render(build_report_model(value, build_incident_summary(value)))


class _SessionRows(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: dict[str, dict[str, str]] = {}
        self.drawers: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        fields = {key: value for key, value in attrs if value is not None}
        if tag == "tr" and "data-session" in fields:
            sid = fields["data-session"]
            assert sid not in self.rows and "data-native-state" in fields
            self.rows[sid] = fields
        if "data-session-detail" in fields:
            self.drawers.append(fields["data-session-detail"])


def _session_filters(page: str) -> dict[str, str]:
    parsed = _SessionRows()
    parsed.feed(page)
    assert len(set(parsed.drawers)) == len(parsed.rows)
    assert [row["data-detail-index"] for row in parsed.rows.values()] == parsed.drawers
    return {sid: row["data-filter"] for sid, row in parsed.rows.items()}


def _sleeping(*session_ids: int) -> list[dict[str, Any]]:
    return [dict(session_id=sid, status="sleeping", login_time=FIXTURE_LOGIN) for sid in session_ids]


def test_session_filters_keep_observed_roles_and_drawer_targets() -> None:
    value = report([
        edge(55, 51, status="suspended", sql_text="SELECT 55", wait_type="LCK_M_S"),
        edge(57, 0, status="running", sql_text="SELECT 57"),
    ], sessions=_sleeping(51, 55, 56, 57))
    value.details["priority_candidates"] = build_priority_candidates(value, include_blocking_victims=True)
    page = _page(value)
    groups = _session_filters(page)
    assert groups == {"51": "blocking", "55": "blocked", "56": "clear", "57": "clear"}
    select = page.split('id="sessionFilter"', 1)[1].split("</select>", 1)[0]
    assert re.findall(r'<option value="([^"]+)">', select) == [
        "all", "blocking", "candidate", "blocked", "clear", "unknown",
    ]
    states = page.split('id="sessionStateFilter"', 1)[1].split("</select>", 1)[0]
    assert '<option value="sleeping">' in states
    parsed = _SessionRows()
    parsed.feed(page)
    assert parsed.rows["57"]["data-native-state"] == "sleeping"
    assert "SELECT 57" in page
    assert re.findall(r'data-detail-index="(\d+)"', page) == re.findall(r'data-session-detail="(\d+)"', page)
    assert 'data-open-session="51"' in page and 'href="#current-request-001"' in page
    assert "直接等待者" in page and "LCK_M_S" in page and "SELECT 55" in page


def test_multiple_blockers_and_intermediate_waiters_are_filtered_by_role() -> None:
    value = report([
        edge(55, 51, status="suspended", request_id=0),
        edge(55, 52, status="suspended", request_id=1),
        edge(54, 55, status="suspended"),
    ], sessions=_sleeping(51, 52, 54, 55))
    page = _page(value)
    assert _session_filters(page) == {"51": "candidate", "52": "candidate", "54": "blocked", "55": "blocked"}
    assert "根阻塞候选" in page and "KILL 51" not in page and "KILL 52" not in page
    assert 'id="shared-node-55" data-blocking-parent="51" data-blocking-child="55"' in page
    assert 'data-blocking-parent="52" data-blocking-child="55"><a href="#shared-node-55">' in page
    assert 'data-blocking-parent="55" data-blocking-child="54"' in page
    assert "中间阻塞" in page and "下游等待者" in page


def test_incomplete_blocking_data_keeps_confirmed_edges_and_explicit_unknowns() -> None:
    value = build_slow_report(INSTANCE, (
        sample("active_requests", [
            edge(55, 51, status="suspended"),
            edge(57, -4, status="suspended"),
            edge(58, 0, status="suspended", wait_type="LCK_M_X"),
        ], truncated=True),
        sample("active_sessions", _sleeping(51, 55, 56, 57, 58)),
        sample("transactions", []),
    ), SQLServerSettings())
    assert _session_filters(_page(value)) == {
        "51": "candidate", "55": "blocked", "56": "unknown", "57": "unknown", "58": "unknown",
    }
    assert "KILL 51" not in _page(value)
    # Older or incomplete reports may carry only the direct request relation.
    value.details.pop("blocking_graph")
    value.details.pop("shared_blocking_graph")
    assert _session_filters(_page(value)) == {
        "51": "unknown", "55": "blocked", "56": "unknown", "57": "unknown", "58": "unknown",
    }


def test_cyclic_edges_keep_observed_waiters_without_inventing_a_root() -> None:
    value = report([edge(55, 51, status="suspended"), edge(51, 55, status="suspended")],
                   sessions=_sleeping(51, 55))
    assert _session_filters(_page(value)) == {"51": "blocked", "55": "blocked"}


@pytest.mark.parametrize(("status", "severity", "tone", "label", "copy_label"), [
    ("CRITICAL", "CRITICAL", "danger", "严重", "严重"),
    ("DEGRADED", "WARNING", "caution", "需关注 · 警告", "需关注 / 警告"),
    ("HEALTHY", "INFO", "clear", "未发现当前活动异常 · 提示", "未发现当前活动异常 / 提示"),
    ("WARNING", "CRITICAL", "danger", "警告 · 严重", "警告 / 严重"),
    ("UNKNOWN", "INFO", "unknown", "未知 · 提示", "未知 / 提示"),
])
def test_slow_header_and_copy_deduplicate_only_equal_display_labels(
    status: str, severity: str, tone: str, label: str, copy_label: str,
) -> None:
    value = report([])
    incident = replace(build_incident_summary(value), status=status, severity=severity, data_completeness="COMPLETE")
    before = render_json({"report": asdict(value), "incident_summary": asdict(incident)})
    page = HtmlReportRenderer().render(build_report_model(value, incident))
    assert f'class="status-pill {tone}"><i class="status-dot" aria-hidden="true"></i>{label}</span>' in page
    payload = re.search(r'id="copySummary" type="button" data-copy="([^"]*)"', page)
    assert payload is not None
    status_fields = [line for line in unescape(payload[1]).splitlines() if line.startswith("状态：")]
    assert len(status_fields) == 1
    if tone == "clear":
        assert status_fields[0] == f"状态：{copy_label}"
    else:
        assert status_fields[0].startswith(f"状态：{copy_label}；问题：")
    assert render_json({"report": asdict(value), "incident_summary": asdict(incident)}) == before


def _connection(sid: int, identity: str, *, port: int | None = 52341, transport: str = "TCP",
                parent: str | None = None, login_time: str | None = FIXTURE_LOGIN) -> dict[str, Any]:
    return {"session_id": sid, "connection_id": identity, "parent_connection_id": parent,
            "net_transport": transport, "client_tcp_port": port, "session_login_time": login_time}


@pytest.mark.parametrize(("connections", "status", "port", "label"), [
    ([_connection(55, "alpha")], "AVAILABLE", 52341, "52341"),
    ([_connection(55, "alpha", port=None)], "NOT_PROVIDED", None, "未提供"),
    ([_connection(55, "alpha", port=None, transport="Named pipe")], "NON_TCP", None, "不适用（非 TCP）"),
    ([], "NO_MATCH", None, "未找到对应连接"),
    ([_connection(55, "alpha", port=0)], "UNKNOWN", None, "未知"),
])
def test_client_tcp_port_status_agrees_between_raw_json_and_html(
    connections: list[dict[str, Any]], status: str, port: int | None, label: str,
) -> None:
    value = report([edge(55, 51, request_id=0, connection_id="ALPHA")],
                   sessions=_sleeping(51, 55, 56),
                   connections=[*connections, _connection(51, "root", port=52051),
                                _connection(56, "idle", port=52056)])
    snapshot = json.loads(render_json(_redact_diagnostic_json({"report": asdict(value)})))
    assert snapshot["report"]["instance"]["credential_alias"] == "[REDACTED]"
    details = snapshot["report"]["details"]
    request = details["all_requests"][0]
    sessions = {row["session_id"]: row for row in details["all_sessions"]}
    assert details["sources"][:len(connections)] == connections
    for row in (request, sessions[55]):
        assert row["client_tcp_port_status"] == status and row["client_tcp_port"] == port
    assert details["roots"][0]["client_tcp_port"] == 52051 and sessions[56]["client_tcp_port"] == 52056
    model = build_report_model(value, build_incident_summary(value))
    sections = {section.section_id: section for section in model.sections}
    assert dict(sections["current-request-001"].detail_fields)["客户端源端口"] == label
    assert dict(sections["wb-root-blocker-001"].fields)["客户端源端口"] == "52051"
    page = HtmlReportRenderer().render(model)
    if label in {"未知", "未采集"}:
        assert f"<dt>客户端源端口</dt><dd>{label}</dd>" not in page
    else:
        assert f"<dt>客户端源端口</dt><dd>{label}</dd>" in page
    assert 'class="detail-label">客户端源端口</span><strong>52056</strong>' in page


def test_request_and_session_ports_keep_exact_identity_with_mars_and_multiple_connections() -> None:
    value = report([
        edge(55, 51, request_id=0, connection_id="Mars"),
        edge(55, 0, request_id=1, connection_id="second"),
        edge(55, 0, request_id=2, connection_id="other-session"),
        edge(56, 0, request_id=1, connection_id=None),
        edge(56, 0, request_id=2, connection_id="gone"),
    ], sessions=_sleeping(55, 56, 57, 58), connections=[
        _connection(55, "second", port=52342),
        _connection(55, "mars", port=None, transport="Session", parent="PHYSICAL"),
        _connection(55, "physical"),
        _connection(56, "other-session", port=52343),
        _connection(57, "mars-only", port=None, transport="Session", parent="physical"),
        _connection(58, "missing-parent", port=None, transport="Session", parent="gone"),
    ])
    requests = value.details["all_requests"]
    assert [(row["client_tcp_port"], row["client_tcp_port_status"], row["client_tcp_port_connection_id"])
            for row in requests] == [
        (52341, "AVAILABLE", "physical"), (52342, "AVAILABLE", "second"),
        (None, "NO_MATCH", None), (None, "NO_MATCH", None), (None, "NO_MATCH", None),
    ]
    assert requests[0]["connection_id"] == "Mars"
    sessions = {row["session_id"]: row for row in value.details["all_sessions"]}
    assert (sessions[55]["client_tcp_port"], sessions[55]["client_tcp_port_status"]) == (None, "AMBIGUOUS")
    assert sessions[56]["client_tcp_port"] == 52343
    assert sessions[57]["client_tcp_port"] == 52341 and sessions[57]["client_tcp_port_connection_id"] == "physical"
    assert sessions[58]["client_tcp_port_status"] == "NO_MATCH"
    assert "客户端源端口</span><strong>无法唯一确认</strong>" in _page(value)


def test_multiple_mars_rows_collapse_to_one_physical_connection() -> None:
    value = report([edge(55, 0, request_id=0, connection_id="mars-a")], sessions=_sleeping(55), connections=[
        _connection(55, "parent"),
        _connection(55, "mars-a", port=None, transport="Session", parent="parent"),
        _connection(55, "mars-b", port=None, transport="Session", parent="parent"),
    ])
    session = value.details["all_sessions"][0]
    assert session["client_tcp_port_connection_id"] == "parent"
    assert session["client_tcp_port"] == value.details["all_requests"][0]["client_tcp_port"] == 52341


def test_reused_session_id_does_not_borrow_port_from_another_login() -> None:
    value = report([], sessions=[{"session_id": 56, "status": "sleeping",
                                  "login_time": "2026-11-21T10:00:00"}],
                   connections=[_connection(56, "new-login", login_time="2026-11-21T10:00:01")])
    assert value.details["all_sessions"][0]["client_tcp_port_status"] == "NO_MATCH"


def test_duplicate_root_session_preserves_ambiguity_without_a_root_card() -> None:
    value = report([edge(55, 51)], sessions=_sleeping(51, 51, 55),
                   connections=[_connection(51, "first"), _connection(51, "second", port=52342)])
    assert not value.details["roots"]
    shared = value.details["shared_blocking_graph"]
    assert "51" in shared["unresolved_nodes"]
    candidates = [row for row in value.details["all_sessions"] if row["session_id"] == 51]
    assert len(candidates) == 2
    assert all(row["client_tcp_port"] is None for row in candidates)
    model = build_report_model(value, build_incident_summary(value))
    assert all(item.section_id != "wb-root-blocker-001" for item in model.sections)


@pytest.mark.parametrize(("error_type", "status", "label"), [
    (None, "NOT_COLLECTED", "未采集"),
    ("QueryDenied", "PERMISSION_DENIED", "功能受限（权限不足）"),
    ("ExecuteTimeout", "TIMEOUT", "执行超时"),
    ("QueryFailed", "FAILED", "采集失败"),
])
def test_unavailable_connections_keep_session_and_request_evidence(
    error_type: str | None, status: str, label: str,
) -> None:
    samples = (
        sample("active_requests", [edge(55, 51, request_id=0, connection_id="alpha", sql_text="SELECT 55")]),
        sample("active_sessions", _sleeping(51, 55)),
        sample("transactions", []),
    )
    if error_type is not None:
        samples += (sample("connections", [], success=False, error_type=error_type),)
    value = build_slow_report(INSTANCE, samples, SQLServerSettings())
    assert value.details["all_requests"][0]["client_tcp_port_status"] == status
    assert all(row["client_tcp_port_status"] == status for row in value.details["all_sessions"])
    assert value.details["blocking_graph"]["roots"] == [51]
    page = _page(value)
    assert "SELECT 55" in page
    if label in {"未知", "未采集"}:
        assert f"<dt>客户端源端口</dt><dd>{label}</dd>" not in page
    else:
        assert f"<dt>客户端源端口</dt><dd>{label}</dd>" in page


def test_truncated_connections_keep_exact_request_but_cannot_confirm_session_uniqueness() -> None:
    value = build_slow_report(INSTANCE, (
        sample("active_requests", [edge(55, 0, connection_id="alpha"), edge(56, 0, connection_id="beta")]),
        sample("active_sessions", _sleeping(55, 56)),
        sample("transactions", []),
        sample("connections", [_connection(55, "alpha")], truncated=True),
    ), SQLServerSettings())
    assert [row["client_tcp_port_status"] for row in value.details["all_requests"]] == ["AVAILABLE", "TRUNCATED"]
    assert [row["client_tcp_port_status"] for row in value.details["all_sessions"]] == ["TRUNCATED", "TRUNCATED"]


@pytest.mark.parametrize(("family", "version"), [
    ("2008r2", "10.50.1"), ("2012", "11.0.1"), ("2014", "12.0.1"),
    ("2016", "13.0.1"), ("2017", "14.0.1"), ("2019", "15.0.1"), ("2022", "16.0.1"),
])
def test_supported_sqlserver_profiles_use_existing_reviewed_dmv_queries(family: str, version: str) -> None:
    engine = DatabaseType.SQLSERVER
    profile = PROFILE_RESOLVER.resolve(engine, family, DetectedDatabaseVersion(version, family), "slow")
    assert profile.support_state == SupportState.SUPPORTED
    registry = SqlScriptRegistry(ROOT / "sql")
    adapter = SimpleNamespace(slow_profile=profile, instance=SimpleNamespace(db_type=engine))
    for collector, columns in (
        ("active_requests", ("r.connection_id",)),
        ("connections", ("c.connection_id", "c.parent_connection_id", "c.net_transport", "c.client_tcp_port")),
    ):
        assert script_for_slow(adapter, collector, collector) == collector
        script = registry.get(collector, engine)
        registry.authorize(script, engine)
        assert family in script.metadata.version_families and script.metadata.max_rows == 5000
        assert all(column in script.text for column in columns)
        assert "dm_exec_input_buffer" not in script.text
