"""PostgreSQL Registry-backed bounded collectors."""

import time
from dataclasses import replace
from datetime import datetime, timezone

from dba.collectors import Collector, CollectorResult
from dba.core import DatabaseInstance, DatabaseType
from dba.errors import ToolkitError
from dba.postgresql import PostgreSQLAdapter
from dba.slow_profiles import normalize_slow_result, profile_for_adapter, script_for_slow


class PostgreSQLCollector(Collector):
    script_name = ""

    def __init__(self, adapter: PostgreSQLAdapter) -> None:
        self.adapter = adapter

    def collect(self, instance: DatabaseInstance) -> CollectorResult:
        if instance != self.adapter.instance or instance.db_type != DatabaseType.POSTGRESQL:
            raise ToolkitError("InstanceMismatch", "Collector and adapter must refer to the same instance.")
        name = script_for_slow(self.adapter, self.script_name, self.script_name)
        script = self.adapter.registry.get(name, DatabaseType.POSTGRESQL)
        result = replace(self.adapter.execute_readonly(script), collector_name=self.script_name)
        profile = profile_for_adapter(self.adapter)
        return normalize_slow_result(profile, result) if profile else result


class ServerInfoCollector(PostgreSQLCollector):
    script_name = "server_info"


class DatabaseStatusCollector(PostgreSQLCollector):
    script_name = "database_status"


class ActiveSessionsCollector(PostgreSQLCollector):
    script_name = "active_sessions"


class TransactionsCollector(PostgreSQLCollector):
    script_name = "transactions"


class BlockingCollector(PostgreSQLCollector):
    script_name = "blocking"


def collect_blocking_locks(adapter: PostgreSQLAdapter, blocking: CollectorResult) -> CollectorResult | None:
    if not blocking.success:
        return None
    pids = sorted({pid for row in blocking.rows
                   for pid in (row.get("blocked_pid"), row.get("blocker_pid"))
                   if type(pid) is int and 0 < pid <= 2147483647})
    if not pids:
        return None
    version = adapter.get_server_version()
    major = int(version) // 10000 if version.isdecimal() and int(version) >= 10000 else 0
    if major not in {13, 14, 15, 16, 17, 18}:
        raise ToolkitError("UNSUPPORTED_VERSION", "Scoped PostgreSQL lock evidence supports existing routes 13–18.")
    name = "blocking_locks_pg13" if major == 13 else "blocking_locks"
    script = adapter.registry.get(name, DatabaseType.POSTGRESQL)
    limit = script.metadata.max_rows
    collected = adapter.execute_blocking_locks(script, pids[:limit])
    return replace(collected, collector_name="blocking_locks",
                   truncated=collected.truncated or len(pids) > limit)


class LongRunningCollector(PostgreSQLCollector):
    script_name = "long_running"

    def collect(self, instance: DatabaseInstance) -> CollectorResult:
        started = time.monotonic()
        result = super().collect(instance)
        threshold = self.adapter.settings.long_running_seconds * 1000
        rows = tuple(row for row in result.rows
                     if type(row.get("duration_ms")) is int and row["duration_ms"] >= threshold)
        return replace(result, rows=rows, row_count=len(rows),
                       finished_at=datetime.now(timezone.utc),
                       elapsed_ms=(time.monotonic() - started) * 1000)


COLLECTORS: dict[str, type[PostgreSQLCollector]] = {
    "server-info": ServerInfoCollector,
    "database-status": DatabaseStatusCollector,
    "active-sessions": ActiveSessionsCollector,
    "long-running": LongRunningCollector,
    "long-running-requests": LongRunningCollector,
}
