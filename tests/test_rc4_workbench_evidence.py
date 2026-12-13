from datetime import datetime, timezone

import pytest

from dba.core import DatabaseInstance, DatabaseType
from dba.incident import build_incident_summary
from dba.reporting import build_report_model
from dba.slow import SlowReport


def sections(engine, details):
    instance = DatabaseInstance("lab", "lab", DatabaseType(engine), "localhost", 1, "test")
    report = SlowReport(instance, datetime.now(timezone.utc), "slow", (), details)
    return {s.section_id: s for s in build_report_model(report, build_incident_summary(report)).sections}


@pytest.mark.parametrize(("extra", "rows", "expected"), [
    ({}, [{"current_wait": "wait/io/file/a", "wait_matches_statement": 1}], "1 个请求"),
    ({}, [{"current_wait": "wait/lock/a", "wait_matches_statement": 1}], "0 个请求"),
    ({"wait_detail_status": "UNAVAILABLE", "wait_detail_reason":
      "Performance Schema events_waits_current consumer is disabled"}, [{}], "未知"),
    ({}, [{"current_wait": "wait/io/file/a", "wait_matches_statement": 1}, {}],
     "已观察 1 个请求（部分证据）"),
    ({}, [{"current_wait": "wait/io/file/a", "wait_matches_statement": 0}], "未知"),
    ({"samples": [{"collector": "active_requests", "success": False,
                   "database_error": {"error_category": "PERMISSION_DENIED"}}]}, [{}], "未知"),
    ({"samples": [{"collector": "active_requests", "success": False}]}, [{}], "未知"),
    ({"samples": [{"collector": "active_requests", "success": True, "truncated": True}]}, [{}], "未知"),
])
def test_mysql_wait_counts(extra, rows, expected):
    details = {"samples": [{"collector": "active_requests", "success": True}],
               "wait_detail_status": "AVAILABLE",
               "active_requests": [{"processlist_id": i + 1, "sql_text": "SELECT 1", **row}
                                   for i, row in enumerate(rows)], **extra}
    assert dict(sections("mysql", details)["wb-resources"].fields)["I/O 等待"] == expected


def test_mysql_row_counts_and_client_ip():
    request = {"processlist_id": 1, "host_ip": "2001:db8::1", "host_raw": "2001:db8::1",
               "client_host_source": "THREADS", "rows_examined": 100, "rows_affected": 0,
               "sql_text": "SELECT '<one>'", "duration_ms": 100}
    model = sections("mysql", {"active_requests": [request]})
    table = model["wb-sessions"].tables[0]
    row = dict(zip(table.headers, table.rows[0], strict=True))
    assert row["检查行数"] == "100 行"
    assert row["影响行数"] == "0 行"
    assert "逻辑读" not in table.headers
    table = model["wb-session-details"].tables[0]
    row = dict(zip(table.headers, table.rows[0], strict=True))
    assert row["客户端 IP"] == "2001:db8::1"
    assert row["客户端源端口"] == "未采集"
    assert "threads.PROCESSLIST_HOST 不提供源端口" in model["wb-sessions"].summary


@pytest.mark.parametrize(("state", "source", "wait", "runtime"), [
    ("WAITING", "SQL_EXEC_START", "db file sequential read", "当前执行"),
    ("WAITED SHORT TIME", "LAST_CALL_ET_ACTIVE", "当前等待未确认", "活动调用估计"),
    (None, None, "当前等待未确认", "来源未知"),
])
def test_oracle_wait_and_runtime(state, source, wait, runtime):
    row = {"sid": 12, "inst_id": 1, "state": state, "event": "db file sequential read",
           "duration_seconds": 4, "duration_source": source, "sql_text": "SELECT 1",
           "client_port": 54321, "client_process": "442", "module": "example", "action": "read"}
    model = sections("oracle", {"active_requests": [row]})
    table = model["wb-sessions"].tables[0]
    values = dict(zip(table.headers, table.rows[0], strict=True))
    resource = dict(model["sql-resource-001"].fields)
    request = dict(model["current-request-001"].fields)
    if state == "WAITING":
        assert values["等待事件"] == resource["当前等待事件"] == wait
        assert values["运行时间"] == "00:00:04" and request["执行时间"] == "00:00:04（4 秒）"
        assert source in model["wb-sql-list"].summary
    else:
        assert values["等待事件"] == ("NULL" if state is None else "")
        assert resource[f"采样事件（{wait}）"] == row["event"]
        assert "当前等待时长" not in resource and "当前等待事件" not in resource
        label = "活动调用时长" if source else "执行时间"
        assert request[label] == f"00:00:04（{runtime}，4 秒）"
        assert values["运行时间"] == ("00:00:04（活动调用估计）" if source else "00:00:04（来源待核验）")
    table = model["wb-session-details"].tables[0]
    values = dict(zip(table.headers, table.rows[0], strict=True))
    assert values["客户端源端口"] == "54321"
    assert values["客户端 OS 进程"] == "442"
    assert values["应用模块"] == "example"
    assert values["应用动作"] == "read"


@pytest.mark.parametrize("tx_start", ["xact", "other"])
def test_postgresql_transaction_identity_and_collection_sources(tx_start):
    row = {"pid": 8, "backend_start": "backend", "xact_start": "xact", "state": "active",
           "wait_event_type": "IO", "wait_event": "DataFileRead", "query": "SELECT 1"}
    data = {"sessions": [row], "active_requests": [row],
            "transactions": [{**row, "xact_start": tx_start, "transaction_age_seconds": 3}],
            "samples": [{"collector": name, "success": True}
                        for name in ("active_sessions", "transactions", "blocking", "long_running")]}
    model = sections("postgresql", data)
    table = model["wb-sessions"].tables[0]
    values = dict(zip(table.headers, table.rows[0], strict=True))
    assert values["等待类型"] == "IO"
    assert values["事务年龄"] == ("00:00:03" if tx_start == "xact" else "未知")
    assert dict(model["wb-resources"].fields)["I/O 等待"] == "1 个请求"
    assert dict(model["wb-engine-signals"].fields)["idle in transaction"] == "0"
