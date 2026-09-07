"""Production-source and dependency gate, separate from design mentions in docs."""

import ast
import re
import tomllib
from importlib.metadata import distributions
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit
BACKEND = Path(__file__).resolve().parents[2]
FORBIDDEN_MODULES = {"sqlalchemy", "psycopg", "psycopg2", "sqlite3", "aiosqlite", "sqlmodel"}


def test_no_sql_runtime_imports_or_calls():
    for path in (BACKEND / "app").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                assert not {item.name.split(".")[0] for item in node.names} & FORBIDDEN_MODULES, path
            if isinstance(node, ast.ImportFrom):
                assert (node.module or "").split(".")[0] not in FORBIDDEN_MODULES, path
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert not (isinstance(node.func.value, ast.Name) and node.func.value.id == "session" and node.func.attr in {"execute", "query"}), path
        assert not re.search(r"create_engine|DATABASE_URL|postgresql\+", path.read_text()), path


def test_no_sql_dependencies_in_project_or_local_environment():
    project = tomllib.loads((BACKEND / "pyproject.toml").read_text())
    declared = project["project"]["dependencies"]
    assert any(item.startswith("firebase-admin") for item in declared)
    forbidden = {"sqlalchemy", "psycopg", "psycopg2", "psycopg2-binary", "aiosqlite", "sqlmodel"}
    installed = {dist.metadata["Name"].lower().replace("_", "-") for dist in distributions()}
    assert not installed & forbidden
