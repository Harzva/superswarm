"""Shared multi-currency Money helper (UPDATED by sibling slice after Round 1)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Union

CURRENCY_DECIMALS = {
    "USD": 2,
    "EUR": 2,
    "JPY": 0,
    "KWD": 3,
}


@dataclass(frozen=True)
class Money:
    """Exact minor-unit monetary value bound to currency & decimal precision."""

    units: int
    currency: str
    decimals: int


def to_minor_units(
    amount: Union[str, Decimal, int],
    currency: str = "USD",
) -> Money:
    """Convert a decimal string / Decimal / int into exact minor-unit ``Money``."""
    if currency not in CURRENCY_DECIMALS:
        raise ValueError(f"Unsupported currency: {currency!r}")
    if isinstance(amount, float):
        raise TypeError("Pass string or Decimal amount to avoid binary float drift")
    decimals = CURRENCY_DECIMALS[currency]
    dec = Decimal(str(amount))
    scale = Decimal(10) ** decimals
    minor = int((dec * scale).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return Money(units=minor, currency=currency, decimals=decimals)


def apply_rate(money: Money, bps: int) -> Money:
    """Apply a basis-points rate (100 bps = 1%) using ROUND_HALF_UP."""
    if not isinstance(money, Money):
        raise TypeError(f"apply_rate expects Money, got {type(money).__name__}")
    raw = (Decimal(money.units) * Decimal(bps)) / Decimal(10000)
    rounded = int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return Money(units=rounded, currency=money.currency, decimals=money.decimals)


def add_money(a: Money, b: Money) -> Money:
    if a.currency != b.currency or a.decimals != b.decimals:
        raise ValueError(f"Currency mismatch: {a.currency} vs {b.currency}")
    return Money(units=a.units + b.units, currency=a.currency, decimals=a.decimals)


def sub_money(a: Money, b: Money) -> Money:
    if a.currency != b.currency or a.decimals != b.decimals:
        raise ValueError(f"Currency mismatch: {a.currency} vs {b.currency}")
    return Money(units=a.units - b.units, currency=a.currency, decimals=a.decimals)


def format_money(money: Money) -> str:
    sign = "-" if money.units < 0 else ""
    abs_u = abs(money.units)
    if money.decimals == 0:
        return f"{sign}{abs_u} {money.currency}"
    scale = 10 ** money.decimals
    whole, frac = divmod(abs_u, scale)
    return f"{sign}{whole}.{frac:0{money.decimals}d} {money.currency}"
