from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path

import pytest

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_CLEANUP_PATHS_KEY = "_dba_managed_cleanup_paths"
_CLEANUP_ROOT_KEY = "_dba_managed_cleanup_root"


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def resolve_external_temp_dir(
    project_root: Path = _PROJECT_ROOT,
    env: Mapping[str, str] | None = None,
) -> Path:
    """Return a writable temporary directory guaranteed to sit outside project_root."""
    environ = os.environ if env is None else env
    candidates: list[Path] = []
    for key in ("TEMP", "TMP", "TMPDIR"):
        raw = environ.get(key)
        if raw:
            candidates.append(Path(raw))
    if os.name == "nt":
        for base_key in ("LOCALAPPDATA", "USERPROFILE"):
            base = environ.get(base_key)
            if base:
                base_path = Path(base)
                candidates.append(
                    base_path / "Temp" if base_key == "LOCALAPPDATA" else base_path / "AppData" / "Local" / "Temp"
                )
        sys_root = environ.get("SystemRoot")
        if sys_root:
            candidates.append(Path(sys_root) / "Temp")
    else:
        candidates.append(Path("/tmp"))

    for candidate in candidates:
        resolved = candidate.resolve()
        if _is_within(resolved, project_root):
            continue
        try:
            resolved.mkdir(parents=True, exist_ok=True)
            probe = resolved / f".dba-temp-probe-{os.getpid()}-{uuid.uuid4().hex[:8]}"
            probe.mkdir(exist_ok=False)
            probe.rmdir()
            return resolved
        except OSError:
            continue
    raise RuntimeError("Could not locate a writable temporary directory outside the project root.")


def ensure_external_process_temp(project_root: Path = _PROJECT_ROOT) -> Path:
    """Redirect process-local TEMP/TMP/tempfile.tempdir outside project_root when needed."""
    needs_redirect = any(
        os.environ.get(key) and _is_within(Path(os.environ[key]), project_root)
        for key in ("TEMP", "TMP", "TMPDIR")
    )
    current_tempdir = tempfile.tempdir
    if current_tempdir and _is_within(Path(current_tempdir), project_root):
        needs_redirect = True
    if not needs_redirect:
        current = Path(tempfile.gettempdir()).resolve()
        if not _is_within(current, project_root):
            return current

    external = resolve_external_temp_dir(project_root)
    external_str = str(external)
    for key in ("TEMP", "TMP", "TMPDIR"):
        os.environ[key] = external_str
    tempfile.tempdir = external_str
    return external


def register_cleanup_path(
    node: pytest.Item,
    path: Path,
    *,
    allowed_root: Path,
) -> None:
    """Register a large test-owned artifact path inside allowed_root for pass-only cleanup."""
    resolved_path = path.resolve()
    resolved_root = allowed_root.resolve()
    if resolved_path == resolved_root or not _is_within(resolved_path, resolved_root):
        raise ValueError(f"Cleanup path must sit strictly inside {resolved_root}: {resolved_path}")
    setattr(node, _CLEANUP_ROOT_KEY, resolved_root)
    registered: list[Path] = getattr(node, _CLEANUP_PATHS_KEY, [])
    if resolved_path not in registered:
        registered.append(resolved_path)
    setattr(node, _CLEANUP_PATHS_KEY, registered)


def cleanup_registered_artifacts_if_passed(node: object) -> bool:
    """Clean registered paths only when setup, call, and teardown all passed."""
    rep_setup = getattr(node, "_rep_setup", None)
    rep_call = getattr(node, "_rep_call", None)
    rep_teardown = getattr(node, "_rep_teardown", None)
    if not (
        rep_setup is not None and getattr(rep_setup, "passed", False)
        and rep_call is not None and getattr(rep_call, "passed", False)
        and rep_teardown is not None and getattr(rep_teardown, "passed", False)
    ):
        return False
    allowed_root: Path | None = getattr(node, _CLEANUP_ROOT_KEY, None)
    paths: list[Path] = list(getattr(node, _CLEANUP_PATHS_KEY, ()))
    if allowed_root is None or not paths:
        return False
    for target in paths:
        try:
            resolved_target = target.resolve()
            if resolved_target != target or resolved_target == allowed_root or not _is_within(
                resolved_target, allowed_root
            ):
                continue
            if resolved_target.is_dir():
                shutil.rmtree(resolved_target, ignore_errors=True)
            elif resolved_target.exists():
                resolved_target.unlink(missing_ok=True)
        except (OSError, RuntimeError):
            # Cleanup must never mask or alter test results.
            continue
    return True


def measure_directory_artifacts(root: Path) -> dict[str, int]:
    """Return file count, total bytes, and Python runtime binary counts under root."""
    files = 0
    total_bytes = 0
    python_dlls = 0
    runtime_bins = 0
    if not root.exists():
        return {"files": 0, "bytes": 0, "python_dlls": 0, "runtime_bins": 0}
    for dirpath, _, filenames in os.walk(root):
        for filename in filenames:
            files += 1
            path = Path(dirpath) / filename
            try:
                total_bytes += path.stat().st_size
            except OSError:
                pass
            lowered = filename.casefold()
            if lowered.startswith("python3") and lowered.endswith(".dll"):
                python_dlls += 1
            if lowered in {"python.exe", "python3.dll", "vcruntime140.dll"} or (
                lowered.startswith("python3") and lowered.endswith(".dll")
            ):
                runtime_bins += 1
    return {
        "files": files,
        "bytes": total_bytes,
        "python_dlls": python_dlls,
        "runtime_bins": runtime_bins,
    }


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    ensure_external_process_temp(_PROJECT_ROOT)
    basetemp = getattr(config.option, "basetemp", None)
    if basetemp:
        resolved_basetemp = Path(basetemp).resolve()
        if _is_within(resolved_basetemp, _PROJECT_ROOT):
            raise pytest.UsageError(
                "Refusing --basetemp inside the repository root "
                f"({resolved_basetemp}). Omit --basetemp or use a directory outside {_PROJECT_ROOT}."
            )


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[None]) -> Iterator[None]:
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"_rep_{rep.when}", rep)
    if rep.when == "teardown":
        cleanup_registered_artifacts_if_passed(item)


class FakeSqlDeadlineClock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def sql_deadline_clock(monkeypatch: pytest.MonkeyPatch) -> FakeSqlDeadlineClock:
    """Inject a deterministic monotonic clock into Adapter-created SQL deadlines."""
    from dba.sql_timeout import SqlDeadline

    clock = FakeSqlDeadlineClock()
    original_start = SqlDeadline.start.__func__

    def start(
        cls: type[SqlDeadline], timeout_seconds: int,
        *, clock: Callable[[], float] | None = None,
    ) -> SqlDeadline:
        return original_start(
            cls, timeout_seconds, clock=clock if clock is not None else clock_value,
        )

    clock_value: Callable[[], float] = clock
    monkeypatch.setattr(SqlDeadline, "start", classmethod(start))
    return clock


@pytest.fixture(autouse=True)
def credential_test_endpoint(request: pytest.FixtureRequest, tmp_path: Path,
                             monkeypatch: pytest.MonkeyPatch) -> None:
    import dba.credential_session as session
    from dba.credentials import KeyringCredentialStore

    # No suite member may discover the real user's default file/keyring/session.
    for variable in ("APPDATA", "LOCALAPPDATA", "XDG_CONFIG_HOME", "XDG_STATE_HOME"):
        monkeypatch.setenv(variable, str(tmp_path / variable.lower()))
    monkeypatch.setattr(KeyringCredentialStore, "_load_keyring", lambda self: self._keyring)

    endpoint = (rf"\\.\pipe\dba-unit-{uuid.uuid4().hex}" if os.name == "nt"
                else str(tmp_path / "unused-agent.sock"))
    monkeypatch.setattr(session, "_endpoint", lambda: endpoint)

    def no_default_agent(_self: session.CredentialSessionClient) -> None:
        pytest.fail("Unit test must inject its own IPC agent")

    monkeypatch.setattr(session.CredentialSessionClient, "ensure_agent", no_default_agent)


@pytest.fixture
def isolated_credential_ipc(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                            credential_test_endpoint: None) -> Iterator[str]:
    """Real IPC with a unique endpoint in both processes; never probe the user agent."""
    import dba.credential_session as session

    endpoint = (rf"\\.\pipe\dba-test-{uuid.uuid4().hex}" if os.name == "nt"
                else str(tmp_path / "agent.sock"))
    monkeypatch.setattr(session, "_endpoint", lambda: endpoint)
    bootstrap = (
        "import os,sys; from pathlib import Path; import dba.credential_session as s; "
        "endpoint=sys.argv[1]; original=s._windows_identity; "
        "s._windows_identity=lambda: (original()[0], endpoint); "
        "s._unix_socket_path=lambda: Path(endpoint); s.serve_agent()"
    )
    agent = subprocess.Popen([sys.executable, "-c", bootstrap, endpoint],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.PIPE)
    client = session.CredentialSessionClient()

    def existing_agent_only(_self: session.CredentialSessionClient) -> None:
        assert client.request("STATUS") is not None, "isolated test agent stopped"

    monkeypatch.setattr(session.CredentialSessionClient, "ensure_agent", existing_agent_only)
    try:
        deadline = time.monotonic() + 8
        while client.request("STATUS") is None:
            assert agent.poll() is None, "isolated test agent exited before becoming ready"
            assert time.monotonic() < deadline, "isolated test agent startup timed out"
            time.sleep(0.05)
        yield endpoint
    finally:
        if agent.poll() is None:
            agent.terminate()
        agent.communicate(timeout=10)

_DATABASE_MARKERS = {
    "test_mysql": "mysql",
    "test_mysql_privileges": "mysql",
    "test_postgresql": "postgresql",
    "test_sqlserver": "sqlserver",
    "test_oracle": "oracle",
}


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Give existing flat tests a default layer without relocating the suite."""
    for item in items:
        path = Path(str(item.path))
        module_name = path.stem
        database_marker = _DATABASE_MARKERS.get(module_name)
        if database_marker:
            item.add_marker(getattr(pytest.mark, database_marker))

        if not any(
            list(item.iter_markers(name)) for name in ("unit", "integration", "system")
        ):
            item.add_marker(pytest.mark.unit)
