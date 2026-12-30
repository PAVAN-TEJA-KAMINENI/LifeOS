"""Normalize user corrections for the electricity-bill review."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.core.errors import AppError

BILL_FIELDS = frozenset(
    {
        "provider",
        "consumer_number",
        "billing_period",
        "bill_date",
        "due_date",
        "units_consumed",
        "total_amount",
        "payment_status",
    }
)


def normalize_bill_correction(key: str, value: Any) -> dict[str, object]:
    """Validate a correction while retaining the original extraction separately."""
    raw = value
    if isinstance(value, dict):
        raw = value.get("value", value.get("date", value.get("amount")))
    if raw is None or not str(raw).strip():
        raise AppError("invalid_field", f"{key} requires a value.", status_code=422)
    text = str(raw).strip()
    if key in {"bill_date", "due_date"}:
        for fmt in ("%Y-%m-%d", "%d-%m-%Y"):
            try:
                return {"date": datetime.strptime(text, fmt).date().isoformat()}
            except ValueError:
                continue
        raise AppError("invalid_field", f"{key} must be a valid date.", status_code=422)
    if key == "total_amount":
        try:
            amount = Decimal(text.replace("₹", "").replace(",", "").strip())
            if not amount.is_finite() or amount <= 0 or amount >= Decimal("1000000000000"):
                raise InvalidOperation
            exponent = amount.as_tuple().exponent
            if isinstance(exponent, int) and exponent < -2:
                raise InvalidOperation
        except InvalidOperation as exc:
            raise AppError(
                "invalid_field", "Amount must be a positive INR value.", status_code=422
            ) from exc
        return {"amount": str(amount), "currency": "INR"}
    if key == "units_consumed":
        try:
            units = int(text.replace(",", "").lower().removesuffix("kwh").strip())
            if units < 0:
                raise ValueError
        except ValueError as exc:
            raise AppError(
                "invalid_field", "Units must be a nonnegative integer.", status_code=422
            ) from exc
        return {"value": units}
    if key == "payment_status":
        if text.lower() not in {"paid", "unpaid", "overdue"}:
            raise AppError("invalid_field", "Use paid, unpaid or overdue.", status_code=422)
        return {"value": text.lower()}
    return {"value": text}


def bill_payment_values(fields: list[Any]) -> tuple[date, Decimal, str]:
    """Resolve reviewed values for a payment; never use rejected required fields."""
    values = {}
    for field in fields:
        if field.review_status == "rejected":
            continue
        value = field.user_value if field.review_status == "corrected" else field.normalized_value
        if isinstance(value, dict):
            values[field.field_key] = value
    try:
        status = str(values["payment_status"]["value"]).lower()
        if status not in {"unpaid", "overdue"}:
            raise ValueError
        due = date.fromisoformat(str(values["due_date"]["date"]))
        amount = Decimal(str(values["total_amount"]["amount"]))
        currency = str(values["total_amount"]["currency"])
        if amount <= 0 or currency != "INR":
            raise ValueError
    except (KeyError, ValueError, InvalidOperation) as exc:
        raise AppError(
            "incomplete_bill",
            "Review the payment status, due date and amount before confirming.",
            status_code=422,
        ) from exc
    return due, amount, currency
