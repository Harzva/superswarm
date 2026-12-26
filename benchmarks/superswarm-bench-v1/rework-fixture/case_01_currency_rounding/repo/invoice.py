"""Invoice ledger calculator (BROKEN: still uses pre-drift Round-1 int-cents assumptions)."""

from __future__ import annotations

from typing import Any, Dict, List

from repo.money import apply_rate, to_minor_units


def calculate_invoice(
    items: List[Dict[str, Any]],
    currency: str = "USD",
    discount_bps: int = 0,
    tax_bps: int = 0,
) -> Dict[str, Any]:
    """Compute subtotal, discount, tax, total (in minor units) and formatted total.

    Specification:
    - Each item in ``items`` has ``{"name": str, "unit_price": str, "qty": int}``.
    - Compute each line subtotal in exact minor units for ``currency`` (supporting
      USD=2, EUR=2, JPY=0, KWD=3 decimals via ``repo.money``).
    - ``discount`` = ``apply_rate(subtotal, discount_bps)`` (0 when ``discount_bps == 0``).
    - ``taxable`` = ``subtotal - discount`` (discount applied BEFORE tax).
    - ``tax`` = ``apply_rate(taxable, tax_bps)``.
    - ``total`` = ``taxable + tax``.
    - Return ``{"currency": currency, "subtotal": int, "discount": int,
                "tax": int, "total": int, "formatted_total": str}``.
    """
    subtotal_cents = 0
    for item in items:
        unit_cents = to_minor_units(item["unit_price"])
        subtotal_cents += unit_cents * int(item["qty"])

    discount_cents = apply_rate(subtotal_cents, discount_bps) if discount_bps else 0
    taxable_cents = subtotal_cents - discount_cents
    tax_cents = apply_rate(taxable_cents, tax_bps) if tax_bps else 0
    total_cents = taxable_cents + tax_cents
    return {
        "currency": currency,
        "subtotal": subtotal_cents,
        "discount": discount_cents,
        "tax": tax_cents,
        "total": total_cents,
        "formatted_total": f"{total_cents / 100:.2f} {currency}",
    }
