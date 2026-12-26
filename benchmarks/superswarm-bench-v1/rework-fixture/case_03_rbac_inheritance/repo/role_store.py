"""Shared RBAC RoleStore (UPDATED by sibling slice after Round 1)."""

from __future__ import annotations

from typing import Any, Dict, FrozenSet, Iterable, Optional, Tuple


def permission_matches(pattern: str, action: str) -> bool:
    """Match an exact permission, global wildcard '*', or prefix wildcard 'ns:*'."""
    if pattern == "*" or pattern == action:
        return True
    if pattern.endswith(":*"):
        prefix = pattern[:-1]  # keeps trailing ':'
        return action.startswith(prefix)
    return False


class RoleStore:
    """In-memory RBAC role catalog with explicit deny rules and ``inherits`` edges."""

    def __init__(self) -> None:
        self._roles: Dict[str, Dict[str, Any]] = {}

    def define_role(
        self,
        name: str,
        *,
        allow: Iterable[str] = (),
        deny: Iterable[str] = (),
        inherits: Iterable[str] = (),
    ) -> None:
        self._roles[name] = {
            "allow": frozenset(allow),
            "deny": frozenset(deny),
            "inherits": tuple(inherits),
        }

    def get_role_def(self, name: str) -> Optional[Dict[str, Any]]:
        """Return ``{"allow": FrozenSet[str], "deny": FrozenSet[str], "inherits": Tuple[str, ...]}``."""
        return self._roles.get(name)
