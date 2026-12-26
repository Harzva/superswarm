"""Tests for Rework Case 05: Query Planner & Composite/Partial Index Catalog Drift."""

from __future__ import annotations

import unittest

from repo.catalog import IndexCatalog, IndexSpec
from repo.planner import choose_access_plan


class TestCase05QueryPlanner(unittest.TestCase):
    def _build_catalog(self) -> IndexCatalog:
        cat = IndexCatalog()
        cat.add_index(IndexSpec("idx_orders_tenant_status", "orders", ("tenant_id", "status")))
        cat.add_index(
            IndexSpec(
                "idx_orders_active_email",
                "orders",
                ("email",),
                unique=False,
                partial_where=("deleted", False),
            )
        )
        cat.add_index(
            IndexSpec("idx_orders_pk_code", "orders", ("tenant_id", "order_code"), unique=True)
        )
        return cat

    def test_leftmost_prefix_single_and_composite_match(self) -> None:
        cat = self._build_catalog()
        plan1 = choose_access_plan(cat, "orders", {"tenant_id": "t1"})
        self.assertEqual(plan1["strategy"], "INDEX_SCAN")
        self.assertEqual(plan1["matched_columns"], ["tenant_id"])

        plan2 = choose_access_plan(cat, "orders", {"tenant_id": "t1", "status": "paid"})
        self.assertEqual(plan2["strategy"], "INDEX_SCAN")
        self.assertEqual(plan2["index_name"], "idx_orders_tenant_status")
        self.assertEqual(plan2["matched_columns"], ["tenant_id", "status"])

    def test_non_leftmost_column_falls_back_to_full_scan(self) -> None:
        cat = self._build_catalog()
        # 'status' is the 2nd column of (tenant_id, status) -> cannot use B-tree index alone
        plan = choose_access_plan(cat, "orders", {"status": "paid"})
        self.assertEqual(plan["strategy"], "FULL_SCAN")
        self.assertIsNone(plan["index_name"])
        self.assertEqual(plan["matched_columns"], [])

    def test_partial_index_used_only_when_partial_where_satisfied(self) -> None:
        cat = self._build_catalog()
        plan = choose_access_plan(
            cat, "orders", {"email": "a@example.com", "deleted": False}
        )
        self.assertEqual(plan["strategy"], "INDEX_SCAN")
        self.assertEqual(plan["index_name"], "idx_orders_active_email")
        self.assertEqual(plan["matched_columns"], ["email"])

    def test_partial_index_rejected_when_predicate_missing_or_contradicted(self) -> None:
        cat = self._build_catalog()
        plan_missing = choose_access_plan(cat, "orders", {"email": "a@example.com"})
        self.assertEqual(plan_missing["strategy"], "FULL_SCAN")

        plan_contra = choose_access_plan(
            cat, "orders", {"email": "a@example.com", "deleted": True}
        )
        self.assertEqual(plan_contra["strategy"], "FULL_SCAN")

    def test_full_unique_key_preferred_over_non_unique_tie(self) -> None:
        cat = self._build_catalog()
        plan = choose_access_plan(
            cat,
            "orders",
            {"tenant_id": "t1", "status": "paid", "order_code": "ORD-9"},
        )
        # Both (tenant_id, status) and unique (tenant_id, order_code) match 2 columns;
        # full unique key wins tie!
        self.assertEqual(plan["strategy"], "INDEX_SCAN")
        self.assertEqual(plan["index_name"], "idx_orders_pk_code")
        self.assertEqual(plan["matched_columns"], ["tenant_id", "order_code"])


if __name__ == "__main__":
    unittest.main()
