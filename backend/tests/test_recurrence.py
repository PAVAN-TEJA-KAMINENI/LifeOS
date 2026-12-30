from datetime import date

import pytest

from app.services.recurrence import next_occurrence, occurrence_at


def test_month_end_preserves_original_anchor():
    anchor = date(2024, 1, 31)
    assert occurrence_at(anchor, "monthly", 1, 1) == date(2024, 2, 29)
    assert occurrence_at(anchor, "monthly", 1, 2) == date(2024, 3, 31)
    assert occurrence_at(anchor, "quarterly", 1, 1) == date(2024, 4, 30)


def test_yearly_leap_day_returns_to_anchor():
    anchor = date(2024, 2, 29)
    assert occurrence_at(anchor, "yearly", 1, 1) == date(2025, 2, 28)
    assert occurrence_at(anchor, "yearly", 1, 4) == date(2028, 2, 29)


def test_next_occurrence_and_inclusive_end():
    anchor = date(2024, 1, 31)
    assert next_occurrence(anchor, "monthly", 1, date(2024, 3, 1)) == date(2024, 3, 31)
    assert next_occurrence(anchor, "monthly", 1, date(2024, 3, 1), date(2024, 3, 31)) == date(
        2024, 3, 31
    )
    assert next_occurrence(anchor, "monthly", 1, date(2024, 3, 1), date(2024, 3, 30)) is None


def test_day_and_week_intervals():
    anchor = date(2024, 1, 1)
    assert next_occurrence(anchor, "daily", 3, date(2024, 1, 5)) == date(2024, 1, 7)
    assert next_occurrence(anchor, "weekly", 2, date(2024, 1, 2)) == date(2024, 1, 15)
    assert next_occurrence(anchor, "weekly", 1, date(2023, 12, 1)) == anchor


def test_invalid_interval_and_index():
    with pytest.raises(ValueError):
        occurrence_at(date(2024, 1, 1), "monthly", 0, 0)
    with pytest.raises(ValueError):
        occurrence_at(date(2024, 1, 1), "monthly", 1, -1)
