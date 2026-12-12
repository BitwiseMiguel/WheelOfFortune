"""Money: always an integer number of cents, and shown the same way everywhere."""

from __future__ import annotations


def format_cents(cents: int) -> str:
    """1234567 -> "€12,345.67"; -50 -> "-€0.50". The only way the game writes an amount."""
    if not isinstance(cents, int) or isinstance(cents, bool):
        raise TypeError(f"cents must be an int, not {type(cents).__name__}")
    sign = "-" if cents < 0 else ""
    euros, rest = divmod(abs(cents), 100)
    return f"{sign}€{euros:,}.{rest:02d}"
