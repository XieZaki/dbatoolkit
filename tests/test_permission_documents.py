"""Offline checks for executable permission examples in shipped documentation."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_FENCE = re.compile(
    r"^[ \t]*(?P<fence>`{3,}|~{3,})[ \t]*(?P<lang>[^ \t\n]*)[^\n]*\n"
    r"(?P<sql>.*?)^[ \t]*(?P=fence)[ \t]*$", re.M | re.S,
)
_LITERAL = re.compile(
    r"--[^\n]*|/\*.*?\*/|(?:^|[ \t])\#[^\n]*"
    r"|'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|`(?:``|[^`])*`|\[(?:\]\]|[^\]])*\]"
    r"|\$(?P<tag>[A-Za-z_]\w*|)\$.*?\$(?P=tag)\$", re.S | re.M,
)


def mixed_blocks(text: str) -> list[int]:
    lines = []
    for block in _FENCE.finditer(text):
        if block["lang"].lower() not in {
            "", "sql", "tsql", "t-sql", "plsql", "postgresql", "pgsql", "mysql", "sqlserver",
        }:
            continue
        sql = _LITERAL.sub(" ", block["sql"])
        if re.search(r"\bGRANT\b(?!\s+OPTION\b)", sql, re.I) and re.search(r"\bREVOKE\b", sql, re.I):
            lines.append(text.count("\n", 0, block.start()) + 1)
    return lines


def test_executable_permission_examples_keep_rollback_separate() -> None:
    paths = sorted({*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md")})
    assert ROOT / "docs/DATABASE_PERMISSIONS.md" in paths
    found = {}
    for path in paths:
        matches = mixed_blocks(path.read_text(encoding="utf-8-sig"))
        if matches:
            found[str(path.relative_to(ROOT))] = matches
    assert not found


@pytest.mark.parametrize("body,expected", [
    ("GRANT SELECT ON t TO m;\n-- rollback\nREVOKE SELECT ON t FROM m;", [1]),
    ("grant select on t to m; /* note */ revoke select on t from m;", [1]),
    ("GRANT SELECT ON t TO m; -- REVOKE SELECT ON t FROM m", []),
    ("/* GRANT */ REVOKE SELECT ON t FROM m;", []),
    ("SELECT N'GRANT SELECT ON ''T'' TO m'; REVOKE SELECT ON t FROM m;", []),
    ("SELECT $$REVOKE foo$$; GRANT SELECT ON t TO m;", []),
    ("GRANT SELECT ON t TO m;\n```\n回撤前请核对 GRANT 记录。\n```sql\nREVOKE SELECT ON t FROM m;", []),
])
def test_document_scanner_distinguishes_sql_from_text(body: str, expected: list[int]) -> None:
    assert mixed_blocks(f"```sql\n{body}\n```") == expected
    assert mixed_blocks("```text\nGRANT and REVOKE\n```") == []
