"""Calendar calculations for manually configured obligation schedules."""

from calendar import monthrange
from datetime import date, timedelta
from typing import Literal

Frequency = Literal["daily", "weekly", "monthly", "quarterly", "yearly"]


def occurrence_at(anchor: date, frequency: Frequency, interval: int, index: int) -> date:
    """Calculate from the original anchor so short months do not shift later dates."""
    if interval < 1 or index < 0:
        raise ValueError("Interval must be positive and index must be nonnegative.")
    step = interval * index
    if frequency == "daily":
        return anchor + timedelta(days=step)
    if frequency == "weekly":
        return anchor + timedelta(weeks=step)
    months_per_step = {"monthly": 1, "quarterly": 3, "yearly": 12}
    if frequency not in months_per_step:
        raise ValueError("Custom frequencies require an explicit calendar rule.")
    month_number = anchor.year * 12 + anchor.month - 1 + step * months_per_step[frequency]
    year, zero_based_month = divmod(month_number, 12)
    month = zero_based_month + 1
    return date(year, month, min(anchor.day, monthrange(year, month)[1]))


def next_occurrence(
    anchor: date,
    frequency: Frequency,
    interval: int,
    on_or_after: date,
    end_date: date | None = None,
) -> date | None:
    """Return the first occurrence on or after a date, respecting an inclusive end."""
    if interval < 1:
        raise ValueError("Interval must be positive.")
    if frequency in ("daily", "weekly"):
        days = interval * (7 if frequency == "weekly" else 1)
        distance = max(0, (on_or_after - anchor).days)
        index = (distance + days - 1) // days
    else:
        months = {"monthly": 1, "quarterly": 3, "yearly": 12}.get(frequency)
        if months is None:
            raise ValueError("Custom frequencies require an explicit calendar rule.")
        distance = max(0, (on_or_after.year - anchor.year) * 12 + on_or_after.month - anchor.month)
        index = distance // (months * interval)
    candidate = occurrence_at(anchor, frequency, interval, index)
    if candidate < on_or_after:
        candidate = occurrence_at(anchor, frequency, interval, index + 1)
    return None if end_date is not None and candidate > end_date else candidate
