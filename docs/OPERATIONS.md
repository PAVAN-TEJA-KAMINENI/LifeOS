# Operations and release readiness

## Local processes

Start PostgreSQL, configure `LIFEOS_DATABASE_URL` (`postgresql+psycopg://...`),
and optionally set `LIFEOS_STORAGE_ROOT` to a private directory outside any
public web root.

### Apply migrations (never run blindly against production)

Inspect the target database revision first:

```powershell
Set-Location backend
uv run --locked alembic current
uv run --locked alembic upgrade head --sql
```

Apply `alembic upgrade head` only to an intended database after confirming backup
and revision state. The revision chain is:
1. `0001_domain_baseline`
2. `0002_extraction_provenance`
3. `0003_m1_domain_constraints`
4. `0004_auth_and_sessions`

### Run services

```powershell
# Terminal 1 — API
Set-Location backend
uv run --locked uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2 — Background worker
Set-Location backend
uv run --locked python -m app.worker

# Terminal 3 — Frontend
Set-Location frontend
pnpm dev
```

## Environment variables (`LIFEOS_` prefix)

| Variable | Default | Purpose |
| --- | --- | --- |
| `LIFEOS_APP_NAME` | `LifeOS` | FastAPI title |
| `LIFEOS_ENVIRONMENT` | `development` | `development`, `test`, or `production` (enables `Secure` cookies in production) |
| `LIFEOS_DATABASE_URL` | unset | PostgreSQL Psycopg connection URL |
| `LIFEOS_STORAGE_ROOT` | `./.lifeos_storage` | Private local document storage directory |
| `LIFEOS_MAX_UPLOAD_BYTES` | `10485760` | Upload size limit (10 MiB) |
| `LIFEOS_SESSION_COOKIE_NAME` | `lifeos_session` | HttpOnly session cookie name |
| `LIFEOS_CSRF_COOKIE_NAME` | `lifeos_csrf` | Double-submit CSRF cookie name |
| `LIFEOS_SESSION_TTL_HOURS` | `168` | Session TTL (7 days) |
| `LIFEOS_DUE_SOON_DAYS` | `7` | Derived `due_state` lookahead window |
| `LIFEOS_WORKER_POLL_SECONDS` | `2.0` | Worker idle poll interval |
| `LIFEOS_WORKER_LEASE_SECONDS` | `120` | Job lease duration before reclaim |
| `LIFEOS_GOOGLE_CLIENT_ID` | unset | Enables Google OIDC start URL when paired with secret and redirect URI |
| `LIFEOS_GOOGLE_CLIENT_SECRET` | unset | Google OIDC client secret |
| `LIFEOS_GOOGLE_REDIRECT_URI` | unset | Google OIDC callback URI |

## Pre-production release checklist

- [ ] Review and approve PDF text extraction library licensing (`PyMuPDF` AGPL vs BSD alternative) and OCR deployment.
- [ ] Configure Google OIDC credentials and implement/verify ID token signature, issuer, audience, expiry, and nonce validation before enabling Google sign-in.
- [ ] Confirm encrypted backup schedule, retention, and tested restore drill for both PostgreSQL and private document storage.
- [ ] Confirm least-privilege database application role and HTTPS termination (`LIFEOS_ENVIRONMENT=production`).
- [ ] Run live PostgreSQL integration tests (`--run-postgres`) against `lifeos_test`.
- [ ] Consider adding malware scanning for uploaded files before public deployment.
- [ ] Configure external email provider only after P0 sign-off.
