"""ISOLATED_OFFLINE_TEST: synthetic SQL Server lock-object Slow HTML/JSON/CLI samples."""
from __future__ import annotations

import sys
from dataclasses import asdict
from pathlib import Path
from tempfile import mkdtemp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_slow import sample  # noqa: E402
from test_sqlserver_lock_resources import HOBT, LOCK_ROWS, TABLE, _blocking_report, lock  # noqa: E402

from dba.cli import _redact_diagnostic_json  # noqa: E402
from dba.incident import build_incident_summary  # noqa: E402
from dba.presentation import render_emergency_triage, render_json  # noqa: E402
from dba.reporting import HtmlReportRenderer, build_report_model  # noqa: E402

OUT = ROOT / "reports" / "offline-samples"
OUT.mkdir(parents=True, exist_ok=True)
OUT = Path(mkdtemp(prefix="lock-", dir=OUT))
print(OUT)
scenarios = {
    "resolved": LOCK_ROWS,
    "unresolved": [lock(55, "X", "GRANT", database_id=9, connection_db=5),
                   lock(56, "X", "WAIT", database_id=9, connection_db=5),
                   lock(55, "X", "GRANT", "PAGE", entity=0, description="1:312", **TABLE),
                   lock(56, "IX", "WAIT", "PAGE", entity=0, description="1:312", **TABLE)],
}
for name, rows in scenarios.items():
    value = _blocking_report(sample("lock_resources", rows))
    summary = build_incident_summary(value)
    stem = OUT / f"slow_lock_object_{name}_synthetic"
    stem.with_suffix(".html").write_text(HtmlReportRenderer().render(build_report_model(value, summary)),
                                         encoding="utf-8")
    stem.with_suffix(".json").write_text(render_json(_redact_diagnostic_json(
        {"report": asdict(value), "incident_summary": asdict(summary)})), encoding="utf-8")
    stem.with_suffix(".txt").write_text(render_emergency_triage(
        value, tuple(value.details["priority_candidates"]), capture_started_at="2026-11-12T10:00:41"),
        encoding="utf-8")
    print(name, HOBT, [item["resolution"] for item in value.details["lock_resources"]["resources"]])
