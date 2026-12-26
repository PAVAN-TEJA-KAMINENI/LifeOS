"""Add occurrence identity and evidence representation constraints.

Revision ID: 0003_m1_domain_constraints
Revises: 0002_extraction_provenance
"""

import sqlalchemy as sa

from alembic import op

revision = "0003_m1_domain_constraints"
down_revision = "0002_extraction_provenance"
branch_labels = None
depends_on = None

EVIDENCE_REPRESENTATION = """
(evidence_type = 'document_file' AND document_file_id IS NOT NULL AND storage_key IS NULL)
OR (evidence_type = 'uploaded' AND document_file_id IS NULL AND storage_key IS NOT NULL
    AND length(btrim(storage_key)) > 0)
OR (evidence_type = 'text' AND document_file_id IS NULL AND storage_key IS NULL
    AND note IS NOT NULL AND length(btrim(note)) > 0)
"""


def upgrade() -> None:
    op.add_column("obligations", sa.Column("occurrence_date", sa.Date(), nullable=True))
    # No inferred backfill. Existing scheduled rows must be reconciled beforehand.
    op.create_check_constraint(
        op.f("ck_obligations_occurrence_schedule_pair"),
        "obligations",
        "(schedule_id IS NULL) = (occurrence_date IS NULL)",
    )
    op.create_index(
        "uq_obligations_current_occurrence",
        "obligations",
        ["schedule_id", "occurrence_date"],
        unique=True,
        postgresql_where=sa.text(
            "schedule_id IS NOT NULL AND occurrence_date IS NOT NULL AND status <> 'superseded'"
        ),
    )
    op.drop_constraint(op.f("ck_evidence_content"), "evidence", type_="check")
    op.create_check_constraint(
        op.f("ck_evidence_representation"), "evidence", EVIDENCE_REPRESENTATION
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_evidence_representation"), "evidence", type_="check")
    op.create_check_constraint(
        op.f("ck_evidence_content"),
        "evidence",
        "document_file_id IS NOT NULL OR storage_key IS NOT NULL OR note IS NOT NULL",
    )
    op.drop_index("uq_obligations_current_occurrence", table_name="obligations")
    op.drop_constraint(
        op.f("ck_obligations_occurrence_schedule_pair"), "obligations", type_="check"
    )
    op.drop_column("obligations", "occurrence_date")
