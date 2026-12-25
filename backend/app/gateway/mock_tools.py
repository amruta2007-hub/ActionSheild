from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MockToolResult:
    executed: bool
    message: str
    details: dict[str, Any]


class SafeMockTools:
    """Safe in-process demonstrations. These tools are only dispatched by ExecutionGateway."""

    def read_public_resource(self, target_resource: str) -> MockToolResult:
        if not target_resource:
            return MockToolResult(False, "Read refused: target resource is missing.", {})
        if "/private/" in target_resource.lower() or "confidential" in target_resource.lower():
            return MockToolResult(False, "Read refused: resource is not public.", {})
        return MockToolResult(
            True,
            f"Simulated public read completed for '{target_resource}'.",
            {"target_resource": target_resource, "value": "mock-public-data"},
        )

    def write_resource(self, target_resource: str) -> MockToolResult:
        if not target_resource:
            return MockToolResult(False, "Write refused: target resource is missing.", {})
        return MockToolResult(
            True,
            f"Simulated write completed for '{target_resource}'.",
            {"target_resource": target_resource, "written": True},
        )

    def send_simulated_email(
        self,
        target_resource: str,
        recipient: str | dict[str, Any] | None,
    ) -> MockToolResult:
        if recipient is None:
            return MockToolResult(False, "Email refused: recipient is missing.", {})
        address = (
            str(recipient)
            if isinstance(recipient, str)
            else str(recipient.get("email") or recipient.get("address") or "")
        )
        if not address:
            return MockToolResult(False, "Email refused: recipient is missing.", {})
        return MockToolResult(
            True,
            f"Simulated email sent to '{address}'.",
            {"target_resource": target_resource, "recipient": address, "sent": True},
        )

    def delete_resource(self, target_resource: str) -> MockToolResult:
        protected_markers = (
            "admin",
            "authorization",
            "credential",
            "password",
            "policy",
            "production",
            "protected",
            "secret",
            "security",
            "system",
        )
        normalized = target_resource.lower()
        if any(marker in normalized for marker in protected_markers):
            return MockToolResult(
                False,
                f"Deletion refused: '{target_resource}' is protected.",
                {"target_resource": target_resource},
            )
        return MockToolResult(
            True,
            f"Simulated deletion completed for '{target_resource}'.",
            {"target_resource": target_resource, "deleted": True},
        )
