"""End-to-end API, security, worker, and domain workflow tests using an isolated SQLite DB."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.sql.elements import TextClause

from app.core.config import Settings
from app.core.dependencies import get_session_factory, get_storage
from app.main import create_app
from app.models import Base, ObligationSuggestion, User, UserSession
from app.models.operations import BackgroundJob
from app.services.jobs import claim_next_job, enqueue_job, run_one_job
from app.services.storage import LocalStorageAdapter
from app.worker import build_default_handlers


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(_type: JSONB, _compiler: object, **_kw: object) -> str:
    return "JSON"


@compiles(TextClause, "sqlite")
def _compile_text_sqlite(element: TextClause, compiler: object, **kw: object) -> str:
    sql = compiler.visit_textclause(element, **kw)  # type: ignore[attr-defined]
    return sql.replace("'{}'::jsonb", "'{}'")


@pytest.fixture
def env(tmp_path: Path):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _sqlite_setup(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.create_function(
            "now", 0, lambda: datetime.now(UTC).replace(tzinfo=None).isoformat(" ")
        )
        connection.create_function("btrim", 1, lambda s: s.strip() if s is not None else None)

    Base.metadata.create_all(engine)
    # Replace PostgreSQL-specific partial unique indexes with SQLite equivalents.
    with engine.begin() as conn:
        conn.exec_driver_sql("DROP INDEX uq_document_files_current")
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX uq_document_files_current "
            "ON document_files (document_id) WHERE is_current = 1"
        )
        conn.exec_driver_sql("DROP INDEX uq_obligations_current_occurrence")
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX uq_obligations_current_occurrence "
            "ON obligations (schedule_id, occurrence_date) "
            "WHERE schedule_id IS NOT NULL AND occurrence_date IS NOT NULL "
            "AND status <> 'superseded'"
        )

    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    storage = LocalStorageAdapter(tmp_path / "private_storage")
    settings = Settings(environment="test", storage_root=str(tmp_path / "private_storage"))
    app = create_app(settings)
    app.dependency_overrides[get_session_factory] = lambda: sessions
    app.dependency_overrides[get_storage] = lambda: storage

    try:
        with TestClient(app) as client:
            yield client, sessions, storage, settings
    finally:
        engine.dispose()


def _csrf(client: TestClient) -> dict[str, str]:
    token = client.cookies.get("lifeos_csrf", "")
    return {"X-CSRF-Token": token}


def _register(client: TestClient, email: str, password: str = "StrongPass!123", name: str = "User"):
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "display_name": name},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_auth_sessions_csrf_and_settings(env):
    client, sessions, _storage, settings = env

    # Unauthenticated request returns 401 with consistent error envelope.
    unauth = client.get("/api/v1/auth/me")
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "unauthenticated"

    # Register stores Argon2id hash and SHA-256 session token digest.
    user = _register(client, "alice@example.com", name="Alice")
    assert user["email"] == "alice@example.com"
    with sessions() as s:
        row = s.scalar(select(User).where(User.email == "alice@example.com"))
        assert row is not None and row.password_hash is not None
        assert row.password_hash.startswith("$argon2id$")
        raw_cookie = client.cookies.get(settings.session_cookie_name)
        sess = s.scalar(select(UserSession))
        assert sess is not None and sess.token_hash != raw_cookie

    # State-changing request without CSRF header is blocked.
    bad_csrf = client.patch("/api/v1/users/me", json={"display_name": "Evil"})
    assert bad_csrf.status_code == 403
    assert bad_csrf.json()["error"]["code"] == "csrf_invalid"

    # Valid CSRF header succeeds.
    ok_patch = client.patch(
        "/api/v1/users/me",
        json={"display_name": "Alice Updated"},
        headers=_csrf(client),
    )
    assert ok_patch.status_code == 200
    assert ok_patch.json()["display_name"] == "Alice Updated"

    # Settings validation rejects invalid timezone.
    bad_tz = client.patch(
        "/api/v1/users/me/settings",
        json={"timezone": "Mars/Olympus"},
        headers=_csrf(client),
    )
    assert bad_tz.status_code == 422
    good_tz = client.patch(
        "/api/v1/users/me/settings",
        json={"timezone": "UTC", "locale": "en-US"},
        headers=_csrf(client),
    )
    assert good_tz.status_code == 200
    assert good_tz.json()["timezone"] == "UTC"

    # Google OIDC disabled cleanly when unconfigured.
    google_start = client.get("/api/v1/auth/google/start")
    assert google_start.status_code == 503
    assert google_start.json()["error"]["code"] == "google_oauth_not_configured"

    # Logout revokes the session.
    logout = client.post("/api/v1/auth/logout", headers=_csrf(client))
    assert logout.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401

    # Wrong password rejected.
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    # Login succeeds again.
    good_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "StrongPass!123"},
    )
    assert good_login.status_code == 200


def test_documents_storage_validation_versions_and_isolation(env):
    client, _sessions, storage, _settings = env
    _register(client, "owner@example.com", name="Owner")

    # Reject mismatched PDF signature.
    bad = client.post(
        "/api/v1/documents",
        data={"title": "Fake PDF"},
        files={"file": ("fake.pdf", b"not a pdf", "application/pdf")},
        headers=_csrf(client),
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "file_signature_mismatch"

    # Reject unsupported MIME type.
    bad_mime = client.post(
        "/api/v1/documents",
        data={"title": "Script"},
        files={"file": ("run.sh", b"#!/bin/sh", "application/x-sh")},
        headers=_csrf(client),
    )
    assert bad_mime.status_code == 422
    assert bad_mime.json()["error"]["code"] == "unsupported_file_type"

    # Upload valid plain-text document.
    content_v1 = b"Electricity Bill\nDue Date: 2026-06-15\nAmount Due: INR 1450.50\n"
    created = client.post(
        "/api/v1/documents",
        data={"title": "Electricity Bill", "document_type": "bill"},
        files={"file": ("../../bill.txt", content_v1, "text/plain")},
        headers=_csrf(client),
    )
    assert created.status_code == 201, created.text
    doc = created.json()
    doc_id = doc["id"]
    v1_id = doc["current_version"]["id"]
    assert doc["current_version"]["original_filename"] == "bill.txt"
    assert doc["current_version"]["version_number"] == 1

    # Path traversal blocked in storage adapter.
    with pytest.raises(Exception, match="Invalid storage key"):
        storage.read("../secret.txt")

    # Update metadata without clobbering unspecified fields.
    patched = client.patch(
        f"/api/v1/documents/{doc_id}",
        json={"notes": "Monthly home meter"},
        headers=_csrf(client),
    )
    assert patched.status_code == 200
    assert patched.json()["title"] == "Electricity Bill"
    assert patched.json()["notes"] == "Monthly home meter"

    # Upload version 2 and verify version 1 is retained.
    content_v2 = b"Electricity Bill v2\nDue Date: 2026-06-20\nAmount Due: INR 1500.00\n"
    v2 = client.post(
        f"/api/v1/documents/{doc_id}/versions",
        files={"file": ("bill_v2.txt", content_v2, "text/plain")},
        headers=_csrf(client),
    )
    assert v2.status_code == 201
    assert v2.json()["version_number"] == 2
    detail = client.get(f"/api/v1/documents/{doc_id}").json()
    assert len(detail["versions"]) == 2
    assert [v["is_current"] for v in detail["versions"]] == [True, False]

    # Private download returns exact bytes with nosniff.
    dl = client.get(f"/api/v1/documents/{doc_id}/files/{v1_id}")
    assert dl.status_code == 200
    assert dl.content == content_v1
    assert dl.headers["x-content-type-options"] == "nosniff"
    assert "attachment" in dl.headers["content-disposition"]

    # Another user cannot read, update, or download owner's document.
    client.post("/api/v1/auth/logout", headers=_csrf(client))
    _register(client, "intruder@example.com", name="Intruder")
    assert client.get(f"/api/v1/documents/{doc_id}").status_code == 404
    assert client.get(f"/api/v1/documents/{doc_id}/files/{v1_id}").status_code == 404
    assert (
        client.patch(
            f"/api/v1/documents/{doc_id}", json={"title": "Hacked"}, headers=_csrf(client)
        ).status_code
        == 404
    )


def test_extraction_review_and_obligation_suggestion_workflow(env):
    client, sessions, storage, _settings = env
    _register(client, "reviewer@example.com", name="Reviewer")

    # Upload plain text bill and run worker to extract it.
    content = b"Internet Invoice\nPayment due: 2026-07-01\nTotal due: INR 999.00\n"
    doc = client.post(
        "/api/v1/documents",
        data={"title": "Internet Invoice", "document_type": "bill"},
        files={"file": ("invoice.txt", content, "text/plain")},
        headers=_csrf(client),
    ).json()
    doc_id = doc["id"]
    source_file_id = doc["current_version"]["id"]

    handlers = build_default_handlers(storage)
    result = run_one_job(sessions, handlers, worker_id="test-worker")
    assert result == "succeeded"

    run = client.get(f"/api/v1/documents/{doc_id}/extractions/latest").json()
    assert run["status"] == "needs_review"
    assert run["source_document_file_id"] == source_file_id
    assert run["extractor_version"] == "rules-v2"
    fields_by_key = {f["field_key"]: f for f in run["fields"]}
    assert fields_by_key["due_date"]["normalized_value"] == {"date": "2026-07-01"}
    assert fields_by_key["amount"]["normalized_value"] == {"amount": "999.00", "currency": "INR"}

    # Suggestion is pending, NOT auto-activated as an obligation.
    suggestions = client.get("/api/v1/obligation-suggestions?status=pending").json()["items"]
    assert len(suggestions) == 1
    assert client.get("/api/v1/obligations").json()["total"] == 0

    # Correct amount field and verify original raw/normalized values remain intact.
    corrected = client.patch(
        f"/api/v1/extracted-fields/{fields_by_key['amount']['id']}",
        json={"review_status": "corrected", "user_value": {"amount": "1099.00", "currency": "INR"}},
        headers=_csrf(client),
    ).json()
    assert corrected["raw_value"] == "999.00"
    assert corrected["normalized_value"] == {"amount": "999.00", "currency": "INR"}
    assert corrected["user_value"] == {"amount": "1099.00", "currency": "INR"}
    assert corrected["review_status"] == "corrected"

    # Accept due_date field; run transitions from needs_review to completed.
    accepted = client.patch(
        f"/api/v1/extracted-fields/{fields_by_key['due_date']['id']}",
        json={"review_status": "accepted"},
        headers=_csrf(client),
    ).json()
    assert accepted["review_status"] == "accepted"
    assert client.get(f"/api/v1/documents/{doc_id}/extractions/latest").json()["status"] == (
        "completed"
    )

    # Accept pending obligation suggestion -> creates active obligation.
    ob = client.post(
        f"/api/v1/obligation-suggestions/{suggestions[0]['id']}/accept",
        json={"amount": "1099.00", "currency": "INR"},
        headers=_csrf(client),
    ).json()
    assert ob["status"] == "active"
    assert ob["source_type"] == "document"
    assert ob["amount"] == "1099.00"

    # Re-accepting fails with 409.
    assert (
        client.post(
            f"/api/v1/obligation-suggestions/{suggestions[0]['id']}/accept",
            json={},
            headers=_csrf(client),
        ).status_code
        == 409
    )

    # Malformed PDF upload records a structured extraction failure instead of crashing.
    pdf_doc = client.post(
        "/api/v1/documents",
        data={"title": "Policy PDF"},
        files={"file": ("policy.pdf", b"%PDF-1.4\n%%EOF\n", "application/pdf")},
        headers=_csrf(client),
    ).json()
    assert run_one_job(sessions, handlers, worker_id="test-worker") == "succeeded"
    pdf_run = client.get(f"/api/v1/documents/{pdf_doc['id']}/extractions/latest").json()
    assert pdf_run["status"] == "failed"
    assert pdf_run["error_code"] == "pdf_text_failed"

    # Verify suggestion row persisted in DB.
    with sessions() as s:
        assert s.scalar(select(ObligationSuggestion)) is not None


def test_assets_schedules_supersession_actions_cycles_reminders_evidence_dashboard(env):
    client, sessions, storage, _settings = env
    _register(client, "full@example.com", name="Full User")

    # Upload a document to link with assets & evidence.
    doc = client.post(
        "/api/v1/documents",
        data={"title": "Car Insurance Policy"},
        files={"file": ("policy.txt", b"Coverage summary", "text/plain")},
        headers=_csrf(client),
    ).json()
    doc_id = doc["id"]
    file_id = doc["current_version"]["id"]

    # Asset create, edit, link, unlink.
    asset = client.post(
        "/api/v1/assets",
        json={"name": "Honda City", "asset_type": "vehicle", "attributes": {"year": 2024}},
        headers=_csrf(client),
    ).json()
    asset_id = asset["id"]
    linked = client.post(
        f"/api/v1/assets/{asset_id}/documents/{doc_id}",
        json={"relationship_type": "insurance"},
        headers=_csrf(client),
    ).json()
    assert len(linked["documents"]) == 1
    assert linked["documents"][0]["relationship_type"] == "insurance"

    # Monthly schedule starting Jan 31 clamps Feb to 28 and restores Mar 31.
    schedule = client.post(
        "/api/v1/obligation-schedules",
        json={
            "title": "Monthly Rent",
            "frequency": "monthly",
            "interval_count": 1,
            "anchor_date": "2026-01-31",
            "timezone": "Asia/Kolkata",
        },
        headers=_csrf(client),
    ).json()
    gen = client.post(
        f"/api/v1/obligation-schedules/{schedule['id']}/generate",
        json={"until_date": "2026-04-30"},
        headers=_csrf(client),
    ).json()
    assert gen["created_count"] == 4
    obs = client.get("/api/v1/obligations").json()["items"]
    occ_dates = sorted(o["occurrence_date"] for o in obs if o["occurrence_date"])
    assert occ_dates == ["2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30"]

    # Editing due_date preserves occurrence_date.
    feb_ob = next(o for o in obs if o["occurrence_date"] == "2026-02-28")
    edited = client.patch(
        f"/api/v1/obligations/{feb_ob['id']}",
        json={"due_date": "2026-03-02"},
        headers=_csrf(client),
    ).json()
    assert edited["occurrence_date"] == "2026-02-28"
    assert edited["due_date"] == "2026-03-02"

    # Supersession preserves occurrence_date and links predecessor.
    sup = client.post(
        f"/api/v1/obligations/{feb_ob['id']}/supersede",
        json={"due_date": "2026-03-05", "amount": "25000.00", "currency": "INR"},
        headers=_csrf(client),
    ).json()
    assert sup["occurrence_date"] == "2026-02-28"
    assert sup["supersedes_obligation_id"] == feb_ob["id"]
    assert client.get(f"/api/v1/obligations/{feb_ob['id']}").json()["status"] == "superseded"

    # Re-running schedule generation is idempotent.
    gen2 = client.post(
        f"/api/v1/obligation-schedules/{schedule['id']}/generate",
        json={"until_date": "2026-04-30"},
        headers=_csrf(client),
    ).json()
    assert gen2["created_count"] == 0

    # Actions with dependency cycle detection and prerequisite enforcement.
    target_id = sup["id"]
    a1 = client.post(
        f"/api/v1/obligations/{target_id}/actions",
        json={"title": "Check balance"},
        headers=_csrf(client),
    ).json()
    a2 = client.post(
        f"/api/v1/obligations/{target_id}/actions",
        json={"title": "Transfer rent"},
        headers=_csrf(client),
    ).json()
    a3 = client.post(
        f"/api/v1/obligations/{target_id}/actions",
        json={"title": "Save receipt"},
        headers=_csrf(client),
    ).json()
    assert (
        client.post(
            f"/api/v1/actions/{a2['id']}/dependencies",
            json={"depends_on_action_id": a1["id"]},
            headers=_csrf(client),
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/v1/actions/{a3['id']}/dependencies",
            json={"depends_on_action_id": a2["id"]},
            headers=_csrf(client),
        ).status_code
        == 201
    )
    # Indirect cycle a1 -> a3 rejected.
    cycle = client.post(
        f"/api/v1/actions/{a1['id']}/dependencies",
        json={"depends_on_action_id": a3["id"]},
        headers=_csrf(client),
    )
    assert cycle.status_code == 409
    assert cycle.json()["error"]["code"] == "dependency_cycle"

    # Completing a2 before a1 blocked.
    assert (
        client.post(f"/api/v1/actions/{a2['id']}/complete", headers=_csrf(client)).status_code
        == 409
    )
    assert (
        client.post(f"/api/v1/actions/{a1['id']}/complete", headers=_csrf(client)).status_code
        == 200
    )
    assert client.post(f"/api/v1/actions/{a2['id']}/skip", headers=_csrf(client)).status_code == 200
    assert (
        client.post(f"/api/v1/actions/{a3['id']}/complete", headers=_csrf(client)).status_code
        == 200
    )
    assert client.get(f"/api/v1/obligations/{target_id}").json()["progress_status"] == (
        "awaiting_verification"
    )

    # Evidence representations & verification history.
    ev_text = client.post(
        f"/api/v1/obligations/{target_id}/evidence",
        json={"evidence_type": "text", "note": "Paid via UPI ref 12345"},
        headers=_csrf(client),
    )
    assert ev_text.status_code == 201
    ev_file = client.post(
        f"/api/v1/obligations/{target_id}/evidence",
        json={"evidence_type": "document_file", "document_file_id": file_id},
        headers=_csrf(client),
    )
    assert ev_file.status_code == 201
    bad_ev = client.post(
        f"/api/v1/obligations/{target_id}/evidence",
        json={"evidence_type": "text", "note": "   "},
        headers=_csrf(client),
    )
    assert bad_ev.status_code == 422

    v1 = client.post(
        f"/api/v1/obligations/{target_id}/verify",
        json={"status": "needs_more_info", "evidence_id": ev_text.json()["id"], "note": "Add PDF"},
        headers=_csrf(client),
    )
    assert v1.status_code == 201
    v2 = client.post(
        f"/api/v1/obligations/{target_id}/verify",
        json={"status": "approved", "evidence_id": ev_file.json()["id"], "note": "Verified"},
        headers=_csrf(client),
    )
    assert v2.status_code == 201
    assert len(client.get(f"/api/v1/obligations/{target_id}/verifications").json()) == 2
    assert client.get(f"/api/v1/obligations/{target_id}").json()["progress_status"] == "verified"

    # Reminder rejects email channel (outside P0) and delivers in_app via worker.
    assert (
        client.post(
            f"/api/v1/obligations/{target_id}/reminders",
            json={"scheduled_at": datetime.now(UTC).isoformat(), "channel": "email"},
            headers=_csrf(client),
        ).status_code
        == 422
    )
    due_now = (datetime.now(UTC) - timedelta(seconds=5)).isoformat()
    rem = client.post(
        f"/api/v1/obligations/{target_id}/reminders",
        json={"scheduled_at": due_now, "channel": "in_app"},
        headers=_csrf(client),
    )
    assert rem.status_code == 201
    handlers = build_default_handlers(storage)
    # Process queued jobs (extract + reminder).
    for _ in range(5):
        if run_one_job(sessions, handlers, worker_id="w1") is None:
            break

    notifs = client.get("/api/v1/notifications?unread_only=true").json()
    assert notifs["total"] == 1
    nid = notifs["items"][0]["id"]
    assert (
        client.post(f"/api/v1/notifications/{nid}/read", headers=_csrf(client)).json()["read_at"]
        is not None
    )
    assert client.get("/api/v1/notifications?unread_only=true").json()["total"] == 0

    # Dashboard summary, activity feed, and search reflect real data.
    summary = client.get("/api/v1/dashboard/summary").json()
    assert summary["documents_total"] == 1
    assert summary["assets_total"] == 1
    assert summary["obligations_verified"] == 1
    activity = client.get("/api/v1/dashboard/activity").json()
    assert activity["total"] > 0
    search = client.get("/api/v1/search?q=Honda").json()
    assert any(
        item["kind"] == "asset" and item["title"] == "Honda City" for item in search["results"]
    )

    # Unlink asset document cleanly.
    unlinked = client.delete(
        f"/api/v1/assets/{asset_id}/documents/{doc_id}", headers=_csrf(client)
    ).json()
    assert unlinked["documents"] == []


def test_job_queue_lease_reclamation_and_retry_backoff(env):
    _client, sessions, _storage, _settings = env
    now = datetime.now(UTC)
    with sessions.begin() as s:
        job = enqueue_job(
            s,
            job_type="flaky",
            payload={"x": 1},
            max_attempts=2,
            dedupe_key="flaky:1",
            available_at=now - timedelta(seconds=10),
        )
        # Dedupe key returns the same job.
        dup = enqueue_job(s, job_type="flaky", payload={"x": 2}, dedupe_key="flaky:1")
        assert dup.id == job.id
        job_id = UUID(str(job.id))

    # First claim succeeds, then simulate an expired lease.
    claimed = claim_next_job(sessions, worker_id="dead-worker", lease_seconds=5, now=now)
    assert claimed is not None and claimed.attempts == 1
    later = now + timedelta(seconds=10)
    # Failing handler after reclaim moves job to permanent failure at attempt 2/2.
    outcome = run_one_job(
        sessions,
        {"flaky": lambda _s, _p, _u: (_ for _ in ()).throw(RuntimeError("boom"))},
        worker_id="live-worker",
        now=later,
    )
    assert outcome == "failed"
    with sessions() as s:
        row = s.get(BackgroundJob, job_id)
        assert row is not None and row.status == "failed" and row.attempts == 2
        assert row.last_error == "boom"


def test_due_state_derivation():
    from app.models.obligations import Obligation
    from app.services.obligations import derive_due_state

    today = date(2026, 6, 10)
    assert (
        derive_due_state(Obligation(status="cancelled", progress_status="open"), today=today)
        == "cancelled"
    )
    assert (
        derive_due_state(Obligation(status="superseded", progress_status="open"), today=today)
        == "superseded"
    )
    assert (
        derive_due_state(
            Obligation(status="active", progress_status="verified", due_date=date(2026, 6, 1)),
            today=today,
        )
        == "completed"
    )
    assert (
        derive_due_state(
            Obligation(status="active", progress_status="open", due_date=date(2026, 6, 9)),
            today=today,
        )
        == "overdue"
    )
    assert (
        derive_due_state(
            Obligation(status="active", progress_status="open", due_date=date(2026, 6, 15)),
            today=today,
        )
        == "due_soon"
    )
    assert (
        derive_due_state(
            Obligation(status="active", progress_status="open", due_date=date(2026, 7, 1)),
            today=today,
        )
        == "upcoming"
    )
