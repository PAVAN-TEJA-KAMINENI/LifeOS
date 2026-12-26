# LifeOS Security Architecture

**Status:** Adopted architecture baseline  
**Scope:** P0 foundation and subsequent implementation  
**Reference:** LifeOS Complete System Architecture and Database Design, Version 1.0

## 1. Security Principles

LifeOS must follow these principles:

- Privacy and security by design.
- Least-privilege access.
- Explicit user consent.
- User-level data isolation.
- Secure handling of authentication credentials and documents.
- Human review of uncertain document extraction.
- Auditability of important operations.

Security controls must be implemented and tested as part of the relevant development milestones.

## 2. Authentication and Password Security

Adopted decisions:

- Passwords must never be stored in plaintext.
- Use Argon2id for password hashing.
- Authentication sessions must be managed by the backend.
- Session tokens must be stored as hashes in the database.
- Authentication cookies must use HttpOnly, Secure in production, and appropriate SameSite settings.
- CSRF protection must be implemented for cookie-authenticated state-changing requests.
- Authentication credentials and session tokens must never be stored in browser localStorage.

## 3. Google Authentication

LifeOS will support Continue with Google using OpenID Connect.

Adopted decisions:

- Use the authorization-code flow managed by the backend.
- Request only `openid`, `email`, and `profile` scopes.
- Do not request Gmail, Google Drive, or Calendar permissions.
- Validate token signature, issuer, audience, expiry, nonce and OAuth state.
- Use Google's stable `sub` claim as the provider identity.
- Require verified email when creating an account.
- Do not silently link an existing password account solely because its email matches.
- Do not store Google access or refresh tokens because LifeOS does not require ongoing Google API access.

## 4. Authorization and Data Isolation

Adopted decisions:

- Every user-owned resource must be associated with its owner.
- Backend authorization must verify ownership on every protected resource operation.
- Never trust user IDs supplied by the frontend as proof of ownership.
- Database relationships must preserve cross-user integrity.
- Users must not be able to access another user's documents, assets, obligations, actions, evidence or notifications.
- Use a least-privilege database application account.

Authorization must be tested independently of frontend visibility.

## 5. Document and File Security

Adopted decisions:

- Uploaded documents must be stored privately.
- Public file URLs must not be exposed.
- Validate file size, MIME type and file signatures.
- Never execute uploaded content.
- Process documents in isolated temporary directories.
- Apply resource limits to PDF parsing and OCR.
- Treat document contents as untrusted input.
- Text extracted from documents must never be treated as instructions to the application or an AI agent.
- Important obligations derived from uncertain extraction require user review and approval.

Future production improvements, such as malware scanning and stronger file isolation, must be evaluated before public deployment.

## 6. Encryption and Secrets Management

Adopted decisions:

- Use HTTPS in production.
- Protect sensitive application data and document storage.
- Store local development secrets in environment variables or ignored local configuration files.
- Never commit passwords, API keys, OAuth client secrets or session secrets to Git.
- Use an appropriate managed secrets solution in production.
- Encrypt backups.

Exact encryption algorithms, key rotation policies and production key-management procedures require approval during deployment design.

## 7. Audit Logging

Important security-sensitive operations should be auditable.

Examples:

- Authentication and session events.
- Document creation and deletion.
- Changes to important obligations.
- Verification and completion decisions.
- Account security changes.

Audit records must not unnecessarily expose passwords, tokens, document contents or other sensitive information.

The audit log should be append-only at the application level.

## 8. Backup and Recovery

Adopted decisions:

- Backups must be protected from unauthorized access.
- Backups containing sensitive information must be encrypted.
- Database and document recovery procedures must be documented.
- Restore procedures must be tested rather than assuming backups are usable.

Backup frequency, retention and recovery objectives require approval before production deployment.

## 9. Security Testing

Security-related tests must include:

- Authentication and session handling.
- Unauthorized access attempts.
- Cross-user resource isolation.
- CSRF protection.
- Google OAuth validation.
- Upload validation and invalid file handling.
- Sensitive information leakage.
- Audit logging behavior.
- Backup restoration.

Security tests must be part of the relevant milestone's acceptance criteria.

## 10. Implementation Boundaries

This document establishes the adopted security architecture. It does not claim that security has already been implemented or independently certified.

Security implementation must happen incrementally:

- M0: Establish project conventions and documentation. No authentication or database security implementation.
- M1: Implement authentication, sessions, Google OIDC and authorization foundations.
- M2 onward: Implement document and resource security alongside their respective features.
- Before production: Complete deployment security review, backup validation and operational security checks.

Any change to an adopted security decision must be documented in `DECISIONS.md` and approved before implementation.

## 11. Outstanding Decisions

The following require further approval:

- Production encryption-at-rest implementation and key management.
- Backup frequency and retention policy.
- Recovery time and recovery point objectives.
- Malware scanning provider and production file isolation.
- Security monitoring and incident response procedures.
- Account recovery and credential reset workflow.

These unresolved items must not be silently treated as finalized decisions.