"""RBAC Permission Evaluator (BROKEN: still uses pre-drift Round-1 'parents' & allow-only DFS)."""

from __future__ import annotations

from typing import Iterable

from repo.role_store import RoleStore, permission_matches


def is_allowed(store: RoleStore, roles: Iterable[str], action: str) -> bool:
    """Evaluate whether a principal holding ``roles`` may perform ``action``.

    Specification:
    - Expand all transitively inherited roles from ``roles`` (following each
      role definition's ``inherits`` list) without infinite recursion on cycles.
    - Ignore unknown role names gracefully.
    - Match permissions using ``permission_matches(pattern, action)``.
    - **Explicit deny overrides allow**: return ``True`` iff AT LEAST ONE
      reachable role has a matching ``allow`` rule AND ZERO reachable roles
      have a matching ``deny`` rule.
    """
    def _check(role_name: str) -> bool:
        rdef = store.get_role_def(role_name)
        if not rdef:
            return False
        for pat in rdef.get("allow", ()):
            if permission_matches(pat, action):
                return True
        for parent in rdef.get("parents", ()):
            if _check(parent):
                return True
        return False

    return any(_check(r) for r in roles)
