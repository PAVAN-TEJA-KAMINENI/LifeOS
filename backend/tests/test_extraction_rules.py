from datetime import date
from decimal import Decimal

from app.services.extraction_rules import suggest_fields


def test_labelled_values_retain_source_offsets():
    text = "Amount due: INR 123.45\nDue date: 2026-12-31\n"
    amount, due = suggest_fields(text)
    assert (amount.field, amount.value, amount.currency) == ("amount", Decimal("123.45"), "INR")
    assert text[amount.start : amount.end] == "123.45"
    assert (due.field, due.value) == ("due_date", date(2026, 12, 31))
    assert text[due.start : due.end] == "2026-12-31"


def test_invalid_and_ambiguous_dates_are_not_suggested():
    assert suggest_fields("Due date: 2026-02-30\nPayment due: 01/02/2026\n") == []
