"""Chinese UI coverage without translating database evidence or changing JSON."""
import json
from dataclasses import asdict
from html.parser import HTMLParser

import pytest
from test_html_reports import _HTMLReferences, _report

from dba.incident import build_incident_summary
from dba.presentation import render_json
from dba.reporting import HtmlReportRenderer, build_report_model
from dba.reporting.normalizers import (
    diagnostic_configuration_label,
    diagnostic_configuration_value,
    display_slow_collector,
    display_slow_label,
    display_slow_value,
)

PARAMETERS = [
    ("diagnostic_sql_timeout_seconds", 30, "SQL 诊断超时时间", "秒"),
    ("slow.threshold_seconds", 10, "慢 SQL 判定阈值", "秒"),
    ("limits.top_n", 10, "TOP 榜单展示数量", "项"),
    ("concurrency.active_requests_threshold", 50, "高并发活动请求阈值", "个活动请求"),
    ("transactions.idle_threshold_seconds", 60, "空闲事务判定阈值", "秒"),
    ("transactions.sqlserver_long_transaction_seconds", 3600, "SQL Server 长事务判定阈值", "秒"),
    ("plans.sqlserver.max_xml_bytes", 1048576, "执行计划 XML 最大字节数", "字节"),
    ("plans.sqlserver.top_operators", 10, "执行计划重点算子数量", "个算子"),
    ("plans.sqlserver.large_scan_rows", 100000, "大规模扫描行数阈值", "行"),
    ("plans.sqlserver.cardinality_ratio_warning", 10, "估算行数偏差预警倍数", "倍"),
    ("plans.sqlserver.cardinality_ratio_critical", 100, "估算行数偏差严重倍数", "倍"),
]


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = 0
        self.text = []
        self.hints = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        if not self.skip:
            self.hints.extend(v for k, v in attrs if k in ("title", "aria-label", "placeholder") and v)

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.text.append(data.strip())


@pytest.mark.parametrize("key,value,label,unit", PARAMETERS)
def test_configuration_names_units_and_primary_metadata_are_chinese(key, value, label, unit):
    assert diagnostic_configuration_label(key) == label
    assert diagnostic_configuration_value(key, value, "DEFAULT") == f"{value} {unit}（默认值）"
    report = _report()
    report.details["diagnostic_configuration"] = {key: {"value": value, "source": "DEFAULT"}}
    before = render_json(asdict(report))
    model = build_report_model(report, build_incident_summary(report))
    assert dict(model.metadata)[key] == f"{value} (DEFAULT)"  # Internal contract stays raw.
    page = HtmlReportRenderer().render(model)
    assert f'class="detail-label">{label}</span>' in page
    assert f'class="detail-label">{key}</span>' not in page
    assert f"{value} {unit}（默认值）" in page
    reference = next(s for s in model.sections if s.section_id == "diagnostic-configuration-reference")
    assert reference.tables[0].rows[0][1] == key
    assert key in page  # Secondary, folded technical reference only.
    assert json.loads(render_json(asdict(report))) == json.loads(before)


@pytest.mark.parametrize("source,label", [
    ("DEFAULT", "默认值"), ("SETTINGS_ENGINE", "旧引擎配置"),
    ("SETTINGS_GLOBAL", "全局诊断配置"), ("INVENTORY_DEFAULTS", "资产默认配置"),
    ("INVENTORY_INSTANCE", "实例配置"), ("CLI", "命令行显式参数"),
])
def test_configuration_provenance(source, label):
    assert diagnostic_configuration_value("slow.threshold_seconds", 17, source) == f"17 秒（{label}）"


@pytest.mark.parametrize("raw,expected", [("test", "测试环境"), ("UNKNOWN", "未知"), ("team-lab", "team-lab")])
def test_environment_keeps_unknown_status_localized_and_custom_names_intact(raw, expected):
    assert display_slow_value("Environment", raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("RESOLVED", "已解析"), ("UNRESOLVED", "未解析"),
    ("PARTIAL", "部分解析"), ("NOT_APPLICABLE", "不适用"), ("UNKNOWN", "未知"),
])
def test_lock_resolution_labels_only_translate_the_product_status_field(raw, expected):
    assert display_slow_value("解析状态", raw) == expected
    assert display_slow_value("对象", raw) == raw


def test_unknown_config_is_explicit_and_html_escaped_without_json_changes():
    report = _report()
    key = 'future.<script>alert("x")</script>'
    report.details["diagnostic_configuration"] = {key: {"value": 7, "source": "FUTURE"}}
    before = render_json(asdict(report))
    page = HtmlReportRenderer().render(build_report_model(report, build_incident_summary(report)))
    assert "未识别的诊断配置项" in page and "7 单位未定义（配置来源未知）" in page
    assert key not in page and "&lt;script&gt;" in page
    assert render_json(asdict(report)) == before


@pytest.mark.parametrize("value,expected", [
    ("Session", "会话 ID"), ("Schema", "架构"), ("Evidence limitation", "证据限制"),
    ("Slow", "慢 SQL 诊断"), ("Top SQL Delta", "Top SQL 增量分析"),
    ("INCIDENT WORKBENCH", "数据库故障诊断工作台"),
])
def test_ui_term_mapping(value, expected):
    assert display_slow_label(value) == expected


@pytest.mark.parametrize("collector,label", [
    ("lock_resources", "锁资源"), ("active_sessions", "活动会话"),
    ("active_requests", "活动请求"), ("transactions", "事务"), ("connections", "连接来源"),
])
def test_collectors_have_human_names_and_secondary_native_identifiers(collector, label):
    assert display_slow_collector(collector) == f"{label}（{collector}）"


def test_all_pages_hints_and_interactions_have_no_known_ui_omissions():
    report = _report()
    report.details["lock_resources"] = {
        "status": "COMPLETE", "resources": [], "raw_row_count": 0,
        "dmv_status": "COMPLETE", "association_status": "COMPLETE",
        "object_resolution_status": "COMPLETE",
    }
    page = HtmlReportRenderer().render(build_report_model(report, build_incident_summary(report)))
    text = VisibleText()
    text.feed(page)
    assert "数据库故障诊断工作台" in text.text
    assert "测试环境" in text.text
    assert "架构" in text.text and "会话 ID" in text.text
    assert not {"INCIDENT WORKBENCH", "test", "Session", "Schema", "Evidence limitation"} & set(text.text)
    assert not any("搜索 Session" in value or "Search Session" in value for value in text.hints)
    assert "搜索会话 / 用户 / 主机 / 程序" in text.hints
    assert "搜索会话 / SQL 文本 / 来源" in text.hints
    for label in ("诊断总览", "当前执行 SQL", "阻塞分析", "执行计划", "资源与引擎诊断", "活跃会话"):
        assert label in text.hints
    assert "关闭会话详情" in text.hints and "关闭人工处置参考" in text.hints
    assert "打印 / PDF" in text.text and "@media print" in page
    assert not any("{{" in value for value in text.text + text.hints)
    refs = _HTMLReferences()
    refs.feed(page)
    assert len(refs.ids) == len(set(refs.ids))
    assert set(refs.fragments) <= set(refs.ids)


@pytest.mark.parametrize("native", ["test", "Session", "Schema", "DEFAULT", "LCK_M_X", "SQLServerCEIP"])
def test_native_identity_fields_are_not_translated(native):
    assert display_slow_value("Program", native) == native
    assert display_slow_value("SQL Text", native) == native
    assert display_slow_value("Database", native) == native
    assert display_slow_value("Host", native) == native
