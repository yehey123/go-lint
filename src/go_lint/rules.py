"""Static policy checks enforcing go.md standards (GO001–GO007)."""

from __future__ import annotations

import re
from pathlib import Path

from go_lint.core import Finding, Severity, check_artifacts, filter_suppressed, parse_suppressions

_ERRORF_V_RE = re.compile(r"fmt\.Errorf\s*\([^)]*%v[^)]*,\s*[^)]*\berr\b")
_ERR_EQ_RE = re.compile(r"\berr\s*(?:==|!=)\s*(?:[A-Za-z0-9_]+\.)?Err[A-Z][A-Za-z0-9_]*\b")
_CMD_DB_RE = re.compile(r'"(?:database/sql|github\.com/jackc/pgx[^"]*)"')
_SQLC_CALL_RE = re.compile(r"\bdb\.New\s*\(|\bsqlc\b")
_RAW_SQL_RE = re.compile(
    r'\.(?:QueryRow|Query|Exec)\s*\([^)]*"\s*(?:SELECT|INSERT|UPDATE|DELETE)\b', re.IGNORECASE
)
_BG_GOROUTINE_RE = re.compile(r"\bgo\s+func\s*\(")
_HTTP_ERROR_RE = re.compile(r"\bhttp\.Error\s*\(")


def is_go_or_sql_file(path: Path) -> bool:
    """Return True for Go source files and golang-migrate SQL files."""
    name = path.name.lower()
    return name.endswith(".go") or name.endswith(".up.sql") or name.endswith(".down.sql")


def _check_go_line(
    path: Path, idx: int, line: str, lines: list[str], is_test: bool
) -> list[Finding]:
    findings: list[Finding] = []
    if _ERRORF_V_RE.search(line):
        findings.append(
            Finding(
                rule="GO001",
                severity=Severity.ERROR,
                path=path,
                line=idx,
                col=1,
                message="Wrap errors with `%w` in `fmt.Errorf`, not `%v`",
            )
        )
    if _ERR_EQ_RE.search(line):
        findings.append(
            Finding(
                rule="GO002",
                severity=Severity.ERROR,
                path=path,
                line=idx,
                col=1,
                message="Compare sentinel errors with `errors.Is(err, ...)`, not `==`/`!=`",
            )
        )
    if not is_test and _BG_GOROUTINE_RE.search(line):
        window = "\n".join(lines[idx - 1 : idx + 6])
        if "context.Background()" in window:
            findings.append(
                Finding(
                    rule="GO006",
                    severity=Severity.WARNING,
                    path=path,
                    line=idx,
                    col=1,
                    message="Goroutine uses `context.Background()`; pass lifetime-scoped `ctx`",
                )
            )
    if not is_test and _HTTP_ERROR_RE.search(line):
        findings.append(
            Finding(
                rule="GO007",
                severity=Severity.WARNING,
                path=path,
                line=idx,
                col=1,
                message="Prefer centralized `httpx.Error(w, err)` over scattered `http.Error`",
            )
        )
    return findings


def _check_go_file(path: Path, source: str) -> list[Finding]:
    findings: list[Finding] = []
    posix = path.as_posix()
    is_test = path.name.endswith("_test.go")
    lines = source.splitlines()

    if (
        not is_test
        and "/cmd/" in posix
        and path.name == "main.go"
        and _CMD_DB_RE.search(source)
        and len(lines) > 80
    ):
        findings.append(
            Finding(
                rule="GO004",
                severity=Severity.ERROR,
                path=path,
                line=1,
                col=1,
                message=(
                    "`cmd/*/main.go` mixes DB imports with >80 LOC; "
                    "move business logic to `internal/`"
                ),
            )
        )

    if not is_test and _SQLC_CALL_RE.search(source) and _RAW_SQL_RE.search(source):
        findings.append(
            Finding(
                rule="GO005",
                severity=Severity.WARNING,
                path=path,
                line=1,
                col=1,
                message="File mixes `sqlc` queries and hand-written raw SQL calls in same package",
            )
        )

    for idx, line in enumerate(lines, start=1):
        findings.extend(_check_go_line(path, idx, line, lines, is_test))
    return findings


def _check_sql_migration(path: Path) -> list[Finding]:
    name = path.name
    if not name.endswith(".up.sql"):
        return []
    down = path.with_name(name[: -len(".up.sql")] + ".down.sql")
    if not down.is_file() or not down.read_text(encoding="utf-8").strip():
        return [
            Finding(
                rule="GO003",
                severity=Severity.ERROR,
                path=path,
                line=1,
                col=1,
                message=f"Migration `{name}` is missing a non-empty `{down.name}` pair",
            )
        ]
    return []


def check_file(path: Path) -> list[Finding]:
    """Run all go-lint policy checks on *path*."""
    try:
        source = path.read_text(encoding="utf-8")
    except OSError:
        return []
    supps, malformed = parse_suppressions(source)
    findings = [
        Finding(rule="SUPP001", severity=Severity.ERROR, path=path, line=ln, col=1, message=m)
        for ln, m in malformed
    ]
    findings.extend(check_artifacts(path, source, "HYG001"))
    if path.name.endswith(".go"):
        findings.extend(_check_go_file(path, source))
    elif path.name.endswith(".up.sql"):
        findings.extend(_check_sql_migration(path))
    return filter_suppressed(findings, supps)
