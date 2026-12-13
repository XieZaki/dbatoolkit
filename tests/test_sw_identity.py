"""Oracle Slow Workbench. Session reuse, row-level XID binding and guarded navigation."""

import re
from html import unescape

import pytest
from test_rc6_shared_blocking_fix2 import channels
from test_slow_workbench_production import INSTANCE, production_shape_samples, sample, table_rows

from dba.oracle_slow import build_slow_report
from dba.settings import OracleSettings


def _report(samples):
    return build_slow_report(INSTANCE, tuple(samples), OracleSettings(), "19.0")


def _transactions(extra, *, reverse=False):
    samples = list(production_shape_samples())
    txs = list(samples[2].rows)
    txs.append({**txs[0], "transaction_age_seconds": 91, **extra})
    samples[2] = sample("transactions", txs[::-1] if reverse else txs)
    return _report(samples)


def _drawer(sections):
    return next(row["事务"] for row in table_rows(sections, "wb-session-details") if row["会话"] == "1:75")


@pytest.mark.parametrize("extra", [
    {"serial_number": 98765},
    {"logon_time": "2026-12-11 08:00:00"},
    {"saddr": "other-session"},
    {"taddr": "other-transaction"},
    {"transaction_addr": "other-transaction"},
    {"serial_number": 98765, "xidsqn": 9},
    {"xidsqn": None},
])
def test_oracle_only_the_matching_row_supplies_root_and_drawer(extra):
    report = _transactions(extra, reverse=True)
    payload, sections, html, cli = channels(report)
    details = payload["report"]["details"]
    txs = [tx for tx in details["transactions"] if tx["sid"] == 75]
    assert [tx["transaction_identity_verified"] for tx in txs] == [False, True]
    assert txs[0]["transaction_identity_quality"] == (
        "IDENTITY_INCOMPLETE" if not txs[0]["transaction_id"] else "UNVERIFIED")
    matched = details["oracle_verified_transactions"]["1:75"]
    assert matched["transaction_id"] == "1:2:75" and matched["transaction_age_seconds"] == 52975
    assert "saddr" not in matched and "transaction_addr" not in matched
    assert txs[0]["saddr"] == txs[1]["saddr"] == "[REDACTED OBJECT]"
    for owner in (details["roots"][0], payload["incident"]["root_cause_candidate"]):
        assert owner["transaction_identity_verified"] is True
        assert owner["transaction_id"] == matched["transaction_id"]
        assert owner["transaction_age_seconds"] == matched["transaction_age_seconds"]
    assert details["roots"][0]["manual_action"]["status"] == "SUPPRESSED"
    assert not payload["incident"]["recovery_actions"]
    assert [tx["transaction_id"] for tx in details["idle_transactions"] if tx["sid"] == 75] == ["1:2:75"]
    marked = [row for row in table_rows(sections, "transaction-analysis") if row["Session"].startswith("1:75:")]
    assert len(marked) == 2 and marked[0]["事务关联核验"] == "已确认"
    assert marked[0]["Session"] == "1:75:32490" and marked[0]["Age"] == "14:42:55"
    assert marked[1]["事务关联核验"] != "已确认" and marked[1]["Age"] == "00:01:31"
    card = dict(sections["wb-root-blocker-001"].fields)
    assert card["事务"] == "未结束事务 1:2:75" and card["未结束事务年龄"] == "14:42:55"
    assert "1:2:75（已核验）" in _drawer(sections) and "14:42:55" in _drawer(sections)
    banner = html.split('class="blocker-banner">', 1)[1].split("</div>", 1)[0]
    assert all(token in banner for token in ("1:75:32490", "1:2:75", "已核验", "14:42:55"))
    assert "1:2:75" in cli and "98765" not in cli and "1:2:9" not in cli


@pytest.mark.parametrize("extra", [{"xidsqn": 9}, {}])
def test_oracle_multiple_matching_xids_even_same_value_do_not_pick_first_or_last(extra):
    payload, sections, html, cli = channels(_transactions(extra))
    details = payload["report"]["details"]
    root = details["roots"][0]
    assert "1:75" not in details["oracle_verified_transactions"]
    assert all(not row["transaction_identity_verified"] for row in details["transactions"] if row["sid"] == 75)
    assert not any(row["sid"] == 75 for row in details["idle_transactions"])
    assert root["transaction_observed"] is True and root["transaction_identity_verified"] is False
    assert root["transaction_id"] is None and root["transaction_age_seconds"] is None
    assert payload["incident"]["root_cause_candidate"]["open_transaction"] == "UNKNOWN"
    assert not payload["incident"]["recovery_actions"]
    assert _drawer(sections) == dict(sections["wb-root-blocker-001"].fields)["事务"] == "事务归属未核验"
    rows = [row for row in table_rows(sections, "transaction-analysis") if row["Session"] == "1:75:32490"]
    assert len(rows) == 2 and all(row["事务关联核验"] == "已观察，关联身份未核验" for row in rows)
    banner = html.split('class="blocker-banner">', 1)[1].split("</div>", 1)[0]
    assert "事务归属未核验" in banner and "1:2:75" not in banner and "1:2:75" not in cli


@pytest.mark.parametrize(("serial", "status"), [(98765, "IDENTITY_CONFLICT"), (None, "IDENTITY_INCOMPLETE")])
def test_oracle_unbound_blocker_identity_is_native_only_never_clickable(serial, status):
    samples = list(production_shape_samples())
    edges = list(samples[3].rows)
    edges[0] = {**edges[0], "blocker_serial_number": serial}
    samples[3] = sample("blocking", edges)
    payload, sections, page, cli = channels(_report(samples))
    details = payload["report"]["details"]
    assert details["shared_blocking_graph"]["native_edges"][0]["status"] == status
    assert details["shared_blocking_graph"]["nodes"]["1:75"]["session_source"] is None
    assert not payload["incident"]["recovery_actions"]
    assert "1:75" in details["oracle_unbound_blocker_keys"]
    assert "1:75" not in details["oracle_verified_transactions"]
    assert _drawer(sections) == "事务归属未核验"
    assert not any(row["sid"] == 75 for row in details["idle_transactions"])
    observed = table_rows(sections, "wb-oracle-native-blocking")[0]
    assert observed["阻塞端"] == ("1:75:98765" if serial else "1:75")
    assert observed["阻塞端"] in cli and status in cli and status in page
    assert not re.search(r'data-(?:open-session|copy|copy-value)="1:75(?::[0-9]+)?"', page)
    assert 'data-session-unverified="true" data-session="1:75"' in page
    assert 'data-open-session="1:1032"' in page
    summary = unescape(page.split('id="copySummary"', 1)[1].split('data-copy="', 1)[1].split('"', 1)[0])
    assert "1:75:32490" not in summary and "1:75:98765" not in summary
    if serial is None:
        assert 'id="shared-node-1:75"' in page and "身份待核验" in page


@pytest.mark.parametrize("changed", [{}, {"serial_number": 999}, {"logon_time": None}])
def test_transaction_request_anchor_requires_the_matching_session_incarnation(changed):
    samples = list(production_shape_samples())
    requests = [dict(row, **changed) if row["sid"] == 1032 else row for row in samples[1].rows]
    samples[1] = sample("active_requests", requests)
    _, sections, _, _ = channels(_report(samples))
    table = sections["transaction-analysis"].tables[0]
    position = next(i for i, row in enumerate(table.rows) if row[0] == "1:1032:40642")
    anchors = [link for i, _, link in table.cell_links if i == position]
    assert len(anchors) == int(not changed)
    if anchors:
        assert "1:1032:40642" in sections[anchors[0][1:]].title
