"""Dependency-free checks scoped to newly authored foundation files only."""

import ast
import json
from pathlib import Path
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FoundationTests(unittest.TestCase):
    def test_manifest_paths_are_unique_present_and_inside_workspace(self):
        files = json.loads((ROOT / "docs/phase0-files.json").read_text())
        self.assertEqual(len(files), len(set(files)))
        for relative in files:
            with self.subTest(path=relative):
                path = (ROOT / relative).resolve()
                self.assertTrue(path.is_relative_to(ROOT))
                self.assertTrue(path.is_file())
                self.assertNotIn("node_modules", path.parts)
                self.assertNotIn(".venv", path.parts)

    def test_required_layer_boundaries_exist(self):
        for name in ("core", "db", "domain", "models", "schemas", "repositories", "services", "api"):
            self.assertTrue((ROOT / "backend/app" / name / "__init__.py").is_file())
        for name in ("app", "components", "lib", "types", "public"):
            self.assertTrue((ROOT / "frontend" / name).is_dir())

    def test_python_foundation_parses_without_generating_bytecode(self):
        files = json.loads((ROOT / "docs/phase0-files.json").read_text())
        for relative in files:
            if relative.endswith(".py"):
                with self.subTest(path=relative):
                    ast.parse((ROOT / relative).read_text(encoding="utf-8"))

    def test_firestore_is_loopback_only_and_browser_access_denied(self):
        config = json.loads((ROOT / "firebase.json").read_text())
        self.assertEqual(config["firestore"]["rules"], "firestore.rules")
        self.assertEqual(config["firestore"]["indexes"], "firestore.indexes.json")
        self.assertEqual(config["emulators"]["firestore"]["host"], "127.0.0.1")
        self.assertEqual(config["emulators"]["ui"]["host"], "127.0.0.1")
        rules = (ROOT / "firestore.rules").read_text()
        self.assertIn("allow read, write: if false;", rules)
        self.assertNotIn("if true", rules)
        self.assertEqual(rules.count("allow "), 1)

    def test_index_definitions_are_valid_and_unique(self):
        data = json.loads((ROOT / "firestore.indexes.json").read_text())
        self.assertEqual(len(data["indexes"]), 31)
        signatures = set()
        schema = (ROOT / "docs/firestore-schema.md").read_text(encoding="utf-8")
        for index in data["indexes"]:
            self.assertEqual(index["queryScope"], "COLLECTION")
            self.assertIn(f'`{index["collectionGroup"]}`', schema)
            fields = index["fields"]
            self.assertGreaterEqual(len(fields), 2)
            self.assertEqual(len(fields), len({field["fieldPath"] for field in fields}))
            self.assertLessEqual(sum("arrayConfig" in field for field in fields), 1)
            for field in fields:
                self.assertTrue(
                    field.get("order") in {"ASCENDING", "DESCENDING"}
                    or field.get("arrayConfig") == "CONTAINS"
                )
            signature = json.dumps(index, sort_keys=True)
            self.assertNotIn(signature, signatures)
            signatures.add(signature)
        for override in data["fieldOverrides"]:
            self.assertEqual(override["indexes"], [])

    def test_schema_covers_required_collections(self):
        required = (
            "users participants colleges events event_categories teams team_members "
            "registrations event_participations payment_obligations payment_orders "
            "attendance judges judge_assignments evaluation_criteria score_submissions "
            "event_results result_ties certificates notifications notification_recipients "
            "announcements venues schedules audit_logs"
        ).split()
        schema = (ROOT / "docs/firestore-schema.md").read_text(encoding="utf-8")
        for collection in required:
            self.assertIn(f"| `{collection}` |", schema)

    def test_frontend_has_no_database_sdk_and_targets_netlify(self):
        package = json.loads((ROOT / "frontend/package.json").read_text())
        self.assertEqual(set(package["dependencies"]), {"next", "react", "react-dom"})
        config = tomllib.loads((ROOT / "netlify.toml").read_text())
        self.assertEqual(config["build"]["base"], "frontend")
        self.assertEqual(config["build"]["publish"], ".next")
        self.assertEqual(config["build"]["command"], "npm run build")

    def test_frontend_lock_matches_declared_dependencies(self):
        package = json.loads((ROOT / "frontend/package.json").read_text())
        lock = json.loads((ROOT / "frontend/package-lock.json").read_text())
        self.assertEqual(lock["lockfileVersion"], 3)
        for section in ("dependencies", "devDependencies"):
            self.assertEqual(package[section], lock["packages"][""][section])

    def test_frontend_auth_contract_is_backend_owned(self):
        required = (
            "frontend/lib/auth.ts", "frontend/components/auth-provider.tsx",
            "frontend/components/auth-form.tsx", "frontend/app/login/page.tsx",
            "frontend/app/register/page.tsx", "frontend/app/account/page.tsx",
        )
        for relative in required:
            self.assertTrue((ROOT / relative).is_file())
        source = "\n".join((ROOT / relative).read_text(encoding="utf-8") for relative in required)
        self.assertIn("/api/v1/auth/login", source)
        self.assertIn("/api/v1/auth/register", source)
        self.assertIn("/api/v1/auth/me", source)
        self.assertIn("/api/v1/auth/logout", source)
        self.assertIn('credentials: "include"', source)
        self.assertNotIn("firebase-admin", source)
        self.assertNotIn("JWT_SIGNING_KEY", source)
        self.assertNotIn("password_hash", source)

    def test_backend_uses_official_firestore_dependency_and_no_business_services(self):
        project = tomllib.loads((ROOT / "backend/pyproject.toml").read_text())
        dependencies = project["project"]["dependencies"]
        self.assertEqual(len(dependencies), 7)
        self.assertTrue(any(item.startswith("fastapi") for item in dependencies))
        self.assertTrue(any(item.startswith("firebase-admin") for item in dependencies))
        self.assertTrue(any(item.startswith("argon2-cffi") for item in dependencies))
        self.assertTrue(any(item.startswith("PyJWT") for item in dependencies))
        for layer in ("services",):
            code = (ROOT / "backend/app" / layer / "__init__.py").read_text()
            tree = ast.parse(code)
            self.assertEqual(len(tree.body), 1)
            self.assertIsInstance(tree.body[0], ast.Expr)

    def test_secret_examples_have_no_active_secret_values(self):
        for relative in (".env.example", "backend/.env.example", "frontend/.env.example"):
            for line in (ROOT / relative).read_text().splitlines():
                if not line or line.startswith("#"):
                    continue
                name, _, value = line.partition("=")
                if any(term in name for term in ("SECRET", "SIGNING_KEY", "CREDENTIAL")):
                    self.assertFalse(value.strip())
        ignore = (ROOT / ".gitignore").read_text()
        for pattern in (".env", ".env.*", "*service-account*.json", "*.key", "*.pem"):
            self.assertIn(pattern, ignore.splitlines())


if __name__ == "__main__":
    unittest.main()
