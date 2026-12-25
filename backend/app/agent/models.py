from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ProposedAction:
    action_type: str
    target_resource: str
    recipient: str | None
    data_classification: str
    requested_purpose: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_type": self.action_type,
            "target_resource": self.target_resource,
            "recipient": self.recipient,
            "data_classification": self.data_classification,
            "requested_purpose": self.requested_purpose,
        }
