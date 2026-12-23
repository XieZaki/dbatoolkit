"""Offline checks for the pinned PostgreSQL 16.11 launch gate. No Docker or DB calls."""
import hashlib
import json
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from integration import verify_pg1611 as entry
from integration.pg16_lab.cluster import Stop

OLD = "pg-gate-audit-20261218"
NEW = "pg-slow-cli-20261218"
GATES = {"scripts/acceptance/verify_postgresql_timeout.py", "tests/test_postgresql_timeout_acceptance.py",
         "tests/test_repository_safety.py"}


def pin(sources: dict[str, str]) -> str:
    return hashlib.sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()


def manifest(root: Path, batch: str, sources: dict[str, str]) -> Path:
    path = root / "reports" / batch / "after.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"sources": sources}), encoding="utf8")
    return path


@pytest.fixture
def fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    # CI does not carry the ignored evidence directories. Only this synthetic tree uses test pins.
    sources = {f"dba/m{i}.py": hashlib.sha256(str(i).encode()).hexdigest() for i in range(425)}
    for name in {"sql/query.sql", "dba/cli.py", *GATES}:
        sources[name] = hashlib.sha256(name.encode()).hexdigest()
    previous = {**sources, "dba/cli.py": hashlib.sha256(b"old").hexdigest()}
    manifest(tmp_path, OLD, previous)
    manifest(tmp_path, NEW, sources)
    monkeypatch.setattr(entry, "ROOT", tmp_path)
    monkeypatch.setattr(entry, "BASELINE_244", pin(previous))
    monkeypatch.setattr(entry, "BASELINE_246", pin(sources))
    monkeypatch.setattr(entry, "docker", Mock(side_effect=AssertionError("offline only")))
    return sources


def populate(root: Path, *, omit_last: bool = False) -> None:
    for name in {"dba/cli.py", "sql/query.sql", *GATES}:
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(name.encode())
    for i in range(424 if omit_last else 425):
        (root / f"dba/m{i}.py").write_bytes(str(i).encode())


def test_pins() -> None:
    assert entry.BASELINE_244 == "81826c99fce03f3214b739730b98e6b1f037954a39e5b59766b6908979f78e43"
    assert entry.BASELINE_246 == "83942a4df3b71f4837a56b4590707ac93d99adb5431a2dc081536915dd09bbd0"
    assert entry.GATES == GATES


def test_frozen(fixture: dict[str, str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    populate(tmp_path)
    cache = tmp_path / "dba/__pycache__"
    cache.mkdir()
    (cache / "example.pyc").write_bytes(b"cache")
    reads: list[str] = []
    original = Path.read_bytes

    def read(path: Path) -> bytes:
        reads.append(path.relative_to(tmp_path).as_posix())
        return original(path)

    monkeypatch.setattr(Path, "read_bytes", read)
    entry.frozen()
    assert len(reads) == 430 and set(reads) == set(fixture)


@pytest.mark.parametrize("name", ["dba/cli.py", "dba/m424.py", "sql/query.sql", *sorted(GATES)])
def test_byte_drift(fixture: dict[str, str], tmp_path: Path, name: str) -> None:
    populate(tmp_path)
    (tmp_path / name).write_bytes(b"old" if name == "dba/cli.py" else b"changed")
    with pytest.raises(Stop, match="source_drift"):
        entry.frozen()


@pytest.mark.parametrize("extra", [True, False])
def test_file_set(fixture: dict[str, str], tmp_path: Path, extra: bool) -> None:
    populate(tmp_path, omit_last=not extra)
    if extra:
        (tmp_path / "sql/extra.sql").touch()
    with pytest.raises(Stop, match="scope_drift"):
        entry.frozen()


@pytest.mark.parametrize("batch", [OLD, NEW])
def test_unapproved_manifest(fixture: dict[str, str], tmp_path: Path, batch: str) -> None:
    manifest(tmp_path, batch, {**fixture, "dba/m0.py": "0" * 64})
    with pytest.raises(Stop, match="baseline_drift"):
        entry.frozen()


@pytest.mark.parametrize("change", ["second", "none", "rename", "missing", "extra", "missing-gate"])
def test_delta_even_with_consistent_digest(fixture: dict[str, str], tmp_path: Path,
                                           monkeypatch: pytest.MonkeyPatch, change: str) -> None:
    if change == "second":
        fixture["sql/query.sql"] = "0" * 64
    elif change == "none":
        fixture["dba/cli.py"] = hashlib.sha256(b"old").hexdigest()
    elif change == "rename":
        fixture["dba/other.py"] = fixture.pop("dba/m1.py")
    elif change == "missing":
        del fixture["dba/m1.py"]
    elif change == "extra":
        fixture["sql/extra.sql"] = "0" * 64
    else:
        fixture["sql/extra.sql"] = fixture.pop("tests/test_repository_safety.py")
    manifest(tmp_path, NEW, fixture)
    monkeypatch.setattr(entry, "BASELINE_246", pin(fixture))
    reason = "unexpected_delta" if change in {"second", "none", "rename"} else "baseline_drift"
    with pytest.raises(Stop, match=reason):
        entry.frozen()


def test_duplicate_key(fixture: dict[str, str], tmp_path: Path) -> None:
    path = manifest(tmp_path, NEW, fixture)
    path.write_text(path.read_text("utf8").replace('{"sources":', '{"sources":{}, "sources":'), encoding="utf8")
    with pytest.raises(Stop, match="duplicate_baseline_key"):
        entry.frozen()


def test_block_before_desktop(monkeypatch: pytest.MonkeyPatch) -> None:
    desktop = Mock(side_effect=AssertionError("desktop reached"))
    monkeypatch.setattr(entry, "desktop", desktop)
    monkeypatch.setattr(entry, "frozen", Mock(side_effect=Stop("source_drift")))
    monkeypatch.setattr(sys, "argv", ["verify_pg1611.py", "run", "--image",
                                     "postgres:16.11-bookworm@sha256:" + "a"*64, "--token", "1"*16])
    with pytest.raises(Stop, match="source_drift"):
        entry.main()
    desktop.assert_not_called()
