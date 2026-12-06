from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

import pytest
from conftest import measure_directory_artifacts, register_cleanup_path

from deployment.windows.release_package import (
    ReleasePackageError,
    _collect_files,
    create_update,
    verify_release,
    verify_update_archive,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BOOTSTRAP = PROJECT_ROOT / "deployment" / "windows" / "update-bootstrap.ps1"
ROLLBACK = PROJECT_ROOT / "deployment" / "windows" / "rollback-portable.ps1"
UPGRADE_PORTABLE = PROJECT_ROOT / "deployment" / "windows" / "upgrade-portable.ps1"
UPDATE_TOOLS = PROJECT_ROOT / "deployment" / "windows" / "update-tools"
POWERSHELL = shutil.which("powershell.exe") or shutil.which("powershell")
POWERSHELLS = tuple(dict.fromkeys(filter(None, (
    POWERSHELL,
    shutil.which("pwsh.exe") or shutil.which("pwsh"),
))))
DATABASES = ("mysql", "postgresql", "oracle", "sqlserver")
_INSTALL_DIRS = ("runtime", "app", "docs", "deployment", "driver-packages")
_INSTALL_ROOT_FILES = (
    "启动.bat",
    "升级.bat",
    "upgrade.bat",
    "dba.bat",
    "README.md",
    "使用说明.md",
    "portable-manifest.json",
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _directory_hashes(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): _sha256_file(path)
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


class SessionPortableAssets:
    """Thread-safe, immutable session cache for portable templates and Update ZIPs."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir
        self._lock = threading.Lock()
        self._templates: dict[tuple[str, bool], tuple[Path, dict[str, str], dict[str, str]]] = {}
        self._updates: dict[
            tuple[str, str, str, bool, tuple[tuple[str, str], ...], bool],
            tuple[Path, str],
        ] = {}

    def get_install_template(
        self,
        version: str,
        *,
        include_real_runtime: bool = True,
    ) -> tuple[Path, dict[str, str]]:
        key = (version, include_real_runtime)
        with self._lock:
            cached = self._templates.get(key)
            if cached is None:
                mode = "real" if include_real_runtime else "light"
                template_dir = self.base_dir / "t" / f"{version}-{mode}"
                staging_dir = template_dir.with_name(f".{template_dir.name}")
                if staging_dir.exists() or template_dir.exists():
                    raise FileExistsError(f"Session template path already exists: {template_dir}")
                default_hashes = _full_tree(
                    staging_dir,
                    version,
                    f"full-{version}",
                    include_real_runtime=include_real_runtime,
                )
                staging_dir.replace(template_dir)
                file_hashes = _directory_hashes(template_dir)
                cached = (template_dir, default_hashes, file_hashes)
                self._templates[key] = cached
            template_dir, default_hashes, expected_hashes = cached
            actual_hashes = _directory_hashes(template_dir)
            if actual_hashes != expected_hashes:
                raise AssertionError(f"Immutable session template mutated: {template_dir}")
            return template_dir, dict(default_hashes)

    def get_update_zip(
        self,
        version: str,
        build_id: str,
        *,
        minimum: str = "0.9.0",
        startup_fails: bool = False,
        driver_versions: dict[str, str] | None = None,
        include_real_runtime: bool = True,
    ) -> Path:
        driver_items = tuple(sorted((driver_versions or {}).items()))
        key = (version, build_id, minimum, startup_fails, driver_items, include_real_runtime)
        with self._lock:
            cached = self._updates.get(key)
            if cached is None:
                digest_tag = hashlib.sha256(repr(key).encode("utf-8")).hexdigest()[:12]
                target_dir = self.base_dir / "u" / digest_tag
                target_dir.mkdir(parents=True, exist_ok=True)
                zip_path = target_dir / f"DBAToolkit-{version}-Windows-x64-Update.zip"
                staging = target_dir / "build"
                staging.mkdir(exist_ok=False)
                full_root = staging / "full"
                _full_tree(
                    full_root,
                    version,
                    build_id,
                    minimum=minimum,
                    startup_fails=startup_fails,
                    driver_versions=driver_versions,
                    include_real_runtime=include_real_runtime,
                )
                create_update(full_root, zip_path, build_id)
                _verify_created_update_zip(zip_path, version)
                _remove_update_staging(staging, target_dir)
                zip_sha256 = _sha256_file(zip_path)
                cached = (zip_path, zip_sha256)
                self._updates[key] = cached
            zip_path, expected_sha256 = cached
            if _sha256_file(zip_path) != expected_sha256:
                raise AssertionError(f"Immutable session Update ZIP mutated: {zip_path}")
            return zip_path

    def verify_all_integrity(self) -> None:
        with self._lock:
            for template_dir, _, expected_hashes in self._templates.values():
                if _directory_hashes(template_dir) != expected_hashes:
                    raise AssertionError(f"Immutable session template mutated: {template_dir}")
            for zip_path, expected_sha256 in self._updates.values():
                if _sha256_file(zip_path) != expected_sha256:
                    raise AssertionError(f"Immutable session Update ZIP mutated: {zip_path}")


@pytest.fixture(scope="session")
def portable_test_assets(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[SessionPortableAssets]:
    assets_root = tmp_path_factory.mktemp("assets")
    assets = SessionPortableAssets(assets_root)
    yield assets
    assets.verify_all_integrity()
    # pytest owns session tmp directories; teardown outcomes are not yet final here.


@pytest.fixture
def portable_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    # Driver version folders and rollback copies need room under Windows path limits.
    return tmp_path_factory.mktemp("p")


@pytest.fixture
def c_portable_path(request: pytest.FixtureRequest) -> Path:
    # Avoid the extra pytest run and node directories for the deep real update tree.
    temp = Path(os.environ.get("TEMP") or tempfile.gettempdir()).resolve(strict=True)
    if temp.is_relative_to(PROJECT_ROOT):
        pytest.fail(f"C-class TEMP must be outside the repository: {temp}", pytrace=False)
    path = Path(tempfile.mkdtemp(prefix="c", dir=temp))
    register_cleanup_path(request.node, path, allowed_root=temp)
    return path


def _windows_path_units(path: Path) -> int:
    return len(str(path).encode("utf-16-le")) // 2


def _check_c_update_path_budget(root: Path, update: Path) -> None:
    """Project the real ZIP and install trees through the updater's generated names."""
    root, update = root.resolve(), update.resolve()
    # The 180-unit probe succeeded and the 256-unit probe did not start Python.
    # Keep 40 units below MAX_PATH for native startup and 20 for filesystem paths.
    runtime_limit, filesystem_limit = 220, 240
    guid = "0" * 32
    stage = root / "updates" / f".staging-{guid}"
    payload = stage / "payload"
    backup = root / "backup" / f"program-backup-20000101-000000-000-{guid}"
    quarantines = (stage / "failed-program", root / "updates" / f".rollback-{guid}")
    paths = {update, stage / "validation-inventory.yaml", backup / "rollback-manifest.json"}
    runtime_paths: set[Path] = set()

    def add_program(base: Path, relative: Path) -> None:
        paths.add(base / relative)
        if relative.parts[0] == "runtime":
            runtime_paths.add(base / relative)

    managed_files = {
        *_INSTALL_ROOT_FILES,
        "deployment/windows/startup_check.py",
        "deployment/windows/upgrade-portable.ps1",
        "deployment/windows/rollback-portable.ps1",
    }
    for entry in root.rglob("*"):
        relative = entry.relative_to(root)
        add_program(root, relative)
        if relative.parts[0] in {"runtime", "app", "docs"} or relative.as_posix() in managed_files:
            add_program(backup / "program", relative)

    with zipfile.ZipFile(update) as archive:
        for info in archive.infolist():
            member = Path(info.filename)
            paths.add(stage / member)
            if member.parts[0] != "payload" or len(member.parts) == 1:
                continue
            relative = Path(*member.parts[1:])
            for destination in (payload, root, *quarantines):
                add_program(destination, relative)
            if relative.parent == Path("app/default-driver-packages") and relative.suffix == ".zip":
                bundle_bytes = archive.read(info)
                with zipfile.ZipFile(BytesIO(bundle_bytes)) as bundle:
                    manifest = json.loads(bundle.read("driver.json"))
                    digest = hashlib.sha256(bundle_bytes).hexdigest()[:16]
                    version_id = f"{manifest['driver_version']}-{manifest['python_abi']}-{digest}"
                    version_root = root / "drivers" / manifest["database"] / "versions" / version_id
                    paths.update(version_root / item for item in bundle.namelist())

    for database in DATABASES:
        state = root / "drivers" / database / "state.json"
        paths.update((state, state.with_name(f"state.json.rollback-{guid}"),
                      backup / "driver-state" / database / "state.json"))

    longest = max(sorted(paths), key=_windows_path_units)
    longest_runtime = max(sorted(runtime_paths), key=_windows_path_units)
    if (_windows_path_units(longest) > filesystem_limit
            or _windows_path_units(longest_runtime) > runtime_limit):
        pytest.fail(
            "C-class Windows path budget exceeded before PowerShell ran. "
            f"Longest projected path: {_windows_path_units(longest)} UTF-16 units "
            f"(limit {filesystem_limit}): {longest}. "
            f"Longest runtime path: {_windows_path_units(longest_runtime)} UTF-16 units "
            f"(limit {runtime_limit}): {longest_runtime}. "
            f"Current TEMP: {root.parent.parent}. Test assets retained at {root.parent}.",
            pytrace=False,
        )


def test_update_hash_verification_does_not_depend_on_get_file_hash_module() -> None:
    scripts = (
        BOOTSTRAP,
        UPDATE_TOOLS / "apply-update.ps1",
        PROJECT_ROOT / "deployment" / "windows" / "upgrade-portable.ps1",
    )
    for script in scripts:
        source = script.read_text(encoding="utf-8")
        assert "Get-FileHash" not in source
        assert "Security.Cryptography.SHA256" in source


def _driver_zip(path: Path, database: str, version: str) -> str:
    manifest = {
        "schema_version": 1,
        "database": database,
        "driver_name": database,
        "driver_version": version,
        "module": "fake_driver",
        "distribution": database,
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
        "python_abi": f"cp{sys.version_info.major}{sys.version_info.minor}",
        "windows_arch": "x86_64",
        "supported_database_versions": ["synthetic"],
        "minimum_toolkit_version": "0.9.0",
        "required_dependencies": [],
        "native_components": [],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("driver.json", json.dumps(manifest, sort_keys=True))
        archive.writestr("site-packages/fake_driver.py", "READY = True\n")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _entry_source() -> str:
    return '''from __future__ import annotations
import hashlib, json, os, sys, zipfile
from pathlib import Path
root = Path(__file__).resolve().parents[1]
args = sys.argv[1:]
os.chdir(root)
if args == ["--version"]:
    manifest = json.loads((root / "portable-manifest.json").read_text(encoding="utf-8"))
    print("DBAToolkit " + manifest["application_version"])
elif "validate" in args:
    if "--inventory" not in args:
        raise SystemExit("staged validation must pass an explicit disposable Inventory")
    inventory = Path(args[args.index("--inventory") + 1])
    if not inventory.is_file() or inventory.read_text(encoding="utf-8").strip() != "databases: []":
        raise SystemExit("staged validation Inventory is missing or invalid")
    print("{\\"success\\":true}")
elif args[:2] == ["driver", "install"]:
    bundle = Path(args[args.index("--file") + 1])
    with zipfile.ZipFile(bundle) as archive:
        driver = json.loads(archive.read("driver.json"))
    digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
    version_id = f"{driver['driver_version']}-{driver['python_abi']}-{digest[:16]}"
    folder = root / "drivers" / driver["database"]
    versions = folder / "versions"
    target = versions / version_id
    target.mkdir(parents=True, exist_ok=True)
    (target / "driver.json").write_text(json.dumps(driver), encoding="utf-8")
    state_path = folder / "state.json"
    old = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"active": None, "backup": None}
    state = {"schema_version": 1, "active": version_id, "backup": old.get("active")}
    state_path.write_text(json.dumps(state, sort_keys=True), encoding="utf-8")
    print(json.dumps({"status":"INSTALLED","active_version":version_id}))
else:
    print("synthetic portable CLI")
'''


def _write_lightweight_runtime(runtime: Path, major_minor: str) -> None:
    for filename in ("python.exe", "python3.dll", f"python{major_minor}.dll", "vcruntime140.dll"):
        (runtime / filename).write_bytes(f"synthetic {filename} sentinel\n".encode("ascii"))
    (runtime / f"python{major_minor}._pth").write_text(".\n", encoding="ascii")


def _full_tree(
    root: Path,
    version: str,
    build_id: str,
    *,
    minimum: str = "0.9.0",
    startup_fails: bool = False,
    driver_versions: dict[str, str] | None = None,
    include_real_runtime: bool = True,
) -> dict[str, str]:
    root.mkdir(parents=True, exist_ok=False)
    runtime = root / "runtime"
    runtime.mkdir()
    major_minor = f"{sys.version_info.major}{sys.version_info.minor}"
    if include_real_runtime:
        base = Path(sys.base_prefix)
        shutil.copy2(base / "python.exe", runtime / "python.exe")
        for filename in ("python3.dll", f"python{major_minor}.dll", "vcruntime140.dll"):
            candidate = base / filename
            if candidate.is_file():
                shutil.copy2(candidate, runtime / filename)
        pth_name = f"python{major_minor}._pth"
        pth_lines = [str(base / f"python{major_minor}.zip"), str(base / "Lib"), str(base / "DLLs"), "."]
        (runtime / pth_name).write_text("\n".join(pth_lines) + "\n", encoding="ascii")
    else:
        _write_lightweight_runtime(runtime, major_minor)
    app = root / "app"
    (app / "sql").mkdir(parents=True)
    (app / "default-driver-packages").mkdir(parents=True)
    (app / "portable_entry.py").write_text(_entry_source(), encoding="utf-8")
    (app / "sql" / "synthetic.sql").write_text("SELECT 1\n", encoding="utf-8")
    (app / "dba").mkdir()
    (root / "docs").mkdir()
    (root / "docs" / "USAGE.md").write_text("synthetic docs\n", encoding="utf-8")
    manual_titles = {
        "用户操作手册.md": "# DBA Toolkit 用户操作手册",
        "DRIVER_SETUP.md": "# Windows 绿色便携版与数据库驱动",
        "UPDATE_GUIDE.md": "# Windows 便携版升级与回退指南",
        "故障排查.md": "# 常见故障排查",
    }
    for filename, title in manual_titles.items():
        (root / "docs" / filename).write_text(title + "\n合成文档内容\n", encoding="utf-8")
    (root / "使用说明.md").write_text("# DBA Toolkit Windows 便携版 — 快速入门\n合成文档内容\n", encoding="utf-8")
    (root / "README.md").write_text("synthetic portable package\n", encoding="utf-8")
    for filename in ("启动.bat", "升级.bat", "upgrade.bat", "dba.bat"):
        (root / filename).write_text("@echo off\r\n", encoding="utf-8")
    deployment = root / "deployment" / "windows"
    deployment.mkdir(parents=True)
    (deployment / "startup_check.py").write_text(
        "raise SystemExit(1)\n" if startup_fails else "raise SystemExit(0)\n", encoding="utf-8"
    )
    for source, target in (
        (PROJECT_ROOT / "deployment" / "windows" / "upgrade-portable.ps1", deployment / "upgrade-portable.ps1"),
        (PROJECT_ROOT / "deployment" / "windows" / "rollback-portable.ps1", deployment / "rollback-portable.ps1"),
        (PROJECT_ROOT / "deployment" / "windows" / "update-bootstrap.ps1", deployment / "update-bootstrap.ps1"),
    ):
        shutil.copy2(source, target)
    hashes: dict[str, str] = {}
    versions = driver_versions or {}
    for database in DATABASES:
        version_string = versions.get(database, "1.0.0" if version in {"0.9.0", "0.10.0"} else "1.1.0")
        bundle = app / "default-driver-packages" / f"{database}.zip"
        hashes[database] = _driver_zip(bundle, database, version_string)
        (root / "driver-packages").mkdir(exist_ok=True)
        shutil.copy2(bundle, root / "driver-packages" / f"{database}.zip")
    manifest = {
        "package_type": "Full",
        "application_version": version,
        "product_version": version,
        "minimum_supported_version": minimum,
        "maximum_supported_version": None,
        "runtime_version": f"{sys.version_info.major}.{sys.version_info.minor}",
        "architecture": "x64",
        "data_schema_version": 1,
        "driver_manifest_version": 1,
        "build_id": build_id,
    }
    (root / "portable-manifest.json").write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")
    return hashes


def _copy_package_contents(package: Path, root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for relative in _INSTALL_DIRS:
        # Always copy independently (no hard links) so per-test mutations never leak.
        shutil.copytree(package / relative, root / relative, copy_function=shutil.copy2)
    for filename in _INSTALL_ROOT_FILES:
        shutil.copy2(package / filename, root / filename)


def _install_tree(
    root: Path,
    version: str,
    *,
    custom_driver: bool = True,
    include_real_runtime: bool = True,
    assets: SessionPortableAssets | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    if assets is not None:
        template_dir, default_hashes = assets.get_install_template(
            version, include_real_runtime=include_real_runtime
        )
        _copy_package_contents(template_dir, root)
    else:
        root.parent.mkdir(parents=True, exist_ok=True)
        default_hashes = _full_tree(
            root,
            version,
            f"full-{version}",
            include_real_runtime=include_real_runtime,
        )
    (root / "deployment" / "windows" / "update-bootstrap.ps1").write_bytes(BOOTSTRAP.read_bytes())
    for path, content in (
        ("config/inventory.yaml", "databases: []\n"),
        ("config/runtime.yaml", "synthetic user config\n"),
        ("data/credential.sqlite", b"SYNTHETIC_CIPHERTEXT_ONLY"),
        ("reports/old.html", "synthetic report\n"),
        ("reports/snapshot.json", "{\"synthetic\":true}\n"),
        ("logs/user.log", "synthetic log\n"),
    ):
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8")
    for database, active_version in (("mysql", "1.0.0"), ("postgresql", "custom-9.9")):
        if database == "postgresql" and not custom_driver:
            continue
        driver_root = root / "drivers" / database
        versions = driver_root / "versions"
        versions.mkdir(parents=True)
        if database == "mysql":
            active = f"{active_version}-cp{sys.version_info.major}{sys.version_info.minor}-{default_hashes[database][:16]}"
        else:
            active = active_version
        (versions / active).mkdir()
        (versions / active / "driver.json").write_text("synthetic preserved package", encoding="utf-8")
        (driver_root / "state.json").write_text(json.dumps({
            "schema_version": 1, "active": active, "backup": None,
        }, sort_keys=True), encoding="utf-8")
    return default_hashes, _hash_user_files(root)


def _hash_user_files(root: Path) -> dict[str, str]:
    selected = (
        "config/inventory.yaml", "config/runtime.yaml", "data/credential.sqlite",
        "reports/old.html", "reports/snapshot.json", "logs/user.log",
        "drivers/postgresql/state.json", "driver-packages/custom.zip",
    )
    custom = root / "driver-packages" / "custom.zip"
    if not custom.exists():
        custom.write_bytes(b"SYNTHETIC CUSTOM DRIVER ARCHIVE")
    result: dict[str, str] = {}
    for relative in selected:
        path = root / relative
        if path.is_file():
            result[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def _verify_created_update_zip(update: Path, version: str) -> None:
    with zipfile.ZipFile(update) as archive:
        verify_update_archive(archive, version)
        names = {name.casefold() for name in archive.namelist()}
        for name in ("payload/使用说明.md", "payload/docs/用户操作手册.md",
                     "payload/docs/DRIVER_SETUP.md", "payload/docs/UPDATE_GUIDE.md",
                     "payload/docs/故障排查.md"):
            assert name.casefold() in names


def _remove_update_staging(staging: Path, parent: Path) -> None:
    if staging.resolve() != parent.resolve() / staging.name:
        raise ValueError(f"Update build directory escaped its temporary parent: {staging}")
    shutil.rmtree(staging)


def _make_update(
    tmp_path: Path,
    version: str,
    build_id: str,
    *,
    minimum: str = "0.9.0",
    startup_fails: bool = False,
    driver_versions: dict[str, str] | None = None,
    include_real_runtime: bool = True,
    assets: SessionPortableAssets | None = None,
) -> Path:
    update = tmp_path / f"DBAToolkit-{version}-Windows-x64-Update.zip"
    if assets is not None:
        cached = assets.get_update_zip(
            version,
            build_id,
            minimum=minimum,
            startup_fails=startup_fails,
            driver_versions=driver_versions,
            include_real_runtime=include_real_runtime,
        )
        shutil.copy2(cached, update)
        if _sha256_file(update) != _sha256_file(cached):
            raise AssertionError("Copied session Update ZIP differs from the verified asset")
        return update
    staging = tmp_path / f"build-{version}"
    staging.mkdir(exist_ok=False)
    full = staging / "full"
    _full_tree(
        full,
        version,
        build_id,
        minimum=minimum,
        startup_fails=startup_fails,
        driver_versions=driver_versions,
        include_real_runtime=include_real_runtime,
    )
    create_update(full, update, build_id)
    _verify_created_update_zip(update, version)
    _remove_update_staging(staging, tmp_path)
    return update


def test_release_verification_requires_full_update_and_standalone_chinese_manual(
    portable_path: Path,
    request: pytest.FixtureRequest,
) -> None:
    full_root = portable_path / "full"
    _full_tree(full_root, "0.9.0", "synthetic-release", include_real_runtime=False)
    release = portable_path / "release"
    release.mkdir()
    register_cleanup_path(request.node, full_root, allowed_root=portable_path)
    register_cleanup_path(request.node, release, allowed_root=portable_path)
    full_zip = release / "DBAToolkit-0.9.0-Windows-x64-Full.zip"
    with zipfile.ZipFile(full_zip, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(full_root.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(full_root).as_posix())
    update_zip = release / "DBAToolkit-0.9.0-Windows-x64-Update.zip"
    create_update(full_root, update_zip, "synthetic-release")
    manual = release / "DBAToolkit-0.9.0-User-Guide.md"
    shutil.copy2(PROJECT_ROOT / "使用说明.md", manual)
    sums = release / "DBAToolkit-0.9.0-SHA256SUMS.txt"
    artifacts = (full_zip, update_zip, manual)
    sums.write_text("".join(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
                             for path in artifacts), encoding="utf-8")

    result = verify_release(release, "0.9.0")

    assert result["manual_bytes"] == manual.stat().st_size
    assert result["manual_sha256"] == hashlib.sha256(manual.read_bytes()).hexdigest()


def test_update_payload_skips_runtime_bytecode_caches(portable_path: Path) -> None:
    root = portable_path / "program"
    cache = root / "app" / "__pycache__"
    cache.mkdir(parents=True)
    (root / "app" / "entry.py").write_text("print('portable')\n", encoding="utf-8")
    (root / "app" / "entry.pyc").write_bytes(b"synthetic stale bytecode")
    (cache / "entry.cpython-312.pyc").write_bytes(b"synthetic old runtime cache")

    files = _collect_files(root, ("app",))

    assert [name for name, _ in files] == ["app/entry.py"]


def test_release_verifier_rejects_non_chinese_manual_content(
    portable_path: Path,
    request: pytest.FixtureRequest,
) -> None:
    full_root = portable_path / "full"
    _full_tree(full_root, "0.9.0", "english-manual", include_real_runtime=False)
    (full_root / "docs" / "故障排查.md").write_text("English only\n", encoding="utf-8")
    update = portable_path / "english-manual.zip"
    register_cleanup_path(request.node, full_root, allowed_root=portable_path)
    register_cleanup_path(request.node, update, allowed_root=portable_path)
    create_update(full_root, update, "english-manual")

    with zipfile.ZipFile(update) as archive, pytest.raises(ReleasePackageError):
        verify_update_archive(archive, "0.9.0")


def _run_bootstrap(
    root: Path, package: Path | None = None, shell: str | None = None,
) -> subprocess.CompletedProcess[str]:
    executable = shell or POWERSHELL
    if not executable:
        pytest.skip("Windows PowerShell is required for the portable updater integration tests.")
    command = [executable, "-NoLogo", "-NoProfile", "-NonInteractive",
               "-File", str(BOOTSTRAP), "-InstallRoot", str(root)]
    if package is not None:
        command.extend(["-PackageZip", str(package)])
    return subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=90, check=False)


@pytest.mark.skipif(os.name != "nt" or not POWERSHELL, reason="Windows PowerShell portable package checks")
@pytest.mark.parametrize("shell", POWERSHELLS)
@pytest.mark.parametrize(("installed", "target"), (
    ("0.9.0", "0.10.0"),
    ("0.9.0", "0.11.0"),
    ("0.10.0", "0.11.0"),
))
def test_direct_update_transition_preserves_user_files_and_custom_driver(
    c_portable_path: Path,
    installed: str,
    target: str,
    shell: str,
    portable_test_assets: SessionPortableAssets,
) -> None:
    root = c_portable_path / "i"
    old_defaults, before = _install_tree(
        root, installed, include_real_runtime=True, assets=portable_test_assets
    )
    new_driver_versions = {database: "1.2.0" for database in DATABASES}
    source_update = portable_test_assets.get_update_zip(
        target, f"build-{target}", driver_versions=new_driver_versions, include_real_runtime=True
    )
    updates = root / "updates"
    updates.mkdir()
    update = updates / source_update.name
    shutil.copy2(source_update, update)
    _check_c_update_path_budget(root, update)

    result = _run_bootstrap(root, shell=shell)

    assert result.returncode == 0, (
        "Portable Update failed its synthetic direct transition: " + result.stdout + result.stderr
    )
    current = json.loads((root / "portable-manifest.json").read_text(encoding="utf-8"))
    assert current["application_version"] == target
    assert (root / "app" / "portable_entry.py").read_bytes() != b"old program"
    assert _hash_user_files(root) == before
    mysql_state = json.loads((root / "drivers" / "mysql" / "state.json").read_text(encoding="utf-8"))
    assert mysql_state["active"].startswith("1.2.0-")
    assert mysql_state["backup"].startswith("1.0.0-")
    custom_state = (root / "drivers" / "postgresql" / "state.json").read_text(encoding="utf-8")
    assert "custom-9.9" in custom_state
    assert list((root / "backup").glob("program-backup-*"))
    assert old_defaults["mysql"]


@pytest.mark.skipif(os.name != "nt" or not POWERSHELL, reason="Windows portable package checks")
@pytest.mark.parametrize("shell", POWERSHELLS)
def test_full_package_sha256_mismatch_rejects_upgrade(portable_path: Path, shell: str) -> None:
    package = portable_path / "synthetic-portable.zip"
    package.write_bytes(b"synthetic package with a deliberately incorrect digest")
    sidecar = Path(str(package) + ".sha256")
    sidecar.write_text("0" * 64 + "  " + package.name + "\n", encoding="ascii")
    install = portable_path / "installed-portable"
    (install / "runtime").mkdir(parents=True)
    (install / "app").mkdir()
    (install / "runtime" / "python.exe").write_bytes(b"synthetic runtime sentinel")
    (install / "app" / "portable_entry.py").write_bytes(b"synthetic program sentinel")
    (install / "启动.bat").write_bytes(b"synthetic launcher sentinel")
    before = {path.relative_to(install): path.read_bytes() for path in install.rglob("*") if path.is_file()}

    result = subprocess.run(
        [shell, "-NoLogo", "-NoProfile", "-NonInteractive",
         "-File", str(UPGRADE_PORTABLE), "-PackageZip", str(package), "-InstallDirectory", str(install)],
        capture_output=True, text=True, errors="replace", timeout=30, check=False,
    )

    assert result.returncode != 0
    assert "sha256 verification failed" in (result.stdout + result.stderr).lower()
    assert {path.relative_to(install): path.read_bytes() for path in install.rglob("*") if path.is_file()} == before
    assert package.read_bytes() == b"synthetic package with a deliberately incorrect digest"


@pytest.mark.skipif(os.name != "nt" or not POWERSHELL, reason="Windows PowerShell portable package checks")
@pytest.mark.parametrize("shell", POWERSHELLS)
def test_startup_failure_restores_program_and_keeps_user_files(
    c_portable_path: Path,
    shell: str,
    portable_test_assets: SessionPortableAssets,
) -> None:
    root = c_portable_path / "i"
    _, before = _install_tree(
        root, "0.9.0", include_real_runtime=True, assets=portable_test_assets
    )
    old_app = (root / "app" / "portable_entry.py").read_bytes()
    update = _make_update(
        c_portable_path,
        "0.10.0",
        "bad-startup",
        startup_fails=True,
        include_real_runtime=True,
        assets=portable_test_assets,
    )
    _check_c_update_path_budget(root, update)

    result = _run_bootstrap(root, update, shell)

    assert result.returncode != 0
    assert "automatically" in (result.stdout + result.stderr).lower() or "restored" in (result.stdout + result.stderr).lower()
    assert (root / "app" / "portable_entry.py").read_bytes() == old_app
    assert json.loads((root / "portable-manifest.json").read_text(encoding="utf-8"))["application_version"] == "0.9.0"
    assert _hash_user_files(root) == before
    assert list((root / "backup").glob("program-backup-*"))


@pytest.mark.skipif(os.name != "nt" or not POWERSHELL, reason="Windows PowerShell portable package checks")
@pytest.mark.parametrize("shell", POWERSHELLS)
@pytest.mark.parametrize("failure", ("truncated", "payload_hash", "missing_file", "unsupported", "disk_space"))
def test_invalid_update_fails_before_program_or_user_files_change(
    portable_path: Path,
    failure: str,
    shell: str,
    portable_test_assets: SessionPortableAssets,
    request: pytest.FixtureRequest,
) -> None:
    root = portable_path / "portable"
    register_cleanup_path(request.node, root, allowed_root=portable_path)
    _, before = _install_tree(
        root, "0.9.0", include_real_runtime=False, assets=portable_test_assets
    )
    old_app = (root / "app" / "portable_entry.py").read_bytes()
    base_update = portable_test_assets.get_update_zip(
        "0.11.0", "invalid-fixture", minimum="0.9.0", include_real_runtime=False
    )
    if failure == "truncated":
        update = portable_path / base_update.name
        update.write_bytes(base_update.read_bytes()[:100])
    else:
        update = portable_path / ("edited-" + base_update.name)
        with zipfile.ZipFile(base_update) as source, zipfile.ZipFile(update, "w", zipfile.ZIP_DEFLATED) as target:
            for info in source.infolist():
                data = source.read(info.filename)
                if failure == "payload_hash" and info.filename == "payload/app/sql/synthetic.sql":
                    # Preserve the manifest size so this case reaches the SHA-256 check.
                    data = b"X" + data[1:]
                elif failure == "missing_file" and info.filename == "payload/app/sql/synthetic.sql":
                    continue
                elif failure == "unsupported" and info.filename == "update-manifest.json":
                    manifest = json.loads(data)
                    manifest["minimum_supported_version"] = "0.10.0"
                    data = json.dumps(manifest).encode("utf-8")
                elif failure == "disk_space" and info.filename == "update-manifest.json":
                    manifest = json.loads(data)
                    manifest["payload_total_bytes"] = 2**63 - 1
                    data = json.dumps(manifest).encode("utf-8")
                target.writestr(info.filename, data)
    register_cleanup_path(request.node, update, allowed_root=portable_path)

    result = _run_bootstrap(root, update, shell)

    assert result.returncode != 0
    expected_errors = {
        "truncated": ("central directory", "end of central directory"),
        "payload_hash": ("update payload hash verification failed",),
        "missing_file": ("archive entries do not match", "archive is missing a manifest file"),
        "unsupported": ("does not support the installed toolkit version",),
        "disk_space": ("insufficient free disk space",),
    }
    output = (result.stdout + result.stderr).lower()
    assert any(message in output for message in expected_errors[failure]), output
    assert (root / "app" / "portable_entry.py").read_bytes() == old_app
    assert _hash_user_files(root) == before


@pytest.mark.skipif(os.name != "nt" or not POWERSHELL, reason="Windows PowerShell portable package checks")
def test_running_toolkit_process_blocks_upgrade(
    c_portable_path: Path,
    portable_test_assets: SessionPortableAssets,
) -> None:
    root = c_portable_path / "i"
    _install_tree(root, "0.9.0", include_real_runtime=True, assets=portable_test_assets)
    update = _make_update(
        c_portable_path, "0.10.0", "running-check", include_real_runtime=False, assets=portable_test_assets
    )
    process = subprocess.Popen([str(root / "runtime" / "python.exe"), "-I", "-c", "import time; time.sleep(30)"])
    try:
        time.sleep(0.5)
        result = _run_bootstrap(root, update)
        assert result.returncode != 0
        assert "still running" in (result.stdout + result.stderr).lower()
        assert json.loads((root / "portable-manifest.json").read_text(encoding="utf-8"))["application_version"] == "0.9.0"
    finally:
        process.terminate()
        process.wait(timeout=10)


@pytest.mark.skipif(os.name != "nt" or not POWERSHELL, reason="Windows PowerShell portable package checks")
@pytest.mark.parametrize("shell", POWERSHELLS)
def test_manual_rollback_restores_program_only(
    c_portable_path: Path,
    shell: str,
    portable_test_assets: SessionPortableAssets,
) -> None:
    root = c_portable_path / "i"
    _, before = _install_tree(
        root, "0.9.0", include_real_runtime=True, assets=portable_test_assets
    )
    update = _make_update(
        c_portable_path, "0.10.0", "manual-rollback", include_real_runtime=True, assets=portable_test_assets
    )
    _check_c_update_path_budget(root, update)
    result = _run_bootstrap(root, update, shell)
    assert result.returncode == 0, result.stderr
    backup = next((root / "backup").glob("program-backup-*"))
    rolled_back = subprocess.run(
        [shell, "-NoLogo", "-NoProfile", "-NonInteractive",
         "-File", str(ROLLBACK),
         "-InstallRoot", str(root), "-BackupDirectory", str(backup)],
        capture_output=True, text=True, errors="replace", timeout=60, check=False,
    )
    assert rolled_back.returncode == 0
    assert json.loads((root / "portable-manifest.json").read_text(encoding="utf-8"))["application_version"] == "0.9.0"
    assert _hash_user_files(root) == before


def test_lightweight_tree_omits_real_python_dlls_and_removes_staging_dirs(
    portable_path: Path,
    portable_test_assets: SessionPortableAssets,
    request: pytest.FixtureRequest,
) -> None:
    light_root = portable_path / "light-install"
    register_cleanup_path(request.node, light_root, allowed_root=portable_path)
    _install_tree(light_root, "0.9.0", include_real_runtime=False, assets=portable_test_assets)

    assert not (light_root / "seed").exists()
    runtime_stats = measure_directory_artifacts(light_root / "runtime")
    assert runtime_stats["python_dlls"] == 2
    for dll in (light_root / "runtime").glob("python*.dll"):
        assert dll.read_bytes() == f"synthetic {dll.name} sentinel\n".encode("ascii")
    assert runtime_stats["bytes"] < 4096

    update = _make_update(
        portable_path,
        "0.10.0",
        "light-staging-check",
        include_real_runtime=False,
    )
    register_cleanup_path(request.node, update, allowed_root=portable_path)
    assert not list(portable_path.glob("build-*"))


def test_session_portable_assets_are_isolated_and_immutable(
    portable_path: Path,
    portable_test_assets: SessionPortableAssets,
    request: pytest.FixtureRequest,
) -> None:
    first = portable_path / "first"
    second = portable_path / "second"
    register_cleanup_path(request.node, first, allowed_root=portable_path)
    register_cleanup_path(request.node, second, allowed_root=portable_path)

    def install(root: Path) -> None:
        _install_tree(root, "0.9.0", include_real_runtime=False, assets=portable_test_assets)

    with ThreadPoolExecutor(max_workers=2) as executor:
        list(executor.map(install, (first, second)))

    template_dir, _ = portable_test_assets.get_install_template("0.9.0", include_real_runtime=False)
    sample_rel = Path("app") / "sql" / "synthetic.sql"
    assert not os.path.samefile(first / sample_rel, second / sample_rel)
    assert not os.path.samefile(first / sample_rel, template_dir / sample_rel)
    assert (first / sample_rel).stat().st_nlink == 1

    (first / sample_rel).write_text("MUTATED\n", encoding="utf-8")
    assert (second / sample_rel).read_text(encoding="utf-8") == "SELECT 1\n"
    portable_test_assets.verify_all_integrity()

    cached_zip = portable_test_assets.get_update_zip(
        "0.11.0", "immutability-check", include_real_runtime=False
    )
    before_digest = _sha256_file(cached_zip)
    portable_test_assets.verify_all_integrity()
    assert _sha256_file(cached_zip) == before_digest


def test_install_without_session_builds_directly_in_target(portable_path: Path) -> None:
    root = portable_path / "install"
    _install_tree(root, "0.9.0", include_real_runtime=False)
    assert (root / "portable-manifest.json").is_file()
    assert not list(portable_path.glob("seed-*"))
    assert (root / "runtime" / "python.exe").stat().st_size < 4096


def test_failed_update_build_retains_staging(portable_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_build(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("synthetic packaging failure")

    monkeypatch.setattr(sys.modules[__name__], "create_update", fail_build)
    with pytest.raises(RuntimeError, match="synthetic packaging failure"):
        _make_update(portable_path, "0.10.0", "failed-build", include_real_runtime=False)
    assert (portable_path / "build-0.10.0" / "full" / "portable-manifest.json").is_file()
