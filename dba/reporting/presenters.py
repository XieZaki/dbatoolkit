"""Bounded, human-oriented diagnostic report model and evidence presenters."""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import datetime, timezone
from math import isfinite
from typing import Any, Callable

from dba.active_sql_report import active_sql_sections
from dba.blocking import (
    blocking_view,
    shared_impact,
    sqlserver_blocking_requests,
    sqlserver_request_key,
    verified_blocking_parents,
)
from dba.core import DatabaseType, DiagnosticReport, Finding, Severity
from dba.incident import IncidentSummary
from dba.inventory import ValidationError
from dba.logging import redact
from dba.memory_grant_report import memory_grant_sections
from dba.mysql_disk_growth_reporter import mysql_disk_sections
from dba.mysql_slow import mysql_innodb_waits
from dba.oracle_disk_growth_reporter import oracle_disk_sections
from dba.postgresql_blocking import IdentityStatus, backend_identity, verified_lock_wait
from dba.postgresql_disk_growth_reporter import postgresql_disk_sections
from dba.reporting.disk_quality import disk_collection_section
from dba.reporting.disk_reclaim import disk_reclaim_sections
from dba.reporting.disk_sections import disk_configuration_section, disk_report_sections
from dba.reporting.formatting import format_time
from dba.reporting.model import (
    DEFAULT_HUMAN_REPORT_POLICY,
    HumanReportPolicy,
    ReportCodeBlock,
    ReportModel,
    ReportSection,
    ReportTable,
)
from dba.reporting.normalizers import (
    blocking_counts_summary,
    diagnostic_configuration_label,
    diagnostic_configuration_value,
    display_finding,
    display_label,
    display_message,
    display_quality_impact,
    display_report_summary,
    display_report_value,
    display_request_status,
    display_slow_collector,
    display_slow_label,
    display_slow_value,
    display_slow_wait,
    execution_status,
    execution_summary,
    oracle_capacity_fields,
    oracle_lock_resolution_summary,
    oracle_pdb_fields,
    oracle_pdb_summary,
    oracle_session_label,
    postgresql_client_source,
    postgresql_server_version_num,
    postgresql_version_label,
    report_model_label,
    report_model_value,
    sqlserver_transaction_label,
)
from dba.reporting.workbench import (
    shared_root_role,
    sqlserver_root_transaction_label,
    workbench_sections,
)
from dba.security import check_sql
from dba.slow import sqlserver_request_counts
from dba.sql_text_evidence import (
    PLAN_REFERENCE_SKIP_REASON,
    plan_reference_skip_reason,
    sql_text_evidence_label,
)
from dba.sqlserver_disk_growth_reporter import sqlserver_disk_sections
from dba.sqlserver_locks import describe_object, describe_raw, root_lock_fields
from dba.top_sql_report import top_sql_error_fields


def _local_time(value: Any) -> str:
    """Slow records the source timezone limitation once in the sampling notes."""
    return format_time(value).removesuffix(" (时区未知)")


def _request_title(session_id: str | None, request_id: Any, role: str) -> str:
    """Show a verified session and a real request id. Omit a request that was not collected."""
    title = ""
    if session_id not in (None, ""):
        title = f"会话 {session_id}"
        if request_id is not None:
            title += f" / 请求 {request_id}"
    if role:
        title = f"{title} · {role}".strip(" ·") if title else role
    return title


def _human(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return str(report_model_value(value))
    if isinstance(value, datetime):
        return _local_time(value)
    if isinstance(value, dict):
        return "; ".join(f"{_label(str(key))}: {_human(item)}" for key, item in value.items())
    if isinstance(value, (tuple, list, set)):
        return ", ".join(_human(item) for item in value) if value else "—"
    if isinstance(value, str):
        value = report_model_value(value)
    return str(redact(value))


def _label(value: str) -> str:
    return report_model_label(value)


def _duration_ms(value: Any) -> str:
    if type(value) not in (int, float) or value < 0:
        return _human(value)
    seconds = int(value // 1000)
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _duration_seconds(value: Any) -> str:
    return _duration_ms(value * 1000) if type(value) in (int, float) and value >= 0 else _human(value)


def _dict_rows(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, list):
        return [row for row in value if isinstance(row, dict)]
    if isinstance(value, dict):
        return [value]
    return []


def _session_id(row: dict[str, Any]) -> str | None:
    for key in ("session_id", "pid", "processlist_id", "sid"):
        value = row.get(key)
        if value not in (None, ""):
            if key == "sid" and row.get("inst_id") is not None:
                return f"{row['inst_id']}:{value}"
            return str(value)
    return None


def _first(row: dict[str, Any], *keys: str) -> Any:
    return next((row[key] for key in keys if row.get(key) is not None), None)


def _fixed_table(rows: list[dict[str, Any]], columns: tuple[tuple[str, tuple[str, ...], Callable[[Any], str]], ...]
                 , row_states: tuple[str, ...] = ()) -> ReportTable | None:
    if not rows:
        return None
    visible = [(label, keys, formatter) for label, keys, formatter in columns
               if any(_first(row, *keys) not in (None, "") for row in rows)]
    if not visible:
        return None
    return ReportTable(tuple(label for label, _, _ in visible), tuple(
        tuple(formatter(_first(row, *keys)) for _, keys, formatter in visible) for row in rows),
        row_states=row_states)


def _table(rows: list[dict[str, Any]], columns: tuple[tuple[str, tuple[str, ...]], ...]
           , row_states: tuple[str, ...] = ()) -> ReportTable | None:
    return _fixed_table(rows, tuple((label, keys, _human) for label, keys in columns), row_states)


def _omitted(total: int, displayed: int, noun: str) -> str:
    omitted = max(0, total - displayed)
    if not omitted:
        return f"共 {total} 条。"
    text = f"共{total}条，显示{displayed}条，省略{omitted}条。"
    if omitted:
        text += " 其余记录见同名 JSON。"
    return text


def _top_sql_section(value: Any) -> ReportSection | None:
    """Present the standalone cumulative Top SQL snapshot."""
    payload = _top_sql_payload(value)
    if payload is None:
        return None
    raw_items: list[Any] = payload.get("items", [])
    if not isinstance(raw_items, list):
        raw_items = []
    metadata = ("collection_status", "completeness", "data_visibility",
                "database_engine", "database_version", "profile_id", "collection_timestamp",
                "ranking_metric", "ranking_direction", "metric_name", "metric_unit",
                "metric_semantics", "metric_scope", "collection_scope", "evidence_source", "limitations",
                "source_metadata", "returned_records")
    fields_list: list[tuple[str, str]] = []
    for key in metadata:
        if key == "returned_records":
            fields_list.append((_label(key), str(len(raw_items))))
        elif payload.get(key) is not None:
            field_value = payload.get(key)
            if key == "database_engine" and isinstance(field_value, str):
                field_value = {"mysql": "MySQL", "postgresql": "PostgreSQL",
                               "sqlserver": "SQL Server", "oracle": "Oracle"}.get(
                                   field_value.lower(), field_value)
            elif key == "database_version" and payload.get("database_engine") == "postgresql":
                field_value = postgresql_version_label(field_value)
            fields_list.append((_label(key), _human(field_value)[:256]))
    fields = (*fields_list, *top_sql_error_fields(payload))
    rows: list[tuple[str, ...]] = []
    for item in raw_items[:10]:
        if not isinstance(item, dict) or item.get("rank") is None:
            continue
        identity = item.get("sql_identity")
        database_name = item.get("database_name")
        identity_fields = identity.get("fields", {}) if isinstance(identity, dict) else {}
        if not isinstance(database_name, str) or not database_name.strip():
            # MySQL's schema_name is its collected database name; numeric DBIDs
            # and other native statement identifiers are never name fallbacks.
            schema_name = (identity_fields.get("schema_name")
                           if isinstance(identity_fields, dict)
                           and isinstance(identity, dict)
                           and identity.get("database_engine") == "mysql" else None)
            database_name = (
                schema_name if isinstance(schema_name, str) and schema_name.strip()
                else "名称未采集"
            )
        rows.append((str(item["rank"]), database_name[:180], _human(item.get("metric_value"))))
    headers = ("Rank", "Database Name", "Metric value")
    table = ReportTable(headers, tuple(rows)) if rows else None
    if payload.get("collection_status") == "COLLECTED" and not raw_items:
        summary = "已完成采集，但没有匹配记录；不生成虚假排名。"
    elif not rows:
        summary = "当前没有可用的已排名 Top SQL 记录；状态和限制见契约字段。"
    else:
        summary = _omitted(len(raw_items), len(rows), "Top SQL rows")
    return ReportSection("top-sql", "Top SQL", summary=summary, fields=fields,
                         tables=(table,) if table else ())


def _top_sql_payload(value: Any) -> dict[str, Any] | None:
    if hasattr(value, "to_dict"):
        value = value.to_dict()
    return value if isinstance(value, dict) else None


def render_report_section_text(section: ReportSection) -> str:
    """Render one already-bounded ReportModel section for the CLI console."""
    lines = [display_label(section.title)]
    if section.summary:
        lines.append(display_report_summary(section.summary))
    lines.extend(f"{display_label(label)}: {display_report_value(label, value)}"
                 for label, value in section.fields)
    for table in section.tables:
        lines.append(" | ".join(display_label(header) for header in table.headers))
        for row in table.rows:
            lines.append(" | ".join(
                display_quality_impact(value)
                if section.section_id == "collection-quality"
                and index < len(table.headers) and table.headers[index] == "Impact" else
                display_report_value(table.headers[index], value)
                if index < len(table.headers) else value
                for index, value in enumerate(row)))
    for block in section.code_blocks:
        lines.extend((display_label(block.title), block.content))
    return "\n".join(lines)


def _sql_block(row: dict[str, Any], policy: HumanReportPolicy, label: str = "SQL", *,
               copy_sample: bool = False) -> ReportCodeBlock | None:
    sql = (row.get("statement_sql_text") if "statement_sql_text" in row else
           _first(row, "sql_text", "query", "sql_fulltext", "current_sql", "previous_sql"))
    if not isinstance(sql, str) or not sql:
        return None
    clipped = sql[:policy.max_sql_chars]
    truncated_key = ("statement_sql_text_truncated" if "statement_sql_text" in row else
                     "sql_text_truncated")
    is_truncated = clipped != sql or bool(_first(row, truncated_key, "query_truncated"))
    title = f"会话 {_session_id(row) or '未知'} {label}"
    if is_truncated:
        title += "（已截断）"
        clipped += "\n[SQL 文本因人工报告长度上限而省略。]" if len(sql) > policy.max_sql_chars else ""
    return ReportCodeBlock(title, str(redact(clipped)), "sql", True,
                           copy_content=str(redact(sql)) if copy_sample else None)


def disk_transaction_sql_blocks(report: DiagnosticReport, policy: HumanReportPolicy = DEFAULT_HUMAN_REPORT_POLICY
                                ) -> tuple[ReportCodeBlock, ...]:
    rows = getattr(report, "details")["other"]["transactions"]
    blocks = []
    for row in rows[:policy.max_transactions]:
        if report.instance.db_type == DatabaseType.SQLSERVER:
            context = row.get("current_request") or {}
            for label, sql, clipped in (
                ("当前采样语句", context.get("statement_sql_text"), context.get("statement_sql_text_truncated")),
                ("最近连接批处理", (row.get("recent_batch") or {}).get("last_sql"),
                 (row.get("recent_batch") or {}).get("last_sql_truncated")),
            ):
                if block := _sql_block({"session_id": row.get("session_id"), "sql_text": sql,
                                        "sql_text_truncated": clipped}, policy, label, copy_sample=True):
                    blocks.append(block)
        elif report.instance.db_type == DatabaseType.POSTGRESQL:
            label = "当前采样 SQL" if row.get("state") == "active" else "最近采样 SQL"
            if block := _sql_block(row, policy, label, copy_sample=True):
                blocks.append(block)
        elif report.instance.db_type == DatabaseType.ORACLE and row.get("sql_text"):
            label = f"采样 SQL · SERIAL# {row['serial_number']}"
            if block := _sql_block(row, policy, label, copy_sample=True):
                blocks.append(block)
        elif block := _sql_block({
            "sql_text": row.get("trx_query"), "query_truncated": row.get("query_truncated"),
            "processlist_id": row.get("trx_mysql_thread_id"),
        }, policy, f"事务 {row.get('trx_id', '未知')} SQL", copy_sample=True):
            blocks.append(block)
    return tuple(blocks)


_SQLSERVER_STATEMENT_TEXT_UNAVAILABLE_LABELS = {
    "Current statement offsets are unavailable or invalid": "当前语句偏移不可用或无效，无法确认正在执行的语句",
    "Current statement contains no text at the sampled offsets": "采样偏移位置没有可用 SQL 文本",
    "SQL text unavailable from sys.dm_exec_sql_text": "采集器未从 sys.dm_exec_sql_text 取得 SQL 文本",
}


def _current_request_sections(
    report: DiagnosticReport, details: dict[str, Any], requests: list[dict[str, Any]],
    sessions: list[dict[str, Any]], policy: HumanReportPolicy,
) -> list[ReportSection]:
    """Present each active request with its exact session source and request evidence."""
    database_type = report.instance.db_type.value
    session_rows: dict[str, list[dict[str, Any]]] = {}
    for row in sessions:
        sid = _session_id(row)
        if sid is not None:
            session_rows.setdefault(sid, []).append(row)
    ambiguous = {sid for sid, rows in session_rows.items() if len(rows) != 1}
    session_by_id = {sid: rows[0] for sid, rows in session_rows.items() if len(rows) == 1}

    samples = _dict_rows(details.get("samples"))
    names = (("active_sessions", "long_running") if database_type == "postgresql" else
             ("active_requests",))
    matching_samples = [row for row in samples if row.get("collector") in names]
    sample = next((row for row in matching_samples if row.get("success") is True),
                  matching_samples[0] if matching_samples else None)
    if requests:
        summary = f"当前共采集到 {len(requests)} 条活动请求；各项数据依次采集，非同一时刻快照。"
    elif sample is not None and sample.get("success") is False:
        summary = "活动请求采集失败；本次不能据此判断实例没有活动 SQL。"
    elif sample is not None and sample.get("success") is True and not sample.get("truncated"):
        summary = "本次采样没有活动请求。"
    else:
        summary = "没有活动请求行，且采集状态未知；不能据此判断实例没有活动 SQL。"

    visible = requests[:policy.max_related_sessions]
    summary += _omitted(len(requests), len(visible), "active requests")
    sections = [ReportSection("request-runtime", "当前活动 SQL（请求运行信息）", summary=summary)]

    def missing_reason(sid: str | None, label: str) -> str:
        if sid is None:
            return "会话 ID 未采集，无法关联会话来源"
        if sid in ambiguous:
            return "会话快照中的会话 ID 不唯一，未关联身份"
        if sid not in session_by_id:
            return "没有找到相同会话 ID 的会话采样"
        return f"{label} 在会话采样中为空或不可见"

    def field(
        request: dict[str, Any], session: dict[str, Any], sid: str | None,
        label: str, keys: tuple[str, ...], *, required: bool = False,
        reason: str | None = None, request_only: bool = False,
    ) -> tuple[str, str] | None:
        value = _first(request, *keys)
        if value in (None, "") and sid not in ambiguous and not request_only:
            value = _first(session, *keys)
        if value in (None, ""):
            if not required:
                return None
            return label, f"未采集（原因：{reason or missing_reason(sid, label)}）"
        return label, _human(value)

    source_fields: dict[str, tuple[tuple[str, tuple[str, ...]], ...]] = {
        "sqlserver": (
            ("登录账号", ("login_name",)), ("原始登录账号", ("original_login_name",)),
            ("Windows 用户", ("nt_user_name",)), ("客户端主机", ("host_name",)),
            ("客户端 IP", ("client_net_address",)), ("应用程序", ("program_name",)),
            ("客户端接口", ("client_interface_name",)), ("客户端进程 ID", ("host_process_id",)),
        ),
        "mysql": (("登录账号", ("user_name", "processlist_user")),
                  ("客户端主机", ("host_raw", "processlist_host", "host_name")),
                  ("客户端 IP", ("host_ip",)),
                  ("应用程序", ("application_name", "program_name"))),
        "postgresql": (("登录账号", ("usename", "user_name")), ("应用程序", ("application_name",))),
        "oracle": (("登录账号", ("username", "user_name")), ("操作系统用户", ("osuser",)),
                   ("客户端主机", ("machine",)), ("应用模块", ("module",)),
                   ("应用动作", ("action",)), ("客户端 OS 进程", ("client_process",)),
                   ("客户端程序", ("program",)), ("客户端标识", ("client_identifier",)),
                   ("会话序列号", ("serial_number", "serial_num", "serial#"))),
    }
    for index, request in enumerate(visible, start=1):
        sid = _session_id(request)
        session = session_by_id.get(sid or "", {})
        request_identity = request.get("request_session_identity")
        if database_type == "postgresql" or request_identity not in (None, "MATCHED"):
            session = {}
        fields: list[tuple[str, str]] = []
        detail_fields: list[tuple[str, str]] = []
        if database_type == "mysql" and request_identity not in (None, "MATCHED"):
            detail_fields.append(("原生请求归属（待核验）", str(request_identity)))
        db = field(request, session, sid, "数据库", ("database_name", "datname", "processlist_db"),
                   required=True,
                   reason="请求所属数据库名称不可见",
                   request_only=database_type == "sqlserver")
        if db is not None:
            fields.append(db)
        fields.append(("会话 ID", sid or "未采集（原因：当前请求没有会话标识）"))
        request_id = _first(request, "request_id", "request")
        if request_id is not None:
            fields.append(("请求 ID", _human(request_id)))
        status = _first(request, "status", "session_status", "state", "state_name")
        if status in (None, ""):
            status_display = "未采集（原因：当前请求没有返回状态）"
        else:
            status_display = str(status) if database_type == "sqlserver" else display_slow_label(_human(status))
        fields.append(("执行状态", status_display))
        started = (_first(request, "start_time", "query_start", "sql_exec_start") or
                   (_first(session, "start_time", "query_start", "sql_exec_start")
                    if sid not in ambiguous else None))
        if started is not None:
            detail_fields.append(("请求开始时间", _local_time(started)))
        elapsed_ms = _first(request, "elapsed_ms", "duration_ms")
        elapsed_seconds = request.get("duration_seconds")
        if type(elapsed_ms) in (int, float) and elapsed_ms >= 0:
            fields.append(("已执行时间", f"{_duration_ms(elapsed_ms)}（{_human(elapsed_ms)} 毫秒）"))
        elif isinstance(elapsed_seconds, (int, float)) and not isinstance(elapsed_seconds, bool) \
                and elapsed_seconds >= 0:
            scope = ""
            timing_label = "已执行时间"
            if database_type == "oracle":
                scope = {"SQL_EXEC_START": "", "LAST_CALL_ET_ACTIVE": "活动调用估计，"}.get(
                    str(request.get("duration_source")), "来源未知，")
                timing_label = "活动调用时长" if request.get("duration_source") == "LAST_CALL_ET_ACTIVE" else "执行时间"
            fields.append((timing_label,
                           f"{_duration_seconds(elapsed_seconds)}（{scope}{_human(elapsed_seconds)} 秒）"))
        else:
            fields.append(("已执行时间", "未采集（原因：当前请求没有返回耗时）"))

        if database_type == "oracle" and (
            sid in {str(item) for item in details.get("oracle_unbound_blocker_keys") or []}
            or any(request.get(key) is None or request[key] != session.get(key)
                   for key in ("serial_number", "logon_time"))
        ):
            session = {}
        for label, keys in source_fields.get(database_type, ()):
            primary = label == "登录账号"
            identity_status = request.get("request_session_identity")
            reason = f"请求与会话身份未核验（{identity_status}）" if identity_status not in (None, "MATCHED") else None
            item = field(request, session, sid, label, keys, required=primary, reason=reason)
            if item is not None:
                (fields if primary else detail_fields).append(item)
        if database_type == "postgresql":
            ip, port, endpoint, host = postgresql_client_source(request)
            detail_fields.extend((("客户端 IP", ip), ("客户端源端口", port),
                                  ("数据库观测对端", endpoint)))
            if host:
                detail_fields.append(("客户端主机", host))
        elif database_type == "sqlserver":
            detail_fields.append(("客户端源端口", _sqlserver_client_port(request)))
        elif database_type in {"mysql", "oracle"}:
            detail_fields.append(("客户端源端口", _wb_client_port(database_type, request, session)))

        if database_type == "oracle":
            if request.get("sql_id") and request.get("child_number") is not None:
                cumulative = (("CPU", "sql_cumulative_cpu_us", "µs"),
                              ("经过时间", "sql_cumulative_elapsed_us", "µs"),
                              ("Buffer Gets", "sql_cumulative_buffer_gets", "次"),
                              ("Disk Reads", "sql_cumulative_disk_reads", "次"),
                              ("执行次数", "sql_cumulative_executions", "次"))
                for label, key, unit in cumulative:
                    value = _resource_counter(request.get(key))
                    if value is not None:
                        detail_fields.append((f"V$SQL 子游标历次执行累计 · {label}", f"{value:,} {unit}"))
            for label, key in (("SQL_ID", "sql_id"), ("CHILD_NUMBER", "child_number")):
                item = field(request, session, sid, label, (key,))
                if item is not None:
                    fields.append(item)
        has_sqlserver_offsets = (database_type == "sqlserver" and
                                 any(key in request for key in
                                     ("statement_start_offset", "statement_end_offset")))
        sqlserver_statement_missing = (has_sqlserver_offsets and "statement_sql_text" not in request)
        sql_text = (request.get("statement_sql_text") if "statement_sql_text" in request else
                    None if sqlserver_statement_missing else
                    _first(request, "sql_text", "query", "sql_fulltext", "current_sql"))
        if isinstance(sql_text, str) and sql_text:
            sql_truncated = bool(request.get(
                "statement_sql_text_truncated" if "statement_sql_text" in request else
                "sql_text_truncated")) or len(sql_text) > policy.max_sql_chars
            if sql_truncated:
                fields.append(("SQL 文本", "当前语句文本已截断。"))
        elif sql_text == "" and request.get("statement_sql_text_truncated"):
            # A strict UTF-16 budget can leave no complete character to show.
            fields.append(("SQL 文本", "当前语句文本已截断。"))
        else:
            if sqlserver_statement_missing:
                reason = "采集器未返回按当前语句偏移提取的 SQL 文本"
            else:
                reason = "采集器未返回当前语句文本"
            raw_reason = request.get("statement_sql_text_unavailable_reason")
            if database_type == "sqlserver" and isinstance(raw_reason, str):
                reason = _SQLSERVER_STATEMENT_TEXT_UNAVAILABLE_LABELS.get(raw_reason, reason)
            fields.append(("SQL 文本", f"未采集（原因：{reason}）"))
        if evidence_label := sql_text_evidence_label(request):
            fields.append(("SQL 文本完整性", evidence_label))

        sql_row = dict(request)
        if "statement_sql_text" in request:
            sql_row["sql_text"] = request.get("statement_sql_text")
            sql_row["sql_text_truncated"] = request.get("statement_sql_text_truncated")
        elif sqlserver_statement_missing:
            sql_row["statement_sql_text"] = None
        sql_role = "SQL 文本" if database_type == "oracle" else "当前执行语句"
        if database_type == "mysql" and request_identity not in (None, "MATCHED"):
            sql_role = "原生请求 SQL（待核验，未归属已核验会话）"
        elif database_type == "mysql" and session.get("command_name") == "Sleep":
            sql_role = "历史 SQL（不是当前执行语句）"
        elif database_type == "oracle" and sid in {
            str(item) for item in details.get("oracle_unbound_blocker_keys") or []
        }:
            sql_role = "独立请求观察（未用于阻塞身份）"
        displayed_sid = oracle_session_label(sid, request) if database_type == "oracle" and sid else sid
        block = _sql_block(sql_row, policy, sql_role, copy_sample=True)
        if block is not None:
            suffix = "（已截断）" if "已截断" in block.title else ""
            block = replace(block, title=_request_title(displayed_sid, request_id, f"{sql_role}{suffix}"),
                            collapsed=False)
        title = _request_title(displayed_sid, request_id, "")
        if database_type == "oracle" and request.get("sql_id"):
            title += f" / SQL_ID {request['sql_id']}"
        sections.append(ReportSection(
            f"current-request-{index:03d}", title,
            fields=tuple(fields), detail_fields=tuple(detail_fields),
            code_blocks=(block,) if block is not None else (), collapsed=index > 3))
    return sections


def _role_map(roots: list[Any], children: dict[str, list[Any]]) -> dict[str, str]:
    roles: dict[str, str] = {}
    for root in roots:
        root_id = str(root)
        roles[root_id] = "Root Blocker"
        pending = [str(child) for child in children.get(root_id, [])]
        while pending:
            child = pending.pop(0)
            if child in roles:
                continue
            roles[child] = "Blocked"
            pending.extend(str(item) for item in children.get(child, []))
    return roles


def _collector_complete(details: dict[str, Any], collector_name: str) -> bool:
    if collector_name in details.get("required_unavailable", []) or \
            collector_name in details.get("optional_unavailable", []):
        return False
    samples = details.get("samples", [])
    if not isinstance(samples, list):
        return False
    matches = [sample for sample in samples if isinstance(sample, dict) and
               str(sample.get("collector", sample.get("source", ""))) == collector_name]
    return bool(matches) and all(sample.get("success", True) and not sample.get("truncated", False)
                                 for sample in matches)


def _blocking_state(report: DiagnosticReport, details: dict[str, Any]) -> tuple[bool, set[str]]:
    """Return whether a clear state can be asserted and IDs proven in the blocking graph."""
    blocking_collector = "active_requests" if report.instance.db_type.value == "sqlserver" else "blocking"
    complete = (_collector_complete(details, blocking_collector) and
                _collector_complete(details, "active_sessions"))
    graph_value = blocking_view(details)
    if not isinstance(graph_value, dict):
        return False, set()
    roots = graph_value.get("roots")
    children = graph_value.get("children")
    anomalies = graph_value.get("anomalies", [])
    unresolved = graph_value.get("unresolved", [])
    if (not isinstance(roots, list) or not isinstance(children, dict) or anomalies or unresolved or
            details.get("blocking_graph_reliable") is False):
        complete = False
        roots = roots if isinstance(roots, list) else []
        children = children if isinstance(children, dict) else {}
    if "shared_blocking_graph" in details:
        complete = graph_value["completeness"] == "COMPLETE"
    blocked = {str(root) for root in roots}
    for parent, descendants in children.items():
        if isinstance(descendants, list):
            blocked.add(str(parent))
            blocked.update(str(child) for child in descendants)
    return complete, blocked


def _long_running_rows(report: DiagnosticReport, details: dict[str, Any]) -> list[dict[str, Any]]:
    configured = _dict_rows(details.get("long_running"))
    sqlserver = report.instance.db_type.value == "sqlserver"
    if sqlserver:
        configured = [row for row in configured if row.get("request_kind") != "ACTIVE_WAIT"]
    if report.instance.db_type.value in {"mysql", "oracle"}:
        # These analyzers exclude confirmed blocked victims and exact intentional waits.
        return configured
    finding = next((item for item in report.findings if item.title == "LONG_RUNNING_SQL"), None)
    threshold = finding.evidence.get("threshold_seconds") if finding else None
    if not isinstance(threshold, (int, float)) or isinstance(threshold, bool):
        return configured
    requests = _dict_rows(details.get("all_requests", details.get("active_requests")))
    long_rows = []
    for row in requests:
        if sqlserver and row.get("request_kind") == "ACTIVE_WAIT":
            continue
        elapsed = _first(row, "elapsed_ms", "duration_ms")
        duration_seconds = row.get("duration_seconds")
        if elapsed is None and isinstance(duration_seconds, (int, float)) \
                and not isinstance(duration_seconds, bool):
            elapsed = duration_seconds * 1000
        if isinstance(elapsed, (int, float)) and not isinstance(elapsed, bool) \
                and elapsed >= float(threshold) * 1000:
            long_rows.append(row)
    return long_rows or configured


def _execution_order(engine: str, row: dict[str, Any]) -> float:
    """Real durations first, stable source order for estimates and missing values."""
    if engine == "oracle" and row.get("duration_source") != "SQL_EXEC_START":
        return -1
    elapsed = _wb_elapsed_ms(row)
    return elapsed if elapsed is not None else -1


def _request_order(rows: list[dict[str, Any]], engine: str, policy: HumanReportPolicy) -> list[dict[str, Any]]:
    # Keep existing detail IDs when the whole sample fits. All link producers use this order.
    if len(rows) <= policy.max_related_sessions:
        return rows
    return sorted(rows, key=lambda row: _execution_order(engine, row), reverse=True)


def _active_request_rows(report: DiagnosticReport, details: dict[str, Any],
                         policy: HumanReportPolicy) -> list[dict[str, Any]]:
    rows = _dict_rows(details.get("all_requests", details.get("active_requests")))
    if report.instance.db_type.value == "postgresql":
        shown = {_session_id(row) for row in rows}
        rows.extend({**row, "query": row.get("sql"), "request_interpretation": "已识别独立主动等待。"}
                    for row in _dict_rows(details.get("active_waits"))
                    if _session_id(row) not in shown)
    if report.instance.db_type == DatabaseType.ORACLE:
        rows = _oracle_wait_projection(rows, details)
    if report.instance.db_type == DatabaseType.MYSQL:
        waits = mysql_innodb_waits(details)
        rows = [dict(row, workbench_innodb_lock_wait=True)
                if row.get("request_session_identity") == "MATCHED"
                and _session_id(row) in waits else row for row in rows]
    return _request_order(rows, report.instance.db_type.value, policy)


def _oracle_wait_projection(requests: list[dict[str, Any]], details: dict[str, Any]) -> list[dict[str, Any]]:
    """Attribute an observed session wait to a uniquely identified request for display."""
    if not all(_collector_complete(details, name) for name in ("active_sessions", "active_requests")):
        return requests
    identity_fields = ("inst_id", "sid", "serial_number", "logon_time")
    sessions: dict[str, list[dict[str, Any]]] = {}
    for session in _dict_rows(details.get("sessions")):
        if (sid := _session_id(session)) is not None:
            sessions.setdefault(sid, []).append(session)
    counts: dict[str | None, int] = {}
    for request in requests:
        sid = _session_id(request)
        counts[sid] = counts.get(sid, 0) + 1
    victims = {row.get("session_key"): row for row in _dict_rows(details.get("blocked_victims"))}
    projected = []
    for request in requests:
        sid = _session_id(request)
        matches = sessions.get(sid, []) if sid is not None else []
        victim = victims.get(sid, {})
        if (request.get("event") or request.get("state") not in (None, "", "WAITING")
                or counts[sid] != 1 or len(matches) != 1):
            projected.append(request)
            continue
        session = matches[0]
        event = session.get("event")
        if (not event or session.get("state") != "WAITING" or victim.get("event") != event
                or any(request.get(key) in (None, "") or request[key] != session.get(key)
                       or request[key] != victim.get(key) for key in identity_fields)
                or any(request.get(left) not in (None, "") and session.get(right) not in (None, "")
                       and request[left] != session[right] for left, right in (
                           ("sql_id", "sql_id"), ("child_number", "sql_child_number"),
                           ("sql_exec_start", "sql_exec_start"), ("sql_exec_id", "sql_exec_id")))):
            projected.append(request)
            continue
        projected.append({**request, "event": event,
                          "workbench_wait_source": "V$SESSION 活跃会话采样",
                          "workbench_wait_us": victim.get("lock_wait_us")})
    return projected


def _blocking_sections(
    details: dict[str, Any], roots: list[Any], children: dict[str, list[Any]],
    sessions: dict[str, dict[str, Any]], requests: list[dict[str, Any]],
    complete: bool, policy: HumanReportPolicy, *, sqlserver: bool,
) -> tuple[list[ReportSection], set[str]]:
    edges = [(parent, str(victim)) for parent, victims in children.items() for victim in victims]
    parents: dict[str, list[str]] = {}
    for parent, victim in edges:
        parents.setdefault(victim, []).append(parent)
    root_ids = {str(root) for root in roots}
    scope = details.get("shared_blocking_graph")
    partial = isinstance(scope, dict) and scope["completeness"] != "COMPLETE"
    root_role = ("根阻塞候选" if partial or (not complete and
                 ("mysql_blocking_evidence" in details or "pg_blocking_evidence" in details)) else "Root Blocker")
    waiter_role = "受阻待核验（已观察子图）" if partial else "Blocked"
    related = root_ids | set(children) | set(parents)
    requests_by_id: dict[str, list[dict[str, Any]]] = {}
    anchors: dict[int, str] = {}
    for index, row in enumerate(requests, 1):
        if (request_sid := _session_id(row)) is not None:
            requests_by_id.setdefault(request_sid, []).append(row)
            if index <= policy.max_related_sessions:
                anchors[id(row)] = f"#current-request-{index:03d}"
    rows: list[dict[str, Any]] = []
    visited: set[str] = set()
    for start in [*(str(root) for root in roots[:policy.max_root_blockers]),
                  *(sorted(related - root_ids) if not complete else ())]:
        pending = deque([(start, 0)])
        branch_rows = 0
        while pending and len(rows) < policy.max_root_blockers * policy.max_blocking_nodes_per_root:
            sid, depth = pending.popleft()
            if sid in visited:
                continue
            visited.add(sid)
            pending.extend((str(child), depth + 1) for child in children.get(sid, []))
            if branch_rows >= policy.max_blocking_nodes_per_root:
                continue
            branch_rows += 1
            unbound_oracle = sid in {str(item) for item in details.get("oracle_unbound_blocker_keys") or []}
            candidates = [] if unbound_oracle else requests_by_id.get(sid, [])
            request = candidates[0] if len(candidates) == 1 else {}
            if sqlserver and sid in parents:
                victim_requests = [row for row in candidates
                                   if str(row.get("blocking_session_id")) in parents[sid]]
                request = max(victim_requests, key=lambda row: (
                    str(row.get("wait_type") or "").startswith("LCK_M_"),
                    _first(row, "wait_time_ms", "wait_ms") or 0), default={})
            anchor = anchors.get(id(request))
            rows.append({"session": f"{'  ' * depth}{'└─ ' if depth else ''}{sid}", "anchor": anchor,
                         "role": root_role if sid in root_ids else waiter_role if sid in parents else "上游会话待核验",
                         "parent": (f"{len(parents[sid])} 个（见直接阻塞关系详情）"
                                    if "pg_blocking_evidence" in details and len(parents.get(sid, [])) > 1
                                    else "、".join(parents.get(sid, [])) or "—"), "depth": depth,
                         "status": (None if unbound_oracle else
                                    _first(request, "status", "state", "session_status", "state_name") or
                                    _first(sessions.get(sid, {}), "status", "state", "session_status", "state_name")),
                         "sql": "查看当前活动 SQL" if anchor else "无可定位的当前请求"})
    table = _table(rows, (("Session", ("session",)), ("Role", ("role",)), ("Direct Blocker", ("parent",)),
                          ("层级", ("depth",)), ("Status", ("status",)), ("当前 SQL", ("sql",))),
                   tuple("blocked" if complete else "observed-blocking" for _ in rows))
    if table is not None:
        table = replace(table, cell_links=tuple((i, len(table.headers) - 1, row["anchor"])
                                               for i, row in enumerate(rows) if row["anchor"]))
    summary = ("当前有界采样观察到的阻塞关系。" if edges and complete else
               "本次采样未观测到阻塞关系。" if complete else
               "阻塞证据不完整。仅展示实际采样的关系，根节点或层级仍可能需要核验。")
    summary += _omitted(len(related), len(rows), "blocking nodes")
    evidence = _table([{"parent": parent, "victim": victim} for parent, victim in
                       edges[:policy.max_related_sessions]],
                      (("Direct Blocker", ("parent",)), ("被阻塞会话", ("victim",))))
    graph = blocking_view(details) or {}
    limitations = tuple(("不确定因素", _human(row)) for row in
                        _dict_rows(graph.get("anomalies"))[:policy.max_wait_rows])
    return [ReportSection("blocking", "Blocking Analysis", summary=summary,
                          tables=(table,) if table else ()),
            ReportSection("blocking-evidence", "原始阻塞边", fields=limitations,
                          summary=_omitted(len(edges), min(len(edges), policy.max_related_sessions), "阻塞边"),
                          tables=(evidence,) if evidence else ())], related


def _session_and_request_sections(report: DiagnosticReport, details: dict[str, Any],
                                  policy: HumanReportPolicy
                                  ) -> tuple[list[ReportSection], set[str]]:
    sessions_list = _dict_rows(details.get("all_sessions", details.get("sessions")))
    requests_list = _active_request_rows(report, details, policy)
    long_rows = _long_running_rows(report, details)
    graph_value = blocking_view(details)
    graph = graph_value if isinstance(graph_value, dict) else {}
    roots_value = graph.get("roots")
    roots: list[Any] = roots_value if isinstance(roots_value, list) else []
    raw_children = graph.get("children")
    raw_children_dict: dict[Any, Any] = raw_children if isinstance(raw_children, dict) else {}
    children: dict[str, list[Any]] = {
        str(key): value for key, value in raw_children_dict.items() if isinstance(value, list)}
    session_rows_by_id: dict[str, list[dict[str, Any]]] = {}
    for row in sessions_list:
        sid = _session_id(row)
        if sid is not None:
            session_rows_by_id.setdefault(sid, []).append(row)
    session_by_id = {sid: rows[0] for sid, rows in session_rows_by_id.items() if len(rows) == 1}
    request_by_id = {(_session_id(row) or ""): row for row in requests_list}
    blocking_complete, blocking_participants = _blocking_state(report, details)
    sections, related = _blocking_sections(
        details, roots, children, session_by_id, requests_list, blocking_complete, policy,
        sqlserver=report.instance.db_type.value == "sqlserver")
    roles = _role_map(roots, children)
    shared_for_roles = details.get("shared_blocking_graph")
    if isinstance(shared_for_roles, dict) and shared_for_roles.get("completeness") != "COMPLETE":
        roles = {sid: ("根阻塞候选" if role == "Root Blocker" else "受阻待核验" if role == "Blocked" else role)
                 for sid, role in roles.items()}
    elif not blocking_complete and ("mysql_blocking_evidence" in details or "pg_blocking_evidence" in details):
        roles.update({str(root): "根阻塞候选" for root in roots})
    long_by_id = {(_session_id(row) or ""): row for row in long_rows}
    for sid in long_by_id:
        if sid:
            related.add(sid)
            roles.setdefault(sid, "Long Running")

    def session_order(sid: str) -> tuple[int, int, str]:
        role_order = {"Root Blocker": 0, "根阻塞候选": 0, "Blocked": 1, "受阻待核验": 1,
                      "Long Running": 2}.get(roles.get(sid, ""), 3)
        numeric = int(sid) if sid.isdigit() else 0
        return role_order, numeric, sid

    unbound_oracle = {str(item) for item in details.get("oracle_unbound_blocker_keys") or []}
    related_rows = []
    for sid in sorted(related, key=session_order):
        request = request_by_id.get(sid, {})
        if report.instance.db_type.value == "mysql":
            matched_requests = [row for row in requests_list if _session_id(row) == sid
                                and row.get("request_session_identity") == "MATCHED"]
            request = matched_requests[0] if len(matched_requests) == 1 else {}
        elif request.get("request_session_identity") not in (None, "MATCHED"):
            request = {}
        session = session_by_id.get(sid, {}) if (
            report.instance.db_type.value == "mysql" or request.get("request_session_identity") in (None, "MATCHED")
            or not request_by_id.get(sid)
        ) else {}
        if report.instance.db_type.value != "mysql" and request_by_id.get(sid, {}).get(
                "request_session_identity") not in (None, "MATCHED"):
            session = {}
        if sid in unbound_oracle:
            session, request = {}, {}
        related_rows.append({"session": sid, "role": roles.get(sid, "Related"),
                             "database": _first(request, "database_name", "datname") or
                                         _first(session, "database_name", "datname"),
                             "status": _first(request, "status", "state") or
                                       _first(session, "status", "state"),
                             "login": _first(session, "login_name", "usename", "user_name") or
                                      _first(request, "login_name", "usename", "user_name"),
                             "host": _first(session, "host_name", "client_hostname", "machine") or
                                     _first(request, "host_name", "client_hostname", "machine"),
                             "program": _first(session, "program_name", "application_name", "program") or
                                        _first(request, "program_name", "application_name", "program"),
                             "client_ip": _first(session, "client_net_address", "client_addr", "client_ip") or
                                          _first(request, "client_net_address", "client_addr", "client_ip"),
                             "open_txn": _first(session, "open_transaction_count", "open_tran"),
                             "mysql_processlist_id": _first(session, "processlist_id", "session_id") or
                                                     _first(request, "processlist_id", "session_id"),
                             "mysql_thread_id": _first(session, "thread_id", "performance_schema_thread_id") or (
                                 _first(request, "thread_id", "performance_schema_thread_id")
                                 if request.get("request_session_identity") in (None, "MATCHED") else None),
                             "oracle_inst_id": _first(session, "inst_id") or _first(request, "inst_id"),
                             "oracle_sid": _first(session, "sid") or _first(request, "sid"),
                             "oracle_serial": _first(session, "serial_number", "serial_num", "serial#") or
                                              _first(request, "serial_number", "serial_num", "serial#"),
                             "postgresql_pid": _first(session, "pid", "process_id") or
                                               _first(request, "pid", "process_id")})
    related_total = len(related_rows)
    related_rows = related_rows[:policy.max_related_sessions]
    identity_columns: tuple[tuple[str, tuple[str, ...]], ...] = (("Session", ("session",)), ("Role", ("role",)),
                        ("Database", ("database",)), ("Status", ("status",)),
                        ("Login", ("login",)), ("Host", ("host",)),
                        ("Program", ("program",)), ("Client IP", ("client_ip",)))
    if report.instance.db_type.value == "mysql":
        identity_columns += (("MySQL PROCESSLIST_ID", ("mysql_processlist_id",)),
                             ("Performance Schema THREAD_ID", ("mysql_thread_id",)))
    elif report.instance.db_type.value == "postgresql":
        identity_columns += (("PostgreSQL PID", ("postgresql_pid",)),)
    elif report.instance.db_type.value == "oracle":
        identity_columns += (("Oracle INST_ID", ("oracle_inst_id",)),
                             ("Oracle SID", ("oracle_sid",)),
                             ("Oracle SERIAL#", ("oracle_serial",)))
    if report.instance.db_type.value == "sqlserver":
        identity_columns += (("Session Open Transaction Count", ("open_txn",)),)
    identity_states = tuple(
        "blocked" if str(row["session"]) in blocking_participants else
        "partial" if (not blocking_complete or
                      (str(row["session"]) not in session_by_id and
                       str(row["session"]) not in request_by_id)) else "clear"
        for row in related_rows)
    identity_table = _table(related_rows, identity_columns, identity_states)
    identity_summary = ("PostgreSQL 会话身份来自 pg_stat_activity 采样；backend_start 和 xact_start 用于人工复核。"
                        if report.instance.db_type.value == "postgresql" else
                        "Oracle 会话身份按 INST_ID/SID 区分；事务关联依据会话地址及 SERIAL#/LOGON_TIME 交叉核验。"
                        if report.instance.db_type.value == "oracle" else
                        "会话级 open_transaction_count 与事务 DMV 返回的事务行数语义不同。"
                        if report.instance.db_type == DatabaseType.SQLSERVER else
                        "MySQL 会话身份使用 PROCESSLIST_ID 与 THREAD_ID。")
    sections.append(ReportSection(
        "session-sources", "Session Identity",
        summary=identity_summary + " " +
                _omitted(related_total, len(related_rows), "incident-related sessions"),
        tables=(identity_table,) if identity_table else ()))

    sections.extend(_current_request_sections(
        report, details, requests_list, sessions_list, policy))
    visible_sql = {(_session_id(row), block.content)
                   for row in requests_list[:policy.max_related_sessions]
                   if (block := _sql_block(row, policy)) is not None}
    extra_sql: list[ReportCodeBlock] = []

    root_ids = {str(item) for item in roots}
    blocked_ids = {str(child) for values in children.values() for child in values}
    parent_of: dict[str, set[str]] = {}
    for parent, victims in children.items():
        for child in victims:
            parent_of.setdefault(str(child), set()).add(str(parent))

    def root_for(session_id: str) -> str | None:
        pending, seen, found = [session_id], set(), set()
        while pending:
            current = pending.pop()
            if current in seen:
                continue
            seen.add(current)
            if current in root_ids:
                found.add(current)
            upstream = parent_of.get(current, ())
            pending.extend(upstream)
        if report.instance.db_type == DatabaseType.POSTGRESQL and (
            not blocking_complete or seen & set(graph.get("identity_status", {}))
        ):
            return "待核验"
        return " / ".join(sorted(found)) if found else None
    shared = details.get("shared_blocking_graph")
    request_edges = sqlserver_blocking_requests(shared) if isinstance(shared, dict) and (
        report.instance.db_type == DatabaseType.SQLSERVER) else {}

    verified_parents = verified_blocking_parents(shared) if isinstance(shared, dict) else {}

    def observed_request_blocker(row: dict[str, Any]) -> Any:
        native = _first(row, "blocking_session_id", "blocking_pid", "blocking_sid")
        if not isinstance(shared, dict):
            return native
        if report.instance.db_type == DatabaseType.SQLSERVER:
            return native if (sqlserver_request_key(row) in request_edges and
                              row.get("blocking_attribution_status") in {"OBSERVED", "CYCLE"}) else None
        return " / ".join(verified_parents.get(_session_id(row) or "", ())) or None

    root_related: list[dict[str, Any]] = []
    blocked_long: list[dict[str, Any]] = []
    nonblocked: list[dict[str, Any]] = []
    for row in long_rows:
        sid = _session_id(row) or "UNKNOWN"
        blocker = observed_request_blocker(row)
        is_blocked = blocker not in (None, "", 0, "0")
        if sid in roles and (sid in root_ids or sid in blocked_ids):
            root_related.append(row)
        elif is_blocked:
            blocked_long.append(row)
        else:
            nonblocked.append(row)
    def elapsed_key(row: dict[str, Any]) -> float:
        value = _first(row, "elapsed_ms", "duration_ms")
        if type(value) in (int, float):
            return float(value)
        seconds = row.get("duration_seconds")
        return (float(seconds) * 1000 if isinstance(seconds, (int, float))
                and not isinstance(seconds, bool) else 0.0)

    root_related.sort(key=elapsed_key, reverse=True)
    blocked_long.sort(key=elapsed_key, reverse=True)
    nonblocked.sort(key=elapsed_key, reverse=True)
    counts = (f"长运行请求 {len(long_rows)} 条 · 阻塞相关 "
              f"{len(root_related) + len(blocked_long)} 条 · 非阻塞 {len(nonblocked)} 条。")
    if long_rows:
        sections.append(ReportSection("workload-summary", "Workload Summary", summary=counts))
        blocked_budget = policy.max_blocked_requests
        for section_id, title, values, cap, noun in (
            ("root-related-requests", "根阻塞相关请求", root_related,
             policy.max_blocked_requests, "root-related requests"),
            ("blocked-long-running", "被阻塞的长运行请求", blocked_long,
             policy.max_blocked_requests, "blocked requests"),
            ("nonblocked-long-running", "非阻塞的长运行请求", nonblocked,
             policy.max_nonblocked_long_running, "non-blocked requests"),
        ):
            visible = values[:cap]
            if section_id in {"root-related-requests", "blocked-long-running"}:
                visible = values[:blocked_budget]
                blocked_budget -= len(visible)
            rows = [{"session": _session_id(row), "status": _first(row, "status", "state"),
                     "elapsed": _duration_ms(_first(row, "elapsed_ms", "duration_ms"))
                               if _first(row, "elapsed_ms", "duration_ms") is not None else
                               _duration_seconds(row.get("duration_seconds")),
                     "wait": _first(row, "wait_type", "wait_event", "current_wait"),
                     "wait_resource": row.get("wait_resource"),
                     "blocker": observed_request_blocker(row),
                     "root_blocker": root_for(str(_session_id(row) or "")),
                     "interpretation": (row.get("request_interpretation")
                         if report.instance.db_type.value == "sqlserver" else
                         "明确的主动等待语句，不代表数据库资源瓶颈" if
                         row.get("request_kind") == "ACTIVE_WAIT" else
                         "长时间主动等待（WAITFOR）" if
                         str(row.get("wait_type", "")).upper() == "WAITFOR" and
                         isinstance(row.get("sql_text"), str) and
                         re.search(r"\bWAITFOR\s+(DELAY|TIME)\b", row["sql_text"], re.IGNORECASE)
                         else "WAITFOR 等待事件；SQL 文本不可用，语义需复核" if
                         str(row.get("wait_type", "")).upper() == "WAITFOR" else None),
                     "database": _first(row, "database_name", "datname")} for row in visible]
            row_states = tuple(
                "blocked" if (str(_session_id(row) or "") in blocking_participants or
                              observed_request_blocker(row) not in (None, "", 0, "0")) else
                "clear" if blocking_complete and _session_id(row) is not None else "partial"
                for row in visible)
            table = _table(rows, (("Session", ("session",)), ("Status", ("status",)),
                                  ("Elapsed", ("elapsed",)), ("Wait", ("wait",)),
                                  ("Wait Resource", ("wait_resource",)),
                                  ("Direct Blocker", ("blocker",)),
                                  ("Root Blocker", ("root_blocker",)),
                                  ("Observation", ("interpretation",)),
                                  ("Database", ("database",))), row_states)
            if values:
                sections.append(ReportSection(section_id, title,
                                              summary=_omitted(len(values), len(visible), noun),
                                              tables=(table,) if table else ()))
            for row in visible:
                block = _sql_block(row, policy, "长运行采样语句")
                if block is not None and (key := (_session_id(row), block.content)) not in visible_sql:
                    visible_sql.add(key)
                    extra_sql.append(block)
        if extra_sql:
            sections.append(ReportSection("additional-request-sql", "补充 SQL 采样",
                                          summary="下列文本未在当前活动请求卡中展示，采样时点或展示范围可能不同。",
                                          code_blocks=tuple(extra_sql)))

    wait_source = requests_list
    wait_rows = [{"session": _session_id(row),
                  "wait": _first(row, "wait_type", "wait_event", "current_wait"),
                  "duration": _duration_ms(_first(row, "wait_time_ms", "wait_time", "wait_ms")),
                  "blocker": observed_request_blocker(row),
                  "resource": row.get("wait_resource")}
                 for row in wait_source if _first(row, "wait_type", "wait_event", "current_wait")]
    shown_waits = wait_rows[:policy.max_wait_rows]
    wait_states = tuple(
        "blocked" if str(row.get("session") or "") in blocking_participants else
        "clear" if blocking_complete and row.get("session") not in (None, "") else "partial"
        for row in shown_waits)
    wait_columns: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("Session", ("session",)), ("Wait", ("wait",)),
        ("Duration", ("duration",)), ("Blocker", ("blocker",)),
    )
    if any(row.get("resource") for row in shown_waits):
        wait_columns += (("Wait Resource", ("resource",)),)
    wait_table = _table(shown_waits, wait_columns, wait_states)
    if wait_rows:
        sections.append(ReportSection("wait-analysis", "Wait Analysis",
                                      summary=_omitted(len(wait_rows), len(shown_waits), "wait rows"),
                                      tables=(wait_table,) if wait_table else ()))

    unrelated = [row for row in sessions_list if (_session_id(row) or "") not in related]
    appendix_rows = [{"session": _session_id(row),
                      "database": _first(row, "database_name", "datname"),
                      "status": _first(row, "status", "state"),
                      "login": _first(row, "login_name", "usename", "user_name"),
                      "host": _first(row, "host_name", "client_hostname", "machine"),
                      "program": _first(row, "program_name", "application_name", "program")}
                     for row in unrelated[:policy.max_appendix_sessions]]
    appendix_states = tuple(
        "blocked" if str(row["session"]) in blocking_participants else
        "clear" if blocking_complete and row.get("session") not in (None, "") and
        str(row["session"]) in session_by_id else "partial"
        for row in appendix_rows)
    appendix_table = _table(appendix_rows, (("Session", ("session",)), ("Database", ("database",)),
                                           ("Status", ("status",)), ("Login", ("login",)),
                                            ("Host", ("host",)), ("Program", ("program",))),
                            appendix_states)
    if unrelated:
        sections.append(ReportSection("appendix", "Appendix — Other Sessions",
                                      summary=_omitted(len(unrelated), len(appendix_rows), "other sessions"),
                                      tables=(appendix_table,) if appendix_table else (), collapsed=True))
    return sections, related


_SQLSERVER_TRANSACTION_BEGIN_SOURCE = "sys.dm_tran_active_transactions.transaction_begin_time"
_SQLSERVER_TRANSACTION_BEGIN_LABEL = "SQL Server 事务 DMV"


def _mysql_verified_transaction(details: dict[str, Any], sid: str) -> dict[str, Any]:
    reasons = details.get("mysql_transaction_reasons") or {}
    bound = (details.get("mysql_session_transactions") or {}).get(sid)
    return bound if sid not in reasons and isinstance(bound, dict) and bound.get("trx_id") not in (None, "") else {}


def _oracle_transaction_bound(details: dict[str, Any], sid: str, transaction: dict[str, Any]) -> bool:
    bound = (details.get("oracle_verified_transactions") or {}).get(sid, {})
    return (transaction.get("transaction_identity_verified") is True
            and bound.get("transaction_identity_verified") is True
            and transaction.get("transaction_id") not in (None, "")
            and transaction["transaction_id"] == bound.get("transaction_id"))


def _transaction_sections(details: dict[str, Any], database_type: str,
                          policy: HumanReportPolicy,
                          report: DiagnosticReport, incident: IncidentSummary) -> list[ReportSection]:
    rows = _dict_rows(details.get("transactions")) or _dict_rows(details.get("idle_transactions"))
    count = incident.impact.get("open_transactions")
    summary = (f"未结束事务数：{count}。" if count is not None else
               "未结束事务总数未知；明细仅展示实际采样的事务。")
    tx_fields: tuple[tuple[str, str], ...] = ()
    if database_type == "postgresql":
        tx_fields = (("已核验事务记录", str(len(details.get("pg_transaction_evidence") or {}))),)
        summary = "未结束事务总数未知。"
    requests = _active_request_rows(report, details, policy)
    request_anchors: dict[str, str] = {}
    oracle_owners = {
        (_session_id(row), row.get("serial_number"), row.get("logon_time"))
        for row in rows if row.get("transaction_identity_verified") is True
    } if database_type == "oracle" else set()
    for index, request in enumerate(requests[:policy.max_related_sessions], 1):
        sid = _session_id(request)
        if database_type == "oracle" and (
                sid, request.get("serial_number"), request.get("logon_time")) not in oracle_owners:
            continue
        if sid is not None:
            request_anchors.setdefault(sid, f"#current-request-{index:03d}")
    roots = _dict_rows(details.get("roots"))
    output = []
    for row in sorted(rows, key=lambda row: (
            age if (age := _wb_number(_first(row, "transaction_age_seconds", "age_seconds"))) is not None else -1
    ), reverse=True):
        age = _first(row, "transaction_age_seconds", "age_seconds")
        if database_type == "sqlserver":
            kind = sqlserver_transaction_label(row.get("transaction_type"))
            state = sqlserver_transaction_label(row.get("transaction_state"), state=True)
        else:
            kind = _human(_first(row, "transaction_type", "type"))
            state = _human(_first(row, "transaction_state", "state"))
        session = row.get("trx_mysql_thread_id") if database_type == "mysql" else _session_id(row)
        txid = _first(row, "transaction_id", "trx_id", "xid")
        started = _first(row, "transaction_start_time", "transaction_begin_time", "begin_time", "trx_started", "xact_start")
        source = row.get("transaction_start_time_source")
        if database_type == "sqlserver":
            if not source and started is not None:
                source = _SQLSERVER_TRANSACTION_BEGIN_SOURCE
            if source == _SQLSERVER_TRANSACTION_BEGIN_SOURCE:
                source = _SQLSERVER_TRANSACTION_BEGIN_LABEL
        verified = any(txid is not None and str(session) == _session_id(root)
                       and txid == _first(root, "transaction_id", "trx_id", "xid")
                       and (root.get("transaction_identity_verified") is True or
                            root.get("transaction_identity_quality") == "VERIFIED") for root in roots)
        if database_type == "postgresql" and started is not None:
            verified = any(str(session) == _session_id(root) and started == root.get("xact_start")
                           and root.get("unfinished_transaction_confirmed") is True for root in roots)
        if database_type == "mysql":
            bound = _mysql_verified_transaction(details, str(session))
            verified = bool(bound and txid == bound["trx_id"] and row.get("thread_id") == bound.get("thread_id")
                            and started == bound.get("trx_started"))
        if database_type == "oracle":
            verified = _oracle_transaction_bound(details, str(session), row)
        output.append({"session": session, "verified": verified,
                       "session_display": oracle_session_label(str(session), row)
                       if database_type == "oracle" and session is not None else session,
                       "transaction_id": txid,
                       "begin": _local_time(started) if started is not None else "未采集（事务记录缺少开始时间）",
                       "begin_source": source,
                       "age": _duration_seconds(age), "type": kind,
                       "state": _human(_first(row, "trx_state")) if database_type == "mysql"
                       else _human(row.get("transaction_status")) if database_type == "oracle" else state,
                        "verification": ("已确认" if verified else
                                        ("已观察，关联身份未核验" if database_type == "oracle"
                                         else "部分确认（已观测，关联身份未核验）")
                                        if session not in (None, "") and (txid is not None or
                                                                           database_type == "postgresql" and started)
                                        else
                                        "无法确认（缺少会话或事务标识）"),
                       "current_sql": "关联身份未核验" if database_type == "oracle" and not verified else
                       ("查看该会话的当前活动 SQL" if verified else "查看同号会话的 SQL（关联待核验）")
                       if str(session) in request_anchors else "当前活动 SQL 未展示或未采集"})
    shown = output[:policy.max_transactions]
    blocking_complete, blocking_participants = _blocking_state(report, details)
    transaction_states = tuple(
        "blocked" if row.get("session") not in (None, "") and
        str(row.get("session")) in blocking_participants and (
            database_type != "oracle" or row["verified"]) else
        "clear" if blocking_complete and row.get("session") not in (None, "") and
        str(row["session"]) not in blocking_participants and (
            database_type != "oracle" or row["verified"]) else "partial"
        for row in shown)
    table = _table(shown, (("Session", ("session_display",)), ("Transaction ID", ("transaction_id",)),
                           ("Begin Time", ("begin",)), ("Begin Time Source", ("begin_source",)),
                           ("Age", ("age",)),
                           ("Type", ("type",)), ("State", ("state",)),
                           ("事务关联核验", ("verification",)), ("当前 SQL", ("current_sql",))), transaction_states)
    dmv_rows = [index for index, row in enumerate(shown)
                if database_type == "sqlserver" and row["begin_source"] == _SQLSERVER_TRANSACTION_BEGIN_LABEL]
    if table is not None:
        links = tuple(
            (index, len(table.headers) - 1, request_anchors[str(row["session"])])
            for index, row in enumerate(shown) if str(row["session"]) in request_anchors
            and (database_type != "oracle" or row["verified"]))
        if dmv_rows:
            source_column = table.headers.index("Begin Time Source")
            links += tuple((index, source_column, "#transaction-start-source") for index in dmv_rows)
        table = replace(table, cell_links=links)
    sections = [ReportSection("transaction-analysis", "事务记录" if tx_fields else "未结束事务",
                              summary=summary + _omitted(len(output), len(shown), "transactions"),
                              fields=tx_fields, tables=(table,) if table else ())]
    if dmv_rows:
        sections.append(ReportSection("transaction-start-source", "事务开始时间来源",
                                      fields=((_SQLSERVER_TRANSACTION_BEGIN_LABEL, _SQLSERVER_TRANSACTION_BEGIN_SOURCE),)))
    return sections


def _recovery_section(incident: IncidentSummary, details: dict[str, Any], scenario: str,
                      database_type: str = "", report: DiagnosticReport | None = None) -> ReportSection:
    identity = {
        "sqlserver": "session_id、login_time、login_name、host_name、program_name、事务标识",
        "postgresql": "pid、backend_start、xact_start、usename、application_name",
        "mysql": "connection_id、user、host、transaction id/start",
        "oracle": "SID、SERIAL#、INST_ID（适用时）、USERNAME、事务和 SQL 上下文",
    }.get(database_type, "会话标识、登录时间、用户、来源、事务及 SQL 上下文")
    safety_fields: tuple[tuple[str, str], ...] = (("人工身份复核", identity),
                     ("处置风险", "终止会话后不会立刻恢复：未提交事务会回滚，期间可能加重 I/O、日志/Undo 压力并让应用报错。"),
                     ("Toolkit 是否执行", "否"))
    if scenario == "slow" and database_type == "sqlserver":
        safety_fields += tuple((f"会话 {_session_id(row)} · 事务", sqlserver_root_transaction_label(row))
                               for row in _dict_rows(details.get("roots")) if _session_id(row))
    actions = incident.recovery_actions
    if not actions:
        root_finding = next((finding for finding in report.findings
                             if finding.title == "ROOT_BLOCKER"), None) if report else None
        manual_action = (root_finding.evidence.get("manual_action", {})
                         if root_finding is not None else {})
        explicit_reason = (manual_action.get("reason")
                           if isinstance(manual_action, dict) else None)
        if scenario == "disk-growth":
            reason = "磁盘与空间检查只读，不生成清理或修复命令。"
        elif explicit_reason:
            reason = f"未生成具体命令：{display_slow_label(str(explicit_reason)) if scenario == 'slow' else explicit_reason}"
        elif incident.data_completeness != "COMPLETE":
            reason = "部分采集项未完成；参考命令仍会单独按根阻塞身份判断。"
        elif scenario != "slow":
            reason = "当前场景不生成会话终止参考命令。"
        elif not blocking_view(details).get("roots"):
            reason = "未发现已确认的根阻塞。"
        else:
            reason = "当前信息不足，暂不生成参考命令。"
        return ReportSection("immediate-recovery", "Immediate Recovery", summary=reason,
                             fields=() if scenario == "slow" else
                             (("需要 DBA 审批", "如后续决定处置，必须先经 DBA 审核"),
                                     *safety_fields))
    rows = [{"session": action.target_session, "action": action.action_type,
             "reason": action.reason, "open_txn": action.open_transaction,
             "risk": display_slow_label(action.rollback_risk) if scenario == "slow" else action.rollback_risk,
             "duration": display_slow_label(action.rollback_duration) if scenario == "slow" else action.rollback_duration,
             "approval": "YES" if action.approval_required else "NO",
             "executed": "NO"} for action in actions]
    table = _table(rows, (("Target Session", ("session",)), ("Action", ("action",)),
                          ("Reason", ("reason",)), ("Open Transaction", ("open_txn",)),
                          ("Rollback Risk", ("risk",)), ("Rollback Duration", ("duration",)),
                          ("DBA Approval Required", ("approval",)),
                          ("Toolkit Executed", ("executed",))))
    commands = tuple(ReportCodeBlock(f"会话 {action.target_session} 参考语句（折叠；人工审核）",
                                     action.reference_command, "sql", True)
                     for action in actions)
    return ReportSection("immediate-recovery", "Immediate Recovery", severity="WARNING",
                         summary="以下命令只是按采样结果生成的参考文本，工具不会执行。动手前请先重新核对会话身份；"
                                 "大事务回滚耗时无法预估，可能加重日志和 I/O 压力并导致应用报错。",
                         fields=safety_fields,
                         tables=(table,) if table else (), code_blocks=commands)


def _quality_section(report: DiagnosticReport, incident: IncidentSummary,
                     details: dict[str, Any]) -> ReportSection:
    quality = []
    for sample in details.get("samples", details.get("collector_results", [])):
        if "samples" not in details and not execution_status(sample):
            continue
        if not isinstance(sample, dict):
            continue
        name = sample.get("collector") or sample.get("source") or sample.get("collector_name", "unknown")
        success = bool(sample.get("success", True))
        truncated = bool(sample.get("truncated", False))
        collector = str(name)
        optional = collector in details.get("optional_unavailable", [])
        required = collector in details.get("required_unavailable", [])
        status = ("FAILED" if report.scenario == "slow" and not success else
                  "MISSING_REQUIRED" if required else
                  "OPTIONAL_UNAVAILABLE" if optional else
                  "FAILED" if not success else "TRUNCATED" if truncated else "COMPLETE")
        impact = (sample.get("error_message") or sample.get("error_type") or
                  ("Collector row limit reached" if truncated else "—"))
        if report.scenario == "slow" and str(impact).casefold() in {"—", "unknown", "n/a"}:
            impact = ("采集失败，影响暂未确定" if not success else
                      "已达行数上限，结果可能被截断" if truncated else "—")
        if "derived_from" in sample:
            impact = f"复用快照 {sample['derived_from']}"
        database_error = sample.get("database_error")
        if not success and (execution := execution_status(sample)):
            status = execution
            impact = execution_summary(sample, report.instance.db_type.value, details)
        elif not success and (report.scenario in {"replication", "top-sql", "memory-grant"} or name == "reconnect"):
            status = sample.get("collection_status", "FAILED")
            impact = execution_summary(sample, report.instance.db_type.value, details)
        elif report.scenario == "slow" and not success and isinstance(database_error, dict):
            vendor_fields = [
                f"{label}={database_error[key]}" for key, label in (
                    ("error_category", "错误分类"), ("driver", "驱动"),
                    ("sqlstate", "SQLSTATE"), ("vendor_code", "数据库错误码"),
                ) if database_error.get(key) is not None
            ]
            timeout = database_error.get("timeout")
            if isinstance(timeout, dict):
                vendor_fields.extend(
                    f"{label}={timeout[key]}" for key, label in (
                        ("execution_phase", "阶段"), ("elapsed_ms", "耗时ms"),
                        ("effective_timeout_seconds", "生效超时s"),
                        ("cancellation_status", "取消状态"),
                        ("connection_status", "连接状态"), ("script_path", "SQL脚本"),
                    ) if timeout.get(key) is not None
                )
            message = database_error.get("message")
            if isinstance(message, str) and message and message not in str(impact):
                vendor_fields.append(message)
            if database_error.get("classification") == "MONITORING_OBJECT_UNAVAILABLE":
                status = "监控视图不可见"
                guidance = database_error.get("guidance")
                if guidance and guidance not in str(impact):
                    vendor_fields.append(guidance)
            if vendor_fields:
                impact = f"{impact} {' · '.join(vendor_fields)}"
        quality.append({"collector": name, "status": status,
                        "impact": display_slow_label(str(impact)) if report.scenario == "slow" else impact,
                        "started": _local_time(sample.get("started_at")),
                        "finished": _local_time(sample.get("finished_at")), "rows": sample.get("row_count")})
    sampled = {str(item.get("collector", item.get("source", "unknown")))
               for item in details.get("samples", []) if isinstance(item, dict)}
    for name, gap in details.get("collection_skips", {}).items():
        sampled.add(name)
        quality.append({"collector": name, "status": "依赖失败" if gap["status"] == "DEPENDENCY_FAILED" else "未执行",
                        "impact": gap["reason"]})
    for name in details.get("required_unavailable", []):
        if name not in sampled:
            quality.append({"collector": name, "status": "MISSING_REQUIRED",
                            "impact": "Required evidence was not collected."})
    for name in details.get("optional_unavailable", []):
        if name not in sampled:
            quality.append({"collector": name, "status": "OPTIONAL_UNAVAILABLE",
                            "impact": "Optional context was not collected."})
    for name in details.get("supplemental_not_collected", []):
        if name in sampled:
            continue
        quality.append({"collector": name, "status": "NOT_COLLECTED",
                        "impact": "应急初报后未采集；不表示查询失败。"})
    for note in details.get("quality", []):
        if isinstance(note, str):
            quality.append({"collector": "快照" if report.scenario == "slow" else "Snapshot", "status": "NOTE",
                            "impact": display_slow_label(note) if report.scenario == "slow" else note})
    if report.scenario == "slow":
        if report.instance.db_type.value == "mysql":
            wait_status = details.get("wait_detail_status")
            if isinstance(wait_status, str) and wait_status not in {"", "AVAILABLE"}:
                wait_reason = details.get("wait_detail_reason")
                quality.append({
                    "collector": "current_wait_detail",
                    "status": wait_status,
                    "impact": _human(wait_reason) if wait_reason else
                              "当前等待详情不可见；基础活动请求采集状态单独列示。",
                })
    if not quality:
        quality = [{"collector": item, "status": "MISSING", "impact": "必需证据不可用"}
                   for item in incident.missing_evidence]
    columns: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("Collector", ("collector",)), ("Status", ("status",)), ("Impact", ("impact",)))
    if report.scenario == "slow":
        columns += (("Capture Started", ("started",)), ("Capture Finished", ("finished",)), ("采样行数", ("rows",)))
        for row in quality:
            row["collector"] = display_slow_collector(str(row["collector"]))
            row["impact"] = display_slow_label(str(row["impact"]))
    table = _table(quality, columns)
    summary = f"证据完整性：{incident.data_completeness}。"
    if details.get("emergency_evidence_status"):
        summary += (f" 应急证据：{details.get('emergency_evidence_status')}。"
                    f"完整配置证据：{details.get('full_profile_evidence_status', 'UNKNOWN')}。")
    if report.scenario == "disk-growth":
        summary += (f" 必需证据：{incident.required_evidence_status}。"
                    f"可选证据：{incident.optional_evidence_status}。")
    if details.get("incomplete"):
        summary += " 这次采集不完整，没看到异常不代表真的没问题。"
    return ReportSection("collection-quality", "Collection Quality", summary=summary,
                         tables=(table,) if table else ())


def _finding_section(report: DiagnosticReport) -> ReportSection | None:
    findings = getattr(report, "findings", ())
    if not findings:
        return None
    rows = []
    for item in findings:
        title = display_finding(item.title)
        evidence_ref = "Root Blockers" if "BLOCK" in item.title else \
                       "Transaction Analysis" if "TRANSACTION" in item.title else \
                       "Request Runtime" if item.session else "Diagnostic Summary"
        severity = {"CRITICAL": "严重", "HIGH": "高", "WARNING": "警告",
                    "INFO": "提示"}.get(item.severity.value, item.severity.value)
        rows.append({"finding": title, "severity": severity,
                     "session": item.session or "—", "evidence": evidence_ref,
                     "recommendation": item.recommendation})
    table = _table(rows, (("Finding", ("finding",)), ("Severity", ("severity",)),
                          ("Session", ("session",)), ("Evidence Reference", ("evidence",)),
                          ("Recommendation", ("recommendation",))))
    return ReportSection("findings", "Findings and Recommendations", tables=(table,) if table else ())


def _mysql_truncated_overview(details: dict[str, Any]) -> tuple[int, list[str]]:
    graph = details.get("shared_blocking_graph", {})
    relations = {(edge["blocker"], edge["blocked"]) for edge in graph.get("edges", ())
                 if edge["status"] in {"OBSERVED", "CYCLE"}}
    transactions = details.get("mysql_session_transactions", {})
    preferred = [sid for root in _dict_rows(details.get("roots"))
                 if (sid := _session_id(root)) is not None
                 and root.get("transaction_identity_quality") == "VERIFIED"
                 and transactions.get(sid, {}).get("trx_state") == "RUNNING"
                 and transactions[sid].get("trx_id") == root.get("transaction_id")
                 and root.get("transaction_id") is not None]
    return len(relations), preferred


def _slow_problem_sections(report: DiagnosticReport, incident: IncidentSummary,
                           policy: HumanReportPolicy) -> list[ReportSection]:
    details = getattr(report, "details", {})
    sqlserver = report.instance.db_type.value == "sqlserver"
    mysql_truncated = (report.instance.db_type == DatabaseType.MYSQL
                       and details.get("mysql_blocking_evidence", {}).get("status") == "TRUNCATED")
    graph = blocking_view(details) or {}
    children = graph.get("children") or {}
    edges = [(str(parent), str(victim)) for parent, victims in children.items()
             if isinstance(victims, list) for victim in victims]
    participants = {sid for edge in edges for sid in edge}
    classified = {finding.session for finding in report.findings
                  if finding.title in {"CPU_PRESSURE", "IO_PRESSURE"} and finding.session is not None}
    findings: list[Finding] = []
    for finding in report.findings:
        if sqlserver and participants and finding.title in {"LONG_RUNNING_SQL", "WAITING_SQL"}:
            rows = _dict_rows(finding.evidence.get("requests"))
            independent = [row for row in rows if (sid := _session_id(row)) is not None
                           and sid not in participants and sid not in classified
                           and row.get("blocking_session_id") in (0, "0")
                           and row.get("request_kind") != "ACTIVE_WAIT"]
            if independent:
                findings.append(replace(finding, evidence={**finding.evidence, "requests": independent,
                                                            "count": len(independent)}))
            continue
        if sqlserver and finding.title == "IDLE_TRANSACTION_BLOCKER" and str(finding.session) in participants:
            continue
        findings.append(finding)
    has_blocking = any(finding.title == "BLOCKING" for finding in findings)
    findings = [finding for finding in findings if not (has_blocking and finding.title == "ROOT_BLOCKER")]
    if incident.primary_problem == "INNODB_LOCK_WAIT":
        findings.insert(0, Finding("INNODB_LOCK_WAIT", Severity.WARNING, {},
                                  "核对 InnoDB 锁等待及阻塞采集状态。"))
    elif incident.primary_problem == "LOCK_WAIT":
        findings.insert(0, Finding("LOCK_WAIT", Severity.WARNING, {},
                                  "复核原生锁等待及阻塞采集状态。"))
    if not findings:
        return [ReportSection("diagnosis-result", "诊断结论", summary=(
            "这次采样没有发现明显异常。" if incident.status == "HEALTHY" and
            incident.data_completeness == "COMPLETE" else "当前信息不足，暂时判断不了问题原因。"))]
    sections = []
    for index, finding in enumerate(findings[:policy.max_wait_rows], 1):
        title = display_finding(finding.title)
        impact = f"会话 {finding.session}" if finding.session else "影响范围未确认"
        count = _first(finding.evidence, "count", "active_requests", "active_queries", "active_statements")
        conclusion = f"活动请求 {count} 条。" if finding.title == "HIGH_CONCURRENCY" and type(count) is int else ""
        cause_label = "发生原因"
        cause = "目前还不能确定根因。"
        evidence = "见下方活动请求、事务或采集记录。"
        uncertainty = "这只是一次快照，看不出后续趋势。"
        confidence = "部分确认" if incident.data_completeness != "COMPLETE" else "已按当前快照观察到"
        if finding.title == "INNODB_LOCK_WAIT":
            conclusion = (f"{incident.impact['innodb_lock_wait_sessions']} 个会话已核验处于 InnoDB LOCK WAIT。")
            cause = "阻塞会话总数未知；未取得完整阻塞关系。"
            evidence, impact, uncertainty = "", "", ""
        elif finding.title == "LOCK_WAIT":
            lock_events = "、".join(f"{event} {count}" for event, count in details["pg_lock_wait_events"].items())
            conclusion = f"{incident.impact['lock_wait_sessions']} 个已观测锁等待会话（{lock_events}）。"
            cause = "阻塞会话总数及根节点未知；仅展示已取得的阻塞关系。"
            evidence, impact, uncertainty = "", "", ""
        elif finding.title in {"BLOCKING", "ROOT_BLOCKER"}:
            root = incident.root_cause_candidate or {}
            root_position_confirmed = False
            if sqlserver:
                cause_label = "根阻塞关联证据"
                cause = "还不能确认这个会话和未结束事务是不是同一个。"
            roots = _dict_rows(details.get("roots"))
            roots_shown = [sid for row in roots[:policy.max_root_blockers]
                           if (sid := _session_id(row)) is not None]
            for key, unit in (("blocked_requests", "条受阻请求"), ("blocked_sessions", "个受阻会话"),
                              ("blocked_statements", "条受阻语句")):
                if key in incident.impact:
                    impact = f"本次样本观测到 {incident.impact[key]} {unit}"
                    break
            confirmed = [sid for sid in roots_shown if shared_root_role(details, sid) == "根阻塞"]
            if roots_shown and not mysql_truncated:
                candidates = [sid for sid in roots_shown if sid not in confirmed]
                labels = []
                if confirmed:
                    labels.append("根阻塞会话 " + "、".join(confirmed))
                if candidates:
                    labels.append("根阻塞候选会话 " + "、".join(candidates))
                if labels:
                    impact += "；" + "；".join(labels)
            conclusion, impact = impact + "。", ""
            if mysql_truncated:
                conclusion = (f"{incident.impact.get('innodb_lock_wait_sessions', 0)} 个已核验 InnoDB 锁等待会话。"
                              if incident.impact.get("innodb_lock_wait_sessions") else "")
                relations, sessions = _mysql_truncated_overview(details)
                conclusion += f"本次确认 {relations:,} 条会话级阻塞关系，完整阻塞范围未知。"
                cause = "阻塞采集达到行数上限。"
                if sessions:
                    cause += f"优先核查会话 {'、'.join(sessions)} 的已核验未结束事务。"
            event = (incident.wait or {}).get("event")
            evidence = f"阻塞关系图；当前等待事件 {event}。" if event and event != "UNKNOWN" else "见阻塞关系图。"
            if report.instance.db_type == DatabaseType.ORACLE:
                root_session = root.get("session")
                if root.get("open_transaction") == "YES":
                    cause = f"根会话 {confirmed[0] if confirmed else root_session} 的未结束事务已核验。"
                if (lock_limit := _oracle_lock_failure(details)):
                    cause += f" {lock_limit}；具体锁资源和取得锁的语句未确认。"
                observed = []
                for row in _active_request_rows(report, details, policy):
                    if not row.get("workbench_wait_source"):
                        continue
                    wait = _wb_wait("oracle", row)
                    duration = row.get("workbench_wait_us")
                    elapsed = f" · {duration / 1000:,.3f} ms" if type(duration) is int else ""
                    observed.append(f"会话 {_session_id(row)} · {wait}{elapsed}")
                if observed:
                    evidence = "；".join(dict.fromkeys(observed[:5]))
            if sqlserver and edges:
                graph_complete, _ = _blocking_state(report, details)
                confidence = "阻塞关系已确认" if graph_complete else "已观测阻塞边，完整链路待核验"
                root_position_confirmed = (graph_complete and str(root.get("session")) in
                                           {str(sid) for sid in graph.get("roots", [])})
                observed_edges = set(edges)
                locks = list(dict.fromkeys(
                    display_slow_wait(row["wait_type"])
                    for row in _active_request_rows(report, details, policy)
                    if (str(row.get("blocking_session_id")), str(_session_id(row))) in observed_edges
                    and ("shared_blocking_graph" not in details or
                         row.get("blocking_attribution_status") in {"OBSERVED", "CYCLE"})
                    and str(row.get("wait_type") or "").startswith("LCK_M_")))
                if locks:
                    evidence = "阻塞关系图。" + "；".join(locks[:5]) + "。"
            if sqlserver and root.get("open_transaction") == "YES":
                session_id = root.get("session")
                position = (f"会话 {session_id} 已确认处于阻塞链根节点" if root_position_confirmed else
                            f"会话 {session_id} 是根阻塞候选")
                cause = (f"{position}，并关联到已核验的未结束事务 {root.get('transaction_id')}。"
                         "暂时看不出事务里具体是哪条语句拿的锁。")
                requests = _dict_rows(details.get("all_requests"))
                if any(row.get("session_id") == root.get("session") and row.get("command") == "WAITFOR"
                       for row in requests):
                    uncertainty = "根会话当前在执行 WAITFOR，暂时看不出之前是哪条语句拿的锁。"
                else:
                    uncertainty = "只能看到当前请求和事务，暂时看不出之前是哪条语句拿的锁。"
        elif finding.title in {"LONG_RUNNING_SQL", "WAITING_SQL"}:
            rows = _dict_rows(_first(finding.evidence, "requests", "queries", "sessions"))
            sessions = list(dict.fromkeys(sid for row in rows if (sid := _session_id(row)) is not None))
            events = list(dict.fromkeys(str(event) for row in rows
                          if (event := _first(row, "wait_type", "wait_event", "event"))))
            count = finding.evidence.get("count")
            if type(count) is int:
                conclusion = (f"{count} 个带等待事件的请求。" if report.instance.db_type == DatabaseType.POSTGRESQL
                              and finding.title == "WAITING_SQL" else f"{title} {count} 条。")
            elif rows and finding.title == "LONG_RUNNING_SQL":
                conclusion = f"慢请求样本 {len(rows)} 条。"
            if sessions:
                impact += "；样例会话 " + "、".join(sessions[:5])
            if events:
                evidence = ("" if report.instance.db_type == DatabaseType.POSTGRESQL and finding.title == "WAITING_SQL"
                            else "当前等待事件：" + "、".join(display_slow_wait(event) for event in events[:5]))
        elif finding.title in {"INCOMPLETE_SNAPSHOT", "BLOCKING_GRAPH_ANOMALY"}:
            confidence = "无法确认"
            uncertainty = "采集或关联证据不完整，详细原因见高级诊断附录。"
            failed = [f"{sample['collector']}（{sample.get('error_type') or '采集失败'}）"
                      for sample in _dict_rows(details.get("samples")) if sample.get("success") is False]
            conclusion = "采集失败：" + "、".join(failed) if failed else ""
        severity = {"CRITICAL": "高", "HIGH": "高", "WARNING": "中", "INFO": "信息"}.get(
            finding.severity.value, "低")
        sections.append(ReportSection(
            f"diagnosis-problem-{index:03d}", title, severity=finding.severity.value,
            fields=(("严重程度", severity), ("诊断结论", conclusion), (cause_label, cause),
                    ("影响范围", impact), ("依据", evidence), ("确定程度", confidence),
                    ("待确认项", uncertainty), ("建议操作", display_slow_label(finding.recommendation)))))
    if len(findings) > len(sections):
        sections.append(ReportSection("diagnosis-result", "诊断展示范围",
                                      summary=_omitted(len(findings), len(sections), "findings")))
    return sections


_REQUEST_RESOURCE_METRICS = {
    "sqlserver": (("CPU 时间（自请求开始累计）", "cpu_ms", "ms"),
                  ("逻辑读取（自请求开始累计）", "logical_reads", "页"),
                  ("物理读取（自请求开始累计）", "reads", "页"),
                  ("写入计数（自请求开始累计）", "writes", "次")),
    "mysql": (("检查行数（当前语句截至采集）", "rows_examined", "行"),
              ("影响行数（当前语句截至采集）", "rows_affected", "行")),
}
def _wb_client_port(engine: str, request: dict[str, Any], session: dict[str, Any]) -> str:
    if engine == "oracle":
        port = request.get("client_port", session.get("client_port"))
        return str(port) if type(port) is int and 0 < port <= 65535 else "未知（V$SESSION.PORT 无有效值）"
    source = request.get("client_host_source") or session.get("client_host_source")
    if source == "PROCESSLIST":
        return "未单独采集（PROCESSLIST.HOST 保留原值）"
    if source == "THREADS" or "host_raw" in request or "host_raw" in session:
        return "未采集"
    return "未知（客户端主机来源未确认）"



def _sqlserver_client_port(row: dict[str, Any]) -> str:
    port, status = row.get("client_tcp_port"), row.get("client_tcp_port_status")
    if status == "AVAILABLE" and type(port) is int:
        return str(port)
    return {
        "NON_TCP": "不适用（非 TCP）",
        "NOT_PROVIDED": "未提供",
        "AMBIGUOUS": "无法唯一确认",
        "NO_MATCH": "未找到对应连接",
        "IDENTITY_INCOMPLETE": "连接生命周期未核验",
        "TRUNCATED": "连接采集已截断",
        "PERMISSION_DENIED": "功能受限（权限不足）",
        "TIMEOUT": "执行超时",
        "VERSION_UNSUPPORTED": "版本不支持",
        "FAILED": "采集失败",
        "UNKNOWN": "未知",
    }.get(str(status), "未采集")
_REQUEST_WAIT_FIELDS = {"sqlserver": "wait_type", "mysql": "current_wait", "postgresql": "wait_event", "oracle": "event"}


def _resource_counter(value: object) -> int | float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value) and value >= 0:
        return value
    return None


def _sqlserver_statement_key(row: dict[str, Any]) -> tuple[int, str, int, int] | None:
    dbid, handle = row.get("database_id"), row.get("sql_handle")
    start, end = row.get("statement_start_offset"), row.get("statement_end_offset")
    if (type(dbid) is not int or dbid <= 0 or not isinstance(handle, str)
            or re.fullmatch(r"0x(?:[0-9a-f]{2}){1,64}", handle, re.IGNORECASE) is None
            or not int(handle, 16) or type(start) is not int or start < 0 or start % 2
            or type(end) is not int or (end != -1 and (end < start or end % 2))
            or row.get("statement_sql_text_unavailable_reason") ==
            "Current statement offsets are unavailable or invalid"):
        return None
    return dbid, handle.lower(), start, end


def _sqlserver_sql_review_clues(sql: str) -> str:
    # Inspect bounded statement text, leaving quoted names, literals and comments out of the lexical hints.
    syntax = re.sub(r"/\*.*?\*/|--[^\r\n]*|'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|\[(?:\]\]|[^\]])*\]",
                    " ", sql, flags=re.DOTALL)
    if "*/" in syntax:
        return "—"
    hints = []
    if re.search(r"\bINDEX\s*\(\s*0\s*\)", syntax, re.IGNORECASE):
        hints.append("INDEX(0) 访问路径限制")
    query = re.split(r"\bOPTION\s*\(", syntax, maxsplit=1, flags=re.IGNORECASE)[0]
    joins = re.split(r"\bJOIN\b", query, flags=re.IGNORECASE)[1:]
    if any(re.search(r"\bON\b(?:(?!\b(?:WHERE|GROUP|ORDER|OPTION)\b).)*?\bCONVERT\s*\(",
                     join, re.IGNORECASE | re.DOTALL) for join in joins):
        hints.append("JOIN 条件中的 CONVERT")
    if len(joins) > 1:
        hints.append("多表 JOIN")
    for keyword in ("GROUP", "ORDER"):
        if re.search(rf"\b{keyword}\s+BY\b", syntax, re.IGNORECASE):
            hints.append(f"{keyword} BY")
    return "、".join(hints) or "—"


def _wb_sqlserver_lock_fields(details: dict[str, Any], root: dict[str, Any],
                              sid: str) -> tuple[tuple[str, str], ...]:
    return root_lock_fields(details.get("lock_resources"), root, sid)


def _sqlserver_counts(details: dict[str, Any], requests: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """Use the analyzer's tallies so HTML and JSON agree; recompute only for reports that predate them."""
    concurrency = details.get("concurrency")
    stored = concurrency if isinstance(concurrency, dict) else {}
    if isinstance(stored.get("request_status_counts"), dict) and isinstance(stored.get("wait_type_counts"), dict):
        return {key: {name: count for name, count in stored[key].items() if type(count) is int}
                for key in ("request_status_counts", "wait_type_counts")}
    return sqlserver_request_counts(requests)


def _sqlserver_status_text(details: dict[str, Any], requests: list[dict[str, Any]]) -> str:
    counts = _sqlserver_counts(details, requests)
    statuses, waits = counts["request_status_counts"], counts["wait_type_counts"]
    shown = ["RUNNABLE", "RUNNING", "SUSPENDED", *(name for name in ("SLEEPING", "BACKGROUND")
                                                   if statuses.get(name)), "UNKNOWN"]
    text = ("请求状态：" + "，".join(
        f"{'状态未知' if name == 'UNKNOWN' else display_request_status(name)} {statuses.get(name, 0)} 条" for name in shown)
        + "。等待类型（与请求状态分别统计）：" + "，".join(
            f"{label} {waits.get(key, 0)} 条" for key, label in (
                ("LOCK", "锁等待（LCK_M_*）"), ("WAITFOR", "WAITFOR"), ("OTHER", "其他等待"), ("NONE", "无等待类型")))
        + "。")
    if not _collector_complete(details, "active_requests"):
        text += "活动请求采样不完整，以上计数仅覆盖已采集的请求。"
    concurrency = details.get("concurrency")
    if isinstance(concurrency, dict) and concurrency.get("high_concurrency_explained_by_blocking") is True:
        text += "全部活动请求均位于已确认的阻塞图中；阻塞影响与高并发分别统计，不推断主机资源瓶颈。"
    return text


def _sqlserver_concurrency_section(details: dict[str, Any], policy: HumanReportPolicy) -> ReportSection | None:
    requests = _request_order(_dict_rows(details.get("all_requests")), "sqlserver", policy)
    if not requests:
        return None
    identified: dict[tuple[int, str, int, int], list[tuple[int, dict[str, Any]]]] = {}
    independent: list[list[tuple[int, dict[str, Any]]]] = []
    for index, row in enumerate(requests, 1):
        key = _sqlserver_statement_key(row)
        if key is None:
            independent.append([(index, row)])
        else:
            identified.setdefault(key, []).append((index, row))
    groups = sorted(identified.values(), key=len, reverse=True) + independent
    complete = _collector_complete(details, "active_requests")
    statuses = _sqlserver_counts(details, requests)["request_status_counts"]
    runnable = statuses["RUNNABLE"]
    yields = sum(str(row.get("wait_type") or "").upper() == "SOS_SCHEDULER_YIELD" for row in requests)

    def total(values: list[int | float | None], unit: str) -> str:
        present = [value for value in values if value is not None]
        if not present:
            return "未采集"
        coverage = f"（{len(present)}/{len(values)} 条已采集）" if len(present) != len(values) else ""
        return f"{sum(present):,} {unit}{coverage}"

    cpu = [[_resource_counter(_first(row, "cpu_ms", "cpu_time")) for _, row in members] for members in groups]
    reads = [[_resource_counter(row.get("logical_reads")) for _, row in members] for members in groups]
    leaders = []
    if identified:
        leaders.append(("可核验组中并发最多", 0))
    if complete and not independent:
        for label, totals in (("累计 CPU 最高", cpu), ("累计逻辑读最高", reads)):
            if all(value is not None for values in totals for value in values):
                leaders.append((label, max(range(len(groups)), key=lambda i: sum(
                    value for value in totals[i] if value is not None))))
    limit = min(10, policy.max_wait_rows, len(groups))
    visible = list(dict.fromkeys([*(i for _, i in leaders), *range(limit)]))[:limit]
    rows, links = [], []
    for index in visible:
        members = groups[index]
        request_index, representative = members[0]
        source_text = representative.get("statement_sql_text")
        block = _sql_block(representative, policy) if isinstance(source_text, str) and source_text else None
        excerpt = " ".join(block.content.split()) if block else ""
        database = representative.get("database_name")
        label = f"SQL {index + 1}" if index < len(identified) else f"请求 {request_index}（身份未核验）"
        if database:
            label += f" · {_human(database)}"
        if excerpt:
            label += f" · {excerpt[:120]}" + ("…" if len(excerpt) > 120 else "")
        clues = (_sqlserver_sql_review_clues(block.content)
                 if block and isinstance(source_text, str) and not representative.get("statement_sql_text_truncated")
                 and len(source_text) <= policy.max_sql_chars else "—")
        rows.append((label, str(len(members)), total(cpu[index], "ms"), total(reads[index], "页"),
                     str(sum(str(row.get("status") or "").strip().upper() == "RUNNABLE" for _, row in members)),
                     _session_id(representative) or "未知", clues))
        if request_index <= policy.max_related_sessions:
            links.append((len(rows) - 1, 5, f"#current-request-{request_index:03d}"))
    runnable_label = display_request_status("RUNNABLE")
    observed = f"本次活动请求样本 {len(requests)} 条。" + _sqlserver_status_text(details, requests)
    if yields:
        observed += f" {yields} 条记录了 SOS_SCHEDULER_YIELD。"
    scheduling = (f"{runnable_label}表示请求等待 CPU 调度，可能存在调度竞争。" if runnable else
                  f"本次样本未观测到{runnable_label}请求。")
    scheduling += " 尚未采集实例 CPU 使用率或调度器运行队列，持续 CPU 瓶颈待核验。"
    findings = "；".join(f"{label}：SQL {i + 1}（{len(groups[i])} 条请求）" for label, i in leaders if i in visible)
    if findings:
        findings += "。优先复核代表会话的执行计划、索引访问路径和 JOIN 条件。"
    quality = "活动请求采样不完整，以下统计仅覆盖可见记录。" if not complete else ""
    if independent:
        quality += f" {len(independent)} 条请求缺少可核验的语句身份，独立列示。"
    if len(leaders) < 3:
        quality += " 资源排名仅在请求采样、语句身份和对应指标完整时给出。"
    summary = (observed + " CPU 和逻辑读为样本中各请求截至采集时的累计值加总。"
               "逻辑读以页计。分组按数据库、批次句柄和语句偏移。"
               + quality + " " + _omitted(len(groups), len(visible), "SQL 分组"))
    table = ReportTable(("SQL 类别", "活动请求", "CPU 累计", "逻辑读累计", runnable_label, "代表会话", "SQL 文本核查线索"),
                        tuple(rows), tuple(links))
    fields: tuple[tuple[str, str], ...] = (("调度证据", scheduling),)
    if findings:
        fields += (("优先核查", findings),)
    return ReportSection("diagnosis-sql-concurrency", "高并发 SQL 聚合分析", summary=summary,
                         fields=fields, tables=(table,))


def _sqlserver_resource_observation(row: dict[str, Any], event: str,
                                    root: dict[str, Any] | None) -> str:
    elapsed = _resource_counter(row.get("elapsed_ms"))
    cpu = _resource_counter(_first(row, "cpu_ms", "cpu_time"))
    wait = _resource_counter(_first(row, "wait_ms", "wait_time_ms"))
    if event == "RESOURCE_SEMAPHORE":
        return "正在等待查询内存授予，持续性和原因待核实"
    if event.startswith("LCK_M_"):
        if wait is None:
            return "当前锁等待时长未采集，无法计算占比"
        return f"当前锁等待占已运行时间 {100 * wait / elapsed:.3g}%" if (
            elapsed and elapsed / 2 < wait <= elapsed) else ""
    if event == "WAITFOR" and root is not None and root.get("transaction_identity_verified") is True:
        return "主动等待；根阻塞事务已核验"
    if not event and elapsed and cpu is not None and cpu > elapsed:
        return "累计 CPU 时间超过已运行时间，可能涉及并行执行"
    if not event and elapsed and cpu is not None and elapsed / 2 < cpu <= elapsed:
        return f"累计 CPU 时间占已运行时间 {100 * cpu / elapsed:.3g}%"
    return ""


def _slow_resource_sections(report: DiagnosticReport, details: dict[str, Any],
                            policy: HumanReportPolicy) -> list[ReportSection]:
    engine = report.instance.db_type.value
    requests = _active_request_rows(report, details, policy)
    visible = requests[:policy.max_related_sessions]
    graph = blocking_view(details)
    graph = graph if isinstance(graph, dict) else {}
    children = graph.get("children")
    parents: dict[str, list[str]] = {}
    if isinstance(children, dict):
        for parent, victims in children.items():
            if isinstance(victims, list):
                for victim in victims:
                    parents.setdefault(str(victim), []).append(str(parent))
    complete, _ = _blocking_state(report, details)
    root_ids = {str(sid) for sid in graph.get("roots", [])} if complete else set()
    roots = {_session_id(row): row for row in _dict_rows(details.get("roots")) if _session_id(row) in root_ids}
    active_waits = {_session_id(row) for row in _dict_rows(details.get("active_waits"))}
    shared = details.get("shared_blocking_graph")
    if isinstance(shared, dict):
        parents = verified_blocking_parents(shared)
    request_edges = sqlserver_blocking_requests(shared) if engine == "sqlserver" and isinstance(shared, dict) else {}
    sections = []
    for index, row in enumerate(visible, 1):
        sid = _session_id(row)
        title = f"会话 {sid or '未知'}"
        request_id = _first(row, "request_id", "request")
        if request_id is not None:
            title += f" / 请求 {request_id}"
        if engine == "oracle" and row.get("sql_id"):
            title += f" / SQL_ID {row['sql_id']}"
        # Match section 03's statement-vs-batch boundary and use its request index.
        statement_missing = (engine == "sqlserver" and "statement_sql_text" not in row and
                             any(key in row for key in ("statement_start_offset", "statement_end_offset")))
        current_sql = (row.get("statement_sql_text") if "statement_sql_text" in row else
                       _first(row, "sql_text", "query", "sql_fulltext", "current_sql"))
        block = _sql_block(row, policy) if not statement_missing and current_sql else None
        excerpt = " ".join(block.content.split()) if block else ""
        excerpt = excerpt[:96] + "…" if len(excerpt) > 96 else excerpt
        rows: list[tuple[str, str]] = []
        for label, key, unit in _REQUEST_RESOURCE_METRICS.get(engine, ()):
            value = _resource_counter(_first(row, "cpu_ms", "cpu_time") if key == "cpu_ms" else row.get(key))
            display = f"{value:,} {unit}" if value is not None else "未采集"
            if key == "logical_reads" and value is not None:
                display += f"（按 8 KiB/页折合 {value * 8:,} KiB）"
            rows.append((label, display))
        event = str(row.get(_REQUEST_WAIT_FIELDS.get(engine, "")) or "")
        blockers = parents.get(sid or "", []) if engine != "sqlserver" else []
        if engine == "sqlserver":
            native_blocker = row.get("blocking_session_id")
            if type(native_blocker) is int and native_blocker > 0:
                request_key = sqlserver_request_key(row)
                if not isinstance(shared, dict) or (request_key in request_edges
                        and row.get("blocking_attribution_status") in {"OBSERVED", "CYCLE"}):
                    blockers = [str(native_blocker)]
                else:
                    status = row.get("blocking_attribution_status", "UNRESOLVED")
                    rows.append(("原生阻塞观察（待核验）", f"{native_blocker} · {status}"))
            elif type(native_blocker) is int and native_blocker < 0:
                rows.append(("特殊阻塞标识", str(native_blocker)))
        event_label = "当前等待事件"
        if engine == "oracle" and event and row.get("state") != "WAITING" and not row.get("workbench_wait_source"):
            event_label = "采样事件（当前等待未确认）"
        if engine == "mysql" and event and row.get("wait_matches_statement") != 1:
            event_label = "线程等待事件（请求关联未确认）"
        rows.append((event_label, _wb_wait(engine, row) if row.get("workbench_wait_source")
                     or row.get("workbench_innodb_lock_wait") else
                     display_slow_wait(event) if event else "未采集"))
        if engine == "sqlserver" or event_label == "当前等待事件" and event:
            wait = _resource_counter(_first(row, "wait_ms", "wait_time_ms")) if engine == "sqlserver" else None
            wait_us = row.get("workbench_wait_us") if engine == "oracle" else None
            rows.append(("当前等待时长", f"{wait:,} ms（{_duration_ms(wait)}）" if wait is not None else
                         f"{wait_us / 1000:,.3f} ms（阻塞边采样）" if type(wait_us) is int else "未采集"))
        if blockers:
            rows.append(("阻塞者", "、".join(blockers)))
        if engine == "sqlserver":
            if analysis := _sqlserver_resource_observation(row, event.upper(), roots.get(sid)):
                label = "等待说明" if event.upper() == "RESOURCE_SEMAPHORE" or (
                    event.upper().startswith("LCK_M_") and wait is None) else "资源判断"
                rows.append((label, analysis))
        elif row.get("request_kind") == "ACTIVE_WAIT" or sid is not None and sid in active_waits:
            rows.append(("请求类型", "主动等待"))
        sections.append(ReportSection(f"sql-resource-{index:03d}", title,
                                      summary=f"SQL 摘要：{excerpt}" if excerpt else "查看当前 SQL 采样详情",
                                      summary_link=f"#current-request-{index:03d}",
                                      fields=tuple(rows), collapsed=index > 3))
    return sections


_SLOW_PLAN_UNAVAILABLE = {
    "sqlserver": ("本次 Slow 诊断不采集执行计划。",
                  "dba diagnose {database_id} plan --session {session}",
                  "独立命令读取当前请求关联的缓存编译计划，不含实际算子运行统计。"),
    "oracle": ("本次 Slow 诊断不采集执行计划。",
               "dba diagnose {database_id} plan --sql-id {sql_id} --child-number {child_number}",
               "独立命令读取当前 V$SQL_PLAN 游标计划，不含 ALLSTATS LAST 行源运行统计。"),
    "postgresql": ("本次 Slow 诊断不采集执行计划。", "", ""),
    "mysql": ("本次 Slow 诊断不采集执行计划。", "", ""),
}


_WB_COUNTER_LABELS = ("CPU", "逻辑读", "物理读", "写入")
_WB_COUNTERS = {
    "sqlserver": {"CPU": ("cpu_ms", "ms"), "逻辑读": ("logical_reads", "页"),
                  "物理读": ("reads", "页"), "写入": ("writes", "次")},
}
_WB_COUNTER_STATES = {
    "mysql": {"CPU": "未采集", "逻辑读": "不支持", "物理读": "不支持", "写入": "不支持"},
    "postgresql": dict.fromkeys(_WB_COUNTER_LABELS, "不支持"),
    "oracle": dict.fromkeys(_WB_COUNTER_LABELS, "未采集"),
}
_WB_COUNTER_SCOPE = {
    "sqlserver": "CPU、读取和写入为当前请求自开始累计至采集时刻的值，不是采样区间增量。",
    "mysql": "检查行数与影响行数按原生语句事件展示。当前报告未采集单语句 CPU 和读计数。",
    "postgresql": "pg_stat_activity 不提供单条执行的 CPU 或读取计数。",
    "oracle": "CPU 和读取为会话累计值，PGA 为采样时会话占用。V$SQL 子游标累计值不作为单次执行指标。执行时长取 SQL_EXEC_START。",
}
_WB_PREVIOUS_SQL_SOURCE = {
    "sqlserver": "最近批处理 SQL（上下文参考）",
    "postgresql": "上一条 SQL（pg_stat_activity.query，会话非 active）",
    "oracle": "上一条 SQL（V$SESSION.PREV_SQL_ID）",
}
_WB_STATES = ("待开发", "未采集", "不支持")
_WB_CONTENTION_MIN_REQUESTS = 2
_WB_RESOURCE_WAITS: tuple[tuple[str, str, dict[str, str]], ...] = (
    ("CPU 调度等待", "cpu", {"sqlserver": "状态为可运行或等待 SOS_SCHEDULER_YIELD 的当前请求",
                           "oracle": "当前等待类为 Scheduler（如 resmgr:cpu quantum）的会话"}),
    ("内存授予等待", "memory", {"sqlserver": "等待 RESOURCE_SEMAPHORE 的当前请求"}),
    ("I/O 等待", "io", {"sqlserver": "等待 PAGEIOLATCH_*、WRITELOG、IO_COMPLETION 的当前请求",
                       "postgresql": "wait_event_type 为 IO 的当前会话",
                       "mysql": "当前等待为 wait/io/* 的语句",
                       "oracle": "当前等待类为 User I/O 或 System I/O 的会话"}),
)
_WB_SQLSERVER_IO_WAITS = {"WRITELOG", "IO_COMPLETION", "ASYNC_IO_COMPLETION"}


def _wb_resource_wait(engine: str, kind: str) -> Callable[[dict[str, Any]], bool] | None:
    """Database-side wait classification for current requests; None when the engine view lacks it."""
    def upper(row: dict[str, Any], key: str) -> str:
        return str(row.get(key) or "").strip().upper()

    def oracle_waiting(row: dict[str, Any], classes: set[str]) -> bool:
        return row.get("wait_class") in classes and upper(row, "state") == "WAITING"

    rules: dict[tuple[str, str], Callable[[dict[str, Any]], bool]] = {
        ("sqlserver", "cpu"): lambda row: upper(row, "status") == "RUNNABLE"
        or upper(row, "wait_type") == "SOS_SCHEDULER_YIELD",
        ("sqlserver", "memory"): lambda row: upper(row, "wait_type").startswith("RESOURCE_SEMAPHORE"),
        ("sqlserver", "io"): lambda row: upper(row, "wait_type").startswith("PAGEIOLATCH_")
        or upper(row, "wait_type") in _WB_SQLSERVER_IO_WAITS,
        ("postgresql", "io"): lambda row: upper(row, "wait_event_type") == "IO",
        ("mysql", "io"): lambda row: row.get("wait_matches_statement") == 1
        and str(row.get("current_wait") or "").startswith("wait/io/"),
        ("oracle", "cpu"): lambda row: oracle_waiting(row, {"Scheduler"}),
        ("oracle", "io"): lambda row: oracle_waiting(row, {"User I/O", "System I/O"}),
    }
    return rules.get((engine, kind))


def _wb_number(value: Any) -> float | None:
    return float(value) if type(value) in (int, float) and value >= 0 else None


def _wb_elapsed_ms(row: dict[str, Any]) -> float | None:
    elapsed = _wb_number(_first(row, "elapsed_ms", "duration_ms"))
    seconds = _wb_number(row.get("duration_seconds"))
    return elapsed if elapsed is not None else seconds * 1000 if seconds is not None else None


def _wb_counter(engine: str, row: dict[str, Any] | None, label: str) -> str:
    if row is None:
        return "—"
    counter = _WB_COUNTERS.get(engine, {}).get(label)
    if counter is None:
        return _WB_COUNTER_STATES.get(engine, {}).get(label, "不支持")
    key, unit = counter
    value = _resource_counter(_first(row, "cpu_ms", "cpu_time") if key == "cpu_ms" else row.get(key))
    return f"{value:,} {unit}" if value is not None else "未采集"


def _wb_wait(engine: str, row: dict[str, Any] | None) -> str:
    if not row:
        return "—"
    event = row.get(_REQUEST_WAIT_FIELDS.get(engine, ""))
    if event in (None, ""):
        if engine == "mysql" and row.get("workbench_innodb_lock_wait"):
            return "InnoDB 锁等待"
        return "—"
    if engine == "postgresql" and row.get("wait_event_type") == "IPC" and event == "SyncRep":
        return "IPC · SyncRep（同步复制确认等待）"
    shown = display_slow_wait(str(event))
    if engine == "oracle" and row.get("workbench_wait_source"):
        return f"{shown}（{row['workbench_wait_source']}）"
    if engine == "oracle" and row.get("state") != "WAITING":
        return f"{shown}（当前等待未确认）"
    if engine == "mysql" and row.get("wait_matches_statement") != 1:
        return f"{shown}（请求关联未确认）"
    return shown


def _oracle_workbench_wait(row: dict[str, Any], missing: str) -> str:
    if row.get("workbench_wait_source") or row.get("state") == "WAITING":
        return _wb_wait("oracle", row) if row.get("event") else (
            "NULL" if "event" in row else "未采集")
    return "" if row.get("state") is not None else "NULL" if "state" in row else missing


def _workbench_collection_state(details: dict[str, Any], collector: str) -> str:
    for row in _dict_rows(details.get("samples")):
        if row.get("collector") != collector:
            continue
        if row.get("success") is True:
            return "采样截断" if row.get("truncated") else ""
        error = row.get("database_error") or {}
        if error.get("classification") == "MONITORING_OBJECT_UNAVAILABLE":
            return "监控视图不可见"
        return {"TIMEOUT": "采集超时", "PERMISSION_DENIED": "功能受限", "CANCELLED_CONFIRMED": "查询已取消"}.get(
            str(error.get("error_category")), "采集失败")
    return "未采集"


def _oracle_lock_failure(details: dict[str, Any]) -> str:
    sample = next((row for row in _dict_rows(details.get("samples"))
                   if row.get("collector") == "blocking_locks" and row.get("success") is False), None)
    if sample is None:
        return ""
    error = sample.get("database_error") or {}
    timeout = error.get("timeout") or {}
    status = "锁明细采集超时" if error.get("error_category") == "TIMEOUT" else "锁明细采集失败"
    parts = [status, error.get("vendor_code"), timeout.get("execution_phase")]
    if type(timeout.get("effective_timeout_seconds")) is int:
        parts.append(f"有效超时 {timeout['effective_timeout_seconds']} 秒")
    return " · ".join(str(part) for part in parts if part)


def _wb_mysql_wait_limit(details: dict[str, Any], requests: list[dict[str, Any]]) -> str:
    samples = _dict_rows(details.get("samples"))
    for sample in samples:
        if sample.get("collector") != "active_requests":
            continue
        error = sample.get("database_error")
        if isinstance(error, dict) and error.get("error_category") == "PERMISSION_DENIED":
            return "权限不足"
        if sample.get("success") is False:
            return "活动请求模块采集失败"
        if sample.get("truncated"):
            return "活动请求采样被截断"
    if details.get("wait_detail_status") == "UNAVAILABLE":
        reason = str(details.get("wait_detail_reason") or "")
        if "events_waits_current consumer is disabled" in reason:
            return "等待 consumer 未启用"
        return "等待来源不可用"
    if details.get("data_visibility") in {"PARTIAL", "UNKNOWN"}:
        return "当前快照可见范围受限，等待覆盖未知"
    if not _collector_complete(details, "active_requests"):
        return "活动请求采集状态未知"
    if any(row.get("current_wait") and row.get("wait_matches_statement") != 1 for row in requests):
        return "等待与请求身份未确认"
    if details.get("wait_detail_status") == "AVAILABLE" and all(
        row.get("current_wait") and row.get("wait_matches_statement") == 1 for row in requests
    ):
        return ""
    return "等待 instrument 覆盖未知"


def _wb_sql_excerpt(engine: str, row: dict[str, Any], policy: HumanReportPolicy, limit: int = 96) -> str:
    statement_missing = (engine == "sqlserver" and "statement_sql_text" not in row and
                         any(key in row for key in ("statement_start_offset", "statement_end_offset")))
    current_sql = (row.get("statement_sql_text") if "statement_sql_text" in row else
                   _first(row, "sql_text", "query", "sql_fulltext", "current_sql"))
    block = _sql_block(row, policy) if not statement_missing and current_sql else None
    excerpt = " ".join(block.content.split()) if block else ""
    return excerpt[:limit] + "…" if len(excerpt) > limit else excerpt or "未采集"


def _wb_impact_order(visible: list[dict[str, Any]], root_ids: set[str],
                     blocked_counts: dict[str, int], parents: dict[str, list[str]],
                     *, shared: bool) -> list[int]:
    """Order current requests: root blockers, then blocked requests, then by runtime."""
    def key(index: int) -> tuple[int, float, int]:
        row = visible[index]
        sid = _session_id(row) or ""
        if blocked_counts.get(sid, 0):
            return 0, -float(blocked_counts[sid]), index
        native = _first(row, "blocking_session_id", "blocking_pid", "blocking_sid")
        if sid in parents or (not shared and native not in (None, "", 0, "0")):
            return 1, -(_wb_number(_first(row, "wait_ms", "wait_time_ms")) or 0.0), index
        return 2, -(_wb_elapsed_ms(row) or 0.0), index
    return sorted(range(len(visible)), key=key)


def _slow_workbench_sections(report: DiagnosticReport, details: dict[str, Any],
                             policy: HumanReportPolicy) -> list[ReportSection]:
    """Workbench views over already-collected Slow evidence; missing data keeps an explicit state."""
    engine = report.instance.db_type.value
    requests = _active_request_rows(report, details, policy)
    visible = requests[:policy.max_related_sessions]
    anchors = {id(row): f"#current-request-{index:03d}" for index, row in enumerate(visible, 1)}
    sessions_list = _dict_rows(details.get("all_sessions", details.get("sessions")))
    session_rows: dict[str, list[dict[str, Any]]] = {}
    for row in sessions_list:
        if (sid := _session_id(row)) is not None:
            session_rows.setdefault(sid, []).append(row)
    session_by_id = {sid: rows[0] for sid, rows in session_rows.items() if len(rows) == 1}
    oracle_unbound = set(details.get("oracle_unbound_blocker_keys") or [])
    if engine == "oracle":
        oracle_unbound.update((details.get("shared_blocking_graph") or {}).get("unresolved_nodes") or [])
    request_collection = _workbench_collection_state(details, "active_requests")
    session_collection = _workbench_collection_state(details, "active_sessions")
    metric_collection = _workbench_collection_state(details, "session_metrics")

    def session_label(sid: str) -> str:
        return (oracle_session_label(sid, session_by_id.get(sid, {}))
                if engine == "oracle" and sid not in oracle_unbound else sid)

    def oracle_request_conflict(sid: str, row: dict[str, Any]) -> bool:
        session = session_by_id.get(sid, {})
        return any(session.get(field) is not None and row.get(field) is not None and
                   session[field] != row[field] for field in ("serial_number", "logon_time"))

    requests_by_id: dict[str, list[dict[str, Any]]] = {}
    for row in requests:
        if (sid := _session_id(row)) is not None:
            requests_by_id.setdefault(sid, []).append(row)
    graph_value = blocking_view(details)
    graph = graph_value if isinstance(graph_value, dict) else {}
    root_ids = [str(root) for root in graph.get("roots", []) or []]
    raw_children = graph.get("children")
    children = {str(parent): [str(child) for child in victims]
                for parent, victims in (raw_children.items() if isinstance(raw_children, dict) else ())
                if isinstance(victims, list)}
    parents: dict[str, list[str]] = {}
    for parent, victims in children.items():
        for victim in victims:
            parents.setdefault(victim, []).append(parent)
    unresolved = {str(sid) for sid in graph.get("unresolved", []) or []}
    complete, participants = _blocking_state(report, details)
    shared = details.get("shared_blocking_graph")
    shared_present = isinstance(shared, dict)
    verified_parents = verified_blocking_parents(shared) if isinstance(shared, dict) else parents
    root_rows = {sid: row for row in _dict_rows(details.get("roots")) if (sid := _session_id(row)) is not None}

    def descendants(sid: str) -> list[str]:
        seen: list[str] = []
        pending = list(children.get(sid, []))
        while pending:
            child = pending.pop(0)
            if child not in seen and child != sid:
                seen.append(child)
                pending.extend(children.get(child, []))
        return seen

    impact = shared_impact(details)
    blocked_counts = {sid: impact.get(sid, {}).get("total", 0) for sid in children} if (
        "shared_blocking_graph" in details) else {sid: len(descendants(sid)) for sid in children}
    transactions = _dict_rows(details.get("transactions")) or _dict_rows(details.get("idle_transactions"))
    transactions_complete = _collector_complete(details, "transactions")
    mysql_evidence = details.get("mysql_blocking_evidence")
    mysql_evidence = mysql_evidence if isinstance(mysql_evidence, dict) else {}
    mysql_transactions = details.get("mysql_session_transactions")
    mysql_transactions = mysql_transactions if isinstance(mysql_transactions, dict) else {}
    mysql_tx_reasons = details.get("mysql_transaction_reasons")
    mysql_tx_reasons = mysql_tx_reasons if isinstance(mysql_tx_reasons, dict) else {}
    mysql_scope = {
        "TRUNCATED": "阻塞采样已截断，仅显示已观察的子图",
        "PERMISSION_DENIED": "权限不足，无法取得阻塞关系",
        "QUERY_FAILED": "阻塞采集失败",
        "NOT_COLLECTED": "阻塞未采集",
        "AMBIGUOUS": "阻塞身份或关系不明确",
        "PARTIAL": "会话证据不完整，仅显示已观察的子图",
    }.get(str(mysql_evidence.get("status")), "")
    mysql_innodb_wait = mysql_innodb_waits(details) if engine == "mysql" else {}
    mysql_locks = _dict_rows(mysql_evidence.get("edges"))
    pg_evidence = details.get("pg_blocking_evidence")
    pg_evidence = pg_evidence if engine == "postgresql" and isinstance(pg_evidence, dict) else {}
    pg_edges: dict[str, dict[str, list[dict[str, Any]]]] = {}
    pg_identities = pg_evidence.get("session_identities", {})
    pg_waitstart_supported = pg_evidence.get("waitstart_supported") is not False
    for edge in _dict_rows(pg_evidence.get("edges")):
        sid, blocker = edge.get("blocked_pid"), edge.get("blocker_pid")
        if type(sid) is int and type(blocker) is int:
            pg_edges.setdefault(str(sid), {}).setdefault(str(blocker), []).append(edge)
    pg_status = {"TRUNCATED": "锁采集截断，部分完整", "QUERY_FAILED": "锁采集失败",
                 "PERMISSION_DENIED": "权限不足，无法取得锁资源", "NOT_COLLECTED": "未采集锁资源",
                 "TIMEOUT": "锁采集超时", "REGISTRY_MISSING": "锁查询 Registry 文件缺失",
                 "REGISTRY_INVALID": "锁查询 Registry 校验失败", "UNSUPPORTED_VERSION": "版本不提供锁采集"}.get(
                 str(pg_evidence.get("status")), "")
    if engine == "postgresql" and not pg_waitstart_supported:
        pg_status = "；".join(filter(None, (pg_status, "PG13 无 waitstart，未展示锁等待时长")))
    if engine == "postgresql" and pg_evidence:
        known_participants = set(pg_edges) | set(children) | set(root_ids)
    else:
        known_participants = set()

    def pg_verified_row(sid: str, row: dict[str, Any]) -> dict[str, Any]:
        if sid not in known_participants:
            return row
        identity = pg_identities.get(sid, {})
        return row if backend_identity(identity, row) == IdentityStatus.MATCHED else {}

    def pg_wait_label(row: dict[str, Any] | None) -> str:
        row = row or {}
        if row.get("wait_event_type") == "Client":
            return f"客户端等待 · {row.get('wait_event') or '事件未知'}"
        if row.get("wait_event_type"):
            if row["wait_event_type"] == "IPC" and row.get("wait_event") == "SyncRep":
                return _wb_wait("postgresql", row)
            return f"{row['wait_event_type']} · {row.get('wait_event') or '事件未知'}"
        return "未知（无可见等待事件）"

    pg_resource_ids: dict[tuple[object, ...], str] = {}
    pg_resources: dict[str, dict[str, None]] = {}
    pg_lock_tag = ("locktype", "database", "relation", "page", "tuple", "virtualxid",
                   "transactionid", "classid", "objid", "objsubid")

    def pg_resource_description(lock: dict[str, Any]) -> str:
        parts = [str(lock.get("locktype") or "未知锁类型")]
        named = ".".join(str(lock[key]) for key in ("object_schema", "object_name") if lock.get(key))
        if named:
            parts.append(named)
        elif lock.get("relation") is not None:
            parts.append({"CROSS_DATABASE": "跨库 OID，仅保留原生标识",
                          "SCHEMA_METADATA_NOT_OBSERVED": "目录中的 schema 不可见",
                          "CATALOG_ROW_NOT_OBSERVED": "未观察到目录对象，可能已变化或不可见"}.get(
                              str(lock.get("object_resolution")), "对象未解析（采样不足）"))
        if lock.get("lock_database_name"):
            parts.append(str(lock["lock_database_name"]))
        for key in pg_lock_tag[1:]:
            if lock.get(key) is not None:
                parts.append(f"{key}={lock[key]}")
        return " · ".join(parts)

    def pg_lock_ref(lock: dict[str, Any]) -> str:
        tag = tuple(lock.get(key) for key in pg_lock_tag)
        description = pg_resource_description(lock)
        mode = str(lock.get("mode") or "模式未知")
        grant = lock.get("granted")
        granted = "已授予" if grant is True else "等待授予" if grant is False else "授予状态未知"
        # A tag without resource coordinates cannot identify a shared resource.
        if not any(value is not None for value in tag[1:]):
            return f"{description} · {mode} · {granted}"
        resource_id = pg_resource_ids.setdefault(tag, f"PG-L{len(pg_resource_ids) + 1:03d}")
        pg_resources.setdefault(resource_id, {})[description] = None
        return f"{resource_id} · {mode} · {granted}"

    def pg_wait_resource(sid: str) -> tuple[str, str]:
        edges = [edge for evidence in pg_edges.get(sid, {}).values() for edge in evidence]
        locks = [edge["waiting_lock"] for edge in edges if isinstance(edge.get("waiting_lock"), dict)]
        resources = list(dict.fromkeys(pg_lock_ref(lock) for lock in locks))
        durations = [verified[1] for edge in edges
                     if (verified := verified_lock_wait(edge, pg_identities.get(sid, {}))) is not None]
        wait = (f"{max(durations):,} ms" if durations else "未知") if pg_waitstart_supported else ""
        return wait, "；".join(resources[:3]) or pg_status or "未知（未取得匹配的原生锁）"

    def mysql_resources(sid: str, *, holder: bool = False) -> list[str]:
        labels: dict[str, None] = {}
        for edge in mysql_locks:
            if edge.get("edge_evidence_status") != "AVAILABLE":
                continue
            if str(edge.get("blocker_pid" if holder else "blocked_pid")) != sid:
                continue
            lock = edge.get("held" if holder else "requested")
            if not isinstance(lock, dict):
                continue
            name = ".".join(str(lock[key]) for key in ("object_schema", "object_name") if lock.get(key))
            name = lock.get("qualified_object") or name
            fields = (name, lock.get("index_name"), lock.get("partition_name"), lock.get("lock_type"),
                      lock.get("lock_mode"), lock.get("lock_status"), lock.get("lock_id"),
                      lock.get("resolution_reason"))
            text = " · ".join(str(value) for value in fields if value)
            if text:
                labels[text] = None
        return list(labels)

    def mysql_wait(sid: str, request: dict[str, Any] | None) -> tuple[str, str]:
        observed = sid in parents or sid in mysql_innodb_wait
        event = _wb_wait(engine, request)
        if observed and event != "InnoDB 锁等待":
            event = f"InnoDB 锁等待 · {event}" if event != "—" else "InnoDB 锁等待"
        tx = mysql_transactions.get(sid)
        elapsed = tx.get("innodb_lock_wait_ms") if isinstance(tx, dict) else None
        if _wb_number(elapsed) is not None:
            duration = f"{elapsed:,} ms（InnoDB）"
        elif observed:
            duration = "未知（InnoDB 事务身份或等待起点未取得）"
        else:
            duration = "—"
        return event, duration

    def pg_transaction_age(sid: str, request: dict[str, Any] | None) -> str:
        session = session_by_id.get(sid)
        if (not session or not session.get("backend_start") or not session.get("xact_start")
                or not transactions_complete):
            return "未知"
        if "pg_transaction_evidence" in details:
            verified = details["pg_transaction_evidence"].get(sid)
            if not isinstance(verified, dict):
                return "未知"
            if request is not None and any(request.get(key) != session.get(key)
                                           for key in ("backend_start", "xact_start", "datid")):
                return "未知"
            age = verified.get("transaction_age_seconds")
            return _duration_seconds(age) if _wb_number(age) is not None else "未知"
        if request is not None and any(request.get(key) != session[key]
                                       for key in ("backend_start", "xact_start")):
            return "未知"
        matches = [tx for tx in transactions if _session_id(tx) == sid]
        if len(matches) != 1 or matches[0].get("xact_start") != session["xact_start"]:
            return "未知"
        backend_start = matches[0].get("backend_start")
        if backend_start is not None and backend_start != session["backend_start"]:
            return "未知"
        age = matches[0].get("transaction_age_seconds")
        return _duration_seconds(age) if _wb_number(age) is not None else "未知"

    def request_runtime(row: dict[str, Any] | None) -> str:
        if row is None:
            return "—"
        elapsed = _wb_elapsed_ms(row)
        if elapsed is None:
            return "NULL" if engine == "oracle" and "duration_seconds" in row else "未采集"
        if engine == "oracle":
            source = row.get("duration_source")
            return (_duration_ms(elapsed) if source == "SQL_EXEC_START" else
                    f"{_duration_ms(elapsed)}（活动调用估计）" if source == "LAST_CALL_ET_ACTIVE" else
                    f"{_duration_ms(elapsed)}（来源待核验）")
        return _duration_ms(elapsed)

    def engine_metrics(row: dict[str, Any] | None, labels: tuple[str, ...]) -> dict[str, str]:
        if engine == "mysql":
            return {label: "—" if row is None else
                    f"{value:,} 行" if (value := _resource_counter(row.get(key))) is not None else "未采集"
                    for label, key in (("检查行数", "rows_examined"), ("影响行数", "rows_affected"))}
        if engine == "postgresql":
            return {"等待类型": str(row["wait_event_type"]) if row and row.get("wait_event_type") else "—"}
        if engine == "oracle":
            return {"应用模块": _human((row or {}).get("module"))}
        return {label: _wb_counter(engine, row, label) for label in labels}

    def request_for(sid: str) -> dict[str, Any] | None:
        candidates = requests_by_id.get(sid, [])
        if engine == "oracle":
            candidates = [row for row in candidates if not oracle_request_conflict(sid, row)]
        if engine == "mysql" and shared_present:
            candidates = [row for row in candidates if row.get("request_session_identity") == "MATCHED"]
        if engine == "sqlserver" and sid in parents:
            lock_rows = [row for row in candidates if str(row.get("blocking_session_id")) in parents[sid]]
            if lock_rows:
                return max(lock_rows, key=lambda row: _wb_number(_first(row, "wait_ms", "wait_time_ms")) or 0.0)
        return candidates[0] if candidates else None

    def pick(sid: str, request: dict[str, Any] | None, *keys: str) -> Any:
        if sid in oracle_unbound:
            return None
        session = (session_by_id.get(sid, {})
                   if (request or {}).get("request_session_identity") in (None, "MATCHED") else {})
        return _first(session, *keys) if _first(session, *keys) not in (None, "") else _first(request or {}, *keys)

    def blocker_of(sid: str, request: dict[str, Any] | None) -> str:
        if engine == "oracle" and request and oracle_request_conflict(sid, request):
            return "采样间身份冲突"
        if engine == "postgresql" and pg_edges.get(sid):
            confirmed = [node for node in (parents.get(sid, []) if shared_present else pg_edges[sid]) if node != "0"]
            if len(confirmed) > 1:
                return f"{len(confirmed)} 个直接阻塞者（见阻塞关系详情）"
            if confirmed:
                return confirmed[0]
            if "0" in pg_edges[sid]:
                return "预备事务（PID 0）"
            return "—"
        if shared_present and engine == "sqlserver":
            if request and request.get("blocking_attribution_status") in {"OBSERVED", "CYCLE"}:
                return str(request["blocking_session_id"])
            return "—"
        if verified_parents.get(sid):
            return "、".join(session_label(parent) for parent in verified_parents[sid])
        if engine == "oracle":
            source = request or session_by_id.get(sid, {})
            status = source.get("blocking_session_status")
            if status in {"NO HOLDER", "NOT IN WAIT"} or (status is None and source.get("state") in {
                    "WAITED KNOWN TIME", "WAITED SHORT TIME", "WAITED UNKNOWN TIME"}):
                return ""
            if (status == "VALID" and source.get("blocking_instance") is not None
                    and source.get("blocking_session") is not None):
                return f"{source['blocking_instance']}:{source['blocking_session']}（待核验）"
            if status in {"UNKNOWN", "GLOBAL", "VALID"} or parents.get(sid):
                return "阻塞者待核验"
            return "NULL" if "blocking_session_status" in source else session_collection or "未采集"
        native = _first(request or {}, "blocking_session_id", "blocking_pid", "blocking_sid")
        if shared_present:
            return "—"
        return str(native) if native not in (None, "", 0, "0") else "—"

    def session_category(sid: str, status: Any) -> str:
        if engine == "postgresql" and sid in pg_edges and sid not in parents:
            prepared_only = "0" in pg_edges[sid] and all(node == "0" for node in pg_edges[sid])
            if prepared_only:
                return "预备事务阻塞提示"
            if not shared_present:
                return "被阻塞"
            return "未知"
        if sid in parents:
            if shared_present and sid not in verified_parents:
                return "未知"
            if sid in unresolved:
                return "被阻塞"
            if sid in children:
                return "中间阻塞"
            return "直接等待者" if any(parent in root_ids for parent in parents[sid]) else "下游等待者"
        current = requests_by_id.get(sid, [])
        if engine == "sqlserver":
            blockers = [row.get("blocking_session_id") for row in current]
            if not shared_present and any(
                type(owner) is int and 0 < owner <= 32767 and str(owner) != sid for owner in blockers
            ):
                return "被阻塞"
            if any(owner not in (None, "", 0, "0") for owner in blockers) or any(
                str(row.get("wait_type") or "").upper().startswith("LCK_M_") for row in current
            ):
                return "未知"
        if sid in unresolved:
            return "未知"
        if sid in root_ids:
            return "根阻塞"
        if current:
            return "执行中"
        if complete and sid in session_by_id and (engine != "sqlserver" or str(status).strip().casefold() == "sleeping"):
            return "空闲"
        return "未知"

    def session_port(sid: str) -> str:
        rows = session_rows.get(sid, [])
        if len(rows) <= 1:
            return _sqlserver_client_port(session_by_id.get(sid, {}))
        statuses = {row.get("client_tcp_port_status") for row in rows}
        if len(statuses) == 1 and not statuses & {None, "AVAILABLE"}:
            return _sqlserver_client_port({"client_tcp_port_status": next(iter(statuses))})
        return "无法唯一确认"

    def transaction_text(sid: str, *, compact: bool = False) -> str:
        if engine == "sqlserver":
            root = root_rows.get(sid)
            if root is not None:
                state = sqlserver_root_transaction_label(root)
                if state == "未结束事务已核验" and root.get("transaction_id") is not None:
                    state += f" · {root['transaction_id']}"
                return state
            count = session_by_id.get(sid, {}).get("open_transaction_count")
            return f"会话事务计数 {count}（归属未核验）" if type(count) is int else "未采集"
        if engine == "mysql":
            if (reason := mysql_tx_reasons.get(sid)) is not None:
                return f"未知（{reason}）"
            tx = _mysql_verified_transaction(details, sid)
            if tx:
                fields = [f"未结束事务 {_human(tx['trx_id'])}（已核验）"]
                if compact:
                    return fields[0]
                if tx.get("trx_state"):
                    fields.append(str(tx["trx_state"]))
                if tx.get("trx_started"):
                    fields.append(f"起点 {_local_time(tx['trx_started'])}")
                age = tx.get("transaction_age_seconds")
                fields.append(f"已持续 {_duration_seconds(age)}" if _wb_number(age) is not None else "事务年龄未知")
                fields.extend(f"{label} {tx[key]}" for label, key in (
                    ("锁定表", "trx_tables_locked"), ("锁定行", "trx_rows_locked"), ("修改行", "trx_rows_modified")
                ) if _wb_number(tx.get(key)) is not None)
                return " · ".join(fields)
            return "本次未取得已核验的事务" if transactions_complete else "事务采集受限或未执行"
        if engine == "postgresql":
            session = session_by_id.get(sid, {})
            native_idle = str(session.get("state") or "").startswith("idle in transaction")
            age = pg_transaction_age(sid, request_for(sid))
            if age != "未知":
                return f"未结束事务 · 已持续 {age}"
            pg_tx_reasons = details.get("pg_transaction_reasons")
            if isinstance(pg_tx_reasons, dict) and pg_tx_reasons.get(sid):
                return f"未知（{pg_tx_reasons[sid]}）"
            if native_idle:
                return "事务归属未核验"
            if (transactions_complete and _collector_complete(details, "active_sessions")
                    and session.get("state") and "xact_start" in session and session["xact_start"] is None
                    and not any(_session_id(tx) == sid for tx in transactions)):
                return "未观测到未结束事务"
            return "未知"
        if engine == "oracle":
            def verified_oracle_text(row: dict[str, Any]) -> str:
                text = f"未结束事务 {_human(row.get('transaction_id'))}（已核验）"
                if compact:
                    return text
                started = row.get("transaction_start_time")
                if started not in (None, ""):
                    text += f" · 起点 {_local_time(started)}"
                age = row.get("transaction_age_seconds")
                if _wb_number(age) is not None:
                    text += f" · 已持续 {_duration_seconds(age)}"
                return text

            if sid in oracle_unbound:
                return "事务归属未核验"
            root = root_rows.get(sid, {})
            if root:
                if (root.get("transaction_identity_verified") is True
                        and root.get("transaction_id") not in (None, "")):
                    return verified_oracle_text(root)
                return "事务归属未核验"
            verified_map = details.get("oracle_verified_transactions")
            verified = verified_map.get(sid) if isinstance(verified_map, dict) else None
            if (isinstance(verified, dict) and verified.get("transaction_identity_verified") is True
                    and verified.get("transaction_id") not in (None, "")):
                return verified_oracle_text(verified)
            return "事务归属未核验"
        rows = [row for row in transactions if _session_id(row) == sid]
        if rows:
            txid = _first(rows[0], "transaction_id", "trx_id", "xid")
            age = _first(rows[0], "transaction_age_seconds", "age_seconds")
            text = f"未结束事务 {_human(txid)}" if txid is not None else "未结束事务"
            if _wb_number(age) is not None:
                text += f" · 已持续 {_duration_seconds(age)}"
            return text + (f"（共 {len(rows)} 条事务记录）" if len(rows) > 1 else "")
        open_count = _first(session_by_id.get(sid, {}), "open_transaction_count", "open_tran")
        if type(open_count) is int and open_count > 0:
            return f"会话报告 {open_count} 个未结束事务，未关联到事务明细"
        return "未观测到未结束事务" if transactions_complete else "未采集"

    def previous_sql(sid: str, *, copy_sample: bool = False) -> tuple[str, str]:
        """Return (source, text) only from collectors that bind the text to this exact session."""
        root = root_rows.get(sid, {})
        session = session_by_id.get(sid, {})
        text: Any = None
        if engine == "sqlserver":
            last = root.get("last_sql")
            text = next((item for item in last if isinstance(item, str) and item), None) \
                if isinstance(last, list) else None
        elif engine == "postgresql":
            text = root.get("last_query") or (session.get("query") if session.get("state") not in
                                              (None, "", "active") else None)
        elif engine == "oracle":
            text = root.get("previous_sql")
        elif engine == "mysql":
            label = "上一条可见历史 SQL（会话上下文，事务归属未证实）"
            verified_last = root.get("last_sql")
            if (isinstance(verified_last, str) and verified_last
                    and str(root.get("processlist_id")) == sid
                    and type(root.get("thread_id")) is int
                    and root.get("last_sql_identity_status") in (None, "MATCHED")):
                block = _sql_block({"sql_text": verified_last, "session_id": sid}, policy, copy_sample=copy_sample)
                if block:
                    event_id = root.get("last_sql_event_id")
                    suffix = f" · Event {event_id}" if type(event_id) is int else ""
                    return (f"上一条 SQL（历史记录，不是当前执行语句；事务归属未证实）{suffix}",
                            block.copy_content or block.content)
            reason = root.get("last_sql_reason")
            if isinstance(reason, str) and reason not in {
                "MySQL current snapshots do not prove the last completed SQL",
                "未采集历史记录",
            }:
                return f"{label} · {reason}", "未采集"
            return "上一条 SQL", "未采集"
        if isinstance(text, str) and text:
            block = _sql_block({"sql_text": text, "session_id": sid}, policy, copy_sample=copy_sample)
            return _WB_PREVIOUS_SQL_SOURCE[engine], (block.copy_content or block.content) if block else "未采集"
        if engine == "mysql" or (engine in {"sqlserver", "oracle"} and sid not in root_rows):
            return ("最近批处理 SQL（上下文参考）" if engine == "sqlserver" else "上一条 SQL"), "未采集"
        return ("最近批处理 SQL（上下文参考）" if engine == "sqlserver" else "上一条 SQL"), "未采集"

    influential = sorted(children, key=lambda sid: (-blocked_counts[sid], sid))
    priority_ids = [str(row["session_id"]) for row in _dict_rows(details.get("priority_candidates"))
                    if row.get("session_id") is not None][:3]
    ordered = list(dict.fromkeys([
        *root_ids, *priority_ids, *influential, *(child for root in root_ids for child in descendants(root)),
        *parents, *(sid for row in (*requests, *sessions_list) if (sid := _session_id(row)) is not None),
    ]))
    shown = ordered[:policy.max_related_sessions]
    oracle_victims = {row.get("session_key"): row for row in _dict_rows(details.get("blocked_victims"))}
    identity_labels = {
        "oracle": (("Oracle INST_ID", "inst_id"), ("Oracle SID", "sid"),
                   ("SERIAL#", "serial_number"), ("登录时间", "logon_time")),
        "mysql": (("MySQL PROCESSLIST_ID", "processlist_id"), ("THREAD_ID", "thread_id")),
        "postgresql": (("PostgreSQL PID", "pid"), ("datid", "datid")),
        "sqlserver": (("登录时间", "login_time"),),
    }.get(engine, ())

    def request_wait(sid: str, request: dict[str, Any] | None) -> str:
        if engine == "postgresql" and sid in pg_edges:
            return pg_wait_resource(sid)[0] or "不支持"
        if engine == "mysql":
            return mysql_wait(sid, request)[1]
        if engine == "oracle":
            source = request or (session_by_id.get(sid, {}) if sid not in oracle_unbound else {})
            if source.get("workbench_wait_source"):
                wait_us = source.get("workbench_wait_us")
            elif source.get("state") == "WAITING":
                wait_us = source.get("current_wait_us")
            else:
                return "" if source.get("state") is not None else session_collection or "未采集"
            return f"{wait_us / 1000:,.3f} ms" if type(wait_us) is int and wait_us >= 0 else (
                "NULL" if "current_wait_us" in source else "未采集")
        wait = _wb_number(_first(request or {}, "wait_ms", "wait_time_ms")) if engine == "sqlserver" else None
        return f"{wait:,.0f} ms" if wait is not None else "不适用" if request is None else "未采集"

    list_rows: list[tuple[str, ...]] = []
    detail_rows: list[tuple[str, ...]] = []
    detail_links: list[tuple[int, int, str]] = []
    states: list[str] = []
    for row_index, sid in enumerate(shown):
        request = request_for(sid)
        session = session_by_id.get(sid, {})
        if engine == "postgresql":
            session = pg_verified_row(sid, session)
            request = pg_verified_row(sid, request or {}) or None
        status = _first(session, "status", "state", "session_status", "state_name")
        if engine == "mysql":
            status = _first(session, "command_name") or status
        category = session_category(sid, status)
        graph_role = shared_root_role(details, sid)
        if graph_role:
            category = graph_role
        elif category == "根阻塞" and not complete and (shared_present or engine in {"mysql", "postgresql"}):
            category = "根阻塞候选"
        if engine == "oracle" and sid in oracle_unbound:
            session = {}
            request = None
            status = None
        ip = pick(sid, request, "client_net_address", "client_addr", "client_ip", "host_ip")
        client = _human(ip) if ip not in (None, "") else "未采集"
        pg_ip, pg_port, pg_endpoint, pg_host = (postgresql_client_source(session) if engine == "postgresql"
                                               else ("", "", "", ""))
        if engine == "postgresql":
            client = pg_endpoint
        metrics = engine_metrics(request, _WB_COUNTER_LABELS[:3]) if engine != "oracle" else {}
        if engine == "postgresql":
            metrics = {"事务年龄": ("未知" if sid in known_participants and not session
                                    else pg_transaction_age(sid, request)), **metrics}
        if engine == "oracle":
            metrics["应用模块"] = _human(pick(sid, request, "module"))
        oracle_no_request = (engine == "oracle" and request is None and
                             (session.get("status") == "INACTIVE" or
                              (session.get("status") == "ACTIVE" and "sql_id" in session and not session["sql_id"])))
        runtime = request_runtime(request)
        if engine == "oracle" and request is None:
            conflict = any(oracle_request_conflict(sid, row) for row in requests_by_id.get(sid, []))
            runtime = ("采样间身份冲突" if conflict else request_collection or
                       ("" if oracle_no_request else "未观测到请求"))
        values = {
            "Session": sid, "状态": _human(status) if status not in (None, "") else "未采集",
            "用户": _human(pick(sid, request, "login_name", "usename", "user_name", "username",
                              "processlist_user", "user")),
            "主机": _human(pick(sid, request, "host_name", "client_hostname", "machine", "host_raw",
                              "processlist_host")),
            "客户端": client,
            "程序": _human(pick(sid, request, "program_name", "application_name", "program")),
            "运行时间": runtime,
            **metrics,
            "等待事件": _wb_wait(engine, request), "阻塞者": blocker_of(sid, request),
        }
        values = {key: "未采集" if value == "—" and key in {"用户", "主机", "程序"} else value
                  for key, value in values.items()}
        if engine == "mysql":
            values["等待事件"] = mysql_wait(sid, request)[0]
        elif engine == "oracle":
            values["等待事件"] = _oracle_workbench_wait(request or session, session_collection or "未采集")
        elif engine == "postgresql":
            values["等待事件"] = pg_wait_label(request or session)
            values.update({"用户": _human(session.get("usename")), "主机": pg_host,
                           "程序": _human(session.get("application_name"))})
        states.append("blocked" if sid in participants and complete and category != "未知" else
                      "observed-blocking" if sid in participants or category == "被阻塞" else
                      "clear" if complete and category != "未知" else "partial")
        root_current = root_rows.get(sid, {}).get("current_sql") if engine == "mysql" and not request else None
        if isinstance(root_current, str) and root_current:
            sql_source = "当前 SQL"
            sql_text = _wb_sql_excerpt(engine, {"sql_text": root_current}, policy, 240)
        elif request is not None and not (engine == "mysql" and session.get("command_name") == "Sleep"):
            sql_source, sql_text = "当前 SQL", _wb_sql_excerpt(engine, request, policy, 240)
        elif engine == "mysql" and session.get("command_name") == "Sleep" and request is not None:
            sql_source, sql_text = "上一条 SQL（历史记录，不是当前执行语句）", _wb_sql_excerpt(engine, request, policy, 240)
        else:
            sql_source, sql_text = (("SQL", "未采集") if engine == "postgresql" and sid in known_participants and not session
                                    else previous_sql(sid))
        port_text = ((_sqlserver_client_port(request) if request and
                      request.get("request_session_identity") not in (None, "MATCHED") else session_port(sid))
                     if engine == "sqlserver" else
                     pg_port if engine == "postgresql" else
                     _wb_client_port(engine, request or {}, session))
        wait_resource = (request or {}).get("wait_resource")
        wait_display = request_wait(sid, request)
        if engine == "mysql":
            wait_resource = "；".join(mysql_resources(sid)[:3]) or (mysql_scope or "未取得原生锁对象" if sid in parents else None)
        if engine == "postgresql" and sid in pg_edges:
            _, wait_resource = pg_wait_resource(sid)
        tx_text = ("未知" if engine == "postgresql" and sid in known_participants and not session
                   else transaction_text(sid))
        database = _human(session.get("datname") if engine == "postgresql" else
                          pick(sid, request, "database_name", "datname", "processlist_db", "db"))
        request_status = _human(_first(request or {}, "status", "state", "state_name", "command_name"))
        if engine == "oracle" and request is None:
            request_status = runtime
        sql_summary = " ".join(sql_text.split())
        if len(sql_summary) > 96:
            sql_summary = sql_summary[:96] + "…"
        tx_compact = transaction_text(sid, compact=True) if tx_text != "未知" else tx_text
        list_rows.append((*values.values(), database, sql_summary, wait_display, tx_compact, request_status, category))
        oracle_details = tuple(_human(pick(sid, request, key))
                               for key in ("osuser", "client_process", "module", "action")) if engine == "oracle" else ()
        pg_details = (pg_endpoint, _local_time(session.get("backend_start")), _local_time(session.get("xact_start"))) \
            if engine == "postgresql" else ()
        if request is not None and (anchor := anchors.get(id(request))) is not None:
            detail_links.append((row_index, 14, anchor))
        history_source, history_text = ("", "")
        if (sql_source == "当前 SQL" and (request or {}).get("request_session_identity") in (None, "MATCHED")
                and (engine != "postgresql" or session)):
            history_source, history_text = previous_sql(sid)
        text_evidence = sql_text_evidence_label(request) if request is not None and sql_source == "当前 SQL" else None
        if isinstance(root_current, str) and root_current:
            copy_sql = str(redact(root_current))
        elif request is not None:
            has_offsets = engine == "sqlserver" and any(key in request for key in
                         ("statement_start_offset", "statement_end_offset"))
            sampled = (_sql_block(request, policy, copy_sample=True)
                       if not has_offsets or "statement_sql_text" in request else None)
            copy_sql = (sampled.copy_content or "") if sampled else ""
        else:
            copy_sql = previous_sql(sid, copy_sample=True)[1] if sql_text not in _WB_STATES else ""
        history_copy = previous_sql(sid, copy_sample=True)[1] if history_text and history_text not in _WB_STATES else ""
        identity_fields = tuple(_local_time(session.get(key)) if label == "登录时间" else _human(session.get(key))
                                for label, key in identity_labels)
        detail_rows.append((
            sid, values["状态"],
            database,
            values["用户"], values["主机"],
            pg_ip if engine == "postgresql" else _human(ip) if ip not in (None, "") else "未采集", port_text,
            values["程序"], values["运行时间"], values["等待事件"],
            wait_display,
            _human(wait_resource) if wait_resource not in (None, "") else "—",
            values["阻塞者"], tx_text, sql_source, sql_text, *oracle_details, *pg_details,
            history_source, history_text, text_evidence or "", request_status, category, copy_sql, history_copy,
            *identity_fields))
    metrics_headers = tuple(engine_metrics(None, _WB_COUNTER_LABELS[:3])) if engine != "oracle" else ("应用模块",)
    if engine == "postgresql":
        metrics_headers = ("事务年龄", *metrics_headers)
    session_summary = _omitted(len(ordered), len(shown), "sessions") if len(shown) < len(ordered) else ""
    oracle_headers = ("操作系统用户", "客户端 OS 进程", "应用模块", "应用动作") if engine == "oracle" else ()
    pg_headers = ("数据库观测对端", "后端起点", "事务起点") if engine == "postgresql" else ()
    if engine == "postgresql":
        session_summary += " 客户端地址为数据库观察到的连接对端，可能经过 NAT、代理或连接池。"
    if engine == "mysql" and shown:
        session_summary += " threads.PROCESSLIST_HOST 不提供源端口；历史来源不明时不解析。"
    sections = [
        ReportSection("wb-sessions", "活跃会话", summary=session_summary.strip(), tables=(ReportTable(
            ("Session", "状态", "用户", "主机", "客户端", "程序", "运行时间", *metrics_headers,
             "等待事件", "阻塞者", "数据库", "SQL 摘要", "等待时长", "事务状态", "请求状态", "分类"),
            tuple(list_rows), row_states=tuple(states)),) if list_rows else ()),
        ReportSection("wb-session-details", "会话详情", tables=(ReportTable(
            ("会话", "状态", "数据库", "用户", "客户端主机", "客户端 IP", "客户端源端口", "程序", "运行时间",
             "等待事件", "等待时长", "等待资源", "阻塞者", "事务", "SQL 来源", "SQL 文本",
             *oracle_headers, *pg_headers, "上一条 SQL 来源", "上一条 SQL", "当前 SQL 采样证据", "请求状态", "阻塞角色",
             "SQL 复制文本", "上一条 SQL 复制文本", *(label for label, _ in identity_labels)),
            tuple(detail_rows), cell_links=tuple(detail_links)),) if detail_rows else ()),
    ]
    sections.append(ReportSection(
        "wb-session-identities", "会话身份",
        fields=tuple((sid, session_label(sid)) for sid in ordered if session_label(sid) != sid),
        detail_fields=tuple((sid, "未核验") for sid in sorted(oracle_unbound))))

    if engine == "postgresql":
        for section_index, section in enumerate(sections[:2]):
            if not section.tables:
                continue
            table = section.tables[0]
            removable = {"主机", "客户端主机"}
            if not pg_waitstart_supported:
                removable.add("等待时长")
            indexes = [i for i, label in enumerate(table.headers)
                       if label not in removable or (label not in {"等待时长"} and any(row[i] for row in table.rows))]
            sections[section_index] = replace(section, tables=(replace(table,
                headers=tuple(table.headers[i] for i in indexes),
                rows=tuple(tuple(row[i] for i in indexes) for row in table.rows),
                cell_links=tuple((r, indexes.index(c), link) for r, c, link in table.cell_links if c in indexes)),))

    def attributed_current_sql(row: dict[str, Any]) -> bool:
        sid = _session_id(row) or ""
        if engine == "oracle" and sid in oracle_unbound:
            return False
        if engine != "mysql" or not shared_present:
            return True
        if row.get("request_session_identity") != "MATCHED":
            return False
        owner = session_by_id.get(sid, {})
        return owner.get("command_name") != "Sleep"

    order = sorted(range(len(visible)), key=lambda index: _execution_order(engine, visible[index]), reverse=True)
    sql_rows: list[tuple[str, ...]] = []
    sql_links: list[tuple[int, int, str]] = []
    sql_sort: list[tuple[str, str]] = []
    unverified_sql: list[tuple[str, ...]] = []
    shown_rank = 0
    oracle_sql_headers = ("SQL ID", "会话累计 CPU", "会话 PGA", "会话累计物理读", "会话累计逻辑读")

    def session_metric(row: dict[str, Any], key: str, unit: str) -> str:
        value = _resource_counter(row.get(key))
        return f"{value:,} {unit}" if value is not None else (
            "NULL" if key in row else metric_collection or "未关联会话样本")

    for index in order:
        row = visible[index]
        sid = _session_id(row) or "未知"
        request_id = _first(row, "request_id", "request")
        session_identity = (oracle_session_label(sid, row)
                            if engine == "oracle" and sid not in oracle_unbound else session_label(sid))
        identity = f"{session_identity} / {_human(request_id)}" if request_id is not None else session_identity
        source = " / ".join(_human(value) for value in (
            pick(sid, row, "host_name", "client_hostname", "machine", "host_raw", "processlist_host"),
            pick(sid, row, "program_name", "application_name", "program")) if value not in (None, ""))
        excerpt = _wb_sql_excerpt(engine, row, policy)
        if not attributed_current_sql(row):
            kind = ("历史 SQL" if engine == "mysql" and row.get("request_session_identity") == "MATCHED"
                    else "待核验请求 SQL")
            unverified_sql.append((kind, identity, excerpt, str(row.get("request_session_identity") or "UNVERIFIED")))
            continue
        shown_rank += 1
        request_status = _human(_first(row, "status", "state", "state_name", "command_name"))
        sql_metrics = tuple(engine_metrics(row, _WB_COUNTER_LABELS).values())
        wait_event = _wb_wait(engine, row)
        if engine == "oracle":
            request_status = _human(row.get("session_status") or "ACTIVE")
            wait_event = _oracle_workbench_wait(row, "未采集")
            sql_metrics = (_human(row.get("sql_id")),
                           session_metric(row, "session_cpu_ms", "ms"),
                           session_metric(row, "session_pga_bytes", "B"),
                           session_metric(row, "session_physical_reads", "块"),
                           session_metric(row, "session_logical_reads", "块"))
        duration = _execution_order(engine, row)
        sql_sort.append((str(index + 1), "" if duration < 0 else str(duration)))
        sql_rows.append((str(shown_rank), excerpt, identity,
                         request_runtime(row), request_status, *sql_metrics,
                         wait_event, blocker_of(sid, row), request_wait(sid, row), source or "未采集"))
        sql_links.append((shown_rank - 1, 1, f"#current-request-{index + 1:03d}"))
    sections.append(ReportSection(
        "wb-sql-list", "当前执行 SQL", summary=(
            _WB_COUNTER_SCOPE.get(engine, "")
            + (_sqlserver_status_text(details, requests) if engine == "sqlserver" and not any(
                finding.title == "HIGH_CONCURRENCY" for finding in report.findings) else "")
            + (" " + _omitted(len(requests), len(visible), "active requests")
               if len(requests) > len(visible) else "")) if sql_rows else "本次采样没有当前活动 SQL。",
        detail_fields=tuple(sql_sort),
        tables=(ReportTable(("排序", "SQL 摘要", "Session / Request", "执行时间",
                             "会话状态" if engine == "oracle" else "请求状态",
                             *(oracle_sql_headers if engine == "oracle" else engine_metrics(None, _WB_COUNTER_LABELS)),
                             "等待事件", "阻塞者", "等待时长", "执行来源"), tuple(sql_rows),
                            cell_links=tuple(sql_links)),) if sql_rows else ()))
    if unverified_sql:
        sections.append(ReportSection(
            "wb-unverified-sql", "未归属当前 SQL 的请求文本",
            summary="下面保留的是原始请求文本。线程或身份没对上的语句不是根会话当前 SQL；Sleep 会话上的文本只代表历史执行过的 SQL。",
            tables=(ReportTable(("归属", "Session / Request", "SQL 文本", "身份状态"), tuple(unverified_sql)),)))

    victims_by_root = {sid: descendants(sid) for sid in root_ids}
    for number, sid in enumerate(root_ids[:5], 1):
        request = request_for(sid)
        if engine == "postgresql":
            request = pg_verified_row(sid, request or {}) or None
        if engine == "oracle" and sid in oracle_unbound:
            request = None
            status = root_rows.get(sid, {}).get("status")
        else:
            status = (_first(session_by_id.get(sid, {}), "command_name") if engine == "mysql" else None) or (
                _first(request or {}, "status", "state") or
                _first(session_by_id.get(sid, {}), "status", "state") or root_rows.get(sid, {}).get("status"))
        resources = list(dict.fromkeys(
            str(victim_request["wait_resource"]) for victim in victims_by_root[sid]
            if (victim_request := request_for(victim)) and victim_request.get("wait_resource")))
        fields: list[tuple[str, str]] = [
            ("会话", sid), ("当前状态", _human(status) if status not in (None, "") else "未采集"),
            ("影响会话数", str(blocked_counts.get(sid, 0))), ("事务", transaction_text(sid)),
            ("用户", _human(pick(sid, request, "login_name", "usename", "user_name", "username", "processlist_user"))),
            ("客户端主机", _human(pick(sid, request, "host_name", "client_hostname", "machine", "host_raw"))),
            ("客户端 IP", _human(pick(sid, request, "client_net_address", "client_addr", "client_ip"))),
            ("程序", _human(pick(sid, request, "program_name", "application_name", "program"))),
            ("锁等待资源（原始值）", "、".join(resources[:5]) if resources else
             "未采集" if engine == "sqlserver" else "不支持"),
            *(_wb_sqlserver_lock_fields(details, root_rows.get(sid, {}), sid) if engine == "sqlserver" else
              (("锁对象（库 / 表 / 索引）", "未采集"), ("锁模式", "未采集"))),
        ]
        if engine == "mysql":
            action = root_rows.get(sid, {}).get("manual_action")
            action = action if isinstance(action, dict) else {}
            replacements = {
                "当前状态": _human(pick(sid, request, "command_name") or status),
                "影响会话数": f"{blocked_counts.get(sid, 0)}",
                "锁等待资源（原始值）": "；".join(mysql_resources(sid, holder=True)[:5]) or "未取得原生持有锁资源",
            }
            fields = [(label, replacements.get(label, value)) for label, value in fields
                      if label not in {"锁对象（库 / 表 / 索引）", "锁模式"}]
            fields += [
                ("根证据", "根阻塞候选（已观察子图）" if not complete else "采样根阻塞会话"),
                ("直接影响", str(len(set(children.get(sid, []))))),
                ("间接影响", str(len(set(victims_by_root[sid]) - set(children.get(sid, []))))),
                ("证据范围", mysql_scope or "仅限本次顺序采样"),
                ("只读核查", " ".join(action.get("read_only_checks") or ())),
                ("处置风险", str(action.get("transaction_risk") or "")),
            ]
        blocks: tuple[ReportCodeBlock, ...] = ()
        link = None
        if engine == "sqlserver":
            fields.append(("客户端源端口", session_port(sid)))
        if engine == "mysql" and shared_present:
            current_sql = root_rows.get(sid, {}).get("current_sql")
            if current_sql:
                fields.append(("当前 SQL", _wb_sql_excerpt(engine, {"sql_text": current_sql}, policy, 160)))
                if request is not None and request.get("sql_text") == current_sql:
                    link = anchors.get(id(request))
        elif request is not None:
            fields.append(("当前 SQL", _wb_sql_excerpt(engine, request, policy, 160)))
            link = anchors.get(id(request))
        source, text = (("SQL", "未采集") if engine == "postgresql" and sid in known_participants
                        and not pg_verified_row(sid, session_by_id.get(sid, {})) else previous_sql(sid))
        if engine == "sqlserver":
            fields.append(("最近批处理来源", "sys.dm_exec_connections.most_recent_sql_handle；"
                           "仅作参考，不一定就是拿锁的 SQL。"))
        if text in _WB_STATES:
            fields.append((source, text))
        else:
            blocks = (ReportCodeBlock(source, text, "sql", copy_content=previous_sql(sid, copy_sample=True)[1]),)
        if engine == "postgresql":
            pg_root = root_rows.get(sid, {})
            action = pg_root.get("manual_action", {})
            root_ip, root_port, root_endpoint, root_host = postgresql_client_source(pg_root)
            tx_age = pg_root.get("transaction_age_seconds")
            root_fields = {
                "当前状态": _human(pg_root.get("state")),
                "事务": (f"未结束事务 · 已持续 {_duration_seconds(tx_age)}" if _wb_number(tx_age) is not None
                         else transaction_text(sid)),
                "用户": _human(pg_root.get("usename")),
                "客户端主机": root_host,
                "客户端 IP": root_ip,
                "程序": _human(pg_root.get("application_name")),
            }
            holder_locks = [edge["blocking_lock"] for edges in pg_edges.values() for group in edges.values()
                            for edge in group if str(edge.get("blocker_pid")) == sid and edge.get("relation_type") == "HARD"
                            and isinstance(edge.get("blocking_lock"), dict)]
            fields = [(label, root_fields.get(label, value)) for label, value in fields
                      if label not in {"锁对象（库 / 表 / 索引）", "锁模式", "锁等待资源（原始值）"}
                      and (label != "客户端主机" or root_host)]
            if not pg_root.get("backend_start") and sid in {str(pid) for pid in graph.get("identity_conflicts", [])}:
                fields = [(label, value) for label, value in fields if label != "当前 SQL"]
                blocks, link = (), None
            fields.extend((
                ("数据库", _human(pg_root.get("datname"))),
                ("客户端源端口", root_port),
                ("数据库观测对端", root_endpoint),
                ("来源说明", "数据库观察到的连接对端，可能经过 NAT、代理或连接池。"),
                ("锁等待资源", "；".join(dict.fromkeys(pg_lock_ref(lock) for lock in holder_locks[:5]))
                 or pg_status or "未取得可匹配的持有锁"),
                ("根证据", "采样根阻塞会话" if complete else "根阻塞候选（已观察子图）"),
                ("当前等待", pg_wait_label(pg_root)),
                ("后端起点", _human(pg_root.get("backend_start"))),
                ("事务起点", _human(pg_root.get("xact_start"))),
                ("直接影响", str(pg_root.get("direct_blocked_count", "未知"))),
                ("间接影响", str(pg_root.get("indirect_blocked_count", "未知"))),
                ("证据范围", "仅限本次采样" if complete else "部分完整，计数仅覆盖已观察子图"),
                ("只读核查", " ".join(action.get("read_only_checks", ()))),
                ("处置风险", str(action.get("transaction_risk", ""))),
            ))
        if engine == "oracle" and "oracle_lock_resources" in details:
            oracle_root = root_rows.get(sid, {})
            fields = [(label, value) for label, value in fields if label in {"会话", "影响会话数", "当前状态"}]
            fields.extend((label, _human(oracle_root[key])) for label, key in (
                ("用户", "username"), ("操作系统用户", "osuser"), ("客户端主机", "machine"),
                ("客户端 OS 进程", "client_process"),
                ("客户端程序", "program"), ("应用模块", "module"), ("应用动作", "action"),
                ("客户端标识", "client_identifier"), ("服务名称", "service_name"),
                ("登录时间", "logon_time"), ("当前等待", "event"),
                ("直接影响", "direct_blocked_count"), ("间接影响", "indirect_blocked_count"),
            ) if oracle_root.get(key) not in (None, ""))
            port = oracle_root.get("client_port")
            if type(port) is int and 1 <= port <= 65535:
                fields.append(("客户端源端口", str(port)))
            if str(sid) in oracle_unbound:
                present = {label for label, _value in fields}
                fields.extend((label, "未采集") for label in
                              ("用户", "客户端主机", "客户端程序", "登录时间") if label not in present)
            if (oracle_root.get("transaction_identity_verified") is True
                    and oracle_root.get("transaction_id") not in (None, "")):
                fields.append(("事务", f"未结束事务 {oracle_root['transaction_id']}"))
                if oracle_root.get("transaction_start_time") not in (None, ""):
                    fields.append(("事务起点", _human(oracle_root["transaction_start_time"])))
                age = oracle_root.get("transaction_age_seconds")
                if _wb_number(age) is not None:
                    fields.append(("未结束事务年龄", _duration_seconds(age)))
            else:
                fields.append(("事务", "事务归属未核验"))
            current = oracle_root.get("current_sql")
            previous = oracle_root.get("previous_sql")
            oracle_sql = _sql_block({"sql_text": current or previous}, policy, copy_sample=True)
            label = "当前 SQL" if current else "上一条 SQL（会话上下文）"
            truncated = oracle_root.get("current_sql_truncated" if current else "previous_sql_truncated")
            if truncated:
                label += " · 已截断"
            blocks = (replace(oracle_sql, title=label, collapsed=False),) if oracle_sql else ()
            link = None
        shared_row = impact.get(sid)
        shared_partial = ("shared_blocking_graph" in details
                          and (shared_row or {}).get("root_status") != "OBSERVED_ROOT")
        if shared_row:
            counts = {"影响会话数": shared_row["total"], "直接影响": shared_row["direct"],
                      "间接影响": shared_row["indirect"]}
            fields = [(label, str(counts[label]) if label in counts else value) for label, value in fields]
            displayed = {label for label, _ in fields}
            fields.extend((label, str(count)) for label, count in counts.items() if label not in displayed)
        graph_role = shared_root_role(details, sid)
        root_label = ("根阻塞会话" if graph_role == "根阻塞" else
                      "根阻塞候选" if graph_role == "根阻塞候选" else
                      "根阻塞候选" if shared_partial or (engine in {"mysql", "postgresql", "oracle"} and not complete)
                      else "根阻塞会话")
        if not any(label == "根证据" for label, _value in fields):
            fields.append(("根证据", "根阻塞候选（已观察子图）" if root_label == "根阻塞候选" else "采样根阻塞会话"))
        if root_label == "根阻塞候选" and not any(label == "影响口径" for label, _value in fields):
            fields.append(("影响口径", "已观察子图，不是已确认阻塞人数"))
        sections.append(ReportSection(f"wb-root-blocker-{number:03d}", f"{root_label} {sid}",
                                      fields=tuple(fields), code_blocks=blocks, summary_link=link,
                                      summary="查看该会话的当前执行 SQL" if link else ""))
    victim_rows: list[tuple[str, ...]] = []
    victim_links: list[tuple[int, int, str]] = []
    roots_by_victim: dict[str, set[str]] = {}
    for candidate_root, victims in victims_by_root.items():
        for victim in victims:
            roots_by_victim.setdefault(victim, set()).add(candidate_root)
    root_of = {victim: next(iter(roots)) if len(roots) == 1 else "UNKNOWN（多个候选根）"
               for victim, roots in roots_by_victim.items()}
    native_victims = [sid for sid in pg_edges if not shared_present or "0" in pg_edges[sid]]
    victims = list(dict.fromkeys([*roots_by_victim, *parents, *native_victims]))
    oracle_locks: dict[str, list[str]] = {}
    for lock in _dict_rows(details.get("oracle_lock_resources")):
        key = f"{lock.get('inst_id')}:{lock.get('blocked_sid')}"
        label = (f"{lock.get('lock_type')} ({lock.get('lock_id1')}, {lock.get('lock_id2')}) · "
                 f"持有模式 {lock.get('held_mode')} / 请求模式 {lock.get('request_mode')}")
        if lock.get("object_name"):
            label += " · " + ".".join(str(lock[field]) for field in
                                      ("database_name", "object_schema", "object_name") if lock.get(field))
        elif lock.get("candidate_table"):
            label += f" · 等待 SQL 候选（未核验） {lock['candidate_schema']}.{lock['candidate_table']}"
        oracle_locks.setdefault(key, []).append(label)
    for sid in victims[:policy.max_blocked_requests]:
        request = request_for(sid)
        wait_ms = _wb_number(_first(request or {}, "wait_ms", "wait_time_ms")) if engine == "sqlserver" else None
        status = _first(request or {}, "status", "state") or _first(session_by_id.get(sid, {}), "status", "state")
        event = _wb_wait(engine, request)
        wait_display = f"{wait_ms:,.0f} ms" if wait_ms is not None else "未采集"
        resource = _human((request or {}).get("wait_resource")) if (request or {}).get("wait_resource") \
            else "未采集" if engine == "sqlserver" else "不支持"
        root_reference = root_of.get(sid, "—")
        if engine == "oracle" and "oracle_lock_resources" in details:
            oracle_victim = oracle_victims.get(sid, {})
            event = _human(oracle_victim["event"]) if oracle_victim.get("event") else ""
            wait_us = oracle_victim.get("lock_wait_us")
            wait_display = f"{wait_us / 1000:,.3f} ms" if type(wait_us) is int else ""
            resource = "；".join(oracle_locks.get(sid, [])[:3])
        if engine == "mysql":
            event, wait_display = mysql_wait(sid, request)
            resource = "；".join(mysql_resources(sid)[:3]) or "未取得原生锁对象"
        if (not complete and root_reference not in ("—", "", None)
                and "候选" not in str(root_reference)):
            root_reference = f"{root_reference}（候选）"
        if engine == "postgresql" and sid in pg_edges:
            event = pg_wait_label(request or session_by_id.get(sid))
            wait_display, resource = pg_wait_resource(sid)
        victim_rows.append((sid, _human(status) if status not in (None, "") else "未采集", event,
                            wait_display, resource,
                            blocker_of(sid, request), root_reference,
                            "查看当前 SQL" if request is not None and id(request) in anchors else "未采集"))
        if request is not None and (anchor := anchors.get(id(request))) is not None:
            victim_links.append((len(victim_rows) - 1, 7, anchor))
    if victim_rows and engine != "postgresql":
        confirmed_scope = not shared_present or complete
        victim_title = "下游被阻塞会话" if confirmed_scope else "下游会话（已观察子图）"
        sections.append(ReportSection("wb-blocked-sessions", victim_title, tables=(ReportTable(
            ("Session", "状态", "等待事件", "等待时长", "等待资源", "直接阻塞者", "根阻塞者", "当前 SQL"),
            tuple(victim_rows), cell_links=tuple(victim_links),
            row_states=tuple("blocked" if confirmed_scope else "observed-blocking" for _ in victim_rows)),)))
    if engine == "oracle":
        notes = []
        if isinstance(shared, dict):
            native_only = [
                (oracle_session_label(str(row["blocker"]), row["native"], side="blocker"),
                 oracle_session_label(str(row["blocked"]), row["native"], side="blocked"),
                 f"待核验 · {row['status']}")
                for row in shared["native_edges"] if row["status"] != "OBSERVED"
            ]
            observations = _dict_rows(details.get("oracle_unbound_session_observations"))
            if observations:
                native_only.extend(
                    (str(row.get("session_key")), "独立会话样本",
                     "未用于阻塞身份 · SERIAL# {serial} · {user} · {logon}".format(
                         serial=row.get("serial_number"), user=row.get("username"), logon=row.get("logon_time")))
                    for row in observations)
            if native_only:
                native_rows = tuple(native_only[:policy.max_wait_rows])
                sections.append(ReportSection(
                    "wb-oracle-native-blocking", "Oracle 原生阻塞观察（待核验）",
                    summary=_omitted(len(native_only), len(native_rows), "blocking nodes"),
                    tables=(ReportTable(("阻塞端", "等待端", "身份状态"), native_rows),)))
        if details.get("oracle_lock_evidence_reason") or _oracle_lock_failure(details):
            notes.append(("锁明细采集", _oracle_lock_failure(details)
                          or _human(details["oracle_lock_evidence_reason"])))
        if resolution := oracle_lock_resolution_summary(_dict_rows(details.get("oracle_lock_resources"))):
            notes.append(("表名解析", resolution))
        if any(not (root.get("current_sql") or root.get("previous_sql")) for root in root_rows.values()):
            notes.append(("根会话 SQL", "部分会话未取得可绑定的 SQL 文本。各会话的原因见诊断 JSON。"))
        if notes:
            sections.append(ReportSection("wb-oracle-lock-notes", "Oracle 证据说明", fields=tuple(notes)))
    if engine == "postgresql" and (pg_edges or pg_status):
        edge_rows = []
        labels = {"HARD": "硬阻塞（已授予冲突锁）", "SOFT": "软阻塞（等待队列前序）", "UNKNOWN": "未知"}
        for sid, edges in pg_edges.items():
            for blocker, edge in ((blocker, edge) for blocker, group in edges.items() for edge in group):
                waiting_lock = edge.get("waiting_lock")
                held = edge.get("blocking_lock")
                status = next((str(edge[key]) for key in ("blocker_identity_status", "blocked_identity_status")
                               if edge.get(key) == "IDENTITY_CONFLICT"), "")
                edge_rows.append((sid, "预备事务（PID 0）" if blocker == "0" else blocker,
                                  status or labels.get(str(edge.get("relation_type")), "未知"),
                                  pg_lock_ref(waiting_lock) if isinstance(waiting_lock, dict) else "未取得",
                                  pg_lock_ref(held) if isinstance(held, dict) else "未取得",
                                  str(edge.get("reason") or "同一原生资源的冲突锁"),
                                  _local_time(edge.get("edge_sampled_at"))))
                if edge.get("relation_type") == "UNKNOWN":
                    for match in _dict_rows(edge.get("lock_matches")):
                        edge_rows.append((sid, blocker, "待核验（其他匹配证据）", pg_lock_ref(match["waiting_lock"]),
                                          pg_lock_ref(match["blocking_lock"]), str(edge.get("reason") or ""),
                                          _local_time(edge.get("edge_sampled_at"))))
        edge_rows = list(dict.fromkeys(edge_rows))
        lock_tables: list[ReportTable] = []
        if edge_rows:
            links = tuple((index, column, f"#pg-lock-{resource_id.lower()}")
                          for index, row in enumerate(edge_rows) for column in (3, 4)
                          if (resource_id := row[column].partition(" · ")[0]) in pg_resources)
            lock_tables.append(ReportTable(("等待者", "原生阻塞者", "关系", "原生等待资源", "阻塞者锁证据",
                                            "证据说明", "采样时刻"), tuple(edge_rows), cell_links=links))
        context_rows = list(dict.fromkeys((sid, pg_lock_ref(lock)) for lock in _dict_rows(pg_evidence.get("locks"))
                            if (sid := str(lock.get("pid"))) in children and lock.get("locktype") == "relation"
                            and lock.get("granted") is True
                            and backend_identity(pg_identities.get(sid, {}), lock) == IdentityStatus.MATCHED))
        if context_rows:
            lock_tables.append(ReportTable(("阻塞者", "已授予关系锁（会话上下文）"),
                                           tuple(context_rows[:policy.max_wait_rows])))
        if pg_resources:
            lock_tables.append(ReportTable(
                ("锁资源 ID", "原生锁资源及对象解析"),
                tuple((resource_id, "；".join(descriptions)) for resource_id, descriptions in pg_resources.items()),
                row_ids=tuple(f"pg-lock-{resource_id.lower()}" for resource_id in pg_resources),
            ))
        limitations: tuple[tuple[str, str], ...] = (
            (("锁采集说明", str(pg_evidence["reason"])),) if pg_evidence.get("reason") else ())
        if context_rows:
            limitations += (("关系锁上下文", "仅供复核，不能据此把 transactionid 等待归因到表或业务行。"
                             + _omitted(len(context_rows), min(len(context_rows), policy.max_wait_rows), "关系锁")),)
        sections.append(ReportSection(
            "wb-pg-blocking-edges", "锁资源与原生阻塞边",
            summary="。".join(filter(None, (pg_status, "原始返回顺序、并行重复及完整边证据见同次 JSON",
                                           "阻塞图部分完整" if not complete else ""))),
            fields=limitations, tables=tuple(lock_tables), collapsed=True))
        tree_rows: list[tuple[str, ...]] = []
        root_names = set(root_ids)
        tree_edge_ids: Iterable[str] = () if "shared_blocking_graph" in details else pg_edges
        tree_ids = list(dict.fromkeys([*root_ids, *children, *tree_edge_ids, *parents]))
        for sid in tree_ids[:policy.max_related_sessions]:
            peer = pg_verified_row(sid, session_by_id.get(sid, {}))
            _, _, endpoint, hostname = postgresql_client_source(peer)
            graph_role = shared_root_role(details, sid)
            role = (graph_role or ("中间阻塞" if sid in children and (sid in parents or sid in pg_edges)
                                   else "等待者"))
            tree_parents = (parents.get(sid, []) if "shared_blocking_graph" in details
                            else list(dict.fromkeys([*pg_edges.get(sid, {}), *parents.get(sid, [])])))
            tree_roots = sorted(roots_by_victim.get(sid, set()) | ({sid} if sid in root_names else set()))
            root_attribution = ("待核验" if not complete or not peer else
                                "、".join(tree_roots) + ("（多个候选根）" if len(tree_roots) > 1 else "")
                                if tree_roots else "未知")
            wait_text, resource = pg_wait_resource(sid) if sid in pg_edges else ("", "")
            tx = transaction_text(sid) if peer else "未知"
            sql = _wb_sql_excerpt(engine, peer, policy, 240) if peer.get("query") else ""
            if sql == "未采集":
                sql = ""
            tree_rows.append((sid, role, _human(peer.get("usename")), _human(peer.get("datname")), endpoint,
                              _human(peer.get("application_name")), _human(peer.get("state")), pg_wait_label(peer),
                              wait_text, tx, str(blocked_counts.get(sid, 0)), hostname,
                              _human(peer.get("backend_start")), _human(peer.get("xact_start")),
                              "、".join("0（预备事务）" if pid == "0" else pid for pid in tree_parents),
                              root_attribution, resource, ("当前 SQL" if peer.get("state") == "active" else "上一条 SQL"),
                              sql, "已核验" if peer else "身份待核验",
                              ",".join(children.get(sid, []))))
        sections.append(ReportSection(
            "wb-pg-tree", "阻塞关系",
            summary=_omitted(len(tree_ids), len(tree_rows), "会话"),
            fields=(("阻塞图", "完整" if complete else "部分完整或待核验"),
                    ("锁资源", pg_status or ("已采集" if pg_evidence.get("status") == "AVAILABLE" else "未知")),
                    ("事务证据", "已采集，逐会话校验" if transactions_complete else "受限或未执行")),
            tables=(ReportTable(("PID", "角色", "用户", "数据库", "数据库观测对端", "程序", "状态", "等待事件",
                                 "锁等待时长", "事务年龄", "影响会话数", "客户端主机", "后端起点", "事务起点",
                                 "直接阻塞者", "根归属", "锁资源", "SQL 来源", "SQL 文本", "身份", "子节点"),
                                tuple(tree_rows)),) if tree_rows else ()))
        key_transactions = tuple((row[0], row[1], row[9], row[13]) for row in tree_rows
                                 if row[1] in {"根阻塞", "根阻塞候选", "中间阻塞"} and row[13] != "—"
                                 and row[9].startswith("未结束事务"))[:policy.max_transactions]
        if key_transactions:
            sections.append(ReportSection("wb-pg-key-transactions", "关键未结束事务", collapsed=True,
                tables=(ReportTable(("PID", "角色", "事务年龄", "事务起点"), key_transactions),)))
    if engine == "mysql" and mysql_evidence:
        observed_counts = tuple(
            (label, str(count) if complete else f"已观测 {count}，总数未知" if count else "未知")
            for label, count in (
                ("阻塞关系数", sum(len(set(ids)) for ids in children.values())),
                ("受阻会话数", len(parents)),
            )
        )
        sections.append(ReportSection(
            "wb-mysql-blocking-evidence", "MySQL 阻塞证据范围",
            summary=mysql_scope or "按唯一等待会话统计。",
            fields=observed_counts +
                   ((("采集说明", str(mysql_evidence["reason"])),) if mysql_evidence.get("reason") else ()),
        ))

    blocked_now = sum(1 for row in requests
                      if (_session_id(row) or "") in parents or
                      _first(row, "blocking_session_id", "blocking_pid", "blocking_sid") not in (None, "", 0, "0"))
    if shared_present:
        blocked_now = (sum(row.get("blocking_attribution_status") in {"OBSERVED", "CYCLE"} for row in requests)
                       if engine == "sqlserver" else len({edge["blocked"] for edge in graph["edges"]
                                                           if edge["status"] in {"OBSERVED", "CYCLE"}}))
    elif engine == "postgresql" and pg_evidence:
        blocked_now = len(pg_edges)
    root_label = "根阻塞候选" if shared_present and not complete else "根阻塞"
    concurrency = f"被阻塞 {blocked_now} · {root_label} {len(root_ids)}"
    if engine in {"mysql", "postgresql"} and not complete:
        concurrency = f"已观测受阻 {blocked_now} · 总数未知" if blocked_now else "受阻会话总数未知"
        if mysql_innodb_wait:
            concurrency += f" · InnoDB LOCK WAIT：{len(mysql_innodb_wait)} 个已核验会话"
        if engine == "postgresql" and (lock_waits := details.get("concurrency", {}).get("lock_wait_sessions")):
            concurrency += f" · 已观测锁等待 {lock_waits} 个会话"
    if isinstance(shared, dict) and (
        complete or engine != "mysql" and (engine != "postgresql" or shared.get("native_edges"))
    ):
        if isinstance(blocking_counts := shared.get("blocking_counts"), dict):
            concurrency += " · " + blocking_counts_summary(blocking_counts)
        if not complete:
            concurrency += " · 仅统计已观测关系"
    if engine == "sqlserver":
        statuses = _sqlserver_counts(details, requests)["request_status_counts"]
        concurrency += "".join(
            f" · {'状态未知' if name == 'UNKNOWN' else display_request_status(name)} {statuses.get(name, 0)}"
            for name in ("RUNNABLE", "RUNNING", "SUSPENDED", "UNKNOWN"))
    request_source = "active_sessions" if engine == "postgresql" else "active_requests"
    requests_complete = _collector_complete(details, request_source)
    wait_limit = _wb_mysql_wait_limit(details, requests) if engine == "mysql" else ""
    if engine == "postgresql" and any(row.get("state") is None for row in sessions_list):
        wait_limit = "会话状态可见性受限"
    if engine == "oracle" and any(row.get("state") is None for row in requests):
        wait_limit = "等待状态未知"
    wait_complete = requests_complete and not wait_limit
    contention: list[str] = []
    resource_fields: list[tuple[str, str]] = []
    resource_notes: list[tuple[str, str]] = []
    for label, kind, note in _WB_RESOURCE_WAITS:
        predicate = _wb_resource_wait(engine, kind)
        if predicate is None:
            resource_fields.append((label, "不支持"))
            resource_notes.append((label, "当前会话视图不提供该类等待"))
            continue
        count = sum(1 for row in requests if predicate(row))
        if wait_complete:
            wait_count_display = f"{count} 个请求"
        elif engine == "sqlserver":
            wait_count_display = "未采集"
        elif count:
            wait_count_display = f"已观察 {count} 个请求（部分证据）"
        else:
            wait_count_display = "未知"
        resource_fields.append((label, wait_count_display))
        if scope_note := note.get(engine):
            resource_notes.append((label, scope_note))
        if wait_complete and count >= _WB_CONTENTION_MIN_REQUESTS:
            contention.append(f"{label} {count} 个请求")
    if not requests_complete:
        judgement = "活动请求采样不完整，暂不判断数据库资源压力。"
    elif wait_limit:
        judgement = f"等待信息不全（{wait_limit}），这次快照判断不了整体竞争情况。"
    elif contention:
        judgement = (f"看到资源竞争迹象：{'，'.join(contention)}。"
                     "请结合主机 CPU、内存、IO 监控再核实，单次快照判断不了是否为容量瓶颈。")
    else:
        judgement = "当前没看到明显的资源竞争。"
    sections.append(ReportSection("wb-resources", "数据库内部资源", summary=judgement, fields=(
        *resource_fields, ("并发", f"{len(requests)} 个活动请求" if requests_complete or engine == "sqlserver" else
                           f"已观察 {len(requests)} 个活动请求（部分证据）" if requests else "未知"),
        ("区间增量", "未采集"),
    ), detail_fields=(
        *resource_notes, ("并发", concurrency),
    )))
    idle_candidates = [row for row in sessions_list
                       if str(row.get("state") or "").startswith("idle in transaction")]
    idle_complete = requests_complete and all(row.get("state") is not None for row in sessions_list)
    signals: dict[str, tuple[tuple[str, str, str], ...]] = {
        "sqlserver": (("内存授予", "未采集", f"Slow 不采集；可运行 dba diagnose {report.instance.id} memory-grant"),),
        "postgresql": (("idle in transaction", str(len(idle_candidates)) if idle_complete
                        else f"已观察 {len(idle_candidates)}（部分采样）" if idle_candidates else "未知",
                        "pg_stat_activity 会话状态。已核验事务记录另计。"),
                       ("WAL / 复制槽保留", "未采集", "Slow 不采集；见 disk-growth、replication 诊断")),
    }
    engine_signals = signals.get(engine, ())
    sections.append(ReportSection("wb-engine-signals", "数据库引擎专项信号", fields=tuple(
        (name, state) for name, state, _ in engine_signals),
        detail_fields=tuple((name, note) for name, _, note in engine_signals)))

    evidence: tuple[tuple[str, str], ...]
    if root_ids:
        evidence = (("根阻塞会话" if complete else "根阻塞候选", "、".join(root_ids)),)
        if engine == "sqlserver":
            evidence += tuple((f"会话 {sid} · 事务", transaction_text(sid)) for sid in root_ids)
    else:
        longest = max((value for row in requests if (value := _wb_elapsed_ms(row)) is not None), default=None)
        waiting = sum(1 for row in requests if
                      (engine != "oracle" or row.get("state") == "WAITING")
                      and (engine != "mysql" or row.get("wait_matches_statement") == 1)
                      and _wb_wait(engine, row) != "—")
        evidence = (("活动请求", str(len(requests)) if requests_complete or engine == "sqlserver" else
                     f"已观察 {len(requests)}（部分证据）" if requests else "未知"),
                    ("最长运行", _duration_ms(longest) if longest is not None else "未采集"),
                    ("等待中请求", str(waiting) if wait_complete or engine == "sqlserver" else
                     f"已观察 {waiting}（部分证据）" if waiting else "未知"))
    sections.append(ReportSection("wb-primary-evidence", "关键证据", fields=evidence))

    top_rows: list[tuple[str, ...]] = []
    mysql_preferred: list[str] = []
    if engine == "mysql" and mysql_evidence.get("status") == "TRUNCATED":
        _relations, mysql_preferred = _mysql_truncated_overview(details)
    for sid in dict.fromkeys([*mysql_preferred, *root_ids]):
        counts = impact.get(sid, {})
        direct = counts.get("direct", len(set(children.get(sid, []))))
        total = counts.get("total", blocked_counts.get(sid, direct))
        indirect = counts.get("indirect", total - direct)
        role = ("根阻塞候选（事务已核验）" if sid in mysql_preferred else
                shared_root_role(details, sid) or ("根阻塞" if complete else "根阻塞候选 · 复核身份"))
        scope = "" if complete else "（已观测）"
        top_rows.append((str(len(top_rows) + 1), sid, role,
                         f"直接 {direct} · 间接 {indirect} · 总影响 {total}{scope}"))
    graph_members = set(children) | set(parents) | unresolved | set(mysql_preferred) | oracle_unbound
    independents: list[tuple[float, str, bool]] = []
    for transaction in transactions:
        raw_sid = transaction.get("trx_mysql_thread_id") if engine == "mysql" else _session_id(transaction)
        age = _wb_number(_first(transaction, "transaction_age_seconds", "age_seconds"))
        if raw_sid is None or str(raw_sid) in graph_members or age is None or age <= 30 * 60:
            continue
        sid = str(raw_sid)
        if engine == "oracle":
            verified = _oracle_transaction_bound(details, sid, transaction)
        elif engine == "mysql":
            verified = bool(_mysql_verified_transaction(details, sid))
        elif engine == "postgresql":
            verified = sid in (details.get("pg_transaction_evidence") or {})
        else:
            verified = transaction.get("transaction_identity_verified") is True
        independents.append((age, sid, complete and verified))
    for age, sid, verified in sorted(independents, reverse=True):
        role = "独立未结束事务" if verified else "复核事务归属" if complete else "复核事务与阻塞关系"
        top_rows.append((str(len(top_rows) + 1), sid, role, _duration_seconds(age)))
    sections.append(ReportSection("wb-top-impact", "优先排查会话", tables=(ReportTable(
        ("排序", "Session", "类型", "影响"), tuple(top_rows)),) if top_rows else ()))
    if engine == "mysql" and mysql_evidence.get("status") == "TRUNCATED":
        sections.append(ReportSection("wb-mysql-overview-scope", "阻塞采集范围",
                                      summary="阻塞采集达到行数上限"))
    capacity = details.get("session_capacity") or {}
    if engine == "oracle" and "status" in capacity:
        if "pdb_overview" in capacity:
            overview = oracle_pdb_fields(capacity)
            sections.append(ReportSection("wb-pdb-overview", "PDB 会话概览", summary=oracle_pdb_summary(capacity),
                                          fields=tuple((k, v) for k, v, _ in overview),
                                          detail_fields=tuple((k, note) for k, _, note in overview)))
        oracle_metrics = oracle_capacity_fields(capacity)
        sections.append(ReportSection("wb-session-capacity", "会话容量",
                                      fields=tuple((k, v) for k, v, _ in oracle_metrics),
                                      detail_fields=tuple((k, note) for k, _, note in oracle_metrics)))
        return sections
    total = capacity.get("total")
    maximum = capacity.get("maximum")
    if isinstance(maximum, str):
        maximum = "不限" if maximum.strip().upper() == "UNLIMITED" else maximum.strip() or None
    capacity_state = _workbench_collection_state(details, "session_capacity") if engine == "oracle" else session_collection
    count_scope = str(capacity.get("scope", ""))
    total_label = "总会话数" if engine == "oracle" else "已观测总会话数"
    if engine == "oracle" and total is None and session_collection in {"", "采样截断"}:
        count_scope += f" · 已观测用户会话 {len(sessions_list)}"
    if capacity.get("total_partial") or total is None and session_collection == "采样截断":
        count_scope += " · 采样截断"
    sections.append(ReportSection("wb-session-capacity", "会话容量", fields=(
        (total_label, str(total) if total is not None else capacity_state or "未知"),
        ("数据库最大会话数", str(maximum) if maximum is not None else capacity_state or "未知"),
    ), detail_fields=((total_label, count_scope),
                      ("数据库最大会话数", str(capacity.get("source", ""))))))
    return sections


def _native_plan_guidance(engine: str, row: dict[str, Any], sid: str,
                          policy: HumanReportPolicy) -> str:
    """Text only: no Adapter, connection or execution capability is accepted here."""
    if engine == "sqlserver":
        if not sid.isdigit() or not 0 < int(sid) <= 32767:
            return "UNKNOWN：缺少可信会话身份，不能生成计划命令。"
        return ("SELECT r.session_id, r.request_id, p.query_plan FROM sys.dm_exec_requests AS r "
                "CROSS APPLY sys.dm_exec_query_plan(r.plan_handle) AS p "
                f"WHERE r.session_id = {int(sid)}; "
                "缓存编译计划；人工核对 request_id、plan_handle 和 query_hash，快照后会话可能变化。"
                "权限：2022+ VIEW SERVER PERFORMANCE STATE；旧版 VIEW SERVER STATE。")
    if engine == "oracle":
        sql_id, child = row.get("sql_id"), row.get("child_number")
        if not isinstance(sql_id, str) or not re.fullmatch(r"[0-9a-z]{13}", sql_id) or type(child) is not int or child < 0:
            return "UNKNOWN：SQL_ID / CHILD_NUMBER 不完整，不能生成精确游标计划命令。"
        return (f"SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY_CURSOR('{sql_id}', {child}, 'TYPICAL')); "
                "当前游标缓存计划，非实际执行统计；人工核对实例、容器及游标是否仍存在。"
                "权限：DBMS_XPLAN 及所需 V$SQL_PLAN/V$SESSION/V$SQL/V$SQL_PLAN_STATISTICS_ALL 只读可见性，"
                "缺少时由 DBA 评估，Toolkit 不授权。")
    if engine not in {"mysql", "postgresql"}:
        return "UNKNOWN：未支持的数据库类型。"
    if skip_reason := plan_reference_skip_reason(row):
        return skip_reason
    block = _sql_block(row, policy)
    if block is None or "已截断" in block.title:
        return "UNKNOWN：SQL 缺失或截断，不能生成完整计划命令。"
    text = block.content.strip().rstrip(';').rstrip()
    try:
        check_sql(text, DatabaseType(engine))
    except ValidationError:
        return "UNKNOWN：SQL 未通过只读单语句检查，不能生成计划命令。"
    if not re.match(r"(?is)^(SELECT|WITH)\b", text):
        return "UNKNOWN：只为只读 SELECT/WITH 生成参考命令。"
    prefix = "EXPLAIN FORMAT=JSON " if engine == "mysql" else "EXPLAIN (FORMAT JSON) "
    return (prefix + text + "; 估算计划，非捕获执行的实际计划；不得添加 ANALYZE。"
            "在原数据库人工核对版本、对象 SELECT 权限、参数和脱敏占位符；用户函数仍需人工审查。")


def _slow_plan_status_section(report: DiagnosticReport, details: dict[str, Any],
                              policy: HumanReportPolicy) -> ReportSection:
    engine = report.instance.db_type.value
    requests = _active_request_rows(report, details, policy)
    visible = requests[:policy.max_related_sessions]
    graph_value = blocking_view(details)
    graph = graph_value if isinstance(graph_value, dict) else {}
    root_ids = {str(root) for root in graph.get("roots", []) or []}
    raw_children = graph.get("children")
    parents: dict[str, list[str]] = {}
    for parent, victims in (raw_children.items() if isinstance(raw_children, dict) else ()):
        for victim in victims if isinstance(victims, list) else ():
            parents.setdefault(str(victim), []).append(str(parent))
    blocked_counts = {str(_session_id(row)): count for row in _dict_rows(details.get("roots"))
                      if type(count := _first(row, "blocked_session_count", "blocked_count")) is int}
    for influence in _dict_rows(graph.get("influence")):
        blocked_counts[str(influence["session_id"])] = influence["downstream_blocked_count"]
    if "shared_blocking_graph" in details:
        blocked_counts = {sid: row["total"] for sid, row in shared_impact(details).items()}
    top = _wb_impact_order(visible, root_ids, blocked_counts, parents,
                           shared="shared_blocking_graph" in details)[:5]
    _, command, scope = _SLOW_PLAN_UNAVAILABLE.get(engine, ("", "", ""))
    plan_state = "未采集"
    rows: list[tuple[str, ...]] = []
    links: list[tuple[int, int, str]] = []
    for rank, request_index in enumerate(top, 1):
        index = request_index + 1
        row = visible[request_index]
        sid = _session_id(row) or "未知"
        guidance = _native_plan_guidance(engine, row, sid, policy)
        request_id = _first(row, "request_id", "request")
        if engine == "oracle":
            sql_id, child = row.get("sql_id"), row.get("child_number")
            sql_identity = (f"SQL_ID {sql_id} / CHILD_NUMBER {child}"
                            if sql_id and type(child) is int else "SQL_ID 或 CHILD_NUMBER 未采集")
            plan_identity = "未采集"
            access = (command.format(database_id=report.instance.id, sql_id=sql_id, child_number=child)
                      if sql_id and type(child) is int else "无法建立计划身份：SQL_ID 或 CHILD_NUMBER 未采集")
        elif engine == "sqlserver":
            query_hash = row.get("query_hash")
            sql_identity = f"query_hash {query_hash}" if query_hash else "query_hash 未采集"
            plan_hash = row.get("query_plan_hash")
            plan_identity = f"query_plan_hash {plan_hash}" if plan_hash else "未采集"
            access = (command.format(database_id=report.instance.id, session=sid)
                      if sid.isdigit() else "无法建立计划身份：会话 ID 未采集")
        else:
            sql_identity = str(_first(row, "query_id", "digest", "sql_id") or "执行身份未采集")
            plan_identity = "未采集"
            access = ("未生成计划参考" if guidance == PLAN_REFERENCE_SKIP_REASON else
                      "DBA 使用右侧原生命令人工获取估算计划")
        identity = f"{sid} / {_human(request_id)}" if request_id is not None else sid
        rows.append((str(rank), _wb_sql_excerpt(engine, row, policy), identity, sql_identity, plan_identity,
                     plan_state, plan_state,
                     f"{access}（{scope}）" if scope and access.startswith("dba ") else access,
                     guidance))
        links.append((rank - 1, 1, f"#current-request-{index:03d}"))
    summary = (f"显示 {len(rows)} / {len(requests)} 条请求。执行前请先核对 SQL 身份和权限。")
    table = ReportTable(("排序", "SQL 摘要", "Session / Request", "SQL 标识", "计划标识", "计划状态",
                         "运行统计", "独立获取方式", "原生命令（仅文本，人工审核执行）"), tuple(rows), cell_links=tuple(links))
    return ReportSection("plan-status", "当前 SQL 执行计划", summary=summary if rows else
                         "本次采样没有当前活动 SQL，不展示历史 SQL 的执行计划。",
                         tables=(table,) if rows else ())


def _sync_sections(sync: dict[str, Any], limit: int) -> list[ReportSection]:
    def show(value: Any) -> str:
        return "未知" if value is None else str(value)

    def group(row: dict[str, Any], keys: str) -> str:
        return " / ".join(show(row.get(key)) for key in keys.split())

    cfg = sync["settings"]
    affected = len(sync["affected_pids"])
    impact = f"{affected} 个会话" if sync["lock_complete"] else f"已确认 {affected} 个，锁证据不完整"
    summary = (f"同步复制确认等待 {len(sync['waiters'])} 个会话，最长 SQL 运行时间 "
               f"{_duration_ms(sync['max_sql_ms'])}，锁影响 {impact}。")
    selected = sync["waiters"][:limit]
    omitted = len(sync["waiters"]) - len(selected)
    note = f"另有 {omitted} 个等待会话见配套 JSON。" if omitted else ""
    tables = [ReportTable(("PID", "数据库", "SQL 运行时间", "锁源头", "直接 / 间接影响"),
                          tuple((str(w["pid"]), show(w["datname"]), _duration_ms(w["duration_ms"]),
                                 {True: "是", False: "否", None: "未确认"}[w["is_root"]],
                                 group(w, "direct_count indirect_count")) for w in selected))]
    if sync["senders"]:
        tables.append(ReportTable(
            ("PID / 应用 / 地址", "状态 / 同步角色 / 优先级", "发送 / 写入 / 刷盘 / 回放 LSN",
             "分段字节差（发送 / 写入 / 刷盘 / 回放）", "写入 / 刷盘 / 回放延迟", "最近反馈"),
            tuple((group(p, "pid application_name client_addr"), group(p, "state sync_state sync_priority"),
                   group(p, "sent_lsn write_lsn flush_lsn replay_lsn"),
                   group(p, "send_bytes write_bytes flush_bytes replay_bytes") +
                   ("（位置顺序不一致）" if p.get("inconsistent") else ""),
                   group(p, "write_lag flush_lag replay_lag"), show(p.get("reply_time"))) for p in sync["senders"])))
    overview = [ReportSection("wb-sync-overview", "同步复制确认等待", summary=summary)] if sync["attention"] else []
    return overview + [ReportSection("wb-sync-rep", "同步复制确认等待", summary=sync["observation"] + note,
                          fields=(("复制采集", sync["status"]), ("工具会话 synchronous_commit / 来源",
                                   group(cfg, "synchronous_commit commit_source")),
                                  ("实例 synchronous_standby_names / 来源", group(cfg, "synchronous_standby_names standby_source")),
                                  ("策略 / 所需数量", group(sync, "strategy required")),
                                  ("当前 WAL", show(cfg["current_lsn"])), ("注意事项", sync["caution"]),
                                  ("延迟说明", "这里的延迟不是等待时长，也不能用来估算追上需要多久。")),
                          tables=tuple(tables))]


def _slow_sections(report: DiagnosticReport, incident: IncidentSummary,
                   details: dict[str, Any], policy: HumanReportPolicy) -> list[ReportSection]:
    sections: list[ReportSection] = [_recovery_section(incident, details, report.scenario,
                                                       report.instance.db_type.value, report)]
    sections.extend(_slow_problem_sections(report, incident, policy))
    sqlserver = report.instance.db_type.value == "sqlserver"
    if sqlserver and any(finding.title == "HIGH_CONCURRENCY" for finding in report.findings):
        concurrency = _sqlserver_concurrency_section(details, policy)
        if concurrency is not None:
            sections.append(concurrency)
    if details.get("sync_rep"):
        sections.extend(_sync_sections(details["sync_rep"], policy.max_related_sessions))
    ssl = details.get("effective_connection", {})
    if "driver_sslmode" in ssl:
        used = {True: "是", False: "否", None: "未确认"}[ssl["ssl_in_use"]]
        sections.append(ReportSection("wb-ssl", "PostgreSQL SSL", fields=(
            ("配置 sslmode", ssl["configured_sslmode"] or "未显式配置"),
            ("来源", {"inventory": "实例", "settings": "全局配置", "default": "工具默认值"}.get(
                ssl["sslmode_source"], "运行时")), ("驱动 sslmode", ssl["driver_sslmode"] or "未传递"),
            ("实际使用 SSL", used))))
    sections.extend(_slow_resource_sections(report, details, policy))
    sections.append(_slow_plan_status_section(report, details, policy))
    sections.extend(_slow_workbench_sections(report, details, policy))
    blocking_complete, blocking_participants = _blocking_state(report, details)
    priority = [item for item in details.get("priority_candidates", []) if isinstance(item, dict)]
    priority_rows = [{"rank": item.get("rank"), "session": item.get("session_id"),
                      "category": _human(item.get("categories", item.get("category"))),
                      "reason": item.get("reason"),
                      "user": item.get("username"), "host": item.get("host"),
                      "client_ip": item.get("client_ip"), "database": item.get("database"),
                      "application": item.get("application"), "state": item.get("state"),
                      "runtime": item.get("running_seconds"),
                      "sql_id": item.get("sql_id"), "transaction_id": item.get("transaction_id"),
                      "mysql_connection_id": item.get("mysql_connection_id"),
                      "performance_schema_thread_id": item.get("performance_schema_thread_id"),
                      "sql_id_type": item.get("sql_id_type"),
                      "login_time": item.get("login_time"),
                      "transaction_age": item.get("transaction_age_seconds"),
                      "transaction_start_time_source": item.get("transaction_start_time_source"),
                      "transaction_identity_quality": _human(item.get("transaction_identity_quality")),
                      "manual_action_status": item.get("manual_action_status"),
                      "oracle_inst_id": item.get("oracle_inst_id"),
                      "oracle_serial_number": item.get("oracle_serial_number"),
                      "transaction_start_time": item.get("transaction_start_time"),
                      "blocked_count": item.get("blocked_session_count"),
                      "evidence_timestamp": item.get("evidence_timestamp"),
                      "identity_quality": _human(item.get("identity_quality")),
                      "identity_reuse_note": item.get("identity_reuse_note"),
                      "identity_recheck": ("人工处置前重新核对 session_id、login_time、transaction_id"
                                           if sqlserver else "人工处置前必须重新核对会话身份")}
                     for item in priority[:5]]
    priority_states = tuple(
        ("blocked" if blocking_complete else "observed-blocking")
        if str(row.get("session")) in blocking_participants else
        "clear" if blocking_complete and row.get("session") not in (None, "") else "partial"
        for row in priority_rows
    ) if sqlserver else tuple("partial" for _ in priority_rows)
    priority_table = _table(priority_rows, (("Rank", ("rank",)), ("Session", ("session",)),
                                           ("Type", ("category",)), ("Reason", ("reason",)),
                                           ("User", ("user",)), ("Host", ("host",)),
                                           ("Client IP", ("client_ip",)), ("Database", ("database",)),
                                           ("Application", ("application",)), ("State", ("state",)),
                                           ("Runtime seconds", ("runtime",)),
                                           ("SQL identity", ("sql_id",)),
                                           ("SQL identifier type", ("sql_id_type",)),
                                           ("MySQL connection ID", ("mysql_connection_id",)),
                                           ("Performance Schema THREAD_ID", ("performance_schema_thread_id",)),
                                           ("Transaction identity", ("transaction_id",)),
                                           ("Login time", ("login_time",)),
                                           ("Transaction age seconds", ("transaction_age",)),
                                           ("Transaction start time source", ("transaction_start_time_source",)),
                                           ("Transaction identity quality", ("transaction_identity_quality",)),
                                           ("Manual action status", ("manual_action_status",)),
                                           ("Oracle INST_ID", ("oracle_inst_id",)),
                                           ("Oracle SERIAL#", ("oracle_serial_number",)),
                                           ("Transaction start time", ("transaction_start_time",)),
                                           ("Blocked session count", ("blocked_count",)),
                                           ("Evidence timestamp", ("evidence_timestamp",)),
                                           ("Identity quality", ("identity_quality",)),
                                           ("Identity reuse note", ("identity_reuse_note",)),
                                            ("Identity recheck", ("identity_recheck",))),
                            priority_states)
    sections.append(ReportSection("priority-candidates", "Priority Review Candidates",
                                  summary="仅供参考排查；工具未核验实时会话身份，也不会自动终止会话。",
                                  tables=(priority_table,) if priority_table else ()))
    triage = details.get("performance_triage")
    if isinstance(triage, dict):
        triage_rows = []
        for assessment in triage.get("assessments", [])[:5]:
            if not isinstance(assessment, dict):
                continue
            references = [item for item in assessment.get("evidence_references", [])
                          if isinstance(item, dict)]
            # Render only stable source metadata and bounded scalar facts. The
            # triage evidence contract intentionally does not carry SQL text.
            classification_evidence = assessment.get("classification_evidence", {})
            evidence_items = []
            if isinstance(classification_evidence, dict):
                for label, conclusion in list(classification_evidence.items())[:5]:
                    if not isinstance(conclusion, dict):
                        continue
                    class_refs = [item for item in conclusion.get("evidence_references", [])
                                  if isinstance(item, dict)]
                    sources = ", ".join(
                        f"{item.get('collector', 'unknown')}:{item.get('source_path', 'unknown')} "
                        f"[{display_slow_label(item.get('integrity') or 'UNKNOWN')} @ {item.get('observed_at') or '未知'}]"
                        for item in class_refs[:2]) or "证据来源不可用"
                    duration = ""
                    if label == "LONG_RUNNING_TRANSACTION" and conclusion.get("status") in {"CONFIRMED", "NOT_TRIGGERED"}:
                        facts = class_refs[0].get("facts", {}) if class_refs else {}
                        age, threshold = facts.get("transaction_age_seconds"), facts.get("threshold_seconds")
                        if type(age) is int and type(threshold) is int:
                            duration = f"（持续 {age} 秒，阈值 {threshold} 秒）"
                    evidence_items.append(
                        f"{display_slow_label(label)} ({conclusion.get('rule_id') or '未知'}, "
                        f"{display_slow_label(conclusion.get('status') or 'UNKNOWN')}){duration}：{sources}")
            reference_text = "; ".join(evidence_items) or "; ".join(
                f"{item.get('collector', 'unknown')}:{item.get('source_path', 'unknown')} "
                f"[{display_slow_label(item.get('integrity') or 'UNKNOWN')} @ {item.get('observed_at') or '未知'}]"
                for item in references[:4])
            triage_rows.append({
                "identity": "；".join(f"{display_slow_label(_label(str(key)))}：{_human(value)}"
                                     for key, value in (assessment.get("native_identity") or {}).items()),
                "classifications": "、".join(display_slow_label(item) for item in assessment.get("classifications", [])) or "未知",
                "status": assessment.get("classification_status", "UNKNOWN"),
                "rules": ", ".join(assessment.get("rule_ids", [])) or "—",
                "evidence": reference_text or "没有可用的证据引用",
                "uncertainty": "；".join(display_slow_label(reason) for reason in
                                        assessment.get("uncertainty_reasons", [])) or "—",
            })
        triage_table = _table(triage_rows, (
            ("Native session identity", ("identity",)),
            ("Classification labels", ("classifications",)),
            ("Evidence status", ("status",)), ("Rule IDs", ("rules",)),
            ("Evidence source / time / integrity", ("evidence",)),
            ("Uncertainty", ("uncertainty",)),
        ))
        triage_summary = (f"快照时间：{triage.get('snapshot_time') or '未知'}；"
                          f"总体状态：{display_slow_label(triage.get('status') or 'UNKNOWN')}；"
                          f"根因状态：{display_slow_label(triage.get('root_cause_status') or 'NOT_ESTABLISHED')}。"
                          "排在前面不一定就是根因。")
        sections.append(ReportSection(
            "performance-triage", "Performance Triage", summary=triage_summary,
            fields=tuple(("Evidence limitation", display_slow_label(str(reason)))
                         for reason in triage.get("unknown_reasons", [])[:8]),
            tables=(triage_table,) if triage_table else ()))
    victims = _dict_rows(details.get("blocked_victims"))
    if victims:
        is_oracle = report.instance.db_type.value == "oracle"
        victim_rows = [{"session": (f"{row.get('inst_id')}:{row.get('sid')}"
                                    if is_oracle else row.get("processlist_id")),
                        "direct_blocker": row.get("direct_blocker_id"),
                        "root_blocker": row.get("root_blocker_id"),
                        "status": row.get("status"), "wait_event": row.get("event"),
                        "request_runtime": _duration_ms(row.get("duration_ms"))
                                           if row.get("duration_ms") is not None else None,
                        "wait_detail": "可用" if row.get("wait_detail_available") else "不可用"}
                       for row in victims]
        victim_columns = [("Session", ("session",)), ("Direct Blocker", ("direct_blocker",)),
                          ("Root Blocker", ("root_blocker",))]
        if is_oracle:
            victim_columns.extend([("Status", ("status",)), ("Wait Event", ("wait_event",))])
        victim_columns.extend([("Request Runtime", ("request_runtime",)),
                               ("Wait Detail", ("wait_detail",))])
        table = _table(victim_rows, tuple(victim_columns),
                       tuple("blocked" for _ in victim_rows))
        sections.append(ReportSection("blocked-victims", "Blocked Victims",
                                      summary="按本次采样阻塞关系单独列出被阻塞会话，不生成终止建议。",
                                      tables=(table,) if table else ()))
    recent_section = _mysql_recent_statements_section(report, details)
    if recent_section:
        sections.append(recent_section)
    active_waits = _dict_rows(details.get("active_waits"))
    if active_waits:
        is_postgresql = report.instance.db_type.value == "postgresql"
        is_oracle = report.instance.db_type.value == "oracle"
        visible_requests = _active_request_rows(report, details, policy)[:policy.max_related_sessions]
        activity_sql = {(_session_id(row), str(_first(row, "sql_text", "query"))) for row in visible_requests}
        wait_rows = [{"session": (f"{row.get('inst_id')}:{row.get('sid')}"
                                  if is_oracle else _first(row, "pid", "processlist_id")),
                      "state": _first(row, "state", "state_name"),
                      "runtime": (row.get("duration_seconds") if is_oracle else
                                  _duration_ms(row.get("duration_ms"))),
                      "wait": _first(row, "wait_event", "wait_event_type"),
                      "sql": ("见当前活动 SQL" if (_session_id(row), str(row.get("sql"))) in activity_sql else
                              row.get("sql")),
                      "interpretation": ("已识别独立主动等待。" if is_postgresql else
                                         row.get("request_interpretation"))}
                     for row in active_waits]
        wait_states = tuple(
            "blocked" if str(row.get("session") or "") in blocking_participants else
            "clear" if blocking_complete and row.get("session") not in (None, "") else "partial"
            for row in wait_rows)
        table = _table(wait_rows, (("Session", ("session",)), ("Status", ("state",)),
                                   ("Request Runtime", ("runtime",)),
                                   *(((("Wait Event", ("wait",)), ("SQL", ("sql",)))
                                      if is_postgresql or is_oracle else ())),
                                   ("Interpretation", ("interpretation",))), wait_states)
        sections.append(ReportSection("active-waits", "Active Wait Statements",
                                      summary=("仅对无锁阻塞且精确匹配 pg_sleep(...) 的 PostgreSQL 查询分类；SQL 来自已脱敏采样。"
                                               if is_postgresql else
                                               "仅对无锁阻塞、完整 SQL 精确匹配 DBMS_SESSION.SLEEP(:1)，且等待事件为 PL/SQL lock timer 的请求分类。"
                                               if is_oracle else
                                               "仅对明确独立 SELECT SLEEP(...) 且状态为 User sleep 的语句分类。"),
                                      tables=(table,) if table else ()))
    if incident.root_cause_candidate:
        root_candidate = dict(incident.root_cause_candidate)
        if sqlserver and root_candidate.get("transaction_identity_verified") is True:
            root = next((row for row in _dict_rows(details.get("roots"))
                         if row.get("session_id") == root_candidate.get("session")), {})
            started = root.get("transaction_begin_time")
            if started is not None:
                root_candidate["transaction_start_time"] = _local_time(started)
                root_candidate["transaction_start_time_source"] = _SQLSERVER_TRANSACTION_BEGIN_SOURCE
        if sqlserver:
            root_candidate["reason"] = "候选会话来自当前采样的阻塞关系。"
            if root_candidate.get("status") is None:
                active = [row for row in _active_request_rows(report, details, policy)
                          if row.get("session_id") == root_candidate.get("session")]
                if len(active) == 1:
                    root_candidate["status"] = active[0].get("status")
            root_candidate["root_cause_status"] = "NOT_ESTABLISHED"
            root_candidate["lock_acquiring_statement"] = "UNKNOWN"
        fields = tuple((_label(str(key)), display_slow_value(key, _human(value)))
                       for key, value in root_candidate.items())
        sections.append(ReportSection("root-cause", "Root Cause Candidate",
                                      severity=incident.severity, fields=fields))
    roots = _dict_rows(details.get("roots"))
    if report.instance.db_type.value == "oracle" and roots:
        context_rows = []
        for root in roots[:5]:
            current_sql_reason = root.get("current_sql_reason")
            previous_sql_reason = root.get("previous_sql_reason")
            action_status = (root.get("manual_action", {}).get("status")
                             if isinstance(root.get("manual_action"), dict) else None)
            action_reason = (root.get("manual_action", {}).get("reason")
                             if isinstance(root.get("manual_action"), dict) else None)
            context_rows.append({
                "session": root.get("session_key"),
                "current_sql_id": root.get("current_sql_id"),
                "current_sql": (root.get("current_sql") or
                                (display_slow_label(str(current_sql_reason)) if current_sql_reason else None)),
                "previous_sql_id": root.get("prev_sql_id"),
                "previous_sql": (root.get("previous_sql") or
                                 (display_slow_label(str(previous_sql_reason)) if previous_sql_reason else None)),
                "transaction": ("已核验" if root.get("transaction_identity_verified") is True else
                                "已观测，归属未核验" if
                                root.get("transaction_observed") is True else "未确认"),
                "transaction_id": root.get("transaction_id"),
                "transaction_started": root.get("transaction_start_time") or "未知",
                "transaction_start_source": root.get("transaction_start_time_source"),
                "transaction_start_time_text": root.get("transaction_start_time_text"),
                "transaction_age_seconds": root.get("transaction_age_seconds"),
                "action_status": display_slow_label(str(action_status)) if action_status else None,
                "action_reason": display_slow_label(str(action_reason)) if action_reason else None,
                "sql_note": root.get("previous_sql_cause_note"),
            })
        table = _table(context_rows, (
            ("Root Session", ("session",)), ("Current SQL_ID", ("current_sql_id",)),
            ("Current SQL / Availability", ("current_sql",)),
            ("PREV_SQL_ID", ("previous_sql_id",)),
            ("Previous SQL / Availability", ("previous_sql",)),
            ("Transaction", ("transaction",)), ("XID", ("transaction_id",)),
            ("Start Time", ("transaction_started",)),
            ("Start Time Source", ("transaction_start_source",)),
            ("START_TIME Raw", ("transaction_start_time_text",)),
            ("Duration Seconds", ("transaction_age_seconds",)),
            ("Manual Action", ("action_status",)), ("Suppression Reason", ("action_reason",)),
            ("Context Note", ("sql_note",)),
        ), tuple("blocked" for _ in context_rows))
        sections.append(ReportSection(
            "oracle-root-sql-context", "Oracle Root Blocker SQL Context",
            summary="上一条 SQL 仅供参考，不能确定是否持有当前锁。",
            tables=(table,) if table else ()))
    session_sections, _ = _session_and_request_sections(report, details, policy)
    sections.extend(session_sections)
    plan_sessions = {finding.session for finding in report.findings
                     if finding.title in {"CPU_PRESSURE", "IO_PRESSURE"}}
    plan_targets = dict.fromkeys(row["session_id"] for row in _active_request_rows(report, details, policy)
                                 if sqlserver and blocking_complete and type(row.get("session_id")) is int
                                 and row["session_id"] > 0
                                 and _session_id(row) in plan_sessions and _session_id(row) not in blocking_participants
                                 and row.get("blocking_session_id") == 0 and row.get("plan_handle")
                                 and str(row.get("command") or "").upper() != "WAITFOR"
                                 and row.get("request_kind") != "ACTIVE_WAIT")
    if plan_targets:
        sections.append(ReportSection(
            "execution-plan-follow-up", "Execution Plan Follow-up",
            summary="下列独立请求已有 CPU 或 I/O 异常证据及计划标识。请求仍在运行时，可先复核会话再只读查看计划。",
            fields=tuple((f"会话 {sid}", f"dba diagnose {report.instance.id} plan --session {sid}")
                         for sid in plan_targets)))
    sections.extend(_transaction_sections(details, report.instance.db_type.value, policy, report, incident))
    return sections


def _mysql_recent_statements_section(report: DiagnosticReport,
                                     details: dict[str, Any]) -> ReportSection | None:
    recent = _dict_rows(details.get("recent_statements"))
    if report.instance.db_type.value != "mysql":
        return None
    samples = [sample for sample in details.get("samples", [])
               if isinstance(sample, dict)
               and sample.get("collector", sample.get("source")) == "recent_statements"]
    failed_sample = next((sample for sample in samples if sample.get("success") is False), None)
    if not recent and not samples:
        return None
    session_threads: dict[int, list[Any]] = {}
    for session in _dict_rows(details.get("sessions")):
        connection_id = session.get("processlist_id")
        if type(connection_id) is int:
            session_threads.setdefault(connection_id, []).append(session.get("thread_id"))
    fields: list[tuple[str, str]] = []
    blocks: list[ReportCodeBlock] = []
    elapsed = details.get("recent_statements_elapsed_ms")
    if isinstance(elapsed, (int, float)) and not isinstance(elapsed, bool) and elapsed >= 0:
        elapsed_text = "<0.1" if elapsed < 0.1 else f"{elapsed:.1f}"
    else:
        elapsed_text = "未记录"
    fields.append(("采集耗时（毫秒）", elapsed_text))
    if failed_sample is not None:
        fields.append(("采集状态", "FAILED"))
        error = failed_sample.get("error_message") or failed_sample.get("error_type")
        fields.append(("采集说明", str(error or "最近执行 SQL 采集失败；核心 Slow 证据保持独立。")))
    elif not recent:
        fields.append(("采集状态", "COLLECTED"))
        fields.append(("最近执行 SQL", "当前快照未发现可展示的最近执行 SQL。"))
    for target in recent[:5]:
        status = str(target.get("evidence_status", target.get("status", "UNKNOWN")))
        if status == "NOT_APPLICABLE":
            fields.append(("采集状态", "COLLECTED"))
            fields.append(("最近执行 SQL", "当前快照未发现可展示的最近执行 SQL。"))
            continue
        if status == "NOT_COLLECTED_CORE_INCOMPLETE":
            fields.append(("采集状态", "NOT_COLLECTED"))
            fields.append(("最近执行 SQL", "核心证据不完整，因此本次未采集最近执行 SQL。"))
            if target.get("reason"):
                fields.append(("采集说明", str(target["reason"])))
            continue
        session_id = target.get("session_id")
        status_label = (f"连接 {session_id} 最近 SQL 状态" if session_id is not None
                        else "最近 SQL 状态")
        fields.append((status_label, status))
        if status in {"NO_HISTORY_ROWS", "THREAD_NOT_CURRENT"}:
            fields.append(("最近执行 SQL", "当前快照未发现可展示的最近执行 SQL。"))
            continue
        if target.get("limit_reached"):
            fields.append((f"连接 {session_id} 采集上限" if session_id is not None else "采集上限",
                           "已达到每连接5条记录上限；是否还有更早事件未知"))
        elif target.get("truncated"):
            fields.append((f"连接 {session_id} 采集上限" if session_id is not None else "采集上限",
                           "存在未显示的历史记录"))
        if target.get("reason"):
            fields.append((f"连接 {session_id} 说明" if session_id is not None else "最近 SQL 说明",
                           str(target["reason"])))
        statements = target.get("statements", [])
        if not isinstance(statements, list) or not statements:
            continue
        thread_id = target.get("thread_id")
        if (status != "AVAILABLE" or type(session_id) is not int or type(thread_id) is not int
                or thread_id <= 0 or session_threads.get(session_id) != [thread_id]):
            fields.append(("最近执行 SQL", "历史证据身份不匹配，未展示 SQL 正文。"))
            continue
        for statement in statements[:5]:
            if (not isinstance(statement, dict) or statement.get("session_id") != session_id
                    or statement.get("thread_id") != thread_id
                    or type(statement.get("event_id")) is not int or statement["event_id"] <= 0):
                continue
            event_id = statement.get("event_id", "不可用")
            fields.extend((("连接 ID", str(statement.get("session_id", session_id))),
                           ("事件 ID", str(event_id)),
                           ("执行耗时（毫秒）", str(statement.get("duration_ms", "不可用"))),
                           ("数据来源", str(statement.get("source", "未知"))),
                           ("证据状态", str(statement.get("evidence_status", "UNKNOWN"))),
                           ("SQL 文本截断", "是" if statement.get("truncated") else "否")))
            sql = statement.get("sql_text_redacted")
            if isinstance(sql, str):
                clipped = sql[:1000]
                text_truncated = len(sql) > 1000
                title = f"连接 {session_id} 事件 {event_id}"
                if statement.get("truncated") or text_truncated:
                    title += " (truncated)"
                if text_truncated:
                    clipped += "\n[SQL text omitted by 1000 character report limit.]"
                blocks.append(ReportCodeBlock(title, clipped,
                                              language="sql", collapsed=True))
    summary = ("最近执行 SQL；不保证属于当前事务，也不保证是持锁 SQL。SQL 文本已脱敏并折叠显示。"
               if blocks else "该区域只反映最近 SQL 证据的独立采集结果；空结果不表示连接失败。")
    return ReportSection(
        "mysql-recent-statements", "Recent SQL Evidence",
        summary=summary,
        fields=tuple(fields), code_blocks=tuple(blocks))


def _disk_growth_sections(details: dict[str, Any]) -> list[ReportSection]:
    sections = []
    for key, title in (("space", "Database Space"), ("log", "Transaction Log"),
                       ("other", "Other Storage Evidence")):
        value = details.get(key)
        if isinstance(value, dict):
            rows = [{"area": label, "value": _human(item)} for label, item in value.items()
                    if label != "wal_retention"]
        elif isinstance(value, list):
            rows = [{"area": _human(_first(row, "area", "category", "name", "database", "file")),
                     "value": _human(_first(row, "size_mb", "size_bytes", "value", "status"))}
                    for row in _dict_rows(value)]
        else:
            rows = []
        table = _table(rows, (("Area", ("area",)), ("Value", ("value",))))
        if table:
            sections.append(ReportSection(key, title, tables=(table,)))
    context_keys = ("dominant_space_category", "history_note", "next_diagnostic_step",
                    "required_evidence_complete", "optional_evidence_status", "data_visibility",
                    "required_unavailable", "optional_unavailable", "not_applicable",
                    "note", "compatibility")
    context_rows = [{"item": _label(key), "value": _human(details[key])}
                    for key in context_keys if key in details]
    context_table = _table(context_rows, (("Item", ("item",)), ("Value", ("value",))))
    if context_table:
        sections.append(ReportSection("diagnostic-context", "Diagnostic Context",
                                      tables=(context_table,)))
    return sections


def _plan_sections(details: dict[str, Any], plan_artifact: str | None,
                   policy: HumanReportPolicy) -> list[ReportSection]:
    sections: list[ReportSection] = []
    request_value = details.get("request")
    request: dict[str, Any] = request_value if isinstance(request_value, dict) else {}
    summary_fields = []
    for label, keys in (("Session", ("session_id",)), ("Source", ("source",)),
                        ("Statement", ("statement_text", "sql_summary")),
                        ("Estimated Cost", ("estimated_total_subtree_cost", "estimated_cost")),
                        ("Estimated Rows", ("estimated_rows",)), ("Actual Rows", ("actual_rows",)),
                        ("Parallel Plan", ("parallel",)), ("Optimization Level", ("optimization_level",)),
                        ("Memory Grant", ("requested_memory_kb", "granted_memory_kb"))):
        value = _first(request, *keys)
        if value is not None:
            rendered = _human(value)
            if label == "Statement" and len(rendered) > policy.max_sql_chars:
                rendered = rendered[:policy.max_sql_chars] + " [语句因报告长度上限而省略]"
            summary_fields.append((label, rendered))
    if details.get("plan_available") is False:
        sections.append(ReportSection(
            "plan-availability", "Execution Plan Availability", severity="WARNING",
            summary=str(display_message(details.get("note") or "Execution plan unavailable; no plan evidence was returned."))))
    if summary_fields:
        sections.append(ReportSection("plan-summary", "Execution Plan Summary",
                                      fields=tuple(summary_fields)))
    operators = _dict_rows(details.get("top_operators"))
    shown = operators[:policy.max_plan_operators]
    operator_rows = [{"operator": _first(row, "physical_op", "logical_op"),
                      "object": _first(row, "object_name", "index_name"),
                      "estimated": row.get("estimated_rows"), "actual": row.get("actual_rows"),
                      "cost": row.get("estimated_total_subtree_cost"),
                      "predicate": row.get("predicate"), "warnings": row.get("warnings"),
                      "conversions": row.get("implicit_conversions")} for row in shown]
    operator_table = _table(operator_rows, (("Operator", ("operator",)), ("Object / Index", ("object",)),
                                            ("Estimated Rows", ("estimated",)),
                                            ("Actual Rows", ("actual",)), ("Cost", ("cost",)),
                                            ("Predicate", ("predicate",)),
                                            ("Warnings", ("warnings",)),
                                            ("Implicit Conversion", ("conversions",))))
    if operators:
        sections.append(ReportSection("plan-operators", "Important Operators",
                                      summary=_omitted(len(operators), len(shown), "plan operators"),
                                      tables=(operator_table,) if operator_table else ()))
    missing = _dict_rows(details.get("missing_indexes"))
    warning_rows = []
    for row in missing:
        warning_rows.append({"type": "Missing Index Evidence",
                             "target": ".".join(str(row.get(key)) for key in ("database", "schema", "table")
                                                if row.get(key)),
                             "details": f"Equality: {_human(row.get('equality_columns'))}; "
                                        f"Inequality: {_human(row.get('inequality_columns'))}; "
                                        f"Include: {_human(row.get('include_columns'))}; "
                                        f"Impact: {_human(row.get('impact'))}"})
    for operator in operators:
        for warning in operator.get("warnings", []) if isinstance(operator.get("warnings"), list) else []:
            if isinstance(warning, dict):
                warning_rows.append({"type": warning.get("name", "Plan Warning"),
                             "target": _human(operator.get("object_name")),
                                     "details": _human(warning.get("evidence"))})
        for conversion in operator.get("implicit_conversions", []) \
                if isinstance(operator.get("implicit_conversions"), list) else []:
            warning_rows.append({"type": "Implicit Conversion", "target": _human(operator.get("object_name")),
                                 "details": _human(conversion)})
    if warning_rows:
        visible_warnings = warning_rows[:policy.max_plan_operators]
        table = _table(visible_warnings, (("Type", ("type",)), ("Target", ("target",)),
                                          ("Details", ("details",))))
        sections.append(ReportSection("plan-warnings", "Warnings and Index Evidence",
                                      summary=_omitted(len(warning_rows), len(visible_warnings),
                                                       "plan warnings"),
                                      tables=(table,) if table else ()))
    if plan_artifact:
        sections.append(ReportSection("plan-artifact", "Raw Execution Plan",
                                      summary="请使用 SQL Server Management Studio 打开 SQLPLAN 计划文件。",
                                      fields=(("Artifact", plan_artifact),)))
    return sections


def _oracle_plan_sections(details: dict[str, Any], policy: HumanReportPolicy) -> list[ReportSection]:
    request_value = details.get("request")
    request = request_value if isinstance(request_value, dict) else {}
    identity_fields = (("SQL_ID", "sql_id"), ("Child Number", "child_number"),
                       ("Instance ID", "inst_id"), ("Container ID", "con_id"),
                       ("Requested Plan Hash", "requested_plan_hash_value"),
                       ("Current Plan Hash", "current_plan_hash_value"))
    fields = tuple((label, _human(request[key])) for label, key in identity_fields
                   if key in request)
    fields += tuple((label, _human(details[key])) for label, key in (
        ("Plan Source", "source"), ("Plan Status", "plan_status"),
        ("Identity Validation", "identity_validation"), ("Completeness", "completeness"),
        ("Data Visibility", "data_visibility"),
        ("Operator Count", "operator_count"), ("Maximum Operators", "max_operators"),
    ) if key in details)
    sections = [ReportSection("oracle-plan-identity", "Oracle Cached Plan Identity", fields=fields)]
    note_rows: list[dict[str, Any]] = [{"item": "Estimate semantics", "value": details.get("statistics_note")},
                 {"item": "Adaptive plan", "value": details.get("adaptive_plan_note")},
                 {"item": "Cursor generation", "value": "仅能确认当前共享池中的游标身份；未采集载入代次。"},
                 {"item": "Plan source", "value": "证据来自当前 V$SQL_PLAN 缓存记录；未执行业务 SQL 或 EXPLAIN。"}]
    note_rows.extend({"item": "Limitation", "value": item}
                     for item in details.get("limitations", []) if isinstance(item, str))
    notes = _table(note_rows, (("Item", ("item",)), ("Details", ("value",))))
    if notes:
        sections.append(ReportSection("oracle-plan-limitations", "Plan Semantics and Limitations",
                                      severity="WARNING", tables=(notes,)))
    if details.get("plan_available") is False:
        sections.append(ReportSection("oracle-plan-availability", "Cached Plan Availability",
            severity="WARNING", summary=str(display_message(details.get("note") or "A complete cached plan is unavailable."))))
    nodes = _dict_rows(details.get("top_operators"))
    shown = nodes[:500]
    rows = [{"id": row.get("id"), "parent": row.get("parent_id"), "depth": row.get("depth"),
             "operation": ("  " * min(row.get("depth", 0), 20)) +
                          " ".join(str(value) for value in (row.get("operation"), row.get("options")) if value),
             "object": ".".join(str(row[key]) for key in ("object_owner", "object_name")
                                if row.get(key) is not None),
             "cardinality": row.get("estimated_rows"), "cost": row.get("estimated_cost"),
             "bytes": row.get("estimated_bytes")} for row in shown]
    table = _table(rows, (("ID", ("id",)), ("Parent ID", ("parent",)), ("Depth", ("depth",)),
                          ("Operation / Options", ("operation",)), ("Object", ("object",)),
                          ("Estimated Rows", ("cardinality",)), ("Estimated Cost", ("cost",)),
                          ("Estimated Bytes", ("bytes",))))
    if table:
        sections.append(ReportSection("oracle-plan-tree", "Cached Plan Tree",
            summary=_omitted(len(nodes), len(shown), "plan nodes"), tables=(table,)))
    return sections


def _replication_sections(report: DiagnosticReport, policy: HumanReportPolicy) -> list[ReportSection]:
    summary = getattr(report, "summary", None)
    members = list(getattr(report, "members", ()))
    lags = list(getattr(report, "lag", ()))
    backlog = getattr(report, "backlog", {})
    issues = list(getattr(report, "issues", ()))
    actions = list(getattr(report, "recommendations", ()))
    summary_fields = tuple((label, _human(value)) for label, value in (
        ("Snapshot Time", getattr(summary, "snapshot_time", None)),
        ("Database", getattr(summary, "database_id", None)),
        ("Platform", getattr(summary, "platform", None)),
        ("Version", getattr(summary, "version", None)),
        ("Local Role", getattr(summary, "local_role", None)),
        ("Vendor Role", getattr(summary, "vendor_role", None)),
        ("Replication Mode", getattr(summary, "replication_mode", None)),
        ("Overall", getattr(summary, "overall", None)),
        ("Status", getattr(summary, "status", None)),
        ("Data Completeness", getattr(summary, "data_completeness", None)),
        ("Transport", getattr(summary, "transport_status", None)),
        ("Apply / Replay", getattr(summary, "apply_status", None)),
        ("Toolkit Executed", "NO"),
    ))
    sections = [ReportSection("replication-summary", "Replication Summary", fields=summary_fields)]
    visible_members = members[:policy.max_replication_rows]
    member_rows = [{"name": item.name, "local": _human(item.local), "role": item.role,
                    "vendor_role": item.vendor_role or "—", "status": item.status,
                    "transport": item.transport_status or "—", "apply": item.apply_status or "—"}
                   for item in visible_members]
    member_table = _table(member_rows, (("Member", ("name",)), ("Local", ("local",)),
                                       ("Role", ("role",)), ("Vendor Role", ("vendor_role",)),
                                       ("Status", ("status",)), ("Transport", ("transport",)),
                                       ("Apply / Replay", ("apply",))))
    sections.append(ReportSection("replication-topology", "Topology", summary=_omitted(
        len(members), len(visible_members), "members"), tables=(member_table,) if member_table else ()))
    visible_lags = lags[:policy.max_replication_rows]
    lag_rows = [{"kind": item.kind, "value": _human(item.value), "unit": item.unit,
                 "severity": item.severity, "source": item.source, "note": item.note or "—"}
                for item in visible_lags]
    lag_table = _table(lag_rows, (("Metric", ("kind",)), ("Value", ("value",)),
                                 ("Unit", ("unit",)), ("Severity", ("severity",)),
                                 ("Source", ("source",)), ("Interpretation", ("note",))))
    sections.append(ReportSection("replication-lag", "Transport, Apply / Replay and Lag",
                                  summary=("未配置复制，不适用。"
                                           if getattr(getattr(report, "summary", None), "status", None)
                                           == "NOT_CONFIGURED" and not lags
                                           else _omitted(len(lags), len(visible_lags), "lag metrics")),
                                  tables=(lag_table,) if lag_table else ()))
    backlog_rows = [{"item": key, "observed": _human(value)} for key, value in list(backlog.items())[:policy.max_replication_rows]]
    backlog_table = _table(backlog_rows, (("Backlog", ("item",)), ("Observed", ("observed",))))
    sections.append(ReportSection("replication-backlog", "Observed Backlog",
                                  summary=_omitted(len(backlog), len(backlog_rows), "backlog metrics"),
                                  tables=(backlog_table,) if backlog_table else ()))
    visible_issues = issues[:policy.max_replication_rows]
    issue_rows = [{"code": item.code, "severity": item.severity,
                   "candidate": "候选" if item.candidate else "证据",
                   "message": item.message,
                   "vendor_message": item.vendor_message or "—"} for item in visible_issues]
    issue_table = _table(issue_rows, (("Issue", ("code",)), ("Severity", ("severity",)),
                                      ("Classification", ("candidate",)),
                                      ("Finding", ("message",)), ("Vendor Error", ("vendor_message",))))
    sections.append(ReportSection("replication-issues", "Issues and Vendor Evidence",
                                  summary=_omitted(len(issues), len(visible_issues), "issues"),
                                  tables=(issue_table,) if issue_table else ()))
    actions_rows = [{"recommendation": item.message,
                     "approval": "需要 DBA 复核" if item.requires_dba_review else "否"}
                    for item in actions[:policy.max_replication_rows]]
    actions_table = _table(actions_rows, (("Recommended DBA Action", ("recommendation",)),
                                         ("Review", ("approval",))))
    sections.append(ReportSection("replication-actions", "Recommended Actions",
                                  summary="Toolkit 未执行操作；不会自动切换、提升、重启、重置或修复。",
                                  tables=(actions_table,) if actions_table else ()))
    return sections


def _diagnostic_timing_section(timings: Mapping[str, object], placeholders: Mapping[str, str]) -> ReportSection:
    fields = []
    for key, label in (
        ("time_to_first_summary_ms", "首次终端摘要耗时"),
        ("collection_ms", "采集阶段耗时"),
        ("full_collection_ms", "初始化至诊断组装耗时"),
        ("report_write_duration_ms", "HTML 文件写入耗时"),
        ("total_report_ms", "诊断至 HTML 写入总耗时"),
    ):
        value = timings.get(key, timings.get("report_write_ms") if key == "report_write_duration_ms" else None)
        fields.append((label, placeholders.get(key, f"{value} ms" if type(value) is int else "未测量")))
    return ReportSection(
        "diagnostic-timing", "诊断耗时", collapsed=True, fields=tuple(fields),
        summary="本次报告各步骤耗时如下（单位：毫秒；不足 1 毫秒按 1 毫秒显示）。",
    )


def build_report_model(report: DiagnosticReport, incident: IncidentSummary,
                       policy: HumanReportPolicy = DEFAULT_HUMAN_REPORT_POLICY,
                       plan_artifact: str | None = None, *,
                       timing_placeholders: Mapping[str, str] | None = None) -> ReportModel:
    """Create a bounded presentation model; plan XML is never embedded in HTML."""
    instance = report.instance
    details = getattr(report, "details", {})
    raw_version = details.get("version", "UNKNOWN")
    version = (postgresql_version_label(raw_version)
               if instance.db_type.value == "postgresql" else _human(raw_version))
    mysql_disk = report.scenario == "disk-growth" and instance.db_type == DatabaseType.MYSQL
    postgres_disk = report.scenario == "disk-growth" and instance.db_type == DatabaseType.POSTGRESQL
    oracle_disk = report.scenario == "disk-growth" and instance.db_type == DatabaseType.ORACLE
    sqlserver_disk = report.scenario == "disk-growth" and instance.db_type == DatabaseType.SQLSERVER
    scoped_disk = mysql_disk or postgres_disk or oracle_disk or sqlserver_disk
    format_capture = _local_time if report.scenario == "slow" else str
    metadata_items: list[tuple[str, str]] = [("Database ID", instance.id), ("Instance", instance.name),
                ("Database Type", instance.db_type.value), ("Version", version),
                ("Scenario", _label(report.scenario)), ("Generated At", _local_time(report.diagnosed_at)),
                ("Environment", instance.environment or "UNKNOWN"),
                ("Data Completeness", incident.data_completeness),
                ("Capture Started", format_capture(details.get("capture_started_at", "N/A"))),
                ("Triage Completed", format_capture(details.get("triage_completed_at", "N/A"))),
                ("Capture Finished", format_capture(details.get("capture_finished_at", "N/A"))),
                ("Snapshot Consistency", str(details.get("snapshot_consistency", "BEST_EFFORT")))]
    if report.scenario == "slow":
        metadata_items.insert(2, ("Endpoint", f"{instance.host}:{instance.port}"))
        if incident.blocking_evidence_completeness != "NOT_APPLICABLE":
            metadata_items.append(("阻塞证据完整性", incident.blocking_evidence_completeness))
    if instance.db_type.value == "postgresql":
        raw_version_num = details.get("server_version_num")
        if raw_version_num is None:
            raw_version_num = postgresql_server_version_num(raw_version)
        if raw_version_num is not None:
            metadata_items.append(("server_version_num (raw)", _human(raw_version_num)))
    if scoped_disk:
        metadata_items = [("Database ID", instance.id), ("Database Type", instance.db_type.value),
                          ("Version", version)]
        metadata_items.append(("报告时间（UTC）", format_time(report.diagnosed_at, target=timezone.utc)))
    else:
        for parameter, evidence in details.get("diagnostic_configuration", {}).items():
            metadata_items.append((parameter, f"{evidence['value']} ({evidence['source']})"))
    if build := details.get("toolkit_build"):
        metadata_items.append(("Toolkit", f"{build['toolkit_version']} · 构建 {build['build_id'] or '未记录'}"))
    if admission := details.get("account_security", {}).get("summary"):
        metadata_items.append(("账号预检", admission))
    metadata: tuple[tuple[str, str], ...] = tuple(metadata_items)
    if report.scenario == "slow":
        # Keep the native counting unit when the shared incident contract aliases a metric.
        concurrency = details.get("concurrency") or {}
        impact = dict(incident.impact)
        for canonical, native_keys in (("blocked_requests", ("blocked_sessions", "blocked_statements")),
                                       ("active_requests", ("active_sql_sessions", "active_statements"))):
            if canonical in impact and canonical not in concurrency:
                native = next((key for key in native_keys if concurrency.get(key) == impact[canonical]), None)
                if native is not None:
                    impact[native] = impact.pop(canonical)
        if instance.db_type not in {DatabaseType.SQLSERVER, DatabaseType.POSTGRESQL} and _collector_complete(details, "transactions"):
            rows = details.get("transactions")
            if isinstance(rows, list):
                impact["open_transactions"] = len(rows)
        timing = dict(incident.timing)
        if instance.db_type == DatabaseType.SQLSERVER:
            if type(wait_ms := details.get("longest_blocked_lock_wait_ms")) is int:
                timing["longest_lock_wait"] = f"{wait_ms:,} ms"
        incident = replace(incident, impact=impact, timing=timing)
        sections = _slow_sections(report, incident, details, policy)
        sections.extend(workbench_sections(report, details))
    elif report.scenario == "active-sql":
        sections = active_sql_sections(details.get("active_sql"))
    elif report.scenario == "top-sql":
        top_sql_section = _top_sql_section(details.get("top_sql"))
        sections = [top_sql_section] if top_sql_section is not None else []
    elif report.scenario == "memory-grant":
        sections = memory_grant_sections(details.get("memory_grant"))
    elif report.scenario == "plan":
        if instance.db_type.value == "oracle":
            sections = _oracle_plan_sections(details, policy)
        else:
            sections = [_recovery_section(incident, details, report.scenario, instance.db_type.value, report),
                        *_plan_sections(details, plan_artifact, policy)]
    elif report.scenario == "replication":
        sections = _replication_sections(report, policy)
    elif mysql_disk:
        sections = mysql_disk_sections(report, transaction_sql=disk_transaction_sql_blocks(report, policy))
    elif postgres_disk:
        sections = postgresql_disk_sections(report, transaction_sql=disk_transaction_sql_blocks(report, policy))
    elif oracle_disk:
        sections = oracle_disk_sections(report, transaction_sql=disk_transaction_sql_blocks(report, policy))
    elif sqlserver_disk:
        sections = sqlserver_disk_sections(report, transaction_sql=disk_transaction_sql_blocks(report, policy))
    else:
        sections = _disk_growth_sections(details)
        sections.insert(0, _recovery_section(incident, details, report.scenario,
                                             instance.db_type.value, report))
    if scoped_disk and "space_reclaim" in details:
        sections = [section for section in sections if section.section_id != "sqlserver-disk-files"]
        sections[:1] = disk_reclaim_sections(details, instance.db_type, sections[0])
        if sqlserver_disk:
            sections = [replace(section, fields=tuple((key, value) for key, value in section.fields
                                                    if key not in {"日志已分配", "日志已使用", "日志使用率"}))
                        if section.section_id == "sqlserver-disk-log" else section for section in sections]
    if not scoped_disk and (findings := _finding_section(report)):
        sections.append(findings)
    if report.scenario == "slow" and details.get("diagnostic_configuration"):
        sections.append(ReportSection(
            "diagnostic-configuration-reference", "诊断配置原始键（高级参考）",
            summary="主要展示使用中文名称；原始键仅供高级诊断参考，不改变配置或数据。",
            tables=(ReportTable(("配置名称", "原始配置键", "有效值及来源"), tuple(
                (diagnostic_configuration_label(key), key,
                 diagnostic_configuration_value(key, evidence["value"], str(evidence["source"])))
                for key, evidence in details["diagnostic_configuration"].items())),),
        ))
    locks = details.get("lock_resources")
    if report.scenario == "slow" and instance.db_type.value == "sqlserver" and isinstance(locks, dict):
        resources = locks.get("resources", [])
        shown = resources[:policy.max_wait_rows]
        lock_rows = []
        for resource in shown:
            lock_native, lock_object = resource["resource"], resource["object"]
            lock_entries = resource.get("requests", [])
            lock_rows.append(tuple(_human(value) for value in (
                resource["resource_id"], lock_native.get("database_name"), lock_object.get("schema_name"),
                lock_object.get("object_name"), lock_object.get("index_name"), lock_object.get("partition_number"),
                lock_native.get("type"),
                "; ".join(f"{lock_entry.get('session_id')}:{lock_entry.get('mode')}:{lock_entry.get('status')}" for lock_entry in lock_entries),
                ", ".join(str(lock_entry.get("session_id")) for lock_entry in lock_entries if lock_entry.get("role") in {"HOLDER", "CONVERTING"}),
                ", ".join(str(lock_entry.get("session_id")) for lock_entry in lock_entries if lock_entry.get("role") in {"WAITER", "CONVERTING"}),
                describe_raw(resource), resource.get("resolution"),
                resource.get("resolution_reason") or describe_object(resource),
            )))
        sections.append(ReportSection(
            "lock-resource-evidence", "锁资源与跨库对象解析",
            summary=f"{display_label(str(locks.get('status')))}；共 {len(resources)} 个资源，显示 {len(shown)} 个，省略 {len(resources) - len(shown)} 个。",
            fields=tuple((label, display_label(str(locks.get(key)))) for label, key in (
                ("锁 DMV", "dmv_status"), ("原始行数", "raw_row_count"),
                ("等待关联", "association_status"), ("对象解析", "object_resolution_status"))),
            tables=(ReportTable(("资源", "数据库", "Schema", "对象", "索引", "分区", "类型",
                                 "会话:模式:状态", "持锁会话", "等待会话", "原始资源", "解析状态", "说明"),
                                tuple(lock_rows)),),
        ))
    if report.scenario == "top-sql" and details.get("diagnostic_configuration"):
        sections.append(ReportSection(
            "diagnostic-configuration", "诊断配置",
            fields=tuple(
                (parameter, f"{evidence['value']} ({evidence['source']})")
                for parameter, evidence in details["diagnostic_configuration"].items()),
        ))
    if scoped_disk:
        sections.append(disk_configuration_section(details))
        sections.append(disk_collection_section(report, incident.data_completeness))
        sections = disk_report_sections(sections)
    else:
        sections.append(_quality_section(report, incident, details))
    timings = details.get("diagnostic_timings_ms")
    if not scoped_disk and isinstance(timings, Mapping):
        sections.append(_diagnostic_timing_section(timings, timing_placeholders or {}))
    title = ("MySQL 空间与日志诊断" if mysql_disk else "PostgreSQL 空间与 WAL 诊断"
             if postgres_disk else "Oracle 空间与日志诊断" if oracle_disk
             else "SQL Server 空间与日志诊断" if sqlserver_disk else "数据库应急诊断报告")
    return ReportModel(title, metadata, incident, tuple(sections), report.scenario)


def _map_section(section: ReportSection, *, max_chars: int, drop_sql: bool = False) -> ReportSection:
    # Graph cells contain lists of keys. Clipping them would create fictitious nodes.
    if section.section_id == "wb-shared-tree":
        return section
    blocks = []
    for block in section.code_blocks:
        if drop_sql and block.language.lower() == "sql":
            continue
        content = block.content
        if len(content) > max_chars:
            content = content[:max_chars] + f"\n[{len(content) - max_chars} characters omitted by report limit.]"
        blocks.append(replace(block, content=content))
    def clip_fields(fields: tuple[tuple[str, str], ...]) -> tuple[tuple[str, str], ...]:
        return tuple((label, value[:max_chars] + f" [{len(value) - max_chars} 字符已省略]"
                      if len(value) > max_chars else value) for label, value in fields)
    tables = tuple(ReportTable(table.headers, tuple(
        tuple(("" if drop_sql else value) if header in {"SQL 复制文本", "上一条 SQL 复制文本"} else
              value[:max_chars] + f" [{len(value) - max_chars} characters omitted]"
              if len(value) > max_chars else value for header, value in zip(table.headers, row, strict=True))
        for row in table.rows), table.cell_links, table.row_states, table.row_ids)
        for table in section.tables)
    return replace(section, title=section.title[:max_chars], summary=section.summary[:max_chars],
                   severity=section.severity[:max_chars], fields=clip_fields(section.fields), tables=tables,
                   detail_fields=clip_fields(section.detail_fields),
                   code_blocks=tuple(blocks))


def _bounded_incident(incident: IncidentSummary, max_chars: int) -> IncidentSummary:
    return replace(
        incident, snapshot_time=incident.snapshot_time[:max_chars],
        data_completeness=incident.data_completeness[:max_chars],
        status=incident.status[:max_chars], severity=incident.severity[:max_chars],
        primary_problem=incident.primary_problem[:max_chars], observed_now=incident.observed_now[:max_chars],
        timing={key[:max_chars]: value[:max_chars] for key, value in incident.timing.items()},
        wait=({key[:max_chars]: value[:max_chars] for key, value in incident.wait.items()}
              if incident.wait else None))


def _dropped_evidence(sections: tuple[ReportSection, ...], dropped_ids: set[str]) -> str:
    details = []
    for section in sections:
        if section.section_id not in dropped_ids:
            continue
        displayed = sum(len(table.rows) for table in section.tables)
        match = re.search(r"共(\d+)条，显示(\d+)条，省略(\d+)条。", section.summary)
        total = int(match.group(1)) if match else displayed
        blocks = len(section.code_blocks)
        omitted = "、".join(part for part in (f"{total} 行" if total else "",
                                              f"{blocks} 个文本块" if blocks else "") if part)
        if omitted:
            details.append(f"{display_label(section.title)}：省略 {omitted}")
    return "；".join(details) or "未省略完整报告区块。"


def render_bounded(model: ReportModel, render: Callable[[ReportModel], str],
                   policy: HumanReportPolicy = DEFAULT_HUMAN_REPORT_POLICY) -> str:
    """Apply byte budgets outside the renderer while preserving valid HTML."""
    page = render(model)
    if len(page.encode("utf-8")) <= policy.soft_report_bytes:
        return page
    if model.scenario == "disk-growth":
        if len(page.encode("utf-8")) <= policy.hard_report_bytes:
            return page
        for row_limit in (200, 50, 20, 5):
            disk_compact_sections = []
            omitted = 0
            for section in model.sections:
                tables = []
                for table in section.tables:
                    limit = len(table.rows) if section.section_id in {"oracle-archive", "collection-quality"} else row_limit
                    omitted += max(0, len(table.rows) - limit)
                    tables.append(replace(table, rows=table.rows[:limit],
                                          cell_links=tuple(link for link in table.cell_links if link[0] < limit),
                                          row_ids=table.row_ids[:limit], row_states=table.row_states[:limit]))
                block_limit = 10 if row_limit > 20 else 2
                omitted += max(0, len(section.code_blocks) - block_limit)
                disk_compact_sections.append(replace(section, tables=tuple(tables),
                                                     code_blocks=section.code_blocks[:block_limit]))
            notice = ReportSection("report-budget", "报告显示范围",
                                   summary=f"已限制 {omitted} 项表格行或 SQL 块。完整采集证据见同名 JSON。")
            bounded_page = render(replace(model, sections=(disk_compact_sections[0], notice, *disk_compact_sections[1:])))
            if len(bounded_page.encode("utf-8")) <= policy.hard_report_bytes:
                return bounded_page
    soft_drop = {"appendix", "nonblocked-long-running", "wait-analysis"}
    sections = tuple(_map_section(section, max_chars=max(256, policy.max_sql_chars // 2),
                                  drop_sql=not (model.scenario == "slow" and
                                                (section.section_id.startswith("current-request-")
                                                 or section.section_id == "wb-session-details")))
                     for section in model.sections if section.section_id not in soft_drop)
    notice = ReportSection("report-budget", "Report Evidence Limit",
                           summary="报告已按显示上限精简。"
                                   + _dropped_evidence(model.sections, soft_drop)
                                   + " 原始证据见同名 JSON。")
    compact = replace(model, sections=(sections[0], notice, *sections[1:]) if sections else (notice,))
    page = render(compact)
    if len(page.encode("utf-8")) <= policy.hard_report_bytes:
        return page

    critical_ids = {"immediate-recovery", "root-cause", "blocking",
                    "collection-quality", "diagnostic-timing", "missing-evidence", "report-budget",
                    "replication-summary", "replication-issues"}
    if model.scenario == "disk-growth":
        critical_ids.update({model.sections[0].section_id, "oracle-archive"})
    hard_sections = tuple(_map_section(section, max_chars=1024, drop_sql=True)
                          for section in compact.sections if section.section_id in critical_ids)
    hard_dropped = {section.section_id for section in compact.sections
                    if section.section_id not in critical_ids}
    hard_notice = ReportSection("report-budget", "Report Evidence Limit",
                                summary="报告达到大小上限，已精简部分内容。"
                                        + _dropped_evidence(compact.sections, hard_dropped)
                                        + " 原始证据见同名 JSON。")
    hard = replace(compact, scenario="bounded-slow" if model.scenario == "slow" else model.scenario,
                   sections=tuple(replace(section, tables=tuple(replace(table, cell_links=())
                                           for table in section.tables)) for section in hard_sections
                                  if section.section_id != "report-budget") + (hard_notice,))
    page = render(hard)
    if len(page.encode("utf-8")) <= policy.hard_report_bytes:
        return page

    # Defensive final bound for unusually large database-derived labels/summary values.
    char_limit = 4096
    while char_limit > 16:
        bounded = replace(hard, title=hard.title[:char_limit],
                          metadata=tuple((key[:char_limit], value[:char_limit])
                                         for key, value in hard.metadata),
                          incident_summary=_bounded_incident(hard.incident_summary, char_limit),
                          sections=tuple(_map_section(section, max_chars=char_limit, drop_sql=True)
                                         for section in hard.sections))
        page = render(bounded)
        if len(page.encode("utf-8")) <= policy.hard_report_bytes:
            return page
        char_limit //= 2
    emergency = replace(hard, title="DBA Toolkit 诊断报告", metadata=(),
                        incident_summary=_bounded_incident(hard.incident_summary, 64),
                        sections=tuple(_map_section(section, max_chars=64, drop_sql=True)
                                       for section in hard.sections
                                       if section.section_id in {"immediate-recovery", "root-cause", "blocking",
                                                                 "collection-quality", "diagnostic-timing",
                                                                 "report-budget"}))
    return render(emergency)
