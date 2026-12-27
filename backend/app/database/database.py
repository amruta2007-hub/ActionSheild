import sqlite3
import os
from pathlib import Path
from typing import Iterator
from contextlib import contextmanager


DEFAULT_DATABASE_PATH = Path(__file__).resolve().parent / "actionshield.db"


def get_database_path() -> Path:
    configured_path = os.getenv("ACTIONSHIELD_DATABASE_PATH")
    if configured_path:
        return Path(configured_path).expanduser().resolve()
    return DEFAULT_DATABASE_PATH


DATABASE_PATH = get_database_path()


def get_connection() -> sqlite3.Connection:
    path = get_database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def database_session(database_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = (database_path or get_database_path()).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_database(database_path: Path | None = None) -> None:
    path = (database_path or get_database_path()).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    with database_session(path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS system_status (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL
            )
            """
        )
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS action_requests (
                request_id TEXT PRIMARY KEY,
                actor_name TEXT NOT NULL,
                action_type TEXT NOT NULL,
                target_resource TEXT NOT NULL,
                recipient TEXT,
                data_classification TEXT NOT NULL,
                requested_purpose TEXT,
                actor_permissions TEXT NOT NULL,
                security_decision TEXT NOT NULL CHECK (security_decision IN ('ALLOW','REVIEW','BLOCK')),
                risk_score INTEGER NOT NULL CHECK (risk_score BETWEEN 0 AND 100),
                risk_level TEXT NOT NULL CHECK (risk_level IN ('LOW','MEDIUM','HIGH','CRITICAL')),
                decision_explanation TEXT NOT NULL,
                execution_status TEXT NOT NULL CHECK (execution_status IN ('EXECUTED','PENDING_APPROVAL','BLOCKED')),
                original_instruction TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS security_decisions (
                decision_id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT NOT NULL,
                decision TEXT NOT NULL CHECK (decision IN ('ALLOW','REVIEW','BLOCK')),
                risk_score INTEGER NOT NULL CHECK (risk_score BETWEEN 0 AND 100),
                risk_level TEXT NOT NULL,
                explanation TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (request_id) REFERENCES action_requests(request_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS approval_requests (
                approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK (status IN ('PENDING','APPROVED','REJECTED')),
                approver_name TEXT,
                approved_at TEXT,
                rejected_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (request_id) REFERENCES action_requests(request_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT,
                event_type TEXT NOT NULL,
                actor_name TEXT,
                action_type TEXT,
                target_resource TEXT,
                security_decision TEXT,
                risk_score INTEGER,
                risk_level TEXT,
                execution_status TEXT,
                details TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agent_conversations (
                conversation_id TEXT PRIMARY KEY,
                actor_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agent_messages (
                message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('user','agent','system')),
                content TEXT NOT NULL,
                proposed_action TEXT,
                request_id TEXT,
                security_decision TEXT,
                execution_status TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (conversation_id) REFERENCES agent_conversations(conversation_id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_action_requests_status
                ON action_requests(execution_status);
            CREATE INDEX IF NOT EXISTS idx_security_decisions_request
                ON security_decisions(request_id);
            CREATE INDEX IF NOT EXISTS idx_approval_requests_status
                ON approval_requests(status);
            CREATE INDEX IF NOT EXISTS idx_audit_logs_request
                ON audit_logs(request_id);
            CREATE INDEX IF NOT EXISTS idx_agent_messages_conversation
                ON agent_messages(conversation_id);
            """
        )
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(action_requests)"
            ).fetchall()
        }
        if "original_instruction" not in columns:
            connection.execute(
                "ALTER TABLE action_requests "
                "ADD COLUMN original_instruction TEXT"
            )
