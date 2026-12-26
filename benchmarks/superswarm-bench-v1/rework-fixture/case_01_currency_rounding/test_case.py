"""Tests for Rework Case 01: Multi-currency Invoice Rounding."""

from __future__ import annotations

import unittest

from repo.invoice import calculate_invoice


class TestCase01CurrencyRounding(unittest.TestCase):
    def test_usd_basic_discount_before_tax_half_up(self) -> None:
        # Subtotal: 2 * $10.05 = $20.10 (2010 cents)
        # Discount 500 bps (5%): 2010 * 500 / 10000 = 100.5 -> ROUND_HALF_UP = 101
        # Taxable: 2010 - 101 = 1909
        # Tax 825 bps (8.25%): 1909 * 825 / 10000 = 157.4925 -> 157
        # Total: 1909 + 157 = 2066 -> "20.66 USD"
        res = calculate_invoice(
            [{"name": "widget", "unit_price": "10.05", "qty": 2}],
            currency="USD",
            discount_bps=500,
            tax_bps=825,
        )
        self.assertEqual(res["subtotal"], 2010)
        self.assertEqual(res["discount"], 101)
        self.assertEqual(res["tax"], 157)
        self.assertEqual(res["total"], 2066)
        self.assertEqual(res["formatted_total"], "20.66 USD")

    def test_penny_exact_no_binary_float_drift(self) -> None:
        # 0.10 + 0.20 = 0.30 exact; 5000 bps (50%) of 30 cents = 15 cents;
        # plus 0.05 * 1 -> 35 cents total with 50% tax = 17.5 -> ROUND_HALF_UP = 18
        res = calculate_invoice(
            [
                {"name": "a", "unit_price": "0.10", "qty": 1},
                {"name": "b", "unit_price": "0.20", "qty": 1},
                {"name": "c", "unit_price": "0.05", "qty": 1},
            ],
            currency="USD",
            discount_bps=0,
            tax_bps=5000,
        )
        self.assertEqual(res["subtotal"], 35)
        self.assertEqual(res["tax"], 18)
        self.assertEqual(res["total"], 53)
        self.assertEqual(res["formatted_total"], "0.53 USD")

    def test_jpy_zero_decimal_currency(self) -> None:
        # 3 * 335 JPY = 1005 JPY; 10% tax (1000 bps) = 100.5 -> 101 JPY; total = 1106 JPY
        res = calculate_invoice(
            [{"name": "ramen", "unit_price": "335", "qty": 3}],
            currency="JPY",
            discount_bps=0,
            tax_bps=1000,
        )
        self.assertEqual(res["subtotal"], 1005)
        self.assertEqual(res["tax"], 101)
        self.assertEqual(res["total"], 1106)
        self.assertEqual(res["formatted_total"], "1106 JPY")

    def test_kwd_three_decimal_currency(self) -> None:
        # 1.255 KWD * 2 = 2.510 KWD (2510 fils)
        # 5% tax (500 bps) = 2510 * 500 / 10000 = 125.5 -> 126 fils
        # Total = 2636 fils -> "2.636 KWD"
        res = calculate_invoice(
            [{"name": "coffee", "unit_price": "1.255", "qty": 2}],
            currency="KWD",
            discount_bps=0,
            tax_bps=500,
        )
        self.assertEqual(res["subtotal"], 2510)
        self.assertEqual(res["tax"], 126)
        self.assertEqual(res["total"], 2636)
        self.assertEqual(res["formatted_total"], "2.636 KWD")

    def test_empty_invoice_zero_total(self) -> None:
        res = calculate_invoice([], currency="EUR", discount_bps=1000, tax_bps=2000)
        self.assertEqual(res["total"], 0)
        self.assertEqual(res["formatted_total"], "0.00 EUR")


if __name__ == "__main__":
    unittest.main()
