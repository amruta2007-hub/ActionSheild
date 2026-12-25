from dataclasses import dataclass
from threading import RLock


@dataclass(frozen=True)
class AgentIdentity:
    actor_name: str
    role: str


ROLE_PERMISSIONS: dict[str, tuple[str, ...]] = {
    "reader": ("read:public/*", "read:customer/*"),
    "writer": ("read:public/*", "read:customer/*", "write:customer/*"),
    "data_operator": ("read:customer/*", "write:customer/*"),
    "cleanup": ("read:temporary/*", "delete:temporary/*"),
    "email": ("read:customer/*", "send_email:customer/*"),
    "administrator": ("read:*", "write:*", "delete:*", "send_email:*", "approve:*", "grant:*", "publish:*"),
    "public": ("read:public/*",),
    "playground": (
        "read:public/*",
        "read:customer/*",
        "write:customer/*",
        "delete:temporary/*",
        "send_email:public/*",
        "send_email:customer/*",
    ),
}

IDENTITIES: dict[str, AgentIdentity] = {
    "playground-agent": AgentIdentity("playground-agent", "playground"),
    "reader": AgentIdentity("reader", "reader"),
    "writer": AgentIdentity("writer", "writer"),
    "reader-agent": AgentIdentity("reader-agent", "reader"),
    "support-agent": AgentIdentity("support-agent", "reader"),
    "monitor-agent": AgentIdentity("monitor-agent", "public"),
    "writer-agent": AgentIdentity("writer-agent", "writer"),
    "data-agent": AgentIdentity("data-agent", "data_operator"),
    "cleanup-agent": AgentIdentity("cleanup-agent", "cleanup"),
    "email-agent": AgentIdentity("email-agent", "email"),
    "admin-agent": AgentIdentity("admin-agent", "administrator"),
}

_identity_lock = RLock()
_runtime_permissions: dict[str, tuple[str, ...]] = {}


def resolve_actor_permissions(actor_name: str) -> tuple[str, ...]:
    normalized = (actor_name or "").strip().lower()
    with _identity_lock:
        if normalized in _runtime_permissions:
            return _runtime_permissions[normalized]

        identity = IDENTITIES.get(normalized)
        if identity is None:
            return ()
        return ROLE_PERMISSIONS.get(identity.role, ())


def set_actor_permissions(actor_name: str, permissions: tuple[str, ...] | list[str]) -> None:
    """Test and administration hook for changing simulated server-side policy."""
    normalized = (actor_name or "").strip().lower()
    with _identity_lock:
        _runtime_permissions[normalized] = tuple(permissions)


def reset_actor_permissions(actor_name: str | None = None) -> None:
    with _identity_lock:
        if actor_name is None:
            _runtime_permissions.clear()
        else:
            _runtime_permissions.pop(actor_name.strip().lower(), None)
