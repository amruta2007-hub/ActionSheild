import os
import sqlite3
import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.database.database import (
    get_database_path,
    init_database,
)
from app.database.agent_repository import AgentRepository
from app.database.repository import ActionShieldRepository
from app.main import get_cors_origins
from app.database.database import demo_mode_enabled, seed_demo_data
from app.database.export_demo_data import export_demo_data


class DeploymentConfigTests(unittest.TestCase):
    def test_existing_records_prevent_malformed_json_from_breaking_startup(self) -> None:
        with TemporaryDirectory() as directory:
            database_path = Path(directory) / "demo.db"
            init_database(database_path)

            connection = sqlite3.connect(database_path)
            connection.execute(
                """
                INSERT INTO action_requests (
                    request_id, actor_name, action_type, target_resource,
                    data_classification, requested_purpose, actor_permissions,
                    security_decision, risk_score, risk_level,
                    decision_explanation, execution_status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "existing-request",
                    "demo-agent",
                    "read",
                    "public/status",
                    "public",
                    "Existing record",
                    "[]",
                    "ALLOW",
                    5,
                    "LOW",
                    "ALLOW",
                    "EXECUTED",
                    "2026-01-01T00:00:00Z",
                    "2026-01-01T00:00:00Z",
                ),
            )
            connection.commit()
            connection.close()

            original_demo_path = __import__(
                "app.database.database",
                fromlist=["DEMO_DATA_PATH"],
            ).DEMO_DATA_PATH
            malformed_path = Path(directory) / "malformed.json"
            malformed_path.write_text("{bad json", encoding="utf-8")

            import app.database.database as database_module
            with patch.object(
                database_module,
                "DEMO_DATA_PATH",
                malformed_path,
            ), patch.dict(
                os.environ,
                {"ACTIONSHIELD_DEMO_MODE": "true"},
                clear=False,
            ):
                self.assertFalse(seed_demo_data(database_path))

            connection = sqlite3.connect(database_path)
            count = connection.execute(
                "SELECT COUNT(*) FROM action_requests"
            ).fetchone()[0]
            connection.close()

        self.assertEqual(count, 1)
        self.assertTrue(original_demo_path.exists())

    def test_seed_demo_data_accepts_string_database_path(self) -> None:
        with TemporaryDirectory() as directory:
            database_path = str(Path(directory) / "demo.db")
            with patch.dict(
                os.environ,
                {"ACTIONSHIELD_DEMO_MODE": "false"},
                clear=False,
            ):
                init_database(Path(database_path))

            with patch.dict(
                os.environ,
                {"ACTIONSHIELD_DEMO_MODE": "true"},
                clear=False,
            ):
                result = seed_demo_data(database_path)

            connection = sqlite3.connect(database_path)
            count = connection.execute(
                "SELECT COUNT(*) FROM action_requests"
            ).fetchone()[0]
            connection.close()

        self.assertTrue(result)
        self.assertGreater(count, 0)
    def test_demo_seeding_populates_empty_database_and_dashboard_counts(self) -> None:
        with TemporaryDirectory() as directory:
            database_path = Path(directory) / "demo.db"
            with patch.dict(
                os.environ,
                {
                    "ACTIONSHIELD_DEMO_MODE": "true",
                    "ACTIONSHIELD_DATABASE_PATH": str(database_path),
                },
                clear=False,
            ):
                init_database(database_path)

                connection = sqlite3.connect(database_path)
                counts = {
                    table: connection.execute(
                        f"SELECT COUNT(*) FROM {table}"
                    ).fetchone()[0]
                    for table in (
                        "action_requests",
                        "security_decisions",
                        "approval_requests",
                        "audit_logs",
                    )
                }
                foreign_key_errors = connection.execute(
                    "PRAGMA foreign_key_check"
                ).fetchall()
                connection.close()

        with open(
            Path(__file__).resolve().parent.parent
            / "app"
            / "database"
            / "demo_data.json",
            "r",
            encoding="utf-8",
        ) as demo_file:
            demo_data = json.load(demo_file)

        self.assertEqual(
            counts["action_requests"],
            len(demo_data["action_requests"]),
        )
        self.assertEqual(
            counts["security_decisions"],
            len(demo_data["security_decisions"]),
        )
        self.assertEqual(
            counts["approval_requests"],
            len(demo_data["approval_requests"]),
        )
        self.assertEqual(
            counts["audit_logs"],
            len(demo_data["audit_logs"]),
        )
        self.assertEqual(foreign_key_errors, [])

    def test_demo_seeding_is_not_duplicate_and_does_not_overwrite(self) -> None:
        with TemporaryDirectory() as directory:
            database_path = Path(directory) / "demo.db"
            with patch.dict(
                os.environ,
                {
                    "ACTIONSHIELD_DEMO_MODE": "true",
                    "ACTIONSHIELD_DATABASE_PATH": str(database_path),
                },
                clear=False,
            ):
                init_database(database_path)
                seed_demo_data(database_path)

                connection = sqlite3.connect(database_path)
                first_count = connection.execute(
                    "SELECT COUNT(*) FROM action_requests"
                ).fetchone()[0]
                first_request_id = connection.execute(
                    "SELECT request_id FROM action_requests LIMIT 1"
                ).fetchone()[0]
                connection.execute(
                    "UPDATE action_requests "
                    "SET requested_purpose = 'Existing record preserved' "
                    "WHERE request_id = ?",
                    (first_request_id,),
                )
                connection.commit()
                connection.close()

                seed_demo_data(database_path)

                connection = sqlite3.connect(database_path)
                second_count = connection.execute(
                    "SELECT COUNT(*) FROM action_requests"
                ).fetchone()[0]
                preserved = connection.execute(
                    "SELECT requested_purpose FROM action_requests "
                    "WHERE request_id = ?",
                    (first_request_id,),
                ).fetchone()[0]
                connection.close()

        self.assertEqual(first_count, second_count)
        self.assertEqual(preserved, "Existing record preserved")

    def test_demo_seeding_disabled_for_empty_database(self) -> None:
        with TemporaryDirectory() as directory:
            database_path = Path(directory) / "demo.db"
            with patch.dict(
                os.environ,
                {
                    "ACTIONSHIELD_DEMO_MODE": "false",
                    "ACTIONSHIELD_DATABASE_PATH": str(database_path),
                },
                clear=False,
            ):
                init_database(database_path)
                connection = sqlite3.connect(database_path)
                count = connection.execute(
                    "SELECT COUNT(*) FROM action_requests"
                ).fetchone()[0]
                connection.close()

        self.assertFalse(demo_mode_enabled())
        self.assertEqual(count, 0)

    def test_export_demo_data_does_not_modify_source_database(self) -> None:
        with TemporaryDirectory() as directory:
            source_path = Path(directory) / "source.db"
            output_path = Path(directory) / "demo.json"
            connection = sqlite3.connect(source_path)
            connection.execute(
                """
                CREATE TABLE action_requests (
                    request_id TEXT PRIMARY KEY,
                    actor_name TEXT,
                    action_type TEXT,
                    target_resource TEXT,
                    recipient TEXT,
                    data_classification TEXT,
                    requested_purpose TEXT,
                    actor_permissions TEXT,
                    security_decision TEXT,
                    risk_score INTEGER,
                    risk_level TEXT,
                    decision_explanation TEXT,
                    execution_status TEXT,
                    original_instruction TEXT,
                    created_at TEXT,
                    updated_at TEXT
                )
                """
            )
            connection.execute(
                """
                INSERT INTO action_requests (
                    request_id, actor_name, action_type, target_resource,
                    recipient, data_classification, requested_purpose,
                    actor_permissions, security_decision, risk_score,
                    risk_level, decision_explanation, execution_status,
                    original_instruction, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "demo-request-1",
                    "demo-agent",
                    "write",
                    "customer/notes",
                    "demo@example.com",
                    "internal",
                    "password=SecretValue",
                    "[]",
                    "BLOCK",
                    20,
                    "MEDIUM",
                    "Demo explanation",
                    "BLOCKED",
                    "Send password=SecretValue",
                    "2026-01-01T00:00:00Z",
                    "2026-01-01T00:00:01Z",
                ),
            )
            connection.commit()
            connection.close()
            source_before = source_path.read_bytes()

            data = export_demo_data(source_path, output_path)

            source_after = source_path.read_bytes()
            self.assertEqual(source_before, source_after)
            self.assertEqual(
                data["action_requests"][0]["request_id"],
                "demo-request-1",
            )
            self.assertNotIn(
                "SecretValue",
                repr(data["action_requests"][0]),
            )

    def test_export_demo_data_refuses_source_output_collision(self) -> None:
        with TemporaryDirectory() as directory:
            source_path = Path(directory) / "source.db"
            connection = sqlite3.connect(source_path)
            connection.execute("CREATE TABLE system_status (id INTEGER)")
            connection.commit()
            connection.close()

            with self.assertRaises(ValueError):
                export_demo_data(source_path, source_path)

    def test_default_database_path_is_local_database(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            path = get_database_path()

        self.assertEqual(path.name, "actionshield.db")
        self.assertEqual(path.parent.name, "database")

    def test_configurable_database_path_creates_directory_and_tables(self) -> None:
        with TemporaryDirectory() as directory:
            database_path = Path(directory) / "render-data" / "actionshield.db"
            with patch.dict(
                os.environ,
                {"ACTIONSHIELD_DATABASE_PATH": str(database_path)},
                clear=False,
            ):
                self.assertEqual(get_database_path(), database_path.resolve())
                init_database()
                repository = ActionShieldRepository()
                agent_repository = AgentRepository()

                self.assertEqual(repository.database_path, database_path.resolve())
                self.assertEqual(agent_repository.database_path, database_path.resolve())

            self.assertTrue(database_path.exists())
            connection = sqlite3.connect(database_path)
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            connection.close()
            self.assertIn("action_requests", tables)
            self.assertIn("approval_requests", tables)
            self.assertIn("agent_conversations", tables)
            self.assertIn("audit_logs", tables)

    def test_cors_includes_local_and_configured_origins(self) -> None:
        with patch.dict(
            os.environ,
            {
                "ACTIONSHIELD_CORS_ORIGINS": (
                    "https://actionshield.vercel.app, "
                    "https://preview.actionshield.vercel.app"
                )
            },
            clear=True,
        ):
            origins = get_cors_origins()

        self.assertIn("http://localhost:5173", origins)
        self.assertIn("https://actionshield.vercel.app", origins)
        self.assertIn("https://preview.actionshield.vercel.app", origins)
        self.assertEqual(len(origins), 3)

    def test_cors_local_origin_is_available_without_environment(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            origins = get_cors_origins()

        self.assertEqual(origins, ["http://localhost:5173"])


if __name__ == "__main__":
    unittest.main()
