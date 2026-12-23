from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import (
    cleanup_registered_artifacts_if_passed,
    ensure_external_process_temp,
    measure_directory_artifacts,
    register_cleanup_path,
    resolve_external_temp_dir,
)

from scripts.check_repository_secrets import _line_findings, _python_findings, scan_repository

ROOT = Path(__file__).resolve().parents[1]


def _git(args: list[str], cwd: Path, *, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", *args], cwd=cwd, check=check,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)


@pytest.mark.skipif(shutil.which("git") is None, reason="git is unavailable")
def test_ignore_rules_cover_local_artifacts_and_keep_examples(tmp_path: Path) -> None:
    _git(["init", "-q"], tmp_path)
    shutil.copyfile(ROOT / ".gitignore", tmp_path / ".gitignore")
    candidates = {
        "config/inventory.yaml": True,
        "config/inventory/prod.yaml": True,
        "config/inventory/.gitkeep": False,
        "examples/inventory/sqlserver.example.yaml": False,
        "reports/report.html": True,
        "logs/dba.jsonl": True,
        "reports/plan.sqlplan": True,
        ".venv/Scripts/python.exe": True,
        ".tmp/pytest/credentials.enc": True,
        "mysql_login_test.py": True,
        "credentials.enc": True,
        "credentials.db": True,
        "credentials.db-journal": True,
        "credentials.db-wal": True,
        "credentials.db-shm": True,
        "var/credentials.credentials.enc": True,
        "master.key": True,
        "unlock.key": True,
    }
    for relative, expected in candidates.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("placeholder", encoding="utf-8")
        result = _git(["check-ignore", "--no-index", "-q", relative], tmp_path, check=False)
        assert (result.returncode == 0) is expected, relative


def test_windows_ci_pytest_temp_uses_runner_temp() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    workflow = (ROOT / ".github/workflows/build-portable-windows.yml").read_text(
        encoding="utf-8"
    )
    test_step = workflow.split("- name: Run Windows test suite", 1)[1].split(
        "- name:", 1
    )[0]

    assert "--basetemp=.tmp/pytest" not in pyproject
    assert "Join-Path $env:RUNNER_TEMP 'dbatoolkit-pytest'" in test_step
    assert "Join-Path $env:RUNNER_TEMP 'dbatoolkit-process-temp'" in test_step
    assert "Test-Path -LiteralPath $pytestTemp -PathType Container" in test_step
    assert "Windows runner current-user SID" in test_step
    assert "DACL trustee SIDs" in test_step
    assert "$env:TEMP = $processTemp" in test_step
    assert "$env:TMP = $processTemp" in test_step
    assert 'python -m pytest -q --basetemp="$pytestTemp"' in test_step


@pytest.mark.skipif(shutil.which("git") is None, reason="git is unavailable")
def test_local_inventory_survives_repository_update(tmp_path: Path) -> None:
    source = tmp_path / "checkout"
    source.mkdir()
    _git(["init", "--initial-branch=main"], source)
    shutil.copyfile(ROOT / ".gitignore", source / ".gitignore")
    (source / "README.md").write_text("release one", encoding="utf-8")
    _git(["add", ".gitignore", "README.md"], source)
    _git(["-c", "user.name=DBA test", "-c", "user.email=test@example.invalid",
          "commit", "-m", "initial"], source)
    first = _git(["rev-parse", "HEAD"], source).stdout.decode().strip()
    (source / "README.md").write_text("release two", encoding="utf-8")
    _git(["add", "README.md"], source)
    _git(["-c", "user.name=DBA test", "-c", "user.email=test@example.invalid",
          "commit", "-m", "update"], source)
    local_inventory = source / "config" / "inventory" / "site.yaml"
    local_inventory.parent.mkdir(parents=True)
    local_inventory.write_text("databases: []\n", encoding="utf-8")
    _git(["checkout", "--detach", first], source)
    assert local_inventory.read_text(encoding="utf-8") == "databases: []\n"
    _git(["checkout", "main"], source)
    assert local_inventory.read_text(encoding="utf-8") == "databases: []\n"
    assert (source / "README.md").read_text(encoding="utf-8") == "release two"


def test_secret_scanner_checks_tracked_files_without_echoing_values(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git is unavailable")
    _git(["init", "-q"], tmp_path)
    safe = tmp_path / "README.md"
    safe.write_text("Never commit a password. Use credential_alias.\n", encoding="utf-8")
    _git(["add", "README.md"], tmp_path)
    assert scan_repository(tmp_path) == []
    safe.write_text("pass" + "word: " + "actual-secret-value" + "\n", encoding="utf-8")
    _git(["add", "README.md"], tmp_path)
    findings = scan_repository(tmp_path)
    assert len(findings) == 1
    assert findings[0].path == "README.md" and findings[0].line == 1
    assert "actual-secret-value" not in repr(findings)


def test_secret_scanner_detects_literal_secret_forms_without_values() -> None:
    constructed_token = "github_pat_" + "abc123" + "..."
    key_header = "-----BEGIN " + "PRIVATE KEY-----"
    cases = [
        ("pass" + "word = " + '"' + "real-looking-secret-value" + '"',
         "credential literal assignment"),
        ("PWD=mysecret", "credential literal assignment"),
        ("postgresql://" + "user:" + "secret@host/db", "URL contains a password"),
        (key_header, "private key material"),
        (constructed_token, "GitHub token pattern"),
        ("Authorization: Bearer " + "A" * 24, "bearer token literal"),
        ("AWS_ACCESS_KEY_ID=AKIA" + "1234567890ABCDEF", "AWS access key pattern"),
    ]
    for line, reason in cases:
        findings = _line_findings("config.env", line)
        assert any(item.reason == reason for item in findings)
        assert all("mysecret" not in repr(item) for item in findings)


def test_secret_scanner_allows_dynamic_values_and_explicit_test_placeholders() -> None:
    lines = [
        "password = getpass.getpass()",
        "password = credential.password",
        "token = os.environ.get('API_TOKEN')",
        'password = "<REDACTED>"',
        'password = "<TEST_ONLY>"',
        'password = "DBA-Test-Secret-987654"',
        "Server=host;Password=$password",
        "Never store passwords in Git.",
    ]
    for line in lines:
        assert _line_findings("sample.py", line) == []


def test_secret_scanner_fails_closed_on_unparseable_python() -> None:
    malformed = "pass" + "word = " + '"' + "unfinished"
    findings = _python_findings("broken.py", malformed)
    assert len(findings) == 1
    assert findings[0].reason == "Python syntax error prevents reliable secret classification"


def test_secret_scanner_uses_staged_python_content_and_ignores_dynamic_inputs(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git is unavailable")
    _git(["init", "-q"], tmp_path)
    candidate = tmp_path / "sample.py"
    dynamic_code = (
        "import getpass, os\n"
        "password = getpass.getpass()\n"
        "token = os.environ.get('API_TOKEN')\n"
        "other = credential.password\n"
    )
    candidate.write_text(dynamic_code, encoding="utf-8")
    _git(["add", "sample.py"], tmp_path)
    assert scan_repository(tmp_path) == []

    literal_code = "pass" + "word = " + '"' + "real-looking-secret-value" + '"\n'
    candidate.write_text(dynamic_code + literal_code, encoding="utf-8")
    # The scanner audits the index, so an unstaged worktree edit is not mistaken
    # for content that would enter the commit.
    assert scan_repository(tmp_path) == []
    _git(["add", "sample.py"], tmp_path)
    findings = scan_repository(tmp_path)
    assert len(findings) == 1
    assert findings[0].reason == "credential literal assignment"
    assert "real-looking-secret-value" not in repr(findings)


def test_secret_scanner_checks_untracked_source_tests_and_configuration(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git is unavailable")
    _git(["init", "-q"], tmp_path)
    tracked = tmp_path / "README.md"
    tracked.write_text("safe tracked text\n", encoding="utf-8")
    _git(["add", "README.md"], tmp_path)
    literal = "pass" + "word = " + '"' + "real-looking-secret-value" + '"\n'
    (tmp_path / "untracked_check.py").write_text(literal, encoding="utf-8")
    findings = scan_repository(tmp_path)
    assert any(item.path == "untracked_check.py" and item.reason == "credential literal assignment"
               for item in findings)
    assert "real-looking-secret-value" not in repr(findings)
    (tmp_path / "untracked_check.py").write_text("password = \"<TEST_ONLY>\"\n", encoding="utf-8")
    assert scan_repository(tmp_path) == []


def test_secret_scanner_flags_tracked_runtime_artifact(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git is unavailable")
    _git(["init", "-q"], tmp_path)
    artifact = tmp_path / "reports" / "incident.html"
    artifact.parent.mkdir()
    artifact.write_text("safe redacted fixture", encoding="utf-8")
    _git(["add", "-f", "reports/incident.html"], tmp_path)
    findings = scan_repository(tmp_path)
    assert findings and findings[0].reason == "tracked local configuration or runtime artifact"


@pytest.mark.skipif(shutil.which("git") is None, reason="git is unavailable")
@pytest.mark.parametrize("filename", ["credentials.enc", "credentials.db", "credentials.db-journal",
                                     "credentials.db-wal", "credentials.db-shm"])
def test_secret_scanner_flags_encrypted_store_without_echoing_contents(tmp_path: Path, filename: str) -> None:
    _git(["init", "-q"], tmp_path)
    artifact = tmp_path / filename
    artifact.write_text("ciphertext-value-must-not-be-printed", encoding="utf-8")
    _git(["add", "-f", filename], tmp_path)
    findings = scan_repository(tmp_path)
    assert findings and "ciphertext-value-must-not-be-printed" not in repr(findings)


def test_upgrade_scripts_do_not_remove_user_state_or_manage_credentials() -> None:
    paths = ("deployment/windows/upgrade.ps1", "deployment/linux/upgrade.sh",
             "deployment/windows/bootstrap.ps1", "deployment/linux/bootstrap.sh")
    scripts = [(ROOT / path).read_text(encoding="utf-8").lower() for path in paths]
    for script in scripts:
        assert "git pull" not in script
        assert "remove-item" not in script and "rm -rf" not in script
        assert "credentials set" not in script and "credentials delete" not in script


def test_upgrade_scripts_resolve_paths_for_their_native_platform() -> None:
    windows = (ROOT / "deployment/windows/upgrade.ps1").read_text(encoding="utf-8")
    linux = (ROOT / "deployment/linux/upgrade.sh").read_text(encoding="utf-8")
    assert "Join-Path $PSScriptRoot" in windows
    assert "script_dir=$(CDPATH= cd --" in linux
    assert "D:\\DBA" not in windows and "D:\\DBA" not in linux


def test_example_inventories_use_disabled_rfc_addresses() -> None:
    files = sorted((ROOT / "examples/inventory").glob("*.example.yaml"))
    assert {path.stem.split(".")[0] for path in files} == {
        "sqlserver", "postgresql", "mysql", "oracle", "mongodb", "redis"}
    contents = "\n".join(path.read_text(encoding="utf-8") for path in files).lower()
    assert "enabled: false" in contents
    assert "credential_alias: example-only-" in contents
    assert "10.10." not in contents and "192.168." not in contents
    assert "password:" not in contents and "secret:" not in contents


def test_secret_scanner_scoped_redaction_fixture_exception() -> None:
    path = "tests/test_performance_triage.py"
    fixture = "def test_evidence_references_never_copy_captured_sql_or_credentials():\n    value = {'password': 'must-not-appear'}\n"
    assert not _python_findings(path, fixture)
    assert _python_findings("tests/other.py", fixture)
    assert _python_findings(path, fixture.replace("must-not-appear", "different-sensitive-value"))
    assert _python_findings(path, fixture.replace("test_evidence_references_never_copy_captured_sql_or_credentials", "test_other"))


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def test_pytest_temp_directories_stay_outside_repository_root(
    tmp_path: Path,
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    basetemp = tmp_path_factory.getbasetemp().resolve()
    resolved_tmp = tmp_path.resolve()
    assert not _is_relative_to(basetemp, ROOT)
    assert not _is_relative_to(resolved_tmp, ROOT)
    for forbidden in (".venv", ".tmp", "dist", "reports"):
        assert not _is_relative_to(resolved_tmp, ROOT / forbidden)


def test_no_test_script_or_config_points_temp_into_project_dirs() -> None:
    targets = [
        ROOT / "pyproject.toml",
        ROOT / "tests" / "conftest.py",
        ROOT / ".github" / "workflows" / "build-portable-windows.yml",
        *sorted((ROOT / "deployment").glob("*.ps1")),
    ]
    forbidden_patterns = (
        "--basetemp=.tmp",
        "--basetemp=.venv",
        "--basetemp=dist",
        "--basetemp=reports",
        "TEMP='.venv",
        'TEMP=".venv',
        "TMP='.venv",
        'TMP=".venv',
        "TEMP='.tmp",
        'TEMP=".tmp',
        "TMP='.tmp",
        'TMP=".tmp',
    )
    for path in targets:
        text = path.read_text(encoding="utf-8")
        for pattern in forbidden_patterns:
            assert pattern not in text, f"Forbidden temp redirect {pattern!r} in {path}"


def test_conftest_redirects_in_repo_temp_env_for_current_process_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = uuid.uuid4().hex
    in_repo_tmp = str(ROOT / ".tmp" / f"forbidden-pytest-{token}")
    in_repo_venv = str(ROOT / ".venv" / f"forbidden-test-{token}")
    assert not Path(in_repo_tmp).exists()
    assert not Path(in_repo_venv).exists()
    monkeypatch.setenv("TEMP", in_repo_tmp)
    monkeypatch.setenv("TMP", in_repo_venv)
    monkeypatch.setenv("TMPDIR", in_repo_tmp)
    monkeypatch.setattr(tempfile, "tempdir", in_repo_tmp)

    resolved = resolve_external_temp_dir(ROOT)
    assert not _is_relative_to(resolved, ROOT)

    redirected = ensure_external_process_temp(ROOT)
    assert not _is_relative_to(redirected, ROOT)
    assert not _is_relative_to(Path(os.environ["TEMP"]), ROOT)
    assert not _is_relative_to(Path(os.environ["TMP"]), ROOT)
    assert not _is_relative_to(Path(tempfile.gettempdir()), ROOT)
    assert not _is_relative_to(Path(os.environ["TMPDIR"]), ROOT)
    assert not Path(in_repo_tmp).exists()
    assert not Path(in_repo_venv).exists()


def test_pass_clean_fail_retain_cleanup_contract(tmp_path: Path) -> None:
    passed_dir = tmp_path / "passed-artifacts"
    passed_dir.mkdir()
    (passed_dir / "python312.dll").write_bytes(b"synthetic dll bytes")
    (passed_dir / "nested").mkdir()
    (passed_dir / "nested" / "update.zip").write_bytes(b"zip")
    stats = measure_directory_artifacts(passed_dir)
    assert stats == {
        "files": 2,
        "bytes": len(b"synthetic dll bytes") + len(b"zip"),
        "python_dlls": 1,
        "runtime_bins": 1,
    }

    outside = tmp_path / "sibling-preserved"
    outside.mkdir()
    (outside / "keep.txt").write_text("keep", encoding="utf-8")

    # Reject registering tmp_path itself or sibling outside allowed_root.
    node_fail = SimpleNamespace(
        _rep_setup=SimpleNamespace(passed=True),
        _rep_call=SimpleNamespace(passed=False),
        _rep_teardown=SimpleNamespace(passed=True),
    )
    register_cleanup_path(node_fail, passed_dir, allowed_root=tmp_path)  # type: ignore[arg-type]
    assert cleanup_registered_artifacts_if_passed(node_fail) is False
    assert passed_dir.exists()

    node_setup_fail = SimpleNamespace(
        _rep_setup=SimpleNamespace(passed=False),
        _rep_call=None,
        _rep_teardown=SimpleNamespace(passed=True),
    )
    register_cleanup_path(node_setup_fail, passed_dir, allowed_root=tmp_path)  # type: ignore[arg-type]
    assert cleanup_registered_artifacts_if_passed(node_setup_fail) is False
    assert passed_dir.exists()

    node_teardown_fail = SimpleNamespace(
        _rep_setup=SimpleNamespace(passed=True),
        _rep_call=SimpleNamespace(passed=True),
        _rep_teardown=SimpleNamespace(passed=False),
    )
    register_cleanup_path(node_teardown_fail, passed_dir, allowed_root=tmp_path)  # type: ignore[arg-type]
    assert cleanup_registered_artifacts_if_passed(node_teardown_fail) is False
    assert passed_dir.exists()

    with pytest.raises(ValueError):
        register_cleanup_path(node_fail, tmp_path, allowed_root=tmp_path)  # type: ignore[arg-type]

    node_pass = SimpleNamespace(
        _rep_setup=SimpleNamespace(passed=True),
        _rep_call=SimpleNamespace(passed=True),
        _rep_teardown=SimpleNamespace(passed=True),
    )
    register_cleanup_path(node_pass, passed_dir, allowed_root=tmp_path)  # type: ignore[arg-type]
    assert cleanup_registered_artifacts_if_passed(node_pass) is True
    assert not passed_dir.exists()
    assert (outside / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_system_scripts_write_bounded_fixed_summary_paths_only() -> None:
    system_scripts = [
        ROOT / "tests" / "test_system_cli.py",
        ROOT / "tests" / "integration" / "run_disk_growth_verification.py",
        ROOT / "tests" / "integration" / "run_docker_verification.ps1",
        ROOT / "tests" / "integration" / "run_mysql_verification.ps1",
        ROOT / "tests" / "integration" / "run_oracle_verification.ps1",
        ROOT / "tests" / "integration" / "run_postgresql_verification.ps1",
    ]
    for script in system_scripts:
        text = script.read_text(encoding="utf-8")
        assert ".tmp" in text
        assert "--basetemp" not in text
        assert "mkdtemp" not in text
        assert "NewGuid" not in text
