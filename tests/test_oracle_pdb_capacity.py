"""Offline Oracle PDB capacity, exact wait attribution and report identity."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from test_oracle_slow_core import VIEWS, inventory
from test_permission_batch_one import run_command
from test_slow_workbench_production import INSTANCE, sample, views
from test_sql_timeout_recovery import make_driver
from test_sql_timeout_report import capture
from test_sw_capacity import CDB, PDB

from dba import __version__, runtime
from dba.oracle_slow import _lock_resources, build_slow_report
from dba.presentation import render_oracle_session_resources
from dba.settings import OracleSettings
from dba.sql_timeout import SqlDeadlineExpired

ROOT = Path(__file__).resolve().parents[1]
EMPTY = dict(inst_id=1, current_con_id=3, current_con_name="SAMPLEPDB", con_id=None, resource_visible=0,
             resource_name=None, current_utilization=None, limit_value=None)
PARAM = dict(inst_id=1, current_con_id=3, con_id=3, session_limit="257")


def setup_driver(row=EMPTY, access=True):
    driver = make_driver("oracle")
    inventory(driver, [*VIEWS, "V_$PARAMETER"] if access else VIEWS)
    driver.connection.data.update(session_capacity=[row], pdb_session_limit=[PARAM])
    return driver


@pytest.mark.parametrize("row,access,called", [
    (EMPTY, True, True), (CDB, True, True), (EMPTY, False, False),
    (PDB, True, False), (dict(EMPTY, current_con_id=1), True, False),
    (dict(EMPTY, current_con_id=0), True, False), (dict(EMPTY, current_con_id=None), True, False),
])
def test_lookup_scope_and_three_outputs(tmp_path, capsys, row, access, called):
    driver = setup_driver(row, access)
    details, page, console = capture(tmp_path, capsys, "oracle", "slow", driver)
    calls = [name for name, _ in driver.connection.calls]
    assert calls.count("pdb_session_limit") == int(called)
    assert calls.count("active_sessions") == calls.count("session_capacity") == 1
    cap = details["session_capacity"]
    assert cap["sampled_user_sessions"] == len(details["sessions"])
    for text in (page, console):
        assert "已观测用户会话数" in text
    if row == EMPTY:
        assert cap["total"] is None and not cap["rows"]
        assert details["full_profile_evidence_status"] == "PARTIAL"
        assert cap["maximum"] == ("257" if access else None)
        for text in (page, console):
            assert "无可见记录" in text and "PDB CON_ID=3" in text
            assert ("V$PARAMETER.sessions" in text and "257" in text) if access else "未取得 PDB 上限" in text
    if row == CDB:
        assert (cap["total"], cap["maximum"], cap["pdb_maximum"]) == (120, "400", "257")
        assert all("当前 PDB 配置上限" in text and "CDB 全库" in text for text in (page, console))
    if row == PDB:
        assert cap["maximum"] == PDB["limit_value"] and cap["total"] == 8


@pytest.mark.parametrize("rows", [[], [PARAM, PARAM], [dict(PARAM, inst_id=2)],
                                  [dict(PARAM, current_con_id=4)], [dict(PARAM, con_id=5)],
                                  [dict(PARAM, session_limit="0")], [dict(PARAM, session_limit="12.5")]])
def test_invalid_parameter_does_not_supply_capacity(tmp_path, capsys, rows):
    driver = setup_driver()
    driver.connection.data["pdb_session_limit"] = rows
    details, page, console = capture(tmp_path, capsys, "oracle", "slow", driver)
    cap = details["session_capacity"]
    assert cap["pdb_limit_status"] == "UNVERIFIED"
    assert cap["maximum"] is None and cap["total"] is None
    assert cap["guidance"] in page and cap["guidance"] in console


@pytest.mark.parametrize("error", [SqlDeadlineExpired("Execute"), RuntimeError("ORA-01031: insufficient privileges")])
def test_parameter_failure_keeps_independent_samples(tmp_path, capsys, error):
    driver = setup_driver()
    driver.connection.fail["pdb_session_limit"] = error
    details, page, console = capture(tmp_path, capsys, "oracle", "slow", driver)
    cap = details["session_capacity"]
    assert cap["pdb_limit_status"] == "FAILED" and cap["maximum"] is None
    assert details["sessions"] and details["full_profile_evidence_status"] == "PARTIAL"
    assert next(s for s in details["samples"] if s["collector"] == "session_metrics")["success"]
    assert all("PDB 参数查询失败" in text for text in (console, page))


def test_truncated_user_count_is_only_a_lower_bound():
    results = (sample("active_sessions", [dict(inst_id=1, sid=2)], truncated=True),
               sample("session_capacity", [EMPTY]))
    report = build_slow_report(INSTANCE, results, OracleSettings(), "19.0")
    assert "至少 1（采样截断）" in render_oracle_session_resources(report.details)
    assert report.details["session_capacity"]["total"] is None


def test_context_row_preserved_without_visible_resource():
    query = (ROOT / "sql/oracle/session_capacity.sql").read_text("utf8")
    with closing(sqlite3.connect(":memory:")) as db:
        db.create_function("SYS_CONTEXT", 2, lambda _, key: {"INSTANCE": 1, "CON_ID": 3, "CON_NAME": "PDB"}[key])
        db.create_function("TO_NUMBER", 1, int)
        db.executescript("CREATE TABLE dual(dummy); INSERT INTO dual VALUES (1);"
                         "CREATE TABLE v$resource_limit(con_id,resource_name,current_utilization,limit_value);"
                         "INSERT INTO v$resource_limit VALUES (4,'sessions',5,12),(3,'processes',8,13);")
        assert db.execute(query).fetchall() == [(1, 3, "PDB", None, None, None, None, 0)]
        db.execute("INSERT INTO v$resource_limit VALUES (3,'sessions',5,12)")
        assert db.execute(query).fetchall() == [(1, 3, "PDB", 3, "sessions", 5, 12, 1)]


EDGE = dict(inst_id=1, blocked_sid=21, blocked_serial_number=7, blocked_logon_time="T1", blocker_inst_id=1,
            blocker_sid=22, blocker_serial_number=8, blocker_logon_time="T2", wait_sequence=123,
            state="WAITING", event="enq: TX - row lock contention", current_wait_us=0)
LOCK = dict(EDGE, con_id=3, lock_type="TX", lock_id1=200, lock_id2=17, held_mode=6, request_mode=6)


@pytest.mark.parametrize("key", ["wait_sequence", "inst_id", "blocked_sid", "blocked_serial_number",
                                  "blocker_sid", "blocker_serial_number", "blocked_logon_time", "blocker_logon_time"])
def test_wait_identity(key):
    assert not _lock_resources([EDGE], [{**LOCK, key: 99}])


def test_wait_ambiguity_and_zero():
    assert _lock_resources([EDGE], [LOCK])[0]["current_wait_us"] == 0
    assert _lock_resources([EDGE, dict(EDGE, current_wait_us=75)], [LOCK])[0]["current_wait_us"] is None
    assert _lock_resources([dict(EDGE, current_wait_us=-1)], [LOCK])[0]["current_wait_us"] is None


@pytest.mark.parametrize("manifest", [None, "{", '{"application_version":"0.9.1","build_id":"bad/path"}',
                                       '{"application_version":"0.9.0","build_id":"older"}',
                                       '{"application_version":"0.9.1","build_id":"local-oracle-test"}'])
def test_report_identity(tmp_path, capsys, monkeypatch, manifest):
    monkeypatch.setattr(runtime, "__file__", str(tmp_path / "app/dba/runtime.py"))
    if manifest:
        (tmp_path / "portable-manifest.json").write_text(manifest, encoding="utf8")
    details, page, console = capture(tmp_path, capsys, "oracle", "slow", setup_driver())
    info = details["toolkit_build"]
    expected = "local-oracle-test" if "local-oracle-test" in (manifest or "") else None
    assert info["toolkit_version"] == __version__ and info["build_id"] == expected
    label = f"Toolkit {__version__} · 构建 {expected or '未记录'}"
    assert label in page and label in console
    assert "bad/path" not in json.dumps(info) + page + console


@pytest.mark.parametrize("privilege", [None, "READ", "SELECT"])
def test_optional_direct_evidence_and_decision(tmp_path, capsys, privilege):
    driver = setup_driver(access=False)
    direct = privilege is not None
    if direct:
        driver.connection.data["preflight_object_grants"].append(
            dict(privilege=privilege, grantable="NO", slow_view="V_$PARAMETER"))
    details, page, console = capture(tmp_path, capsys, "oracle", "slow", driver)
    account = details["account_security"]
    cap = details["session_capacity"]
    assert account["admission_status"] == "ALLOWED"
    assert account["pdb_parameter_direct"] is cap["pdb_parameter_direct"] is direct
    assert account["slow_unobserved_direct_grants"]["pdb_session_limit"] == ([] if direct else ["SYS.V_$PARAMETER"])
    assert cap["pdb_limit_status"] == ("AVAILABLE" if direct else "NOT_COLLECTED")
    assert cap["total"] is None
    assert cap["sampled_user_sessions"] == len(details["sessions"]) > 0
    assert sum(name == "pdb_session_limit" for name, _ in driver.connection.calls) == int(direct)
    for text in (page, console):
        assert account["summary"] in text and "含非活跃会话" in text
        assert text.index("已观测用户会话数") < text.index("总会话数")
        if not direct:
            assert cap["pdb_limit_reason"] == "DIRECT_GRANT_NOT_OBSERVED"
            assert cap["guidance"] in text and "同一 PDB" in text and "跳过补采" in text
        else:
            assert "未见直授" not in text and "V$PARAMETER.sessions" in text


@pytest.mark.parametrize("direct", [False, True])
def test_connection_advisory_never_runs_parameter_query(tmp_path, capsys, direct):
    driver = setup_driver(access=direct)
    account = run_command(tmp_path, capsys, "oracle", driver, "test-connection")["account_security"]
    assert account["pdb_parameter_direct"] is direct
    assert "SYS.V_$PARAMETER" in account["summary"]
    assert not any(name == "pdb_session_limit" for name, _ in driver.connection.calls)


@pytest.mark.parametrize("raw", [None, " ", "invalid"])
@pytest.mark.parametrize("total", [0, 8])
def test_missing_native_limit_preserves_usage_and_global_row(tmp_path, capsys, raw, total):
    driver = setup_driver()
    driver.connection.data["session_capacity"] = [CDB, dict(PDB, current_utilization=total, limit_value=raw)]
    cap_details, page, console = capture(tmp_path, capsys, "oracle", "slow", driver)
    cap = cap_details["session_capacity"]
    assert (cap["total"], cap["maximum"], cap["status"]) == (total, "257", "AVAILABLE")
    assert cap["rows"][1]["limit_value"] == raw
    assert cap["maximum_source"] == "V$PARAMETER.sessions"
    for text in (page, console):
        assert "CDB CON_ID=0 已用/上限 120/400" in text and "V$PARAMETER.sessions" in text
        assert "257" in text
    assert f"总会话数：{total}" in console


@pytest.mark.parametrize("rows", [[PDB, PDB], [dict(PDB, limit_value="UNLIMITED")],
                                  [dict(EMPTY, inst_id=2)], [dict(EMPTY, con_id=3)],
                                  [dict(PDB, con_id=4, limit_value=None)]])
def test_no_lookup_for_unverified_or_complete_capacity(tmp_path, capsys, rows):
    driver = setup_driver()
    driver.connection.data["session_capacity"] = rows
    details, _, _ = capture(tmp_path, capsys, "oracle", "slow", driver)
    assert "pdb_limit_status" not in details["session_capacity"]
    assert not any(name == "pdb_session_limit" for name, _ in driver.connection.calls)


def test_omitted_sample_is_not_proof_of_a_missing_grant():
    cap = build_slow_report(INSTANCE, (sample("session_capacity", [EMPTY]),),
                            OracleSettings(), "19.0").details["session_capacity"]
    assert cap["pdb_parameter_direct"] is None and cap["pdb_limit_reason"] == "NO_SAMPLE"
    assert "未见" not in cap["guidance"] and cap["sampled_user_sessions"] is None


def test_global_usage_without_direct_grant_is_not_complete_pdb_evidence(tmp_path, capsys):
    driver = setup_driver(CDB, access=False)
    details, page, console = capture(tmp_path, capsys, "oracle", "slow", driver)
    cap = details["session_capacity"]
    assert (cap["total"], cap["maximum"], cap["con_id"]) == (120, "400", 0)
    assert "pdb_maximum" not in cap
    assert details["data_visibility"] == details["full_profile_evidence_status"] == "PARTIAL"
    assert all("当前 PDB 配置上限" in text and cap["guidance"] in text for text in (page, console))


def test_legacy_has_no_pdb_grant_advisory(tmp_path, capsys):
    driver = setup_driver()
    driver.connection.data["preflight"][0]["server_version"] = "11.2.0.4"
    account = run_command(tmp_path, capsys, "oracle", driver, "test-connection")["account_security"]
    assert "pdb_parameter_direct" not in account
    assert "pdb_session_limit" not in account["slow_unobserved_direct_grants"]
    assert "V_$PARAMETER" not in account["summary"]


def test_pdb_observed_users_and_limit_in_three_outputs(tmp_path, capsys):
    driver = setup_driver()
    rows = driver.connection.data["active_sessions"]
    driver.connection.data["active_sessions"] = [
        dict(rows[0], sid=i + 10, serial_number=i + 20, status="ACTIVE" if i < 99 else "INACTIVE")
        for i in range(101)]
    driver.connection.data["pdb_session_limit"] = [dict(PARAM, session_limit="322")]
    details, page, console = capture(tmp_path, capsys, "oracle", "slow", driver)
    cap = details["session_capacity"]
    summary = cap["pdb_overview"]
    assert cap["rows"] == [] and cap["total"] is None and cap["status"] == "PARTIAL"
    assert summary["maximum_source"] == "V$PARAMETER.sessions"
    assert details["full_profile_evidence_status"] == "PARTIAL"
    assert len(summary["partial_reasons"]) == 1
    reason = summary["partial_reasons"][0]
    assert "查询成功" in reason and "用量不可见" in reason
    cards = page.split('class="grid kpi-grid"')[1].split("</article></div>")[0]
    detail = page.split('id="pdb-capacity-details">')[1].split("</details>")[0]
    assert "总会话数" not in cards and "无可见记录" not in cards
    for key, label, value in (("user_sessions", "已观测用户会话数", 101),
                              ("active_sessions", "活跃会话数", 99),
                              ("inactive_sessions", "非活跃会话数", 2),
                              ("maximum", "PDB 配置上限", "322")):
        assert summary[key] == value
        assert f'>{label}</span></div><strong class="kpi-value">{value}</strong>' in cards
        assert f"{label}：{value}" in console.split("容量详情")[0]
    for text in (detail, console):
        assert reason in text and "总会话数：无可见记录" in text and "采集失败" not in text
    calls = [name for name, _ in driver.connection.calls]
    for name in ("active_sessions", "session_capacity", "pdb_session_limit"):
        assert calls.count(name) == 1


@pytest.mark.parametrize("states,counts", [
    ([], (0, 0, 0)), (["INACTIVE", "KILLED", "SNIPED", None, "ACTIVE"], (1, 1, 3)),
])
def test_status_counts_are_disjoint_and_keep_other_statuses(states, counts):
    sessions = [dict(inst_id=1, sid=i + 1, serial_number=1, status=v) for i, v in enumerate(states)]
    report = build_slow_report(INSTANCE, (sample("active_sessions", sessions),
                               sample("session_capacity", [CDB, PDB])), OracleSettings(), "23.0")
    cap = report.details["session_capacity"]
    summary = cap["pdb_overview"]
    assert summary["user_sessions"] == len(states)
    assert tuple(summary[k] for k in ("active_sessions", "inactive_sessions", "other_sessions")) == counts
    assert not summary["partial_reasons"] and cap["rows"] == [CDB, PDB]
    sections, page = views(report)
    assert dict(sections["wb-pdb-overview"].fields)["PDB 配置上限"] == "200"
    for text in (page, render_oracle_session_resources(report.details)):
        assert "会话容量证据不完整" not in text
        assert ("其他状态 3 个" in text) == bool(states)
        assert "总会话数：8" in text and "CDB CON_ID=0 已用/上限 120/400" in text


@pytest.mark.parametrize("failed", [True, False])
def test_missing_or_truncated_user_sample(failed):
    rows = [] if failed else [dict(inst_id=1, sid=1, serial_number=2, status="ACTIVE")]
    report = build_slow_report(INSTANCE, (sample("active_sessions", rows, success=not failed, truncated=not failed),
                               sample("session_capacity", [PDB])), OracleSettings(), "23.0")
    summary = report.details["session_capacity"]["pdb_overview"]
    assert summary["inactive_sessions"] == (None if failed else 0)
    assert report.details["data_visibility"] == "PARTIAL"
    sections, page = views(report)
    fields = dict(sections["wb-pdb-overview"].fields)
    assert fields["活跃会话数"] == ("未知" if failed else "至少 1（采样截断）")
    assert fields["非活跃会话数"] == ("未知" if failed else "至少 0（采样截断）")
    assert all(summary["partial_reasons"][0] in text for text in (page, render_oracle_session_resources(report.details)))


@pytest.mark.parametrize("direct", [False, True])
def test_global_only_never_substitutes_global_ceiling(tmp_path, capsys, direct):
    details, page, console = capture(tmp_path, capsys, "oracle", "slow", setup_driver(CDB, direct))
    cap = details["session_capacity"]
    summary = cap["pdb_overview"]
    assert summary["maximum"] == ("257" if direct else None)
    assert (cap["total"], cap["maximum"]) == (120, "400")
    for text in (page, console):
        assert "仅返回 CDB 全库记录" in text and "总会话数：120" in text
        assert "PDB 配置上限：400" not in text
    assert "PDB 配置上限：" + ("257" if direct else "未取得") in console


@pytest.mark.parametrize("context", [0, 1, None])
def test_no_pdb_overview_without_known_pdb(tmp_path, capsys, context):
    driver = setup_driver(dict(EMPTY, current_con_id=context))
    details, page, console = capture(tmp_path, capsys, "oracle", "slow", driver)
    assert "pdb_overview" not in details["session_capacity"]
    assert 'id="pdb-capacity-details"' not in page and "PDB 配置上限：" not in console
