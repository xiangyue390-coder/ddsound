#!/usr/bin/env python3
"""Validate Alembic migration scripts against SQLite batch-alter rules.

Rules:
- Disallow direct global op.add_column/op.drop_column/op.alter_column/op.create_foreign_key
  in migration files.
- Allow op.create_table/op.drop_table.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
VERSIONS_DIR = PROJECT_ROOT / "backend" / "alembic" / "versions"

FORBIDDEN_PATTERNS = [
    r"\bop\.add_column\(",
    r"\bop\.drop_column\(",
    r"\bop\.alter_column\(",
    r"\bop\.create_foreign_key\(",
]


def main() -> int:
    if not VERSIONS_DIR.exists():
        print(f"ERROR: versions dir not found: {VERSIONS_DIR}")
        return 1

    violations: list[tuple[Path, int, str]] = []

    for path in sorted(VERSIONS_DIR.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()

        for i, line in enumerate(lines, start=1):
            for pattern in FORBIDDEN_PATTERNS:
                if re.search(pattern, line):
                    violations.append((path, i, line.strip()))

    if violations:
        print("SQLite batch migration check failed:")
        for path, line_no, line in violations:
            print(f"- {path}:{line_no}: {line}")
        return 2

    print("SQLite batch migration check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
