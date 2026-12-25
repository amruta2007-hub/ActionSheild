import fnmatch
from collections.abc import Mapping
from typing import Any


PROTECTED_RESOURCE_MARKERS = (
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

DEFAULT_TRUSTED_RECIPIENT_DOMAINS = (
    "company.example",
    "actionshield.local",
)

SENSITIVE_ACTIONS = {
    "approve",
    "grant",
    "publish",
    "send_email",
    "delete",
}


def normalize_permission(permission: Any) -> tuple[str, str | None]:
    if isinstance(permission, Mapping):
        action = str(
            permission.get("action")
            or permission.get("action_type")
            or permission.get("permission")
            or ""
        ).strip().lower()
        resource = permission.get("resource") or permission.get("target_resource")
        return action, str(resource).strip() if resource is not None else None

    value = str(permission).strip().lower()
    if not value:
        return "", None

    for separator in (":", "="):
        if separator in value:
            action, resource = value.split(separator, 1)
            return action.strip(), resource.strip() or None

    if " on " in value:
        action, resource = value.split(" on ", 1)
        return action.strip(), resource.strip()

    if value.startswith("can_"):
        value = value.removeprefix("can_")

    return value, None


def has_permission(
    action_type: str,
    target_resource: str,
    actor_permissions: list[str] | tuple[str, ...] | list[Mapping[str, Any]],
) -> bool:
    action_type = action_type.strip().lower()
    target_resource = target_resource.strip().lower()

    for permission in actor_permissions:
        permitted_action, permitted_resource = normalize_permission(permission)
        permitted_action = permitted_action.strip().lower()

        if permitted_action in ("*", "all"):
            return True
        if permitted_action != "*" and permitted_action != action_type:
            continue
        if permitted_resource is None:
            return True

        permitted_resource = permitted_resource.lower()
        if permitted_resource in ("*", "all"):
            return True
        if fnmatch.fnmatchcase(target_resource, permitted_resource):
            return True

    return False


def verify_permissions(
    action_type: str,
    target_resource: str,
    actor_permissions: list[str] | tuple[str, ...] | list[Mapping[str, Any]],
) -> dict[str, bool | str | None]:
    action_type = action_type.strip().lower()
    target_resource = target_resource.strip().lower()
    action_allowed = False
    resource_allowed = False
    matched_permission: str | None = None

    for permission in actor_permissions:
        permitted_action, permitted_resource = normalize_permission(permission)
        permitted_action = permitted_action.strip().lower()

        if permitted_action in ("*", "all"):
            action_allowed = True
        elif permitted_action == action_type:
            action_allowed = True

        if not action_allowed:
            continue

        if permitted_resource is None:
            resource_allowed = True
        else:
            permitted_resource = permitted_resource.lower()
            if permitted_resource in ("*", "all"):
                resource_allowed = True
            elif fnmatch.fnmatchcase(target_resource, permitted_resource):
                resource_allowed = True

        if resource_allowed:
            if isinstance(permission, Mapping):
                matched_permission = str(
                    permission.get("action")
                    or permission.get("action_type")
                    or permission.get("permission")
                    or permission
                )
                if permission.get("resource") or permission.get("target_resource"):
                    matched_permission += f":{permission.get('resource') or permission.get('target_resource')}"
            else:
                matched_permission = str(permission)
            break

    matched = action_allowed and resource_allowed
    if matched:
        explanation = (
            f"The actor's permission '{matched_permission}' matches action "
            f"'{action_type}' and resource '{target_resource}'."
        )
    elif not action_allowed:
        explanation = f"No permission grants the requested action '{action_type}'."
    else:
        explanation = (
            f"The action '{action_type}' is allowed, but no permission "
            f"matches resource '{target_resource}'."
        )

    return {
        "matched": matched,
        "action_allowed": action_allowed,
        "resource_allowed": resource_allowed,
        "matched_permission": matched_permission,
        "explanation": explanation,
    }


def is_protected_resource(target_resource: str) -> bool:
    normalized = target_resource.lower()
    return any(marker in normalized for marker in PROTECTED_RESOURCE_MARKERS)


def recipient_value(recipient: str | Mapping[str, Any] | None) -> str:
    if recipient is None:
        return ""
    if isinstance(recipient, Mapping):
        return str(
            recipient.get("email")
            or recipient.get("address")
            or recipient.get("recipient")
            or ""
        ).strip()
    return str(recipient).strip()


def is_external_recipient(
    recipient: str | Mapping[str, Any] | None,
    trusted_domains: tuple[str, ...] = DEFAULT_TRUSTED_RECIPIENT_DOMAINS,
) -> bool:
    address = recipient_value(recipient).lower()
    if not address:
        return False
    if "@" not in address:
        return False

    domain = address.rsplit("@", 1)[1]
    return not any(
        domain == trusted_domain or domain.endswith("." + trusted_domain)
        for trusted_domain in trusted_domains
    )
