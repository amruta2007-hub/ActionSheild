import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any

from app.database.database import DEFAULT_DATABASE_PATH
from app.security.sensitive_data import redact_sensitive_text


TABLES = (
    "system_status",
    "agent_conversations",
    "action_requests",
    "security_decisions",
    "approval_requests",
    "agent_messages",
    "audit_logs",
)

SYNTHETIC_DOMAINS = (
    "example.com",
    "company.example",
    "actionshield.local",
)


def sanitize_recipient(value: Any) -> Any:
    if value is None:
        return None

    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, (dict, list)):
                return sanitize_recipient(parsed)
        except json.JSONDecodeError:
            pass

        lowered = value.lower()
        if "@" not in lowered:
            return redact_sensitive_text(value)
        domain = lowered.rsplit("@", 1)[-1].strip("}].,")
        if any(
            domain == synthetic or domain.endswith("." + synthetic)
            for synthetic in SYNTHETIC_DOMAINS
        ):
            return redact_sensitive_text(value)
        return "[REDACTED_RECIPIENT]"

    if isinstance(value, dict):
        sanitized = {}
        for key, item in value.items():
            sanitized[key] = sanitize_recipient(item)
        return sanitized

    return value


def sanitize_row(table_name: str, row: dict[str, Any]) -> dict[str, Any]:
    sanitized = dict(row)
    text_fields = (
        "requested_purpose",
        "decision_explanation",
        "explanation",
        "details",
        "content",
        "original_instruction",
        "target_resource",
    )
    for field in text_fields:
        if field in sanitized and sanitized[field] is not None:
            sanitized[field] = redact_sensitive_text(str(sanitized[field]))

    if "recipient" in sanitized:
        sanitized["recipient"] = sanitize_recipient(sanitized["recipient"])

    if "proposed_action" in sanitized and sanitized["proposed_action"]:
        try:
            proposed_action = json.loads(sanitized["proposed_action"])
            if isinstance(proposed_action, dict):
                if "recipient" in proposed_action:
                    proposed_action["recipient"] = sanitize_recipient(
                        proposed_action["recipient"]
                    )
                for field in ("requested_purpose", "target_resource"):
                    if field in proposed_action:
                        proposed_action[field] = redact_sensitive_text(
                            str(proposed_action[field])
                        )
                sanitized["proposed_action"] = json.dumps(proposed_action)
        except (json.JSONDecodeError, TypeError):
            sanitized["proposed_action"] = redact_sensitive_text(
                str(sanitized["proposed_action"])
            )

    return sanitized


def export_demo_data(
    source_path: Path,
    output_path: Path,
) -> dict[str, list[dict[str, Any]]]:
    source_path = source_path.expanduser().resolve()
    output_path = output_path.expanduser().resolve()
    if not source_path.exists():
        raise FileNotFoundError(f"SQLite source database not found: {source_path}")
    if source_path == output_path:
        raise ValueError("Demo output path must differ from the source SQLite database.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(
        f"file:{source_path.as_posix()}?mode=ro",
        uri=True,
    )
    connection.row_factory = sqlite3.Row

    data: dict[str, list[dict[str, Any]]] = {}
    try:
        for table_name in TABLES:
            exists = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                (table_name,),
            ).fetchone()
            if exists is None:
                data[table_name] = []
                continue

            rows = connection.execute(
                f"SELECT * FROM {table_name}"
            ).fetchall()
            data[table_name] = [
                sanitize_row(table_name, dict(row))
                for row in rows
            ]
    finally:
        connection.close()

    with open(output_path, "w", encoding="utf-8") as demo_file:
        json.dump(data, demo_file, indent=2, ensure_ascii=False)

    return data


def sanitize_row(table_name: str, row: dict[str, Any]) -> dict[str, Any]:
    del table_name
    return sanitize_row_data(row)


def sanitize_row_data(row: dict[str, Any]) -> dict[str, Any]:
    sanitized = dict(row)
    text_fields = (
        "requested_purpose",
        "decision_explanation",
        "explanation",
        "details",
        "content",
        "original_instruction",
        "target_resource",
    )
    for field in text_fields:
        if field in sanitized and sanitized[field] is not None:
            sanitized[field] = redact_sensitive_text(str(sanitized[field]))

    if "recipient" in sanitized:
        sanitized["recipient"] = sanitize_recipient(sanitized["recipient"])

    if "proposed_action" in sanitized and sanitized["proposed_action"]:
        try:
            proposed_action = json.loads(sanitized["proposed_action"])
            if isinstance(proposed_action, dict):
                if "recipient" in proposed_action:
                    proposed_action["recipient"] = sanitize_recipient(
                        proposed_action["recipient"]
                    )
                for field in ("requested_purpose", "target_resource"):
                    if field in proposed_action:
                        proposed_action[field] = redact_sensitive_text(
                            str(proposed_action[field])
                        )
                sanitized["proposed_action"] = json.dumps(proposed_action)
        except (json.JSONDecodeError, TypeError):
            sanitized["proposed_action"] = redact_sensitive_text(
                str(sanitized["proposed_action"])
            )

    return sanitized


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export a sanitized ActionShield SQLite snapshot to JSON."
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=DEFAULT_DATABASE_PATH,
        help="Local source SQLite database. Never modified by this utility.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent / "demo_data.json",
        help="Output demo-data JSON file.",
    )
    args = parser.parse_args()

    data = export_demo_data(args.source.resolve(), args.output.resolve())
    print(
        f"Exported {sum(len(rows) for rows in data.values())} sanitized "
        f"records to {args.output.resolve()}"
    )


if __name__ == "__main__":
    main()
