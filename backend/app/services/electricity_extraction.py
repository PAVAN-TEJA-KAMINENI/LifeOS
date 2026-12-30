"""Labelled electricity-bill fields from selectable text."""

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True)
class BillField:
    field: str
    value: str | date | Decimal | int
    currency: str | None
    start: int
    end: int


def is_electricity_bill(text: str) -> bool:
    return bool(re.search(r"\belectricity(?:\s+consumption)?\s+bill\b", text[:4000], re.I))


def extract_bill_fields(text: str) -> list[BillField]:
    """Read explicit labels only. Ambiguous or malformed values are omitted."""
    fields: list[BillField] = []
    labels = {
        "consumer_number": r"service connection|consumer (?:number|no\.?)",
        "billing_period": r"billing period",
        "payment_status": r"payment status",
        "bill_date": r"bill date",
        "due_date": r"payment due|due date",
        "units_consumed": r"energy consumed|units consumed",
        "total_amount": r"current bill total|total payable|amount payable|amount due|total due",
    }
    for key, label in labels.items():
        match = re.search(rf"(?im)^[ \t]*(?:{label})[ \t]*:?[ \t]+([^\r\n]+)", text)
        if match is None:
            continue
        raw = match.group(1).strip()
        start = match.start(1) + len(match.group(1)) - len(match.group(1).lstrip())
        value: str | date | Decimal | int = raw
        currency = None
        if key in {"bill_date", "due_date"}:
            try:
                value = datetime.strptime(raw, "%d-%m-%Y").date()
            except ValueError:
                continue
        elif key == "units_consumed":
            units = re.fullmatch(r"(\d[\d,]*)(?:[ \t]*(?:kWh|units))?", raw, re.I)
            if not units:
                continue
            value = int(units.group(1).replace(",", ""))
        elif key == "total_amount":
            money = re.fullmatch(r"(?:₹|INR|Rs\.?)?[ \t]*([\d,]+(?:\.\d{1,2})?)", raw, re.I)
            if not money:
                continue
            try:
                value = Decimal(money.group(1).replace(",", ""))
            except InvalidOperation:
                continue
            currency = "INR"
        fields.append(BillField(key, value, currency, start, start + len(raw)))
    first = re.match(r"[^\r\n]+", text)
    if first and "electricity" not in first.group().lower():
        fields.append(BillField("provider", first.group(), None, first.start(), first.end()))
    return sorted(fields, key=lambda field: field.start)


def payable_bill(fields: list[BillField]) -> bool:
    values = {field.field: field.value for field in fields}
    return (
        str(values.get("payment_status", "")).lower() in {"unpaid", "overdue"}
        and isinstance(values.get("due_date"), date)
        and isinstance(values.get("total_amount"), Decimal)
        and Decimal(str(values["total_amount"])) > 0
    )
