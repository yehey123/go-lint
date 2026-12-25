"""Tests for go-lint rules."""

from __future__ import annotations

from pathlib import Path

from go_lint.rules import check_file


def test_go_error_and_migration_rules(tmp_path: Path) -> None:
    p = tmp_path / "internal/svc.go"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        'package svc\nimport "fmt"\nfunc f(err error) error {\n'
        "    if err == ErrNotFound {\n"
        '        return fmt.Errorf("failed: %v", err)\n'
        "    }\n"
        "    go func() { _ = context.Background() }()\n"
        '    http.Error(w, "bad", 400)\n'
        "    return nil\n"
        "}\n",
        encoding="utf-8",
    )
    rules = [f.rule for f in check_file(p)]
    assert {"GO001", "GO002", "GO006", "GO007"} <= set(rules)

    mig = tmp_path / "migrations/0001_init.up.sql"
    mig.parent.mkdir(parents=True, exist_ok=True)
    mig.write_text("CREATE TABLE t (id int);\n", encoding="utf-8")
    assert "GO003" in [f.rule for f in check_file(mig)]

    mig.with_name("0001_init.down.sql").write_text("DROP TABLE t;\n", encoding="utf-8")
    assert "GO003" not in [f.rule for f in check_file(mig)]
