# API conventions and inventory

## Conventions

The planned REST API uses /api/v1, JSON, UUID identifiers, ISO-8601 timestamps, and YYYY-MM-DD for date-only values. Define request and response schemas with Pydantic. Use a consistent error envelope with code, message, and details. Paginate collections and define a maximum page size.

The baseline uses 201 for creation, 202 for accepted asynchronous work, 204 for an empty success response, 401 for unauthenticated requests, 403 for unauthorized requests, 404 for absent or non-owned resources, 409 for conflicts, and 422 for invalid input.

## M0

GET /health/live reports that the process responds. GET /health/ready is planned to report application initialization in M0. Database readiness is added when database integration begins in M1. The health response contract will be finalized with the backend foundation.

## Planned product endpoints

| Area | Paths and methods under /api/v1 |
| --- | --- |
| Auth | POST /auth/register, POST /auth/login, POST /auth/logout, GET /auth/me, GET /auth/google/start, GET /auth/google/callback, POST /auth/google/link/start, POST /auth/google/unlink |
| Users | GET/PATCH /users/me, GET/PATCH /users/me/settings |
| Documents | POST/GET /documents, GET/PATCH /documents/{id}, GET /documents/{id}/files/{file_id}, POST /documents/{id}/versions, POST /documents/{id}/reprocess |
| Extraction | GET /documents/{id}/extractions/latest, PATCH /extracted-fields/{id} |
| Suggestions | GET /obligation-suggestions, POST /obligation-suggestions/{id}/accept, POST /obligation-suggestions/{id}/reject |
| Obligations | GET/POST /obligations, GET/PATCH /obligations/{id}, POST /obligations/{id}/cancel, POST /obligations/{id}/supersede, GET/POST/PATCH /obligation-schedules |
| Assets | GET/POST /assets, GET/PATCH /assets/{id}, POST /assets/{id}/documents/{document_id} |
| Actions | GET/POST /obligations/{id}/actions, PATCH /actions/{id}, POST /actions/{id}/complete, POST /actions/{id}/skip |
| Evidence | POST /actions/{id}/evidence, POST /obligations/{id}/evidence, POST /actions/{id}/verify, POST /obligations/{id}/verify |
| Reminders | GET /reminders, POST /obligations/{id}/reminders, DELETE /reminders/{id} |
| Notifications | GET /notifications, POST /notifications/{id}/read |
| Dashboard | GET /dashboard/summary, GET /dashboard/activity, GET /search |

These are the baseline inventory. Additional implemented convenience routes include `POST /documents/{id}/extractions/run`, `GET /documents/{id}/extractions`, `DELETE /assets/{id}/documents/{document_id}`, `PATCH /obligation-schedules/{id}`, `POST /obligation-schedules/{id}/generate`, `GET /actions`, `POST /actions/{id}/dependencies`, `DELETE /actions/{id}/dependencies/{depends_on_id}`, `GET /actions/{id}/evidence`, `GET /obligations/{id}/evidence`, `GET /actions/{id}/verifications`, and `GET /obligations/{id}/verifications`. See `docs/OPERATIONS.md` for runtime configuration.
