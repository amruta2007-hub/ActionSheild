import sqlite3
import os
import json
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
DEMO_DATA_PATH = Path(__file__).resolve().parent / "demo_data.json"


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
        seed_demo_data(path, connection)


def demo_mode_enabled() -> bool:
    return os.getenv("ACTIONSHIELD_DEMO_MODE", "").strip().lower() == "true"


def seed_demo_data(
    database_path: Path | str | None = None,
    connection: sqlite3.Connection | None = None,
) -> bool:
    if not demo_mode_enabled():
        return False

    path = (
        Path(database_path) if database_path is not None else get_database_path()
    ).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    if not DEMO_DATA_PATH.exists():
        return False

    if connection is not None:
        return _seed_demo_data_connection(connection)

    with database_session(path) as active_connection:
        return _seed_demo_data_connection(active_connection)


def _seed_demo_data_connection(connection: sqlite3.Connection) -> bool:
    action_count = connection.execute(
        "SELECT COUNT(*) AS count FROM action_requests"
    ).fetchone()["count"]
    if action_count > 0:
        return False

    with open(DEMO_DATA_PATH, "r", encoding="utf-8") as demo_file:
        data = json.load(demo_file)

    try:
        for row in data.get("system_status", []):
            connection.execute(
                "INSERT OR IGNORE INTO system_status (id, name, status) "
                "VALUES (?, ?, ?)",
                (row["id"], row["name"], row["status"]),
            )

        for row in data.get("agent_conversations", []):
            connection.execute(
                "INSERT OR IGNORE INTO agent_conversations "
                "(conversation_id, actor_name, created_at, updated_at) "
                "VALUES (?, ?, ?, ?)",
                (
                    row["conversation_id"],
                    row["actor_name"],
                    row["created_at"],
                    row["updated_at"],
                ),
            )

        for row in data.get("action_requests", []):
            connection.execute(
                """
                INSERT OR IGNORE INTO action_requests (
                    request_id, actor_name, action_type, target_resource, recipient,
                    data_classification, requested_purpose, actor_permissions,
                    security_decision, risk_score, risk_level, decision_explanation,
                    execution_status, original_instruction, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["request_id"],
                    row["actor_name"],
                    row["action_type"],
                    row["target_resource"],
                    row.get("recipient"),
                    row["data_classification"],
                    row["requested_purpose"],
                    row["actor_permissions"],
                    row["security_decision"],
                    row["risk_score"],
                    row["risk_level"],
                    row["decision_explanation"],
                    row["execution_status"],
                    row.get("original_instruction"),
                    row["created_at"],
                    row["updated_at"],
                ),
            )

        for row in data.get("security_decisions", []):
            connection.execute(
                """
                INSERT OR IGNORE INTO security_decisions (
                    decision_id, request_id, decision, risk_score, risk_level,
                    explanation, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["decision_id"],
                    row["request_id"],
                    row["decision"],
                    row["risk_score"],
                    row["risk_level"],
                    row["explanation"],
                    row["created_at"],
                ),
            )

        for row in data.get("approval_requests", []):
            connection.execute(
                """
                INSERT OR IGNORE INTO approval_requests (
                    approval_id, request_id, status, approver_name,
                    approved_at, rejected_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["approval_id"],
                    row["request_id"],
                    row["status"],
                    row.get("approver_name"),
                    row.get("approved_at"),
                    row.get("rejected_at"),
                    row["created_at"],
                    row["updated_at"],
                ),
            )

        for row in data.get("agent_messages", []):
            connection.execute(
                """
                INSERT OR IGNORE INTO agent_messages (
                    message_id, conversation_id, role, content, proposed_action,
                    request_id, security_decision, execution_status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["message_id"],
                    row["conversation_id"],
                    row["role"],
                    row["content"],
                    row.get("proposed_action"),
                    row.get("request_id"),
                    row.get("security_decision"),
                    row.get("execution_status"),
                    row["created_at"],
                ),
            )

        for row in data.get("audit_logs", []):
            connection.execute(
                """
                INSERT OR IGNORE INTO audit_logs (
                    audit_id, request_id, event_type, actor_name, action_type,
                    target_resource, security_decision, risk_score, risk_level,
                    execution_status, details, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["audit_id"],
                    row.get("request_id"),
                    row["event_type"],
                    row.get("actor_name"),
                    row.get("action_type"),
                    row.get("target_resource"),
                    row.get("security_decision"),
                    row.get("risk_score"),
                    row.get("risk_level"),
                    row.get("execution_status"),
                    row.get("details"),
                    row["created_at"],
                ),
            )
        return True
    except Exception:
        raise
