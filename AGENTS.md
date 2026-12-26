# LifeOS engineering instructions

## Scope and references

Read the relevant documents in docs/ before making changes. The finalized architecture specification described in docs/reference/README.md is the primary product reference.

Respect the modular monolith and module ownership described in docs/ARCHITECTURE.md. Keep decisions and changes consistent with the approved milestone. Propose changes to product scope, architecture, or schema semantics for approval before adopting them.

## Working agreement

1. Inspect the repository and existing changes before editing.
2. Define a bounded task and its acceptance criteria.
3. Implement only the approved task.
4. Add relevant tests and update documentation and migrations alongside the change when applicable.
5. Run applicable checks and inspect the resulting changes.
6. Report changed files, decisions, check results, limitations, and the next smallest task.

Do not commit or push without the owner's approval. Do not change remotes without approval. Do not introduce paid services or external integrations without approval. Avoid destructive commands and production operations.

## Milestone boundaries

Use docs/ROADMAP.md for the sequence. M0 establishes development tooling and a minimal application shell. Product features belong to later milestones. Keep unresolved decisions visible in docs/DECISIONS.md.
