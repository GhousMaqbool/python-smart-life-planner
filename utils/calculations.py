"""Small reusable calculation helpers (integer maths wherever possible)."""
import math


def normalize_amount(value):
    """Round to 2 decimals; return an int when the value is whole."""
    rounded = round(float(value), 2)
    return int(rounded) if rounded.is_integer() else rounded


def sum_amounts(values):
    return normalize_amount(sum(values))


def format_pkr(amount):
    value = normalize_amount(amount)
    sign = "-" if value < 0 else ""
    value = abs(value)
    body = f"{value:,}" if isinstance(value, int) else f"{value:,.2f}"
    return f"{sign}PKR {body}"


def ceil_div(numerator, denominator):
    """Ceiling division without floating point error."""
    if denominator <= 0:
        raise ValueError("Denominator must be positive.")
    return -(-int(numerator) // int(denominator))


def rooms_required(travellers, room_capacity):
    """required rooms = ceiling(travellers / room capacity)."""
    return ceil_div(travellers, room_capacity)


def percent_of(amount, percent):
    """Ceiling of ``percent`` % of a whole-PKR amount (e.g. emergency allowance)."""
    return ceil_div(int(amount) * int(percent), 100)


def percentage(part, whole):
    return round(part / whole * 100, 2) if whole else 0.0
