"""Read-only historical compatibility diagnostic for the LifeOS development DB."""

import argparse
import json
import re
import sys
from pathlib import Path

VALID_EVIDENCE = """
(
    (e.evidence_type = 'document_file'
     AND e.document_file_id IS NOT NULL
     AND e.storage_key IS NULL)
    OR
    (e.evidence_type = 'uploaded'
     AND e.document_file_id IS NULL
     AND e.storage_key IS NOT NULL
     AND length(btrim(e.storage_key)) > 0)
    OR
    (e.evidence_type = 'text'
     AND e.document_file_id IS NULL
     AND e.storage_key IS NULL
     AND e.note IS NOT NULL
     AND length(btrim(e.note)) > 0)
)
"""

INVALID_TARGET = """
(
    (e.action_id IS NULL) = (e.obligation_id IS NULL)
    OR (e.action_id IS NOT NULL AND a.id IS NULL)
    OR (e.obligation_id IS NOT NULL AND o.id IS NULL)
)
"""

CHAIN_CTE = """
WITH RECURSIVE walk AS (
    SELECT id AS origin, id AS node_id,
           supersedes_obligation_id AS parent_id,
           ARRAY[id] AS path, false AS cycle
    FROM public.obligations
    WHERE supersedes_obligation_id IS NOT NULL
    UNION ALL
    SELECT w.origin, o.id, o.supersedes_obligation_id,
           w.path || o.id, o.id = ANY(w.path)
    FROM walk w
    JOIN public.obligations o ON o.id = w.parent_id
    WHERE NOT w.cycle
)
"""

TARGET_JOIN = """
FROM public.evidence e
LEFT JOIN public.actions a ON a.id = e.action_id
LEFT JOIN public.obligations o ON o.id = e.obligation_id
"""


def load_engine():
    """Delegate connection configuration to the backend."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
    from app.core.config import get_settings
    from app.core.database import create_database_engine

    return create_database_engine(get_settings())


def rows(conn, sql):
    return [dict(row) for row in conn.exec_driver_sql(sql).mappings()]


def diagnose(conn, details=False):
    report = {}

    # Must be the first statement in a new transaction.
    conn.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
    target = conn.exec_driver_sql("SELECT current_database() AS database_name").mappings().one()
    if target["database_name"] != "lifeos":
        raise ValueError("Unexpected database")

    report["migration"] = rows(conn, """
        SELECT CASE
            WHEN version_num IN (
                '0001_domain_baseline', '0002_extraction_provenance'
            ) THEN version_num
            ELSE 'unrecognized_revision'
        END AS revision
        FROM public.alembic_version
    """)

    report["recurrence"] = rows(conn, """
        SELECT
            count(*) FILTER (WHERE schedule_id IS NOT NULL) AS scheduled_total,
            count(*) FILTER (WHERE schedule_id IS NOT NULL)
                AS requiring_identity_reconciliation,
            count(*) FILTER (
                WHERE schedule_id IS NOT NULL AND due_date IS NULL
            ) AS scheduled_without_due_date,
            count(*) FILTER (
                WHERE status = 'cancelled' AND schedule_id IS NOT NULL
            ) AS scheduled_cancelled,
            count(*) FILTER (
                WHERE status = 'superseded' AND schedule_id IS NOT NULL
            ) AS scheduled_superseded
        FROM public.obligations
    """)

    report["obligations_per_schedule"] = rows(conn, """
        SELECT s.id AS schedule_id, count(o.id) AS obligation_count
        FROM public.obligation_schedules s
        LEFT JOIN public.obligations o ON o.schedule_id = s.id
        GROUP BY s.id
        ORDER BY s.id
    """)

    # Equal due dates are candidate signals, not occurrence identities.
    report["potential_duplicates"] = rows(conn, """
        SELECT schedule_id, count(*) AS record_count,
               array_agg(id ORDER BY id) AS obligation_ids
        FROM public.obligations
        WHERE schedule_id IS NOT NULL AND due_date IS NOT NULL
          AND status <> 'superseded'
        GROUP BY schedule_id, due_date
        HAVING count(*) > 1
        ORDER BY schedule_id
    """)

    report["supersession_summary"] = rows(conn, CHAIN_CTE + """
        SELECT count(DISTINCT origin) AS starting_records,
               count(*) FILTER (WHERE cycle) AS cycle_steps,
               coalesce(max(cardinality(path) - 1), 0)
                   AS maximum_traversal_depth
        FROM walk
    """)

    report["branching_histories"] = rows(conn, """
        SELECT supersedes_obligation_id AS predecessor_id,
               count(*) AS successor_count,
               array_agg(id ORDER BY id) AS successor_ids
        FROM public.obligations
        WHERE supersedes_obligation_id IS NOT NULL
        GROUP BY supersedes_obligation_id
        HAVING count(*) > 1
        ORDER BY supersedes_obligation_id
    """)

    report["supersession_schedule_mismatches"] = rows(conn, """
        SELECT count(*) AS record_count
        FROM public.obligations child
        JOIN public.obligations parent
          ON parent.id = child.supersedes_obligation_id
        WHERE child.schedule_id IS DISTINCT FROM parent.schedule_id
    """)

    if details:
        report["scheduled_ids_requiring_reconciliation"] = rows(conn, """
            SELECT id FROM public.obligations
            WHERE schedule_id IS NOT NULL ORDER BY id
        """)
        report["supersession_chains"] = rows(conn, CHAIN_CTE + """
            SELECT origin, path, cycle
            FROM walk
            WHERE cycle OR parent_id IS NULL OR NOT EXISTS (
                SELECT 1 FROM public.obligations o WHERE o.id = walk.parent_id
            )
            ORDER BY origin
        """)
        report["cancelled_and_superseded_ids"] = rows(conn, """
            SELECT id, status FROM public.obligations
            WHERE schedule_id IS NOT NULL
              AND status IN ('cancelled', 'superseded')
            ORDER BY id
        """)

    # Never output unrecognized free-text type values.
    report["evidence_types"] = rows(conn, """
        SELECT CASE
            WHEN evidence_type IN ('document_file','uploaded','text')
            THEN evidence_type ELSE 'unrecognized'
        END AS type_group, count(*) AS record_count
        FROM public.evidence
        GROUP BY 1 ORDER BY 1
    """)

    report["evidence_summary"] = rows(conn, f"""
        SELECT count(*) AS total,
            count(*) FILTER (WHERE document_file_id IS NOT NULL)
                AS document_reference_present,
            count(*) FILTER (WHERE document_file_id IS NULL)
                AS document_reference_absent,
            count(*) FILTER (WHERE storage_key IS NOT NULL) AS storage_key_present,
            count(*) FILTER (WHERE storage_key IS NULL) AS storage_key_absent,
            count(*) FILTER (WHERE note IS NULL) AS note_null,
            count(*) FILTER (WHERE note IS NOT NULL AND btrim(note) = '')
                AS note_blank,
            count(*) FILTER (WHERE document_file_id IS NOT NULL
                              AND storage_key IS NOT NULL) AS mixed_file_references,
            count(*) FILTER (WHERE NOT coalesce({VALID_EVIDENCE}, false))
                AS incompatible_representations,
            count(*) FILTER (WHERE {INVALID_TARGET}) AS invalid_targets
        {TARGET_JOIN}
    """)

    report["evidence_presence_combinations"] = rows(conn, """
        SELECT document_file_id IS NOT NULL AS has_document_reference,
               storage_key IS NOT NULL AS has_storage_key,
               CASE WHEN note IS NULL THEN 'null'
                    WHEN btrim(note) = '' THEN 'blank'
                    ELSE 'nonblank' END AS note_category,
               count(*) AS record_count
        FROM public.evidence
        GROUP BY 1, 2, 3 ORDER BY 1, 2, 3
    """)

    if details:
        report["evidence_ids_requiring_review"] = rows(conn, f"""
            SELECT e.id {TARGET_JOIN}
            WHERE NOT coalesce({VALID_EVIDENCE}, false) OR {INVALID_TARGET}
            ORDER BY e.id
        """)

    for table in ("reminders", "background_jobs"):
        # Only fixed, trusted table names are interpolated.
        report[f"{table}_dedupe"] = rows(conn, f"""
            WITH duplicates AS (
                SELECT count(*) AS n FROM public.{table}
                WHERE dedupe_key IS NOT NULL
                GROUP BY dedupe_key HAVING count(*) > 1
            )
            SELECT count(*) AS total,
                count(*) FILTER (WHERE dedupe_key IS NULL) AS null_keys,
                count(*) FILTER (
                    WHERE dedupe_key IS NOT NULL AND btrim(dedupe_key) = ''
                ) AS blank_keys,
                (SELECT count(*) FROM duplicates) AS duplicate_key_groups,
                coalesce((SELECT sum(n - 1) FROM duplicates), 0)
                    AS duplicate_extra_records
            FROM public.{table}
        """)

    return report


def failure_summary(stage, exc):
    """Report exception categories without rendering exception messages."""
    original = getattr(exc, "orig", None)
    state = getattr(original, "sqlstate", None) or getattr(exc, "sqlstate", None)
    if not isinstance(state, str) or not re.fullmatch(r"[A-Z0-9]{5}", state):
        state = None
    return {
        "stage": stage,
        "exception": type(exc).__name__,
        "driver_exception": type(original).__name__ if original is not None else None,
        "sqlstate": state,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()

    stage = "configuration"
    try:
        engine = load_engine()
        try:
            if engine.url.database != "lifeos":
                raise ValueError("Unexpected database")
            stage = "connection"
            with engine.connect() as conn:
                transaction = conn.begin()
                try:
                    stage = "diagnostic"
                    report = diagnose(conn, details=args.details)
                    stage = "rollback"
                finally:
                    transaction.rollback()
        finally:
            engine.dispose()

        print(json.dumps(report, indent=2, default=str))
    except Exception as exc:
        print(json.dumps(failure_summary(stage, exc)), file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
