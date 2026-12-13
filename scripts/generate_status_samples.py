"""ISOLATED_OFFLINE_TEST: synthetic SQL Server Slow HTML/JSON for the status and concurrency fixes."""
from __future__ import annotations

import sys
from dataclasses import asdict
from pathlib import Path
from tempfile import mkdtemp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_slow_status_concurrency import (  # noqa: E402
    _prepare,
    _scenario_a_pure_concurrency,
    _scenario_b_blocking_pile_up,
)

from dba.cli import _redact_diagnostic_json  # noqa: E402
from dba.incident import build_incident_summary  # noqa: E402
from dba.presentation import render_json  # noqa: E402
from dba.reporting import HtmlReportRenderer, build_report_model  # noqa: E402

OUT = ROOT / "reports" / "offline-samples"
OUT.mkdir(parents=True, exist_ok=True)
OUT = Path(mkdtemp(prefix="status-", dir=OUT))
print(OUT)
for name, factory in (("high_concurrency", _scenario_a_pure_concurrency), ("blocking", _scenario_b_blocking_pile_up)):
    value = _prepare(factory())
    summary = build_incident_summary(value)
    html = OUT / f"slow_status_fix_{name}_synthetic.html"
    html.write_text(HtmlReportRenderer().render(build_report_model(value, summary)), encoding="utf-8")
    payload = _redact_diagnostic_json({"report": asdict(value), "incident_summary": asdict(summary)})
    data = OUT / f"slow_status_fix_{name}_synthetic.json"
    data.write_text(render_json(payload), encoding="utf-8")
    concurrency = value.details["concurrency"]
    print(name, html.stat().st_size, data.stat().st_size, sorted(f.title for f in value.findings),
          summary.primary_problem, concurrency["request_status_counts"], concurrency["wait_type_counts"])
