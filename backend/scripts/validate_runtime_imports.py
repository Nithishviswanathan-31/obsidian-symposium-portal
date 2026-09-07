"""Fail if the production application imports a forbidden SQL runtime."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

FORBIDDEN_MODULES = {
    "sqlalchemy",
    "psycopg",
    "psycopg2",
    "sqlite3",
}


def main() -> int:
    root = Path(__file__).resolve().parents[1] / "app"
    violations: list[str] = []
    for source in sorted(root.rglob("*.py")):
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for name in names:
                if name == "sqlite3" or any(name == module or name.startswith(f"{module}.") for module in FORBIDDEN_MODULES):
                    violations.append(f"{source}:{node.lineno}: {name}")
    if violations:
        print("Forbidden runtime imports found:")
        print("\n".join(violations))
        return 1
    print("Runtime import audit passed: no forbidden SQL runtime imports.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
