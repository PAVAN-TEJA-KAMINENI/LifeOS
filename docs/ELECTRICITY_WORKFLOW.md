# Electricity bill workflow

The worker reads selectable PDF text and UTF-8 text. The electricity rules
recognize explicit labels in the sample bill, including bill date, payment due,
consumer reference, billing period, units, total and payment status. The first
line is treated as the provider for this sample layout. Other provider layouts
may need additional rules and fixtures.

A payment suggestion is created only when the bill explicitly says unpaid or
overdue and has a valid due date and positive total. Paid or unknown-status
bills do not produce a payment suggestion. Reprocessing a document retains its
existing suggestion. Approval creates the obligation, source link and action
in one transaction. For future due dates, an in-app reminder is scheduled for
09:00 in the user's configured timezone when that time is still in the future.

## Running locally

From `backend`, start the API and worker in separate terminals.

```powershell
uv run --locked uvicorn app.main:app --reload
uv run --locked python -m app.worker
```

From `frontend` run `pnpm dev`. Upload the sample, open its detail page and
review the extracted fields and suggested responsibility. Use the manual
extraction button to retry an existing failed run after updating the backend.
The worker is required for automatic processing and reminder delivery.

## PDF dependency and limits

The project uses pypdf for selectable text. The upstream project identifies
its license as BSD-3-Clause, a permissive license. Retain its license notices
when redistributing. See https://pypdf.readthedocs.io/en/latest/meta/faq.html.
PyMuPDF was not introduced.

Image-only PDFs and image uploads require OCR, which is not implemented.
Extraction does not establish that arbitrary provider layouts are supported.
The included synthetic sample is `backend/tests/fixtures/electricity_bill_sample.pdf`.
