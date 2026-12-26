"""Add optional source file provenance for extraction runs.

Revision ID: 0002_extraction_provenance
Revises: 0001_domain_baseline
"""

import sqlalchemy as sa

from alembic import op

revision = "0002_extraction_provenance"
down_revision = "0001_domain_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_document_files_document_id_id", "document_files", ["document_id", "id"]
    )
    op.add_column("extraction_runs", sa.Column("source_document_file_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_extraction_runs_source_document_file",
        "extraction_runs",
        "document_files",
        ["document_id", "source_document_file_id"],
        ["document_id", "id"],
    )
    op.create_index(
        "ix_extraction_runs_source_document_file_id", "extraction_runs", ["source_document_file_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_extraction_runs_source_document_file_id", table_name="extraction_runs")
    op.drop_constraint(
        "fk_extraction_runs_source_document_file", "extraction_runs", type_="foreignkey"
    )
    op.drop_column("extraction_runs", "source_document_file_id")
    op.drop_constraint("uq_document_files_document_id_id", "document_files", type_="unique")
