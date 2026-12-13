"""ISOLATED_OFFLINE_TEST: render synthetic Slow reports to HTML. No database connection is made."""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import mkdtemp

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

from dba.core import DatabaseInstance, DatabaseType  # noqa: E402
from dba.incident import build_incident_summary  # noqa: E402
from dba.reporting import HtmlReportRenderer, build_report_model  # noqa: E402
from dba.slow import SlowReport  # noqa: E402
from tests.test_slow import mixed_waitfor_workbench_fixture  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "offline-samples"
OUT.mkdir(parents=True, exist_ok=True)
OUT = Path(mkdtemp(prefix="workbench-", dir=OUT))
print(OUT)

ROWS = {
    DatabaseType.ORACLE: {"sid": 42, "inst_id": 1, "sql_id": "synthetic0001", "child_number": 0,
                          "duration_seconds": 75, "duration_source": "LAST_CALL_ET_ACTIVE",
                          "sql_cumulative_cpu_us": 9000, "state": "WAITED KNOWN TIME",
                          "event": "db file sequential read", "username": "FIXTURE_USER",
                          "sql_text": "SELECT /* synthetic */ COUNT(*) FROM fixture_orders"},
    DatabaseType.POSTGRESQL: {"pid": 42, "duration_ms": 42_000, "datname": "fixture_pg", "client_port": 50432,
                              "client_addr": "192.0.2.20", "usename": "fixture_user",
                              "wait_event": "DataFileRead", "wait_event_type": "IO",
                              "query": "SELECT /* synthetic */ * FROM fixture_orders WHERE id > 0"},
    DatabaseType.MYSQL: {"processlist_id": 42, "duration_ms": 12_500, "rows_examined": 40_000,
                         "rows_affected": 0, "current_wait": "wait/io/file/innodb/innodb_data_file",
                         "user": "fixture_user", "host_raw": "192.0.2.30:53110",
                         "sql_text": "SELECT /* synthetic */ * FROM fixture_orders"},
}
PORTS = {DatabaseType.ORACLE: 1521, DatabaseType.POSTGRESQL: 5432, DatabaseType.MYSQL: 3306}

renderer = HtmlReportRenderer()
sqlserver = mixed_waitfor_workbench_fixture()
paths = []
reports = [("sqlserver", sqlserver)]
for engine, row in ROWS.items():
    instance = DatabaseInstance(f"fixture-{engine.value}", f"Synthetic {engine.value}", engine,
                                "192.0.2.1", PORTS[engine], "monitor", environment="test")
    reports.append((engine.value, SlowReport(instance, datetime(2026, 11, 12, tzinfo=timezone.utc), "slow", (),
                                             {"active_requests": [row],
                                              "blocking_graph": {"roots": [], "children": {}}})))
for name, report in reports:
    page = renderer.render(build_report_model(report, build_incident_summary(report)))
    path = OUT / f"slow_workbench_{name}_synthetic.html"
    path.write_text(page, encoding="utf-8")
    paths.append(path)
for path in paths:
    print(path.relative_to(OUT.parents[1]), path.stat().st_size)
