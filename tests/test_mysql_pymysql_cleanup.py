import gc
import importlib.metadata
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from pymysql.connections import Connection, MySQLResult
from pymysql.cursors import SSCursor
from pymysql.err import OperationalError
from pymysql.protocol import MysqlPacket
from test_mysql import adapter

from dba.core import DatabaseType
from dba.mysql import _isolate_pymysql_result
from dba.sql_timeout import SqlDeadline


@pytest.mark.parametrize(("case", "expected_error", "reads"), [
    ("eof", None, 2),
    ("exact", None, 2000),
    ("over", None, 2000),
    ("execute_timeout", "QueryTimeout", 0),
    ("fetch_timeout", "QueryTimeout", 1),
    ("disconnect", "QueryConnectionLost", 1),
    ("deadline", "FetchTimeout", 1),
    ("close_failure", "QueryConnectionLost", 1),
    ("wrong_version", "StreamingDriverUnsupported", 0),
    ("foreign_cursor", "StreamingCursorMismatch", 0),
])
def test_real_pymysql_stream_discard(monkeypatch, case, expected_error, reads):
    assert importlib.metadata.version("PyMySQL") == "1.1.3"
    target, _ = adapter()
    connection = Connection(defer_connect=True)
    socket = SimpleNamespace(sendall=lambda _: None, close=lambda: None)
    connection._sock = socket
    connection.server_status = 2
    cursor = SSCursor(connection)
    result = MySQLResult(connection)
    other_connection = Connection(defer_connect=True)
    other_cursor = SSCursor(other_connection)
    target._connection = connection
    target._ready = True
    target._streaming_cursor = SSCursor
    script = target.registry.get("blocking", DatabaseType.MYSQL)
    count = 0
    clock = [0.0]
    events = []
    calls = []
    real_close = connection.close
    real_cursor_close = cursor.close
    real_read = connection._read_packet

    def query(sql, unbuffered=False):
        calls.append(sql)
        assert unbuffered
        if case == "execute_timeout":
            raise OperationalError(3024, "synthetic Execute timeout")
        result.unbuffered_active = True
        result.description = [("id",)]
        result.converters = [(None, int)]
        connection._result = result

    def read(*_):
        nonlocal count
        if not connection.open:
            return real_read()
        count += 1
        if case == "fetch_timeout":
            raise TimeoutError("synthetic socket timeout")
        if case in {"disconnect", "close_failure"}:
            connection._force_close()
            raise OperationalError(2013, "synthetic disconnected peer")
        if case == "deadline":
            clock[0] = script.metadata.timeout_seconds + 0.01
        total = {"eof": 1, "exact": 2000, "over": 2001}.get(case, 1)
        raw = b"\x011" if count <= total else b"\xfe\x00\x00\x02\x00"
        return MysqlPacket(raw, connection.encoding)

    def close():
        assert not result.unbuffered_active
        real_close()
        if case == "close_failure":
            raise RuntimeError("synthetic close failure")

    def cursor_close():
        assert not result.unbuffered_active
        real_cursor_close()

    connection.query = query
    connection._read_packet = read
    connection.cursor = lambda *_: other_cursor if case == "foreign_cursor" else cursor
    connection.close = close
    cursor.close = cursor_close
    start = SqlDeadline.start
    monkeypatch.setattr(sys, "unraisablehook", lambda error: events.append(error.exc_type))
    with patch.object(SqlDeadline, "start", side_effect=lambda seconds: start(seconds, clock=lambda: clock[0])):
        if case == "wrong_version":
            monkeypatch.setattr(importlib.metadata, "version", lambda _: "1.1.2")
        response = target.execute_readonly(script)

    assert count == reads
    assert response.error_type == expected_error
    assert response.success == (expected_error is None)
    assert response.truncated == (case in {"exact", "over"})
    assert response.row_count == (1 if case == "eof" else 2000 if response.truncated else 0)
    assert not result.unbuffered_active
    if case in {"wrong_version", "foreign_cursor"}:
        assert not calls
    if case in {"exact", "over", "fetch_timeout", "disconnect", "deadline", "close_failure"}:
        assert result.connection is cursor.connection is connection._result is cursor._result is None
    if case == "eof":
        assert target._connection is connection
    else:
        assert target._connection is None
        assert not connection.open
    if case == "close_failure":
        assert response.database_error["vendor_code"] == 2013
    target.disconnect()
    target.disconnect()
    connection = cursor = result = real_close = real_cursor_close = real_read = None
    gc.collect()
    assert not events


def test_identity_mismatch_does_not_change_actual_driver_objects():
    connection = Connection(defer_connect=True)
    cursor = SSCursor(connection)
    foreign_result = MySQLResult(connection)
    detached_result = MySQLResult(connection)
    connection._result = foreign_result
    cursor._result = detached_result
    assert not _isolate_pymysql_result(connection, cursor, MySQLResult)
    assert cursor.connection is connection and connection._result is foreign_result
    assert cursor._result is detached_result and detached_result.connection is connection
    cursor.close()
