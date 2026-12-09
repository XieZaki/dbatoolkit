"""Human-readable diagnostic values shared by report presenters."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from math import isfinite
from typing import Any


def format_time(value: Any, *, target: timezone | None = None) -> str:
    if isinstance(value, datetime):
        if value.utcoffset() is None:
            return value.isoformat(sep=" ", timespec="seconds") + " (时区未知)"
        moment = value.astimezone(target)
    elif isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value)
            if parsed.utcoffset() is None:
                return parsed.isoformat(sep=" ", timespec="seconds") + " (时区未知)"
            moment = parsed.astimezone(target)
        except ValueError:
            return value
    else:
        return "UNKNOWN"
    return moment.isoformat(sep=" ", timespec="seconds")


def format_bytes(count: int | None) -> str:
    if count is None:
        return "未知"
    for unit, divisor in (("TiB", 1024**4), ("GiB", 1024**3), ("MiB", 1024**2), ("KiB", 1024)):
        if count >= divisor:
            return f"{Decimal(count) / divisor:,.2f} {unit}"
    return f"{count:,} B"


def format_seconds(value: Any) -> str:
    if type(value) is int:
        return f"{value:,} 秒" if value >= 0 else "未知"
    if type(value) is float and isfinite(value) and value >= 0:
        return f"{value:,.3f}".rstrip("0").rstrip(".") + " 秒"
    return "未知"


def format_percent(value: Any) -> str:
    """Display an already scaled percentage at two decimal places."""
    try:
        percent = Decimal(str(value))
    except InvalidOperation:
        return "—"
    if not percent.is_finite():
        return "—"
    if 0 < percent < Decimal("0.01"):
        return "<0.01%"
    if Decimal("-0.01") < percent < 0:
        return ">-0.01%"
    return f"{percent:.2f}%"
