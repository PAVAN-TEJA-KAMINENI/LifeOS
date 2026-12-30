"""Deterministic suggestions from already extracted document text."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal


@dataclass(frozen=True)
class TextSuggestion:
    field: Literal["due_date", "amount"]
    value: date | Decimal
    currency: str | None
    start: int
    end: int


_DATE = re.compile(r"(?im)^\s*(?:due date|payment due)\s*:\s*(\d{4}-\d{2}-\d{2})\b")
_AMOUNT = re.compile(
    r"(?im)^\s*(?:amount due|total due)\s*:\s*([A-Z]{3})[ \t]+(\d+(?:\.\d{1,2})?)\b"
)


def suggest_fields(text: str) -> list[TextSuggestion]:
    """Return explicitly labelled values with source offsets for human review."""
    suggestions: list[TextSuggestion] = []
    for match in _DATE.finditer(text):
        try:
            value = date.fromisoformat(match.group(1))
        except ValueError:
            continue
        suggestions.append(TextSuggestion("due_date", value, None, *match.span(1)))
    for match in _AMOUNT.finditer(text):
        currency = match.group(1).upper()
        suggestions.append(
            TextSuggestion("amount", Decimal(match.group(2)), currency, *match.span(2))
        )
    return sorted(suggestions, key=lambda suggestion: suggestion.start)
