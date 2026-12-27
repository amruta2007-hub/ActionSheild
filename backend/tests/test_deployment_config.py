import os
import sqlite3
import unittest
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


class DeploymentConfigTests(unittest.TestCase):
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
