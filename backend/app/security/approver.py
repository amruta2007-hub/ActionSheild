import hmac
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ApproverIdentity:
    identity_name: str
    role: str
    can_approve: bool
    can_reject: bool


APPROVER_ROLES = {
    "security-admin": "security_admin",
    "security-reviewer": "security_reviewer",
}


def resolve_trusted_approver(identity_name: str, secret_key: str | None) -> ApproverIdentity | None:
    normalized = (identity_name or "").strip().lower()
    role = APPROVER_ROLES.get(normalized)
    if role is None or not secret_key:
        return None

    environment_key = os.getenv("ACTIONSHIELD_APPROVER_KEY")
    if not environment_key:
        return None

    if not hmac.compare_digest(secret_key, environment_key):
        return None

    return ApproverIdentity(
        identity_name=normalized,
        role=role,
        can_approve=True,
        can_reject=True,
    )
