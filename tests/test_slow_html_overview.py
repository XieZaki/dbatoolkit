"""Presentation-only overview regressions; no connections or diagnostic rule changes."""
from copy import deepcopy
from dataclasses import asdict, replace
from html.parser import HTMLParser

import pytest
from test_html_reports import _HTMLReferences, _report

from dba.core import DatabaseType
from dba.incident import build_incident_summary
from dba.reporting import HtmlReportRenderer, build_report_model


def _idle_report(engine=DatabaseType.SQLSERVER):
    report = replace(_report(), findings=(), instance=replace(_report().instance, db_type=engine))
    report.details.update(
        all_requests=[], active_requests=[], transactions=[], roots=[], long_running=[],
        all_sessions=[{"session_id": 51, "status": "sleeping", "open_transaction_count": 0,
                       "program_name": "SQLServerCEIP"}],
        blocking_graph={"roots": [], "children": {}, "anomalies": []},
        concurrency={"active_requests": 0, "blocked_requests": 0, "open_transactions": 0},
        priority_candidates=[], performance_triage={"status": "UNKNOWN"},
    )
    return report


@pytest.mark.parametrize("engine", list(DatabaseType)[:4])
@pytest.mark.parametrize("missing_candidates", [False, True])
def test_empty_triage_never_promotes_an_idle_session(engine, missing_candidates):
    report = _idle_report(engine)
    if missing_candidates:
        report.details.pop("priority_candidates")
    before = deepcopy(asdict(report))
    incident = build_incident_summary(report)
    model = build_report_model(report, incident)
    top = next(s for s in model.sections if s.section_id == "wb-top-impact")
    assert top.tables == ()
    page = HtmlReportRenderer().render(model)
    assert 'class="priority-item"' not in page
    assert "暂无可排序的会话。" in page
    assert "SQLServerCEIP" in page  # Retained in the ordinary session list/appendix.
    assert asdict(report) == before
    assert report.details["performance_triage"]["status"] == "UNKNOWN"


@pytest.mark.parametrize("count", [1, 2, 3, 4])
def test_top_candidates_keep_triage_order_identity_impact_and_detail_targets(count):
    report = _report()
    # A priority order that differs from graph influence order must stay intact.
    candidates = [
        {"session_id": 59, "category": "INTERMEDIATE_BLOCKER", "blocked_session_count": 1},
        {"session_id": 57, "category": "ROOT_BLOCKER", "blocked_session_count": 2},
        {"session_id": 67, "category": "BLOCKED_VICTIM"},
        {"session_id": 68, "category": "LONG_RUNNING_SQL", "running_seconds": 62},
    ][:count]
    report.details["priority_candidates"] = candidates
    report.details["all_sessions"].insert(0, {
        "session_id": 51, "status": "sleeping", "open_transaction_count": 0,
        "program_name": "SQLServerCEIP"})
    before = deepcopy(asdict(report))
    model = build_report_model(report, build_incident_summary(report))
    top = next(s for s in model.sections if s.section_id == "wb-top-impact").tables[0]
    assert [r[1] for r in top.rows] == [str(c["session_id"]) for c in candidates[:3]]
    if count >= 2:
        assert top.rows[1][2] == "根阻塞"
        assert top.rows[1][3] == "直接阻塞 1 · 下游影响 2 个会话"
    assert top.rows[0][3] == "直接阻塞 1 · 下游影响 1 个会话"
    page = HtmlReportRenderer().render(model)
    priority_list = page.split('class="priority-list"', 1)[1].split('class="grid lower-grid"', 1)[0]
    assert 'data-open-session="51"' not in priority_list
    assert 'data-open-session="51"' in page.split('id="sessionTable"', 1)[1].split('</table>', 1)[0]
    assert "SQLServerCEIP" in page
    class SessionTargets(HTMLParser):
        def __init__(self):
            super().__init__()
            self.rows = {}
            self.details = set()

        def handle_starttag(self, tag, attrs):
            values = dict(attrs)
            if tag == "tr" and "data-session" in values:
                self.rows[values["data-session"]] = values["data-detail-index"]
            if "data-session-detail" in values:
                self.details.add(values["data-session-detail"])

    targets = SessionTargets()
    targets.feed(page)
    for candidate in candidates[:3]:
        sid = candidate["session_id"]
        assert f'data-open-session="{sid}"' in page
        assert targets.rows[str(sid)] in targets.details
    refs = _HTMLReferences()
    refs.feed(page)
    assert len(refs.ids) == len(set(refs.ids))
    assert set(refs.fragments) <= set(refs.ids)
    assert asdict(report) == before


def test_graph_supplies_priorities_when_triage_is_empty():
    report = _report()
    report.details["priority_candidates"] = []
    model = build_report_model(report, build_incident_summary(report))
    top = next(s for s in model.sections if s.section_id == "wb-top-impact").tables[0]
    assert [(row[1], row[2]) for row in top.rows] == [("57", "根阻塞"), ("59", "中间阻塞")]
    assert report.details["blocking_graph"]["roots"] == [57]


@pytest.mark.parametrize("engine", list(DatabaseType)[:4])
def test_complete_healthy_is_a_snapshot_label_not_an_overall_health_assessment(engine):
    report = _idle_report(engine)
    incident = replace(build_incident_summary(report), status="HEALTHY", severity="INFO",
                       data_completeness="COMPLETE", primary_problem="UNKNOWN",
                       observed_now="NOT_DETECTED")
    before = deepcopy((asdict(report), asdict(incident)))
    page = HtmlReportRenderer().render(build_report_model(report, incident))
    assert "未发现当前活动异常 · 提示" in page
    assert page.count("判断范围：当前采样。") == 1
    assert "健康 · 提示" not in page
    assert report.details["performance_triage"]["status"] == "UNKNOWN"
    assert (asdict(report), asdict(incident)) == before


@pytest.mark.parametrize("status,severity,tone", [
    ("CRITICAL", "CRITICAL", "danger"), ("DEGRADED", "WARNING", "caution"),
    ("UNKNOWN", "INFO", "unknown"), ("PARTIAL", "WARNING", "caution"),
])
def test_abnormal_and_unknown_statuses_keep_their_severity(status, severity, tone):
    report = _report()
    incident = replace(build_incident_summary(report), status=status, severity=severity)
    model = build_report_model(report, incident)
    page = HtmlReportRenderer().render(model)
    assert f'status-pill {tone}' in page
    if severity in {"CRITICAL", "WARNING"}:
        assert ("严重" if severity == "CRITICAL" else "警告") in page
    assert "未发现当前活动异常" not in page
    assert model.incident_summary.status == status
    assert model.incident_summary.severity == severity


@pytest.mark.parametrize("completeness", ["PARTIAL", "MISSING_REQUIRED", "UNKNOWN"])
@pytest.mark.parametrize("engine", list(DatabaseType)[:4])
def test_incomplete_evidence_never_looks_healthy(completeness, engine):
    report = _idle_report(engine)
    incident = replace(build_incident_summary(report), status="HEALTHY", severity="INFO",
                       data_completeness=completeness)
    page = HtmlReportRenderer().render(build_report_model(report, incident))
    assert "未发现当前活动异常" not in page
    assert "本次采样未发现异常" not in page
    assert "健康 · 提示" not in page
    assert 'status-pill caution' in page
    assert "证据不足 · 提示" in page
    assert incident.status == "HEALTHY"  # Domain value is deliberately unchanged.
