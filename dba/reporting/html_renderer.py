"""Escaped, offline HTML rendering from the shared report model."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import replace
from html import escape
from importlib.resources import files
from urllib.parse import quote

from dba.logging import redact
from dba.reporting.model import ReportDistribution, ReportModel, ReportSection, ReportTable
from dba.reporting.normalizers import (
    display_database_type,
    display_label,
    display_quality_impact,
    display_report_summary,
    display_report_value,
    display_scenario,
    display_slow_label,
    display_slow_ui_text,
    display_slow_value,
)
from dba.sql_text_evidence import PLAN_REFERENCE_SKIP_REASON

_COMMON_SQL_INTEGRITY = "无法确认数据库返回时是否截断；工具采集时未再截断"
_VLF_LABELS = {"active": "活动", "internal": "内部非活动", "tail": "连续非活动尾部"}
_HEAP_LABELS = {"live": "活动元组（估算）", "dead": "死亡元组", "free": "内部空闲（估算）", "other": "其他开销（差额）"}


def _compact_sql_integrity(value: str) -> str:
    if value.startswith(_COMMON_SQL_INTEGRITY):
        return "源端完整性未知 · 采集未截断" + value.removeprefix(_COMMON_SQL_INTEGRITY)
    return value


def _escape(value: object) -> str:
    return escape(str(redact(value)), quote=True)


def _disk_distributions(items: tuple[ReportDistribution, ...]) -> str:
    scope = items[0].kind
    labels = _HEAP_LABELS if scope == "heap" else _VLF_LABELS
    legend = "".join(f'<span><i class="{scope}-{kind}" aria-hidden="true"></i>{label}</span>'
                     for kind, label in labels.items())
    bars = []
    for item in items:
        totals: Counter[str] = Counter()
        for kind, size in item.runs:
            totals[kind] += size
        total = sum(totals.values())
        description = "，".join(f"{label} {totals[kind] / total:.2%}" for kind, label in labels.items())
        caption = _escape(item.label)
        segments = "".join(f'<span class="{scope}-{kind}" style="flex-grow:{size / total:.8f}" aria-hidden="true"></span>'
                           for kind, size in item.runs)
        bars.append(f'<div class="vlf-file"><span>{caption}</span>'
                    f'<div class="vlf-bar" role="img" aria-label="{caption} · {description}">{segments}</div></div>')
    return f'<div class="vlf-layout"><div class="vlf-legend">{legend}</div>{"".join(bars)}</div>'


def _severity_badge(severity: str) -> str:
    severity_class = _escape(severity.upper())
    return f' <span class="badge {severity_class}">{_escape(_label(severity))}</span>'


def _report_value(label: str, value: str, *, slow: bool = False) -> str:
    normalized = " ".join(label.replace("_", " ").split()).casefold()
    if normalized in {"environment", "环境"}:
        return display_slow_value(label, value)
    if normalized in {"database type", "database engine", "数据库类型"} or normalized == "type" and not slow:
        return display_database_type(value)
    if normalized in {"scenario", "diagnostic scenario", "诊断场景"}:
        if slow and value.casefold() == "slow":
            return display_slow_label("Slow")
        return display_scenario(value.casefold() if slow else value)
    return display_slow_value(label, value) if slow else display_report_value(label, value)


def _human_metadata(model: ReportModel, *, slow: bool = False) -> Iterable[tuple[str, str]]:
    configuration = {
        row[1]: (row[0], row[2]) for section in model.sections
        if section.section_id == "diagnostic-configuration-reference"
        for table in section.tables for row in table.rows if len(row) == 3
    }
    for key, value in model.metadata:
        if key in configuration:
            yield configuration[key]
        else:
            yield (display_slow_label(key) if slow else _label(key)), _report_value(key, value, slow=slow)


class HtmlReportRenderer:
    """Render a self-contained report using small packaged HTML templates."""

    def __init__(self, *, companion_json: str | None = None) -> None:
        self._companion_json = companion_json
        self._root = files("dba.reporting.templates")

    def _template(self, name: str) -> str:
        return self._root.joinpath(name).read_text(encoding="utf-8")

    def _fragment(self, name: str, **values: str) -> str:
        template = self._template(name)
        for key, value in values.items():
            template = template.replace("{{" + key + "}}", value)
        return template

    def _table(self, table: ReportTable, *, table_id: str | None = None,
               session_search: bool = False, tree: bool = False,
               section_id: str | None = None, slow: bool = False, disk: bool = False) -> str:
        label = display_slow_label if slow else _label
        headers = "".join(f"<th scope=\"col\">{_escape(label(header))}</th>" for header in table.headers)
        links = {(row_index, column_index): target
                 for row_index, column_index, target in getattr(table, "cell_links", ())
                 if type(row_index) is int and type(column_index) is int and isinstance(target, str)
                 and re.fullmatch(r"#[a-z][a-z0-9_-]{0,100}", target)}
        state_labels = {
            "blocked": ("danger", "已确认参与阻塞"),
            "observed-blocking": ("caution", "有阻塞，关系可能不全"),
            "clear": ("clear", "未参与阻塞"),
            "partial": ("unknown", "无法确认是否阻塞"),
        }
        rendered_rows = []
        for row_index, row in enumerate(table.rows):
            cells = []
            for column_index, value in enumerate(row):
                normalized = str(redact(value)).strip().upper()
                badge_class = {
                    "CRITICAL": "danger", "HIGH": "danger", "FAILED": "danger",
                    "MISSING_REQUIRED": "danger", "COMPLETE": "clear", "HEALTHY": "clear",
                    "READY": "clear", "WARNING": "caution", "PARTIAL": "caution",
                    "OPTIONAL_UNAVAILABLE": "caution", "TRUNCATED": "caution",
                    "UNKNOWN": "caution", "NOT_COLLECTED": "caution",
                    "UNSUPPORTED": "caution", "UNAVAILABLE": "caution",
                    "SOURCE_UNAVAILABLE": "caution", "SOURCE_NOT_CONFIGURED": "caution",
                    "PERMISSION_DENIED": "danger", "COLLECTION_FAILED": "danger",
                    "IDENTITY_INCOMPLETE": "caution", "NOT_ASSESSED": "caution",
                }.get(normalized)
                is_status = column_index < len(table.headers)
                header = table.headers[column_index] if is_status else ""
                display_cell = (display_quality_impact(str(value))
                                if section_id == "collection-quality" and header == "Impact" else
                                _report_value(header, str(value), slow=slow) if is_status else str(value))
                explicit_rollback = (section_id == "immediate-recovery"
                                     and header in {"Rollback Risk", "Rollback Duration"})
                if slow and not explicit_rollback and not _evidence_value(display_cell):
                    cells.append("<td></td>")
                    continue
                escaped = (f'<span class="state-badge {badge_class}">{_escape(_label(display_cell))}</span>'
                           if badge_class else _escape(display_cell))
                state = table.row_states[row_index] if row_index < len(table.row_states) else ""
                if column_index == 0 and state in state_labels:
                    state_class, state_text = state_labels[state]
                    escaped = f'<span class="state-badge {state_class}">{state_text}</span> {escaped}'
                target = links.get((row_index, column_index))
                if target is not None:
                    escaped = f'<a href="{_escape(target)}">{escaped}</a>'
                cell_class = ' class="tree-session"' if tree and header == "Session" else ""
                if disk and re.fullmatch(r"-?[\d,]+(?:\.\d+)?(?: ?(?:[KMGT]iB|B|%|秒))?", display_cell):
                    cell_class = ' class="numeric-cell"'
                cells.append(f"<td{cell_class}>{escaped}</td>")
            state = table.row_states[row_index] if row_index < len(table.row_states) else ""
            if state not in {"blocked", "clear", "partial", "observed-blocking"}:
                state = ""
            row_class = f' class="row-{state}" data-diagnostic-state="{state}"' if state else ""
            row_id = table.row_ids[row_index] if table.row_ids else ""
            anchor = f' id="{_escape(row_id)}"' if re.fullmatch(r"[a-z][a-z0-9_-]{0,100}", row_id) else ""
            rendered_rows.append(f"<tr{anchor}{row_class}>" + "".join(cells) + "</tr>")
        rows = "".join(rendered_rows)
        identifier = f' id="{_escape(table_id)}"' if table_id and re.fullmatch(
            r"[a-z][a-z0-9_-]{0,100}", table_id) else ""
        search_attr = ' data-session-search="true"' if session_search else ""
        table_markup = f"<table{identifier}{search_attr}><thead><tr>{headers}</tr></thead><tbody>{rows}</tbody></table>"
        region = f' tabindex="0" role="region" aria-label="{_escape("、".join(table.headers[:2]))}"' if disk else ""
        return f'<div class="table-wrap"{region}>{table_markup}</div>'

    def _section(self, section: ReportSection, *, slow: bool = False, copy_sql: bool = False,
                 disk: bool = False) -> str:
        label = display_slow_label if slow else _label

        def fields_markup(fields: tuple[tuple[str, str], ...]) -> str:
            visible = []
            for field, value in fields:
                shown = _report_value(field, value, slow=slow)
                if slow and not _evidence_value(shown):
                    continue
                visible.append((field, shown))
            if not visible:
                return ""
            items = "".join(self._fragment("field.html", LABEL=_escape(label(field)),
                                           VALUE=_escape(shown))
                            for field, shown in visible)
            return f'<dl class="fields">{items}</dl>'
        searchable = not slow and section.section_id in {"appendix", "session-sources"}
        tables = "".join(self._table(
            table,
            table_id=("sessionTable" if section.section_id == "appendix" and index == 0 else
                      "sessionIdentityTable" if section.section_id == "session-sources" and index == 0 else
                      f"{section.section_id}-table-{index + 1}" if slow else None),
            session_search=searchable,
            tree=section.section_id == "blocking", section_id=section.section_id, slow=slow, disk=disk)
            for index, table in enumerate(section.tables))
        blocks: list[str] = []
        for block in section.code_blocks:
            code = self._fragment("code_block.html", TITLE=_escape(_label(block.title)),
                                  LANGUAGE=_escape("SQL" if slow and block.language == "sql" else block.language),
                                  CONTENT=_escape(block.content))
            if disk:
                heading = "" if block.collapsed else f"<h3>{_escape(_label(block.title))}</h3>"
                code = re.sub(r"<h3>.*?</h3>", lambda _: heading, code, count=1)
            if slow and block.language == "sql" and _sql_is_long(block.content):
                code = code.replace(
                    "<pre><code>", '<div class="sql-fold"><pre class="sql-box sql-preview"><code>', 1,
                ).replace(
                    "</code></pre>",
                    '</code></pre><button class="button" type="button" data-sql-expand>展开完整 SQL</button></div>',
                    1)
            if slow or (copy_sql and block.copy_content is not None):
                copy_value = block.copy_content if block.copy_content is not None else block.content
                copy_label = "复制采样 SQL" if block.copy_content is not None else "复制文本"
                copy_button = (f'<button class="button button-copy" type="button" data-copy="{_escape(copy_value)}">'
                               f'{copy_label}</button>')
                code = code.replace("<div class=\"code-block\">", '<div class="code-block code-copyable">', 1)
                marker = "<pre>" if disk and block.collapsed else "<h3>"
                code = code.replace(marker, copy_button + marker, 1)
            anchor_id = getattr(block, "anchor_id", None)
            if anchor_id and re.fullmatch(r"[a-z][a-z0-9_-]{0,100}", anchor_id):
                code = f'<div id="{_escape(anchor_id)}">{code}</div>'
            if block.collapsed:
                detail = self._fragment("details.html", TITLE=_escape(_label(block.title)), BODY=code)
                if slow:
                    detail = detail.replace("<details>", '<details data-expandable>', 1)
                blocks.append(detail)
            else:
                blocks.append(code)
        summary_text = _escape(section.summary if section.summary_link else display_report_summary(section.summary))
        if section.summary_link and re.fullmatch(r"#[a-z][a-z0-9_-]{0,100}", section.summary_link):
            summary_text = f'<a href="{_escape(section.summary_link)}">{summary_text}</a>'
        summary = f"<p>{summary_text}</p>" if section.summary else ""
        detail = (self._fragment("details.html", TITLE="连接与请求详情", BODY=fields_markup(section.detail_fields))
                  .replace("<details>", '<details data-expandable>', 1) if section.detail_fields else "")
        fields_html = fields_markup(section.fields)
        metrics = ""
        if disk and section.metrics:
            cards = []
            for metric in section.metrics:
                meter = (f'<meter min="0" max="100" value="{metric.ratio:.4f}" aria-label="{_escape(metric.label)}"></meter>'
                         if metric.ratio is not None else "")
                note = f'<small>{_escape(metric.note)}</small>' if metric.note else ""
                cards.append(f'<div class="disk-metric"><div>{_escape(metric.label)}</div>'
                             f'<strong>{_escape(metric.value)}</strong>{meter}{note}</div>')
            metrics = '<div class="disk-metrics">' + "".join(cards) + "</div>"
        if disk and section.section_id.endswith("-disk-overview") and tables:
            tables = '<div class="disk-focus"><h3>重点异常</h3>' + tables + "</div>"
        distributions = _disk_distributions(section.distributions) if disk and section.distributions else ""
        body = metrics + summary + fields_html + distributions + tables + "".join(blocks) + detail
        if slow and not fields_html and not tables and not blocks and not detail and not section.summary:
            return ""
        badge = "" if (slow or disk) and section.severity.upper() in {"INFO", "OK"} else _severity_badge(section.severity)
        if disk and section.collapsed:
            return self._fragment("collapsible_section.html", ID=_escape(section.section_id),
                                  TITLE=_escape(_label(section.title)) + badge, BODY=body)
        section_html = self._fragment("section.html", ID=_escape(section.section_id),
                                      TITLE=_escape(_label(section.title)), BADGE=badge, BODY=body)
        if slow:
            section_html = section_html.replace("<section id=", '<section class="report-section" id=', 1)
            if section.section_id == "immediate-recovery":
                section_html = section_html.replace(
                    'class="report-section"', 'class="report-section manual-action"', 1)
        if section.collapsed:
            section_html = section_html.replace(f'id="{_escape(section.section_id)}"', "")
            collapsible = self._fragment("collapsible_section.html", ID=_escape(section.section_id),
                                         TITLE=_escape(_label(section.title)), BODY=section_html)
            if slow:
                collapsible = collapsible.replace("<details", '<details data-expandable', 1)
            return collapsible
        return section_html

    def render(self, model: ReportModel) -> str:
        if model.scenario == "slow":
            return self._render_slow(model)
        if model.scenario == "top-sql":
            return self._render_top_sql(model)
        disk_engine = dict(model.metadata).get("Database Type") if model.scenario == "disk-growth" else None
        scoped_disk = disk_engine in {"mysql", "postgresql", "oracle", "sqlserver"}
        copy_disk_sql = scoped_disk and any(block.copy_content is not None
                                            for section in model.sections for block in section.code_blocks)
        if scoped_disk:
            return self._render_disk(model, copy_sql=copy_disk_sql)
        incident = model.incident_summary
        cards = (
            ("状态", _label(incident.status)), ("主要问题", _label(incident.primary_problem)),
            ("当前观测", _label(incident.observed_now)), ("严重程度", _label(incident.severity)),
        )
        summary_metrics = "".join(
            f"<div class=\"summary-metric\"><strong>{_escape(label)}</strong> "
            f"<span>{_escape(value)}</span></div>" for label, value in cards)
        summary_fields: list[tuple[str, str]] = []
        summary_fields.append(("证据完整性", incident.data_completeness))
        if incident.required_evidence_status != "NOT_APPLICABLE":
            summary_fields.extend((
                ("必需证据", incident.required_evidence_status),
                ("可选证据", incident.optional_evidence_status),
            ))
        if incident.unavailable_optional_evidence:
            summary_fields.append(("不可用的可选证据",
                                   ", ".join(incident.unavailable_optional_evidence)))
        for impact_key, impact_value in incident.impact.items():
            summary_fields.append((_label(impact_key), str(impact_value)))
        for timing_key, timing_value in incident.timing.items():
            summary_fields.append((_label(timing_key), timing_value))
        if incident.wait:
            summary_fields.extend((("主要等待类别", incident.wait.get("category", "UNKNOWN")),
                                   ("主要等待事件", incident.wait.get("event", "UNKNOWN"))))
        summary_fields.append(("采样时间", _local_snapshot(incident.snapshot_time)))
        summary_body = "".join(self._fragment("field.html", LABEL=_escape(_label(label)),
                                                VALUE=_escape(_report_value(label, value)))
                               for label, value in summary_fields)
        summary_section = self._fragment(
            "section.html", ID="incident-summary", TITLE="故障概况",
            BADGE=_severity_badge(incident.severity),
            BODY=f"<div class=\"summary-metrics\">{summary_metrics}</div>"
                 f"<dl class=\"fields\">{summary_body}</dl>")

        metadata = "".join(self._fragment("field.html", LABEL=_escape(label), VALUE=_escape(value))
                            for label, value in _human_metadata(model))
        sections = [self._section(section) for section in model.sections]
        toc_sections = (ReportSection("incident-summary", "故障概况"), *model.sections)
        toc = "".join(f"<a href=\"#{_escape(section.section_id)}\">{_escape(_label(section.title))}</a>"
                      for section in toc_sections)
        body = self._fragment("report_body.html", TITLE=_escape(model.title), SUMMARY=summary_section,
                              METADATA=metadata, TOC=toc, SECTIONS="".join(sections))
        page = self._template("report.html").replace("{{PAGE_TITLE}}", _escape(model.title))
        page = page.replace("{{BODY}}", body)
        return page + "\n"

    def _render_disk(self, model: ReportModel, *, copy_sql: bool) -> str:
        metadata = "".join(self._fragment("field.html", LABEL=_escape(label), VALUE=_escape(value))
                           for label, value in _human_metadata(model))
        toc = "".join(f'<a href="#{_escape(section.section_id)}">{_escape(_label(section.title))}</a>'
                      for section in model.sections)
        sections = "".join(self._section(section, copy_sql=copy_sql, disk=True) for section in model.sections)
        clipboard = (self._fragment("copy_controls.html", COPY_FUNCTIONS=self._template("copy_functions.html"))
                     if copy_sql else "")
        return self._fragment("disk_report.html", TITLE=_escape(model.title), METADATA=metadata,
                              TOC=toc, SECTIONS=sections, CLIPBOARD=clipboard) + "\n"

    def _render_top_sql(self, model: ReportModel) -> str:
        """Render Top SQL as a statistics snapshot, not an incident assessment."""
        metadata = dict(model.metadata)
        section = next((item for item in model.sections if item.section_id == "top-sql"), None)
        fields = dict(section.fields) if section is not None else {}

        def value(*keys: str, default: str = "UNKNOWN") -> str:
            return next((str(source[key]) for source in (fields, metadata)
                         for key in keys if source.get(key) not in (None, "", "—")), default)

        collection_status = value("Collection Status")
        completeness = value("Completeness", "Data Completeness")
        summary_items: tuple[tuple[str, str], ...] = (
            ("数据库类型", value("Database Engine", "Database Type")),
            ("数据库版本", value("Database Version", "Version")),
            ("采集状态", collection_status),
            ("证据完整性", completeness),
            ("返回记录数", value("Returned Records", default="0")),
            ("排序指标", value("Ranking Metric", "Metric Name")),
            ("指标单位", value("Metric Unit")),
            ("指标语义", value("Metric Semantics")),
            ("统计范围", value("Metric Scope", "Collection Scope")),
            ("采集范围", value("Collection Scope")),
            ("数据来源", value("Evidence Source")),
            ("采集时间", value("Collection Timestamp")),
        )
        if "账号预检" in metadata:
            summary_items = (*summary_items, ("账号预检", metadata["账号预检"]))
        status_class = ("collected" if collection_status == "COLLECTED" else
                        "failed" if collection_status in {"FAILED", "PERMISSION_DENIED"} else
                        "limited" if collection_status not in {"UNKNOWN", ""} else "unknown")
        completeness_class = ("complete" if completeness == "COMPLETE" else
                              "partial" if completeness == "PARTIAL" else "unknown")
        cards: list[str] = []
        for label, item in summary_items:
            if label == "采集状态":
                rendered = (f'<span class="top-sql-badge status-{status_class}">'
                            f'{_escape(_label(item))}</span>')
            elif label == "证据完整性":
                rendered = (f'<span class="top-sql-badge completeness-{completeness_class}">'
                            f'{_escape(_label(item))}</span>')
            else:
                display_value = (display_report_value("Metric Semantics", item)
                                 if label == "指标语义" else
                                 display_report_value("Metric Unit", item)
                                 if label == "指标单位" else
                                 display_report_value("Metric Scope", item)
                                 if label == "统计范围" else
                                 display_report_value("Collection Scope", item)
                                 if label == "采集范围" else
                                 display_database_type(item)
                                 if label == "数据库类型" else _label(item))
                rendered = _escape(display_value)
            cards.append(f'<div class="summary-metric"><strong>{_escape(label)}</strong> '
                         f'<span>{rendered}</span></div>')
        summary = ("这里列出的是数据库统计视图里的资源消耗排名。累计值高，不一定是当前故障的原因。"
                   if collection_status == "COLLECTED" else
                   "采集是否成功、数据是否完整分开展示；失败或无权限的数据不会算作完整结果。")
        summary_section = (
            '<section id="summary" class="top-sql-summary"><div class="section-heading">'
            f'<h2>Top SQL 统计摘要</h2><p>{_escape(summary)}</p></div>'
            f'<div class="summary-metrics">{"".join(cards)}</div></section>')
        report_sections = model.sections
        rendered_sections = "".join(self._section(item) for item in report_sections)
        toc = ''.join(f'<a href="#{_escape(item.section_id)}">{_escape(_label(item.title))}</a>'
                      for item in (ReportSection("summary", "Top SQL Summary"), *report_sections))
        body = self._fragment("report_body.html", TITLE=_escape(model.title), SUMMARY=summary_section,
                              METADATA="", TOC=toc, SECTIONS=rendered_sections)
        page = self._template("report.html").replace("{{PAGE_TITLE}}", _escape(model.title))
        page = page.replace("{{BODY}}", body)
        return page + "\n"

    def _render_slow(self, model: ReportModel) -> str:
        incident = model.incident_summary
        sections = {section.section_id: section for section in model.sections}
        metadata = dict(model.metadata)

        def pick(values: Mapping[str, object], *keys: str) -> object | None:
            return next((values[key] for key in keys if values.get(key) not in (None, "")), None)

        def meta_value(*keys: str, default: str = "UNKNOWN") -> str:
            return next((str(metadata[key]) for key in keys if metadata.get(key) not in (None, "")), default)

        status = incident.status or "UNKNOWN"
        severity = incident.severity or "UNKNOWN"
        clear_snapshot = (status == "HEALTHY" and incident.data_completeness == "COMPLETE"
                          and severity in {"INFO", "OK"})
        status_class = ("danger" if severity in {"CRITICAL", "HIGH"} or status == "CRITICAL" else
                        "clear" if clear_snapshot else
                        "caution" if status in {"DEGRADED", "PARTIAL"} or
                        incident.data_completeness != "COMPLETE" else "unknown")
        database_type = meta_value("Database Type", "数据库类型", default="UNKNOWN").lower()
        blocked_count = pick(incident.impact, "blocked_requests", "blocked_sessions", "blocked_statements")
        status_display = ("未发现当前活动异常" if clear_snapshot else
                          "证据不足" if status == "HEALTHY" else _label(status))
        severity_display = _label(severity)
        status_labels = (status_display,) if status_display == severity_display else (status_display, severity_display)
        primary_problem_display = _label(incident.primary_problem)

        impact = incident.impact
        timing = incident.timing
        innodb_waits = impact.get("innodb_lock_wait_sessions")
        mysql_truncated = "wb-mysql-overview-scope" in sections
        pg_lock_waits = impact.get("lock_wait_sessions")
        unresolved_lock_waits = (innodb_waits or pg_lock_waits) if blocked_count is None else None
        open_transactions = pick(impact, "open_transactions", "idle_transactions", "long_transactions")
        transaction_title = "未结束事务"
        transaction_foot = "含已关联与未关联明细的事务"
        if database_type == "postgresql":
            tx_section = sections.get("transaction-analysis")
            open_transactions = dict(tx_section.fields).get("已核验事务记录") if tx_section else None
            transaction_title = "已核验事务记录"
            transaction_foot = "未结束事务总数未知"
        sqlserver_slow = database_type == "sqlserver" and model.scenario == "slow"
        if open_transactions is None and sqlserver_slow:
            open_transactions = _label("UNKNOWN")

        def sampled_count(value: object | None) -> object | None:
            return None if value == 0 and incident.data_completeness != "COMPLETE" else value

        metrics = (
            ("活动 SQL 会话" if "active_sql_sessions" in impact else
             "活动语句" if "active_statements" in impact else
             "活动会话" if "active_sessions" in impact and "active_requests" not in impact else "活动请求",
             sampled_count(pick(impact, "active_requests", "active_sql_sessions", "active_statements", "active_sessions"))),
            ("阻塞请求" if "blocked_requests" in impact else
             "阻塞会话" if "blocked_sessions" in impact else
             "受阻语句" if "blocked_statements" in impact else
             "阻塞会话" if database_type == "postgresql" else "阻塞请求",
             sampled_count(pick(impact, "blocked_requests", "blocked_sessions", "blocked_statements"))),
            ("根阻塞会话", sampled_count(pick(impact, "root_blockers"))),
            (transaction_title, open_transactions),
            ("最长受阻锁等待" if sqlserver_slow else "最长锁等待" if database_type == "postgresql" else "最长阻塞",
             (f"{timing['longest_lock_wait']}（{timing.get('lock_wait_scope', '本次采样')}）"
              if timing.get("longest_lock_wait") else
              pick(timing, "longest_block", "longest_blocking", "blocking_duration"))),
        )
        if mysql_truncated:
            metrics = (
                ("已核验 InnoDB 锁等待会话", innodb_waits),
                ("已确认受阻会话", blocked_count),
                ("完整阻塞范围", "未知"),
                *metrics[3:],
            )
        shared_tree = sections.get("wb-shared-tree")
        identities = sections.get("wb-session-identities")
        session_labels = dict(identities.fields) if identities else {}
        unverified_ids = {sid for sid, _ in identities.detail_fields} if identities else set()
        root_sessions = ([row[0] for row in shared_tree.tables[0].rows if row[1].startswith("根阻塞")]
                         if shared_tree and shared_tree.tables else
                         [dict(section.fields)["会话"] for section in model.sections
                          if section.section_id.startswith("wb-root-blocker-") and section.fields])
        pg13_lock_limit = database_type == "postgresql" and any(
            "PG13 无 waitstart" in value for _, value in sections.get("wb-pg-tree", ReportSection("", "")).fields)
        longest_wait = metrics[4][1]
        wait_foot = ("PG13 无 waitstart" if pg13_lock_limit else
                     f"{metrics[4][0]} {longest_wait}" if longest_wait not in (None, "") else
                     "仅在已确认锁等待时显示")
        kpi_feet = ("",
                    f"InnoDB LOCK WAIT：{innodb_waits} 个会话；阻塞关系未确认"
                    if innodb_waits and blocked_count is None else
                    f"已观测锁等待：{pg_lock_waits} 个会话" if pg_lock_waits and blocked_count is None else wait_foot,
                    "会话 " + "、".join(session_labels.get(sid, sid) for sid in root_sessions) if root_sessions else
                    "根节点未核验" if unresolved_lock_waits else "未观测到根阻塞",
                    transaction_foot)
        if mysql_truncated:
            kpi_feet = ("InnoDB 事务证据", "已确认关系覆盖的会话", "阻塞采集达到行数上限", transaction_foot)
        native = sections.get("wb-session-capacity")
        pdb = sections.get("wb-pdb-overview")
        capacity = pdb or native
        capacity_details = ""
        if pdb and native:
            notes = dict(native.detail_fields)
            caption = "容量详情" + (f" · {pdb.summary}" if pdb.summary else "")
            evidence = "".join(
                f"<p>{_escape(label)}：{_escape(value)}（{_escape(notes[label])}）</p>"
                for label, value in native.fields if label != "已观测用户会话数")
            capacity_details = (
                '<details class="card card-pad report-disclosure" data-expandable id="pdb-capacity-details">'
                f"<summary>{_escape(caption)}</summary>{evidence}</details>")
        capacity_scope = dict(capacity.detail_fields) if capacity else {}
        capacity_metrics = capacity.fields if capacity else ()
        kpi_items = [*((label, value, foot) for (label, value), foot in zip(metrics[:4], kpi_feet, strict=True)),
                     *((label, value, capacity_scope.get(label, "")) for label, value in capacity_metrics)]
        kpi_html = "".join(
            f'<article class="card kpi"><div class="kpi-top"><span class="metric-label">{_escape(label)}</span>'
            '</div>'
            f'<strong class="kpi-value{" danger" if index in (1, 2) and value not in (None, 0, "0") else ""}">'
            f'{_escape(value if value is not None else "未知")}</strong>'
            f'<div class="kpi-foot">{_escape(foot)}</div></article>'
            for index, (label, value, foot) in enumerate(kpi_items)
            if value is not None or (index in (1, 2) and unresolved_lock_waits))
        version_text = meta_value("Version", "版本", default="")
        version_known = _known_version(version_text)
        database_label = display_database_type(meta_value("Database Type", "数据库类型"))
        summary_lines = [
            f"报告时间：{meta_value('Generated At', '报告生成时间')}",
            f"实例：{meta_value('Instance', '实例')}",
            f"数据库：{database_label}" + (f" / {display_slow_label(version_text)}" if version_known else ""),
            f"采集：{display_slow_label(meta_value('Capture Started', '采集开始', default='N/A'))} — "
            f"{display_slow_label(meta_value('Capture Finished', '采集结束', default='N/A'))}",
            f"一致性：{display_slow_label(meta_value('Snapshot Consistency', '快照一致性', default='UNKNOWN'))}",
            f"采集完整性：{display_slow_value('采集完整性', incident.data_completeness)}",
            f"状态：{' / '.join(status_labels)}" + ("" if clear_snapshot else f"；问题：{primary_problem_display}"),
            *[f"{label if label.startswith('最长') or label in {'已核验事务记录', '完整阻塞范围'} else label + '数'}："
              f"{value if value is not None else '未知'}"
              for label, value in (metrics[:4] if pg13_lock_limit else metrics)
              if not (str(label).startswith("最长") and value in (None, ""))],
            *[f"{label}：{value} {capacity_scope.get(label, '')}".rstrip() for label, value in capacity_metrics],
        ]
        if pdb and pdb.summary:
            summary_lines.append(pdb.summary)
        if "Toolkit" in metadata:
            summary_lines.append(f"Toolkit {metadata['Toolkit']}")
        if innodb_waits:
            summary_lines.append(f"InnoDB LOCK WAIT 会话：{innodb_waits}；阻塞关系另计。")
        if pg_lock_waits:
            summary_lines.append(f"已观测锁等待会话：{pg_lock_waits}；阻塞关系另计。")

        def render_section(section_id: str, *, collapsed: bool | None = None) -> str:
            section = sections.get(section_id)
            if section is None:
                return ""
            if collapsed is not None and section.collapsed != collapsed:
                section = replace(section, collapsed=collapsed)
            return self._section(section, slow=True)

        def table_of(section_id: str) -> ReportTable | None:
            section = sections.get(section_id)
            return section.tables[0] if section is not None and section.tables else None

        def links_of(table: ReportTable) -> dict[tuple[int, int], str]:
            return {(row, column): target for row, column, target in table.cell_links
                    if re.fullmatch(r"#[a-z][a-z0-9_-]{0,100}", target)}

        # Overview: primary conclusion, evidence and impact ranking.
        problems = [section for section in model.sections
                    if section.section_id.startswith("diagnosis-") and section.section_id != "diagnosis-sql-concurrency"]
        primary = problems[0] if problems else ReportSection("diagnosis-result", "诊断结论",
                                                             summary="当前信息不足，暂时判断不了问题原因。")
        primary_fields = dict(primary.fields)
        cause = next((value for label, value in primary.fields if label in {"根阻塞关联证据", "发生原因"}), "")
        conclusion = primary_fields.get("诊断结论") or primary.summary
        severity_tag = {"CRITICAL": ("tag-red", "高优先级"), "HIGH": ("tag-red", "高优先级"),
                        "WARNING": ("tag-amber", "中优先级")}.get(primary.severity.upper(), ("tag-blue", "信息"))
        tone = "danger" if severity_tag[0] == "tag-red" else "caution" if severity_tag[0] == "tag-amber" else "info"
        evidence_section = sections.get("wb-primary-evidence")
        board_native = _board_native_resources(sections.get("wb-lock-board"))
        evidence_html = "" if root_sessions else "".join(
            f'<div class="evidence"><strong>{_state_value(value)}</strong><span>{_escape(label)}</span></div>'
            for label, value in (evidence_section.fields if evidence_section else ())
            if _evidence_value(value) and not (board_native and value in board_native))
        diagnosis_html = (
            (f'<div class="diagnosis-main"><div><h2>{_escape(_label(primary.title))}</h2>'
             + ("" if root_sessions else f'<p>{_escape(conclusion)}</p>') + '</div></div>' if not clear_snapshot else "")
            + (f'<div class="evidence-row">{evidence_html}</div>' if evidence_html else "")
            + '<div class="action-row"><a class="button button-primary" href="#blocking-chain">查看阻塞源与锁</a>'
              '<button class="button button-danger" id="openRecovery" type="button">查看人工处置参考</button>'
              '<a class="button" href="#current-requests">查看当前 SQL</a></div>')
        if "report-budget" in sections:
            diagnosis_html += render_section("report-budget")
        diagnosis_class = f"card card-pad diagnosis {tone}"

        detail_table = table_of("wb-session-details")
        available_details = {row[0] for row in detail_table.rows if row[0] not in unverified_ids} if detail_table else set()

        def priority_item(row: tuple[str, ...]) -> str:
            sid = row[1]
            content = ('<span class="priority-info">'
                       f'<span class="priority-name">会话 {_escape(session_labels.get(sid, sid))}</span>'
                       f'<span class="priority-meta">{_escape(row[2])}</span></span>'
                       f'<span class="priority-impact"><strong>{_escape(row[3])}</strong></span>')
            if sid not in available_details:
                reason = "身份待核验" if sid in unverified_ids else "详情见 JSON"
                return f'<div class="priority-item">{content}<span>{reason}</span></div>'
            return f'<button class="priority-item" type="button" data-open-session="{_escape(sid)}">{content}</button>'

        top_table = table_of("wb-top-impact")
        top_html = "".join(priority_item(row) for row in (top_table.rows if top_table else ()))
        top_html = top_html or '<p class="empty">暂无可排序的会话。</p>'

        if sync := sections.get("wb-sync-overview"):
            top_html += f'<p class="note"><a href="#evidence">{_escape(sync.summary)}</a></p>'
        resources = sections.get("wb-resources")
        resource_notes = dict(resources.detail_fields) if resources else {}
        resource_judgement = (f'<p class="note">{_escape(resources.summary)}</p>'
                              if resources and resources.summary else "")
        overview_resources = "".join(
            f'<div class="resource-line"><span>{_escape(label)}</span><strong>{_state_value(value)}</strong></div>'
            for label, value in (resources.fields if resources else ()) if _evidence_value(value)) + resource_judgement
        report_info = "".join(
            f'<div class="detail-cell"><span class="detail-label">{_escape(key)}</span>'
            f'<strong>{_escape(value)}</strong></div>'
            for key, value in _human_metadata(model, slow=True)
            if _evidence_value(value) and key not in {"实例", "数据库 ID", "连接地址", "数据库类型", "版本",
                                                     "Instance", "Database ID", "Endpoint", "Database Type", "Version",
                                                     "快照一致性", "Snapshot Consistency"})

        if ssl := sections.get("wb-ssl"):
            report_info += "".join(f'<div class="detail-cell"><span class="detail-label">{_escape(key)}</span>'
                                   f'<strong>{_escape(value)}</strong></div>' for key, value in ssl.fields)

        # Current SQL: actual runtime order and one detail panel per current request.
        sql_table = table_of("wb-sql-list")
        sql_order = dict(sections["wb-sql-list"].detail_fields) if sql_table else {}
        sql_rows = []
        if sql_table is not None:
            sql_links = links_of(sql_table)
            for row_index, row in enumerate(sql_table.rows):
                target = sql_links.get((row_index, 1), "")
                index = target.rsplit("-", 1)[-1] if target else ""
                cells = [f'<td><span class="priority-rank">{_escape(row[0])}</span></td>',
                         f'<td class="sql-text"><a href="{_escape(target)}">{_escape(row[1])}</a></td>'
                         if target else f'<td class="sql-text">{_escape(row[1])}</td>',
                         f'<td class="mono">{_escape(row[2])}</td>']
                cells.extend(_workbench_cell(header, value) for header, value in
                             zip(sql_table.headers[3:], row[3:], strict=True))
                context = " ".join(value for value in row[1:] if _evidence_value(value))
                duration = sql_order.get(str(int(index)), "") if index else ""
                sql_rows.append(f'<tr data-sql-index="{_escape(index)}" data-sql-context="{_escape(context)}" '
                                f'data-sql-duration="{_escape(duration)}" tabindex="0">{"".join(cells)}</tr>')
        sql_headers = "".join(
            '<th scope="col" aria-sort="descending"><button class="button sort-button" id="sortSqlDuration" '
            'type="button">执行时间</button></th>' if header == "执行时间" else
            f'<th scope="col">{_escape(display_slow_label(header))}</th>' for header in (sql_table.headers if sql_table else ()))
        sql_list = (f'<div class="table-wrap"><table data-sql-table><thead><tr>{sql_headers}</tr></thead>'
                    f'<tbody>{"".join(sql_rows)}</tbody></table></div>'
                    if sql_rows else '<p class="empty">本次采样没有当前活动 SQL。</p>')
        sql_summary = sections["wb-sql-list"].summary if "wb-sql-list" in sections else ""
        detail_panels = []
        shared_integrity_count = 0
        for section in model.sections:
            if not section.section_id.startswith("current-request-"):
                continue
            index = section.section_id.rsplit("-", 1)[-1]
            resource = sections.get(f"sql-resource-{index}")
            # Oracle's current waits and session counters already appear in the SQL list.
            if database_type == "oracle" and resource and "采样事件（当前等待未确认）" not in dict(resource.fields):
                resource = None
            request_fields = tuple(
                (label, _compact_sql_integrity(value) if label == "SQL 文本完整性" else value)
                for label, value in section.fields
            )
            shared_integrity_count += request_fields != section.fields
            detail_panels.append(
                f'<div class="sql-detail" data-sql-detail="{_escape(index)}"><div class="two-col">'
                f'{self._section(replace(section, collapsed=False, fields=request_fields), slow=True)}'
                f'{self._section(replace(resource, collapsed=False), slow=True) if resource else ""}</div></div>')
        current_requests = "".join(detail_panels) if detail_panels else render_section("request-runtime")
        if shared_integrity_count:
            sql_summary += f" {shared_integrity_count} 条请求的 SQL 完整性说明：{_COMMON_SQL_INTEGRITY}。"

        # Blocking: banner, chain visualization, manual reference, root details and victims.
        roots = [section for section in model.sections if section.section_id.startswith("wb-root-blocker-")]
        root_sections = {sid: section for section in roots if (sid := dict(section.fields).get("会话"))}
        root_fields = {sid: dict(section.fields) for sid, section in root_sections.items()}
        shared_table = table_of("wb-shared-tree")
        shared_nodes = ({row[0]: dict(zip(shared_table.headers, row, strict=True)) for row in shared_table.rows}
                        if shared_table else {})
        root_roles = {sid: values["角色"] for sid, values in shared_nodes.items()
                      if values["角色"].startswith("根阻塞")}
        if not shared_table:
            root_roles = {sid: section.title.rsplit(" ", 1)[0] for sid, section in root_sections.items()}
        root_ids = tuple(sid for sid in root_roles if sid not in unverified_ids)
        root_summaries = []
        root_copy = []
        objects_by_root: dict[str, list[str]] = {}
        lock_table = table_of("wb-lock-board")
        if lock_table:
            for row in lock_table.rows:
                lock = dict(zip(lock_table.headers, row, strict=True))
                object_label = (".".join(filter(None, (lock["数据库"], lock["Schema"].removesuffix("（候选）"), lock["表名"])))
                                if lock["表名"] else lock["锁信息"])
                for native_id in lock["阻塞者"].split("、"):
                    sid = ":".join(native_id.split(":")[:2]) if database_type == "oracle" else native_id
                    if object_label and sid in root_roles:
                        objects_by_root.setdefault(sid, []).append(object_label)
        for sid, role in root_roles.items():
            display_sid = session_labels.get(sid, sid)
            fields = root_fields.get(sid, {})
            relationship = shared_nodes.get(sid, {})
            direct = relationship.get("直接阻塞", fields.get("直接影响", "未采集"))
            total = relationship.get("总影响", fields.get("影响会话数", "未采集"))
            tx = fields.get("事务", "未采集")
            wait_object = "、".join(dict.fromkeys(objects_by_root.get(sid, ())))
            if not wait_object and database_type != "postgresql":
                wait_object = _resource_not_on_board(fields.get("锁等待资源（原始值）", ""), board_native)
            context = f"直接 {direct} · 总影响 {total} · 事务 {tx}"
            if age := fields.get("未结束事务年龄"):
                context += f" · 已核验 · 已持续 {age}"
            if _evidence_value(wait_object):
                context += f" · 锁信息 {wait_object}"
            if sid not in unverified_ids:
                root_copy.append(f"{role} {display_sid} · {context}")
            name = f'{_escape("根阻塞会话" if role == "根阻塞" else role)} {_escape(display_sid)}'
            if sid in available_details:
                heading = (f'<button class="button session-link" type="button" '
                           f'data-open-session="{_escape(sid)}" aria-haspopup="dialog">{name}</button>')
            else:
                reason = "身份待核验" if sid in unverified_ids else "详情见 JSON"
                heading = f'<span class="session-identifier">{name} · {reason}</span>'
            root_summaries.append(f'<div class="blocker-banner">{heading}<span>{_escape(context)}</span></div>')
        banner = "".join(root_summaries)
        blocking_table = table_of("blocking") if shared_tree is None else None
        chain_html = ""
        if blocking_table is not None and blocking_table.rows:
            headers = blocking_table.headers
            blocking_links = links_of(blocking_table)
            levels: dict[str, list[str]] = {}
            for row_index, row in enumerate(blocking_table.rows):
                values = dict(zip(headers, row, strict=False))
                session = values.get("Session", "").replace("└─", "").strip()
                role = values.get("Role", "")
                link = blocking_links.get((row_index, len(headers) - 1))
                node = (f'<div class="chain-node{" root" if role == "Root Blocker" else ""}">'
                        f'<div class="sid">层级 {_escape(values.get("层级", ""))} · '
                        f'{_escape(_report_value("Role", role, slow=True))}</div>'
                        f'<div class="node-title">会话 {_escape(session)}</div>'
                        f'<div class="node-meta">状态 {_escape(_report_value("Status", values.get("Status", "—"), slow=True))}'
                        f'<br>直接阻塞者 {_escape(values.get("Direct Blocker", "—"))}</div>'
                        + (f'<a href="{_escape(link)}">当前 SQL</a>' if link else "")
                        + (f'<button class="button" type="button" data-open-session="{_escape(session)}">详情</button>'
                           if session in available_details else "")
                        + "</div>")
                levels.setdefault(values.get("层级", "0"), []).append(node)
            columns = [f'<div class="chain-level">{"".join(nodes)}</div>' for _, nodes in sorted(
                levels.items(), key=lambda item: int(item[0]) if item[0].isdigit() else 0)]
            chain_html = f'<div class="chain">{"".join(columns)}</div>'
        blocking_section = sections.get("blocking")
        chain_summary = _escape(display_report_summary(blocking_section.summary)) if blocking_section else ""
        chain_body = (chain_html or f'<p class="empty">{chain_summary or "本次采样未观测到阻塞关系。"}</p>')
        if blocking_section is not None and blocking_table is not None and blocking_table.rows:
            chain_body += (f'<details data-expandable><summary>阻塞树明细</summary>'
                           f'{self._section(blocking_section, slow=True)}</details>')
        if database_type == "postgresql" and (pg_tree := sections.get("wb-pg-tree")) and "wb-shared-tree" not in sections:
            chain_body = _postgresql_blocking_tree(pg_tree)
        if (shared_tree := sections.get("wb-shared-tree")) is not None:
            chain_body = _shared_blocking_tree(shared_tree, session_labels, available_details)
        relations = "".join(render_section(section_id) for section_id in (
            "wb-mysql-blocking-evidence", "wb-pg-blocking-edges", "wb-pg-indirect", "wb-blocked-sessions",
            "wb-oracle-lock-notes", "wb-oracle-native-blocking"))
        root_details = render_section("wb-pg-key-transactions") if database_type == "postgresql" else ""
        raw_lock_details = render_section("blocking-evidence")
        root_lock_fields = {"锁对象（库 / 表 / 索引）", "锁模式", "锁资源（锁 DMV 原始值）", "锁对象解析"}
        for root in roots:
            lock_fields = tuple((key, value) for key, value in root.fields if key in root_lock_fields)
            if lock_fields and database_type == "sqlserver":
                raw_lock_details += self._section(ReportSection(
                    root.section_id, root.title + " · 锁 DMV", fields=lock_fields, collapsed=True), slow=True)
        if relations or raw_lock_details:
            relations = ('<details data-expandable><summary>原始阻塞边与锁记录</summary>'
                         + relations + raw_lock_details + '</details>')

        # Plans: TOP 5 current SQL on the left, selected plan panel on the right.
        plan_section = sections.get("plan-status")
        plan_table = plan_section.tables[0] if plan_section and plan_section.tables else None
        plan_html = f'<p class="empty">{_escape(plan_section.summary if plan_section else "本次采样没有当前活动 SQL。")}</p>'
        if plan_table is not None and plan_table.rows:
            plan_links = links_of(plan_table)
            items = []
            panels = []
            for row_index, row in enumerate(plan_table.rows):
                values = dict(zip(plan_table.headers, row, strict=False))
                link = plan_links.get((row_index, 1), "")
                plan_status = values.get("计划状态", "")
                plan_status_html = (f' · 计划 {_escape(plan_status)}' if _evidence_value(plan_status) else "")
                items.append(f'<button class="plan-list-item" type="button" data-plan-select="{row_index}">'
                             f'<span class="plan-query">{_escape(values.get("SQL 摘要", ""))}</span>'
                             f'<span class="plan-meta">#{_escape(values.get("排序", ""))} · 会话 ID '
                             f'{_escape(values.get("Session / Request", ""))}{plan_status_html}</span></button>')
                native_guidance = values.get("原生命令（仅文本，人工审核执行）", "")
                access = values.get("独立获取方式", "")
                command = access.split("（", 1)[0] if access.startswith("dba ") else ""
                native_reference = ""
                sql_link_label = "查看完整 SQL"
                if native_guidance == PLAN_REFERENCE_SKIP_REASON:
                    sql_link_label = "查看采样 SQL"
                    native_reference = (f'<div class="plan-runtime-note"><strong>{_escape(access)}</strong>'
                                        f'<span>{_escape(native_guidance)}</span></div>')
                elif native_guidance:
                    native_reference = ('<div class="plan-runtime-note"><strong>原生查看方式（仅生成文本）</strong>'
                                        f'<pre class="sql-box"><code>{_escape(native_guidance)}</code></pre></div>')
                meta = _detail_grid(((label, values.get(label, "")) for label in
                                     ("Session / Request", "SQL 标识", "计划标识", "计划状态", "运行统计")),
                                    cell_class="plan-meta-cell", grid_class="plan-meta-grid")
                panels.append(
                    f'<div class="plan-panel" data-plan-panel="{row_index}"><div class="plan-summary"><div>'
                    f'<div class="section-title">排序 {_escape(values.get("排序", ""))} · 会话 ID '
                    f'{_escape(values.get("Session / Request", ""))}</div>'
                    f'</div></div>'
                    f'<div class="plan-sql-panel"><div class="plan-sql-head"><strong>SQL 摘要</strong>'
                    + (f'<a href="{_escape(link)}">{sql_link_label}</a>' if link else "")
                    + f'</div><div class="sql-box">{_escape(values.get("SQL 摘要", ""))}</div></div>{meta}'
                    + (f'<div class="plan-runtime-note"><strong>独立获取方式</strong>'
                       f'<pre class="sql-box"><code>{_escape(command)}</code></pre>'
                       f'<button class="button button-copy" type="button" data-copy="{_escape(command)}">复制命令</button>'
                       f'<span>{_escape(access[len(command):].strip("（）"))}</span></div>' if command else "")
                    + native_reference
                    + "</div>")
            plan_html = (f'<div class="plan-layout"><div class="card"><div class="card-pad plan-list-head">'
                         f'<div class="section-title">请求列表（{len(items)}）</div>'
                         f'<div class="section-sub">{_escape(plan_section.summary if plan_section else "")}</div></div>'
                         f'{"".join(items)}</div><div class="card plan-canvas">{"".join(panels)}</div></div>')

        # Resources and engine signals.
        resource_cards = "".join(
            f'<div class="card resource-card"><div class="small">{_escape(label)}</div>'
            f'<div class="big">{_state_value(value)}</div><div class="small">{_escape(resource_notes.get(label, ""))}</div></div>'
            for label, value in (resources.fields if resources else ()) if _evidence_value(value))
        signals = sections.get("wb-engine-signals")
        signal_notes = dict(signals.detail_fields) if signals else {}
        signal_html = "".join(
            f'<div class="signal"><div class="signal-top"><span class="signal-name">{_escape(name)}</span>'
            f'{_state_value(value)}</div><div class="signal-note">{_escape(display_slow_ui_text(signal_notes.get(name, "")))}</div></div>'
            for name, value in (signals.fields if signals else ()) if _evidence_value(value)) or '<p class="empty">本报告未提供该数据库的专项信号。</p>'

        # Sessions: searchable list; the drawer reads the matching hidden detail block.
        session_table = table_of("wb-sessions")
        filters = {"根阻塞": ("blocking", "tag-red"), "被阻塞": ("blocked", "tag-amber"),
                   "根阻塞候选": ("candidate", "tag-amber"),
                   "直接等待者": ("blocked", "tag-amber"), "下游等待者": ("blocked", "tag-amber"),
                   "中间阻塞": ("blocked", "tag-amber"),
                   "预备事务阻塞提示": ("blocked", "tag-amber")}
        state_labels = {"blocked": "已确认参与阻塞", "observed-blocking": "已观测阻塞，阻塞图不完整",
                        "clear": "完整采样确认未参与阻塞", "partial": "阻塞状态未能确认"}
        session_rows = []
        session_details = []
        native_states: set[str] = set()
        session_columns = _session_columns(session_table) if session_table else ()
        if session_table is not None:
            for row_index, row in enumerate(session_table.rows):
                session_label = session_labels.get(row[0], row[0])
                category = row[-1]
                state = session_table.row_states[row_index] if row_index < len(session_table.row_states) else ""
                filter_value, tag = filters.get(category, ("clear" if state == "clear" else "unknown", "tag-gray"))
                role = category if category in filters else "未参与阻塞" if state == "clear" else "未核验"
                native_state = row[session_table.headers.index("状态")]
                native_states.add(native_state)
                if row[0] in available_details:
                    identity = (f'<button class="button session-link" type="button" aria-haspopup="dialog" '
                                f'data-open-session="{_escape(row[0])}" '
                                f'aria-label="查看会话 {_escape(session_label)} 详情">{_escape(session_label)}</button>'
                                f'<span class="print-session-id">{_escape(session_label)}</span>')
                else:
                    identity = f'<span class="session-identifier">{_escape(session_label)} · 身份待核验</span>'
                cells = [f'<td>{identity} <span class="tag {tag}">{_escape(role)}</span></td>']
                for column in session_columns:
                    cells.append(_workbench_cell(session_table.headers[column], row[column]))
                state_attr = (f' class="row-{state}" data-diagnostic-state="{state}" title="{state_labels[state]}"'
                              if state in state_labels else "")
                if row[0] not in available_details:
                    state_attr += ' data-session-unverified="true"'
                session_rows.append(f'<tr{state_attr} data-session="{_escape(row[0])}" '
                                    f'data-session-label="{_escape(session_label)}" data-filter="{filter_value}" '
                                    f'data-native-state="{_escape(native_state)}" '
                                    f'data-detail-index="{row_index}">{"".join(cells)}</tr>')
        if detail_table is not None:
            detail_links = links_of(detail_table)
            for row_index, row in enumerate(detail_table.rows):
                values = dict(zip(detail_table.headers, row, strict=False))
                session_key = values["会话"]
                if session_key in unverified_ids:
                    continue
                link = detail_links.get((row_index, detail_table.headers.index("SQL 来源")), "")
                state = session_table.row_states[row_index] if session_table and row_index < len(session_table.row_states) else ""
                if values["阻塞角色"] not in filters:
                    values["阻塞角色"] = "未参与阻塞" if state == "clear" else "未核验"
                values["会话"] = session_labels.get(session_key, session_key)
                evidence = _session_evidence(values, link, state_labels.get(state, "未采集"),
                                             shared_nodes.get(session_key, {}),
                                             root_fields.get(session_key, {}), root_sections.get(session_key))
                session_details.append(f'<article data-session-detail="{row_index}">'
                                       f'<button class="button button-copy" type="button" '
                                       f'data-copy="{_escape(values["会话"])}">复制会话身份</button>{evidence}</article>')
        visible_headers = [session_table.headers[index] for index in session_columns] if session_table else []
        session_headers = '<th scope="col">会话 ID／阻塞角色</th>' + "".join(
            f'<th scope="col">{_escape("会话状态" if header == "状态" else display_slow_label(header))}</th>'
            for header in visible_headers)
        session_list = (f'<div class="table-wrap"><table id="sessionTable" data-session-search="true"><thead><tr>'
                        f'{session_headers}</tr></thead><tbody>{"".join(session_rows)}</tbody></table></div>'
                        if session_rows else '<p class="empty">本次采样没有可展示的会话。</p>')
        session_summary = sections["wb-sessions"].summary if "wb-sessions" in sections else ""

        reserved = {"blocking", "immediate-recovery", "transaction-analysis", "collection-quality", "report-budget",
                    "request-runtime", "observed-wait", "workload-summary", "nonblocked-long-running",
                    "active-waits", "plan-status", "findings", "priority-candidates", "root-related-requests",
                    "blocked-long-running", "blocked-victims", "diagnosis-sql-concurrency", "blocking-evidence",
                    "appendix", "session-sources"}
        reserved.update(section.section_id for section in model.sections
                        if section.section_id.startswith(("current-request-", "sql-resource-", "diagnosis-", "wb-")))
        appendix = "".join(render_section(section.section_id, collapsed=True)
                           for section in model.sections if section.section_id not in reserved)

        def nav_count(value: object) -> str:
            return (f'<span class="nav-count">{_escape(value)}</span>'
                    if type(value) is int and value > 0 else "")

        toc_items = [("page-overview", "◈", "诊断总览", ""),
                     ("page-sessions", "▤", "活跃会话", nav_count(len(session_rows))),
                     ("page-blocking", "⊣", "阻塞分析", nav_count(metrics[1][1])),
                     ("page-sql", "⌁", "当前 SQL 性能", nav_count(metrics[0][1])),
                     ("page-plans", "⌘", "执行计划", ""),
                     ("page-resources", "▥", "资源与引擎诊断", "")]
        active_tab = ' class="active" aria-current="page"'
        toc = "".join(
            (('<div class="nav-heading">根因分析</div>' if anchor == "page-resources" else "")
             + f'<a href="#{anchor}" data-tab="{anchor}"{active_tab if index == 0 else ""}>'
             f'<span class="nav-icon" aria-hidden="true">{icon}</span><span>{_escape(label)}</span>{count}</a>')
            for index, (anchor, icon, label, count) in enumerate(toc_items))
        endpoint = meta_value("Endpoint", "连接地址", default="")
        engine_name = database_label
        chips = [("engine", f"{engine_name} {display_slow_label(version_text)}" if version_known
                  else engine_name),
                 ("", f"{meta_value('Instance', '实例')} / {meta_value('Database ID', '数据库 ID')}")]
        if "Toolkit" in metadata:
            chips.append(("", f"Toolkit {metadata['Toolkit']}"))
        if endpoint:
            chips.append(("endpoint", endpoint))
        instance_chips = "".join(f'<span class="instance-chip {kind}"'
                                 + (' title="数据库引擎与版本"' if kind == "engine" and version_known else "")
                                 + f'>{_escape(text)}</span>'
                                 for kind, text in chips)
        copied_edges = [f"{session_labels.get(parent, parent)} → {session_labels.get(sid, sid)}"
                        for sid, row in shared_nodes.items()
                        for parent in (row["主阻塞者"], *row["其他阻塞者"].split("、"))
                        if parent and parent not in unverified_ids and sid not in unverified_ids]
        if not shared_table and blocking_table:
            chain_rows = [dict(zip(blocking_table.headers, row, strict=True)) for row in blocking_table.rows]
            copied_edges = [f"{row['Direct Blocker']} → {row['Session']}" for row in chain_rows
                            if row.get("Direct Blocker") not in (None, "", "—")
                            and row["Session"].replace("└─", "").strip() not in unverified_ids
                            and row["Direct Blocker"] not in unverified_ids]
        chain_limits = shared_tree.summary if shared_tree else ""
        def limited_summary(summary: str) -> str:
            text = _escape(summary)
            if self._companion_json and "其余记录见同名 JSON。" in text:
                href = "./" + quote(self._companion_json, safe="")
                return text.replace("其余记录见同名 JSON。", f'<a href="{href}">查看其余记录（JSON）</a>')
            return text

        values = {
            "WORKBENCH_NAME": _escape(display_slow_label("INCIDENT WORKBENCH")),
            "SQL_SEARCH_PLACEHOLDER": "搜索会话 ID、来源或 SQL",
            "SESSION_SEARCH_PLACEHOLDER": _escape(display_slow_label("Search Session / User / Host / Program")),
            "PAGE_TITLE": _escape(model.title), "TITLE": _escape(model.title),
            "STATUS": _escape(" · ".join(status_labels)),
            "STATUS_CLASS": status_class,
            "STATUS_NOTE": '<p class="note">判断范围：当前采样。</p>' if clear_snapshot else "",
            "COMPLETENESS": _escape(display_slow_value("采集完整性", incident.data_completeness)),
            "CAPTURE_TIME": _escape(display_slow_label(meta_value("Capture Finished", "采集结束", default="未知"))),
            "KPIS": kpi_html, "CAPACITY_DETAILS": capacity_details,
            "DIAGNOSIS_CLASS": diagnosis_class, "DIAGNOSIS": diagnosis_html,
            "TOP_IMPACT": top_html, "OVERVIEW_RESOURCES": overview_resources, "REPORT_INFO": report_info,
            "SQL_CONCURRENCY": render_section("diagnosis-sql-concurrency"),
            "SQL_SUMMARY": limited_summary(sql_summary), "SQL_LIST": sql_list, "CURRENT_REQUESTS": current_requests,
            "BLOCKER_BANNER": banner,
            "BLOCKING_CHAIN": chain_body,
            "RECOVERY": render_section("immediate-recovery"),
            "RECOVERY_NOTE": ('<p class="note">执行前复核会话身份、事务归属及回滚风险。</p>'
                              if incident.recovery_actions else ""),
            "BLOCKING_RELATIONS": relations,
            "BLOCKING_LOCKS": render_section("wb-lock-board"),
            "ROOT_DETAILS": root_details,
            "TRANSACTIONS": render_section("transaction-analysis"),
            "PLANS": plan_html, "RESOURCE_JUDGEMENT": resource_judgement + render_section("wb-sync-rep"),
            "RESOURCE_CARDS": resource_cards,
            "ENGINE_SIGNALS": (f'<section class="card card-pad"><h2 class="section-title">引擎信号</h2>'
                               f'<div class="signal-grid">{signal_html}</div></section>' if signals and signals.fields else ""),
            "SESSION_SUMMARY": limited_summary(session_summary), "SESSION_LIST": session_list,
            "SESSION_STATES": "".join(f'<option value="{_escape(state)}">{_escape(state)}</option>'
                                      for state in sorted(native_states)),
            "SESSION_DETAILS": "".join(session_details),
            "QUALITY": render_section("collection-quality"), "APPENDIX": appendix,
            "SUMMARY_COPY": _escape("\n".join([
                *summary_lines,
                "根会话：" + ("、".join(session_labels.get(sid, sid) for sid in root_ids)
                          if root_ids else "未观测或未核验"), *root_copy,
                "阻塞关系（阻塞者 → 等待者）：" + ("；".join(copied_edges) if copied_edges else "未取得"),
                f"诊断结论：{conclusion}",
                "限制：" + " ".join(dict.fromkeys(filter(None, (
                    cause, primary_fields.get("待确认项") or primary_fields.get("不确定因素"), chain_limits)))),
            ])),
            "INSTANCE_CHIPS": instance_chips, "TOC": toc,
            "COPY_FUNCTIONS": self._template("copy_functions.html"),
        }
        page = self._template("slow_report.html")
        page = re.sub(r"\{\{([A-Z_]+)\}\}", lambda match: values.get(match.group(1), match.group(0)), page)
        return _pool_copy_text(page) + "\n"


_STATES = {"待开发", "未采集", "不支持"}
_PLACEHOLDERS = {"", "—", "-", "N/A", "n/a", "未知", "未采集", "不支持", "待开发", "UNKNOWN", "UNAVAILABLE"}


_DIAGNOSTIC_MARKERS = (
    "IDENTITY_CONFLICT", "ROOT_CANDIDATE", "PARTIAL", "AMBIGUOUS", "PERMISSION",
    "TRUNCATED", "权限不足", "截断", "事务归属未核验", "功能受限", "根阻塞候选",
)


_ABSENT_VERSIONS = {
    "", "UNKNOWN", "UNAVAILABLE", "FAILED", "NOT_COLLECTED", "COLLECTION_FAILED", "N/A", "NA", "NONE", "NULL",
}
_ABSENT_VERSION_TEXT = {"未知", "不可用", "未采集", "采集失败", "版本未知", "不适用", "—", "-", "N/A"}


def _known_version(value: object) -> bool:
    text = str(value).strip()
    return text.upper() not in _ABSENT_VERSIONS and text not in _ABSENT_VERSION_TEXT


def _sql_is_long(content: str) -> bool:
    return content.count("\n") >= 8 or len(content) > 480


def _drawer_sql(content: str, *, linked: bool) -> str:
    if _sql_is_long(content):
        return _sql_pre(content)
    if linked:
        return f'<div class="sql-box">{_escape(content)}</div>'
    return f'<pre class="sql-box"><code>{_escape(content)}</code></pre>'


def _session_evidence(values: dict[str, str], link: str, state: str,
                      blocking: dict[str, str], root: dict[str, str], root_section: ReportSection | None) -> str:
    presentation = {**values, "会话状态": values["状态"],
                    "阻塞状态": state,
                    "主阻塞者": blocking.get("主阻塞者", ""),
                    "其他阻塞者": blocking.get("其他阻塞者", ""),
                    "直接等待会话": "、".join(filter(None, blocking.get("子节点", "").split(","))),
                    "已观察影响会话数": blocking.get("总影响", root.get("影响会话数", "")),
                    "直接阻塞数": blocking.get("直接阻塞", root.get("直接影响", ""))}
    groups = (
        ("会话身份与来源", ("会话", "Oracle INST_ID", "Oracle SID", "SERIAL#", "MySQL PROCESSLIST_ID", "THREAD_ID",
                     "PostgreSQL PID", "datid", "后端起点", "登录时间",
                     "数据库", "用户", "客户端主机", "客户端 IP", "客户端源端口", "程序",
                      "数据库观测对端", "操作系统用户", "客户端 OS 进程", "应用模块", "应用动作")),
        ("状态", ("会话状态", "请求状态", "阻塞角色", "阻塞状态", "运行时间", "等待事件", "等待时长")),
        ("事务信息", ("事务", "事务起点")),
        ("阻塞关系", ("阻塞者", "主阻塞者", "其他阻塞者", "直接等待会话", "直接阻塞数", "已观察影响会话数", "等待资源")),
    )
    parts = [f'<section><h4>{title}</h4>{_detail_grid((key, presentation[key]) for key in keys if key in presentation)}</section>'
             for title, keys in groups]
    source = values["SQL 来源"]
    text = values["SQL 文本"]
    history_source = values.get("上一条 SQL 来源", "")
    history_text = values.get("上一条 SQL", "")
    sql = []
    if source != "当前 SQL":
        sql.append('<p class="note">当前 SQL：未取得可展示证据</p>')
    if history_source in ("上一条 SQL", "最近批处理 SQL（上下文参考）") and history_text in ("", "未采集"):
        history_source = history_text = ""
    for caption, content, target, copy in ((source, text, link, values.get("SQL 复制文本", "")),
                                           (history_source, history_text, "", values.get("上一条 SQL 复制文本", ""))):
        if not caption and not content:
            continue
        label = _escape(caption)
        if not _evidence_value(content) or content in _STATES:
            sql.append(f'<p class="note">{label}：{_escape(content if _evidence_value(content) else "未采集")}</p>')
            continue
        jump = f'<a href="{_escape(target)}">查看请求详情</a>' if target else ""
        copy_attr = (f'data-copy-ref="{_escape(target)}"' if target and caption == "当前 SQL" else
                     f'data-copy="{_escape(copy)}"')
        copy_button = (f'<button class="button button-copy" type="button" {copy_attr}>复制采样 SQL</button>'
                       if copy and _evidence_value(copy) else "")
        sql.append(f'<div class="source-title">{label} {jump}{copy_button}'
                   f'</div>{_drawer_sql(content, linked=bool(target))}')
    history_available = (history_text and _evidence_value(history_text) or
                         source != "当前 SQL" and _evidence_value(text))
    if history_available:
        batch_source = root.get("最近批处理来源") if any(
            caption == "最近批处理 SQL（上下文参考）" and _evidence_value(content)
            for caption, content in ((source, text), (history_source, history_text))
        ) else None
        history_note = batch_source or "历史 SQL 的事务归属未证实，不能据此认定其取得了当前锁。"
        sql.append(f'<p class="note">{_escape(history_note)}</p>')
    if root_section and not any(_evidence_value(value) and value not in _STATES for value in (text, history_text)):
        if root_section.summary_link:
            sql.append(f'<a href="{_escape(root_section.summary_link)}">查看当前执行 SQL</a>')
        elif root.get("当前 SQL"):
            sql.append(f'<div class="source-title">当前 SQL 摘要</div>{_drawer_sql(root["当前 SQL"], linked=False)}')
        for block in root_section.code_blocks:
            copy = block.copy_content or block.content
            sql.append(f'<div class="source-title">{_escape(block.title)} '
                       f'<button class="button button-copy" type="button" data-copy="{_escape(copy)}">复制采样 SQL</button>'
                       f'</div>{_drawer_sql(block.content, linked=False)}')
    parts.append(f'<section><h4>SQL 信息</h4>{"".join(sql)}</section>')
    text_evidence = values.get("当前 SQL 采样证据") or ""
    read_only_checks = root.get("只读核查", "")
    checks = f'<p class="note">只读核查：{_escape(read_only_checks)}</p>' if _evidence_value(read_only_checks) else ""
    note = f'<p class="note">{_escape(_compact_sql_integrity(text_evidence))}</p>' if text_evidence else ""
    parts.append(f'<section><h4>证据与限制</h4>{note}{checks}'
                 '<a href="#collection-quality">查看采集限制</a></section>')
    return "".join(parts)


def _workbench_cell(header: str, value: str) -> str:
    numeric = (header in {"运行时间", "执行时间", "等待时长", "CPU", "逻辑读", "物理读", "写入", "事务年龄"}
               or header.startswith(("累计", "会话累计")) or header == "会话 PGA")
    css = ' class="numeric"' if numeric else ' class="mono"' if header == "SQL 摘要" else ""
    text = (f'<span class="muted-value">{_escape(value)}</span>' if value in _PLACEHOLDERS
            else _escape(value))
    return f"<td{css}>{text}</td>"


def _session_columns(table: ReportTable) -> tuple[int, ...]:
    preferred = ("状态", "数据库", "用户", "SQL 摘要", "阻塞者", "等待事件", "等待时长", "事务状态",
                 "请求状态", "运行时间", "客户端", "程序")
    headers = table.headers[1:-1]
    ordered = (*preferred, *(header for header in headers if header not in preferred))
    indexes = (table.headers.index(header) for header in ordered if header in headers)
    return tuple(index for index in indexes if any(_evidence_value(row[index]) for row in table.rows))


def _sql_pre(content: str) -> str:
    if not _sql_is_long(content):
        return f'<div class="sql-box">{_escape(content)}</div>'
    return (f'<div class="sql-fold"><pre class="sql-box sql-preview"><code>{_escape(content)}</code></pre>'
            f'<button class="button" type="button" data-sql-expand aria-expanded="false">展开完整 SQL</button></div>')


def _board_native_resources(section: ReportSection | None) -> set[str]:
    if section is None or not section.tables:
        return set()
    table = section.tables[0]
    try:
        index = table.headers.index("锁信息")
    except ValueError:
        return set()
    return {row[index] for row in table.rows if index < len(row) and row[index]}


def _resource_not_on_board(value: str, native: set[str]) -> str:
    pieces = [part.strip() for part in re.split(r"[、；]", value) if part.strip()]
    remaining = [part for part in pieces if part not in native]
    if not pieces or not remaining:
        return ""
    return value if len(remaining) == len(pieces) else "、".join(remaining)


def _evidence_value(value: object) -> bool:
    """Hide a value only when it is a placeholder, not when it explains a real result."""
    text = str(value).strip()
    if any(marker in text for marker in _DIAGNOSTIC_MARKERS):
        return True
    return text not in _PLACEHOLDERS


def _state_value(value: str) -> str:
    text = str(redact(value))
    if text in {"待开发", "不支持"}:
        return f'<span class="tag tag-gray">{escape(text)}</span>'
    if text == "未采集":
        return '<span class="tag tag-amber">未采集</span>'
    return _escape(value)


def _pool_copy_text(page: str) -> str:
    pattern = re.compile(r'data-copy="([^"]{40,})"')
    counts = Counter(pattern.findall(page))
    repeated = {value: str(index) for index, value in enumerate(
        (value for value, count in counts.items() if count > 1), 1)}
    if not repeated:
        return page
    pool = ''.join(f'<span data-copy-key="{key}" data-copy-value="{value}"></span>'
                   for value, key in repeated.items())
    page = pattern.sub(lambda match: f'data-copy-key="{repeated[match[1]]}"'
                       if match[1] in repeated else match[0], page)
    return page.replace("<script>", f'<div id="copyTextPool" hidden>{pool}</div><script>', 1)


def _shared_blocking_tree(section: ReportSection, session_labels: dict[str, str],
                          available_details: set[str] | None = None) -> str:
    """Emit one node or cross-reference per visit without retaining subtree strings."""
    if not section.tables or not section.tables[0].rows:
        return '<p class="empty">本次采样未观测到阻塞关系。</p>'
    table = section.tables[0]
    rows = {row[0]: dict(zip(table.headers, row, strict=True)) for row in table.rows}
    unverified = {row[0] for row, state in zip(table.rows, table.row_states, strict=False)
                  if state == "unverified"}
    roots = [sid for sid, row in rows.items() if row["角色"].startswith("根阻塞")]
    root_set = set(roots)
    visible = int(dict(section.fields).get("可见子节点", "3"))
    seen: set[str] = set()
    fragments: list[str] = []
    detached = False
    edge_count = 0
    for start in (*roots, *rows):
        if start in seen:
            continue
        if start not in root_set and not detached:
            fragments.append('<p class="note">未定位到根会话的已观测关系</p>')
            detached = True
        # Stack entries are either (node, parent) or literal open/close tags.
        pending: list[tuple[str, str] | str] = [(start, "")]
        while pending:
            item = pending.pop()
            if isinstance(item, str):
                fragments.append(item)
                continue
            sid, parent = item
            safe_id = _escape(sid)
            row = rows.get(sid)
            verified = row is not None and sid not in unverified
            label = _escape(session_labels.get(sid, sid)) if verified else safe_id
            edge = ""
            if parent:
                edge = f' data-blocking-parent="{_escape(parent)}" data-blocking-child="{safe_id}"'
                edge_count += 1
            if sid in seen:
                fragments.append(f'<div class="chain-cross-reference"{edge}><a href="#shared-node-{safe_id}">'
                                 f'会话 {label}</a> · 交叉引用</div>')
                continue
            seen.add(sid)
            attrs = f'id="shared-node-{safe_id}"{edge}'
            heading = f'<span class="session-identifier">会话 {label}</span> '
            if row is None:
                fragments.append(f'<div class="chain-node" {attrs}>{heading}身份待核验</div>')
                continue
            children = list(dict.fromkeys(filter(None, row["子节点"].split(","))))
            stats = [f"{name} {row[key]}" for name, key in
                     (("直接", "直接阻塞"), ("间接", "间接影响"), ("总影响", "总影响"))
                     if row[key] != "—" and children]
            role_tag = "tag-red" if row["角色"] == "根阻塞" else "tag-amber"
            heading += (f'<span class="tag {role_tag}">{_escape(row["角色"])}</span> '
                        f'{_escape(" · ".join(stats))} ')
            if verified:
                if available_details is not None and sid in available_details:
                    heading += (f'<button class="button" type="button" data-open-session="{safe_id}" '
                                f'aria-haspopup="dialog" aria-label="查看会话 {label} 详情">详情</button>')
                heading += f'<button class="button button-copy" type="button" data-copy="{label}">复制会话</button>'
            else:
                heading += '身份待核验'
            impact = (f' data-impact-direct="{_escape(row["直接阻塞"])}"'
                      f' data-impact-indirect="{_escape(row["间接影响"])}"'
                      f' data-impact-total="{_escape(row["总影响"])}"')
            if not children:
                fragments.append(f'<div class="chain-node tree-leaf" {attrs}{impact}>{heading}</div>')
                continue
            opened = " open" if sid in root_set else ""
            fragments.append(f'<details{opened} class="chain-node" {attrs} data-expandable{impact}>'
                             f'<summary>{heading}</summary>')
            pending.append("</details>")
            if len(children) > visible:
                pending.append("</details>")
                pending.extend((child, sid) for child in reversed(children[visible:]))
                pending.append(f'<details data-expandable><summary>另有 {len(children) - visible} 个关系</summary>')
            pending.extend((child, sid) for child in reversed(children[:visible]))
    note = f'<p class="note">{_escape(section.summary)}</p>' if section.summary else ""
    edge_list = (f'<details id="blockingEdgeList"><summary>已观测阻塞关系（{edge_count} 条）</summary>'
                 '<ol aria-label="阻塞者指向等待者"></ol></details>' if edge_count else "")
    return f'{note}{edge_list}<div id="shared-blocking-tree">{"".join(fragments)}</div>'


def _postgresql_blocking_tree(section: ReportSection) -> str:
    header = _detail_grid(section.fields)
    if not section.tables:
        return header + '<p class="empty">本次没有可展示的阻塞节点。</p>'
    table = section.tables[0]
    rows = {row[0]: dict(zip(table.headers, row, strict=True)) for row in table.rows}
    if not rows:
        return header
    visited: set[str] = set()

    def node(pid: str, *, root: bool = False) -> str:
        safe_pid = _escape(pid)
        if pid in visited:
            return f'<div><a href="#pg-blocker-{safe_pid}">PID {safe_pid}（同一节点的另一条关系）</a></div>'
        if pid not in rows:
            return f'<div>PID {safe_pid}（详见原生边附录）</div>'
        visited.add(pid)
        row = rows[pid]
        summary = " · ".join((f"PID {pid}", *(row[key] for key in (
            "角色", "用户", "数据库", "数据库观测对端", "程序", "状态", "等待事件") if row[key] not in {"", "—"}),
            *(f"{key} {row[key]}" for key in ("锁等待时长", "事务年龄", "影响会话数") if row[key])))
        fields = _detail_grid((key, value) for key, value in row.items()
                              if key in {"客户端主机", "后端起点", "事务起点", "直接阻塞者", "根归属",
                                         "锁资源", "身份"} and value)
        sql = (f'<div class="source-title">{_escape(row["SQL 来源"])}</div>'
               f'<pre class="sql-box"><code>{_escape(row["SQL 文本"])}</code></pre>') if row["SQL 文本"] else ""
        children = [child for child in row["子节点"].split(",") if child]
        nodes = "".join(node(child) for child in children[:3])
        if len(children) > 3:
            nodes += (f'<details><summary>……另有 {len(children) - 3} 个会话</summary>'
                      + "".join(node(child) for child in children[3:]) + '</details>')
        opened = " open" if root else ""
        return (f'<details{opened} id="pg-blocker-{safe_pid}" class="chain-node" data-expandable>'
                f'<summary>{_escape(summary)}</summary><button class="button" type="button" data-open-session="{safe_pid}" '
                f'aria-haspopup="dialog" aria-label="查看会话 {safe_pid} 详情">详情</button>'
                f'{fields}{sql}{nodes}</details>')

    roots = "".join(node(pid, root=True) for pid, row in rows.items() if row["角色"].startswith("根阻塞"))
    orphaned = "".join(node(pid) for pid in rows if pid not in visited)
    return header + (f'<p class="note">{_escape(section.summary)}</p>' if section.summary else "") + roots + (
        f'<details><summary>其余观察到的节点</summary>{orphaned}</details>' if orphaned else "")


def _detail_grid(pairs: Iterable[tuple[str, str]], *, cell_class: str = "detail-cell",
                 grid_class: str = "detail-grid") -> str:
    cells = "".join(f'<div class="{cell_class}"><span class="detail-label">{_escape(display_slow_label(label))}</span>'
                    f'<strong>{_state_value(value)}</strong></div>'
                    for label, value in pairs if _evidence_value(value))
    return f'<div class="{grid_class}">{cells}</div>' if cells else ""


def _label(value: str) -> str:
    return display_label(value)


def _local_snapshot(value: str) -> str:
    from datetime import datetime

    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            return parsed.isoformat(sep=" ", timespec="seconds")
        return parsed.astimezone().isoformat(sep=" ", timespec="seconds")
    except ValueError:
        return value
