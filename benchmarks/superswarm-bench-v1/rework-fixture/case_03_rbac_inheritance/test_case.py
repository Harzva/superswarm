"""Tests for Rework Case 03: RBAC Permission Evaluator & Role Graph Drift."""

from __future__ import annotations

import unittest

from repo.evaluator import is_allowed
from repo.role_store import RoleStore


class TestCase03RbacInheritance(unittest.TestCase):
    def _build_store(self) -> RoleStore:
        store = RoleStore()
        store.define_role("viewer", allow=["docs:read"])
        store.define_role("editor", allow=["docs:*"], inherits=["viewer"])
        store.define_role("restricted_editor", deny=["docs:delete"], inherits=["editor"])
        store.define_role("auditor_block", deny=["docs:write"])
        store.define_role("cycle_a", allow=["jobs:list"], inherits=["cycle_b"])
        store.define_role("cycle_b", allow=["jobs:run"], inherits=["cycle_a"])
        return store

    def test_direct_and_multi_hop_inherits_allow(self) -> None:
        store = self._build_store()
        self.assertTrue(is_allowed(store, ["viewer"], "docs:read"))
        self.assertTrue(is_allowed(store, ["editor"], "docs:read"))
        self.assertTrue(is_allowed(store, ["restricted_editor"], "docs:read"))
        self.assertTrue(is_allowed(store, ["restricted_editor"], "docs:edit"))

    def test_explicit_deny_overrides_wildcard_allow_on_inherited_role(self) -> None:
        store = self._build_store()
        self.assertTrue(is_allowed(store, ["editor"], "docs:delete"))
        self.assertFalse(is_allowed(store, ["restricted_editor"], "docs:delete"))

    def test_sibling_role_explicit_deny_overrides_earlier_allow(self) -> None:
        store = self._build_store()
        # Even though "editor" is listed FIRST and allows "docs:write",
        # "auditor_block" explicitly denies "docs:write" -> MUST return False!
        self.assertFalse(is_allowed(store, ["editor", "auditor_block"], "docs:write"))

    def test_cyclic_role_graph_terminates_cleanly(self) -> None:
        store = self._build_store()
        self.assertTrue(is_allowed(store, ["cycle_a"], "jobs:run"))
        self.assertFalse(is_allowed(store, ["cycle_a"], "jobs:delete"))

    def test_unknown_role_returns_false(self) -> None:
        store = self._build_store()
        self.assertFalse(is_allowed(store, ["ghost_role"], "docs:read"))


if __name__ == "__main__":
    unittest.main()
