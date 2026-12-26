# Product requirements

## Purpose

LifeOS turns scattered personal information into connected records, responsibilities, guided actions, and a history of completion. The primary workflow starts with a document or manual input, continues through review and an obligation, and ends with actions, reminders, evidence, and verification.

## Product pillars

- Connected information links documents, assets, obligations, actions, and evidence.
- Discovery produces suggestions that require user review before activation.
- Action management supports ordered tasks, dependencies, and progress.
- Completion verification retains evidence and decision history.

Initial domains include bills, insurance, vehicle records, warranties, subscriptions, deposits, identity expiry, rental renewals, and education deadlines.

## Release priorities

| Tier | Scope |
| --- | --- |
| P0 | Accounts, private document handling and versioning, extraction and review, manual and suggested obligations, assets, actions, manual recurring schedules, reminders, in-app notifications, evidence, verification, dashboard, and audit history. |
| P1 | Automatic recurrence discovery, duplicate detection, suggested links, reconciliation, trends, version comparison, advanced search, templates, optional email, and improved extraction. |
| P2 | Natural-language queries, deeper cross-document reasoning, predictive assistance, and personalized workflows. |

P0 excludes inbox or SMS ingestion, external account discovery, automatic payments, shared household accounts, third-party integrations, and autonomous external actions.

## Product rules

Consequential suggestions require user approval. Preserve provenance and history when records are corrected, rejected, cancelled, or superseded. Use deterministic extraction and rules first. Treat automatic recurrence discovery as P1 and manually configured recurrence as P0.

The baseline calls for user ownership and private records. Their implementation and verification are outside M0.1.
