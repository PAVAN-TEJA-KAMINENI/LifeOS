from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.services.electricity_extraction import (
    extract_bill_fields,
    is_electricity_bill,
    payable_bill,
)
from app.services.extraction import DefaultTextExtractor, TextExtractionError

SAMPLE = Path(__file__).parent / "fixtures" / "electricity_bill_sample.pdf"


def test_selectable_sample_pdf_fields():
    text = DefaultTextExtractor().extract_text(SAMPLE.read_bytes(), "application/pdf")
    assert is_electricity_bill(text)
    fields = extract_bill_fields(text)
    values = {field.field: field.value for field in fields}
    assert values["provider"] == "Vennela Grid Services"
    assert values["consumer_number"] == "EL-SAMPLE-1042"
    assert values["bill_date"] != values["due_date"]
    assert isinstance(values["bill_date"], date)
    assert values["units_consumed"] == 186
    assert values["total_amount"] == Decimal("1005.00")
    assert values["payment_status"] == "Unpaid"
    assert "billing_period" in values
    assert payable_bill(fields)
    assert all(text[field.start : field.end] for field in fields)


def test_paid_and_unknown_status_do_not_suggest_payment():
    text = DefaultTextExtractor().extract_text(SAMPLE.read_bytes(), "application/pdf")
    assert not payable_bill(
        extract_bill_fields(text.replace("Payment status Unpaid", "Payment status Paid"))
    )
    assert not payable_bill(extract_bill_fields(text.replace("Payment status Unpaid", "")))


def test_bad_dates_are_not_used_as_due_dates():
    fields = extract_bill_fields("Electricity bill\nBill date 01-01-2026\nPayment due 31-02-2026")
    assert "due_date" not in {field.field for field in fields}
    assert not payable_bill(fields)


def test_invalid_pdf_reports_extraction_failure():
    with pytest.raises(TextExtractionError) as error:
        DefaultTextExtractor().extract_text(b"not a PDF", "application/pdf")
    assert error.value.error_code == "pdf_text_failed"
