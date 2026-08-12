"""DuckDB-backed patient contact log and model-feedback log for the Prioritised
Calling List's Patient Action Drawer (see OP_Forecast_App.py).

Two tables, both snapshotting the forecast the action related to at the time it
was taken (dna_prob_forecast / dna_forecast / confidence_score) - not so this
build wires up a retraining loop, but so a later one can without needing to
re-derive what the model believed about a patient months after the fact:

- patient_contact_log: one row per contact attempt, keyed by a session_id
  generated when the drawer opens (see OP_Forecast_App.py) so a quick outcome
  click followed later by the optional full form UPDATES that row rather than
  creating a duplicate.
- model_feedback_log: "Flag as inaccurate" events - a distinct kind of event
  from a call outcome, so kept in its own table rather than shoehorned into the
  contact log's columns.

This app is one shared Streamlit instance the whole team opens (see
config.CONTACT_LOG_DB / .env.example) - DuckDB allows a single writer process
at a time, which is fine for occasional form submits from a handful of
concurrent users but would need reconsidering under heavier write concurrency.
"""

import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from config import CONTACT_LOG_DB

# Detailed screenshot-form fields, all nullable - only populated if a user opens
# "Add full details" in the drawer. Column name -> SQL type.
_DETAIL_FIELDS = {
    "identity_confirmed": "BOOLEAN",
    "appt_details_received": "BOOLEAN",
    "planning_to_attend": "BOOLEAN",
    "comms_support_required": "BOOLEAN",
    "comms_support_detail": "VARCHAR",
    "received_clear_info": "BOOLEAN",
    "foresees_difficulties": "BOOLEAN",
    "transport_support_required": "BOOLEAN",
    "barrier_financial": "BOOLEAN",
    "barrier_childcare": "BOOLEAN",
    "barrier_caregiving": "BOOLEAN",
    "barrier_work": "BOOLEAN",
    "barrier_uncertainty": "BOOLEAN",
    "barrier_other": "BOOLEAN",
    "barrier_other_detail": "VARCHAR",
    "knows_contact_if_health_changes": "BOOLEAN",
    "knows_who_to_call_if_unwell": "BOOLEAN",
    "understands_dna_discharge_policy": "BOOLEAN",
    "understands_ward_wait_policy": "BOOLEAN",
    "needs_further_support": "BOOLEAN",
    "further_support_detail": "VARCHAR",
    "clinical_readiness_pending": "BOOLEAN",
    "further_comments": "VARCHAR",
}

_CONTACT_LOG_SCHEMA = """
    CREATE TABLE IF NOT EXISTS patient_contact_log (
        session_id VARCHAR PRIMARY KEY,
        submitted_at TIMESTAMP,
        contacted_by VARCHAR,

        cds_opa_id VARCHAR,
        mrn VARCHAR,
        reporting_site VARCHAR,
        specialty VARCHAR,
        appointment_date TIMESTAMP,
        mobile_telephone VARCHAR,
        dna_prob_forecast DOUBLE,
        dna_forecast INTEGER,
        confidence_score DOUBLE,

        outcome VARCHAR,
        quick_note VARCHAR,

        {detail_columns}
    )
""".format(
    detail_columns=",\n        ".join(
        f"{col} {typ}" for col, typ in _DETAIL_FIELDS.items()
    )
)

_FEEDBACK_LOG_SCHEMA = """
    CREATE TABLE IF NOT EXISTS model_feedback_log (
        feedback_id VARCHAR PRIMARY KEY,
        submitted_at TIMESTAMP,
        flagged_by VARCHAR,

        cds_opa_id VARCHAR,
        mrn VARCHAR,
        reporting_site VARCHAR,
        reason_text VARCHAR,

        dna_prob_forecast DOUBLE,
        dna_forecast INTEGER,
        confidence_score DOUBLE
    )
"""


def get_connection(db_path: str = None):
    """One short-lived connection per call - DuckDB file connections are cheap
    to open/close and this avoids holding a write lock across Streamlit reruns."""
    return duckdb.connect(db_path or CONTACT_LOG_DB)


def init_schema(db_path: str = None):
    """Idempotent - safe to call on every app startup."""
    con = get_connection(db_path)
    try:
        con.execute(_CONTACT_LOG_SCHEMA)
        con.execute(_FEEDBACK_LOG_SCHEMA)
    finally:
        con.close()


def new_session_id() -> str:
    """Called once when the Patient Action Drawer opens for a patient; held in
    st.session_state for the life of that dialog so quick-outcome and
    full-detail submissions land on the same row."""
    return str(uuid.uuid4())


def insert_or_update_contact(
    session_id: str, record: dict, db_path: str = None
):
    """Upsert by session_id. `record` may contain any subset of the contact_log
    columns (forecast snapshot + outcome/quick_note on the fast path, plus the
    detail fields if the full form was submitted) - only the columns present in
    `record` are touched on an update, so a quick-outcome click followed later
    by the detail form doesn't clobber the outcome already recorded."""
    init_schema(db_path)
    con = get_connection(db_path)
    try:
        record = dict(record)
        record["session_id"] = session_id
        record.setdefault("submitted_at", datetime.now(timezone.utc))

        existing = con.execute(
            "SELECT 1 FROM patient_contact_log WHERE session_id = ?",
            [session_id],
        ).fetchone()

        columns = list(record.keys())
        values = [record[c] for c in columns]

        if existing:
            set_clause = ", ".join(
                f"{c} = ?" for c in columns if c != "session_id"
            )
            set_values = [record[c] for c in columns if c != "session_id"]
            con.execute(
                f"UPDATE patient_contact_log SET {set_clause} WHERE session_id = ?",
                set_values + [session_id],
            )
        else:
            placeholders = ", ".join("?" for _ in columns)
            con.execute(
                f"INSERT INTO patient_contact_log ({', '.join(columns)}) VALUES ({placeholders})",
                values,
            )
    finally:
        con.close()


def insert_feedback(record: dict, db_path: str = None):
    """One row per 'Flag as inaccurate' click - always an insert, no upsert
    semantics needed (each flag is its own event)."""
    init_schema(db_path)
    con = get_connection(db_path)
    try:
        record = dict(record)
        record.setdefault("feedback_id", str(uuid.uuid4()))
        record.setdefault("submitted_at", datetime.now(timezone.utc))
        columns = list(record.keys())
        placeholders = ", ".join("?" for _ in columns)
        con.execute(
            f"INSERT INTO model_feedback_log ({', '.join(columns)}) VALUES ({placeholders})",
            [record[c] for c in columns],
        )
    finally:
        con.close()


def load_contact_log(cds_opa_ids=None, db_path: str = None) -> pd.DataFrame:
    """Full contact log, or filtered to a set of CDS_OPA_IDs (used to join
    'last contacted' onto the calling list). One row per session_id; if a
    patient's been contacted more than once, the calling list join in
    OP_Forecast_App.py takes the most recent by submitted_at.

    Always reads the whole table and filters in pandas rather than building
    a SQL IN(...) clause with one placeholder per id - the contact log stays
    small regardless (bounded by actual call volume, not by the size of the
    forecast dataset), so this is cheap either way, and it avoids a query
    with tens/hundreds of thousands of placeholders. Confirmed to cause a
    DuckDB out-of-memory crash on every rerun once the calling list's "Show
    only 70%+ risk" toggle is switched off and cds_opa_ids covers close to
    the full ~145k-row unfiltered forecast - this was also why buttons
    looked unresponsive: every interaction reruns the script, which hit
    this same crash immediately."""
    init_schema(db_path)
    con = get_connection(db_path)
    try:
        df = con.execute("SELECT * FROM patient_contact_log").fetchdf()
    finally:
        con.close()
    if cds_opa_ids is not None:
        df = df[df["cds_opa_id"].isin(set(cds_opa_ids))]
    return df


def todays_impact_stats(site: str = None, db_path: str = None) -> dict:
    """Powers the daily impact banner: calls logged today, how many were
    Confirmed, and how many were Cancelled (read as 'slots freed for
    reallocation' - a working definition, easy to change once real usage shows
    what staff actually want celebrated)."""
    init_schema(db_path)
    con = get_connection(db_path)
    try:
        where = ["CAST(submitted_at AS DATE) = CURRENT_DATE"]
        params = []
        if site:
            where.append("reporting_site = ?")
            params.append(site)
        where_clause = " AND ".join(where)

        row = con.execute(
            f"""
            SELECT
                COUNT(*) AS calls_made,
                SUM(CASE WHEN outcome = 'Confirmed' THEN 1 ELSE 0 END) AS confirmed,
                SUM(CASE WHEN outcome = 'Cancelled' THEN 1 ELSE 0 END) AS slots_freed
            FROM patient_contact_log
            WHERE {where_clause}
            """,
            params,
        ).fetchone()
        return {
            "calls_made": int(row[0] or 0),
            "confirmed": int(row[1] or 0),
            "slots_freed": int(row[2] or 0),
        }
    finally:
        con.close()


if __name__ == "__main__":
    # Self-test against a throwaway DuckDB file - doesn't touch CONTACT_LOG_DB,
    # doesn't need the Trust SQL Server, safe to run anywhere.
    import os
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        test_db = os.path.join(tmp, "test.duckdb")
        init_schema(test_db)

        sid = new_session_id()
        insert_or_update_contact(
            sid,
            {
                "cds_opa_id": "TEST123",
                "mrn": "MRN000001",
                "reporting_site": "Whipps Cross",
                "dna_prob_forecast": 0.82,
                "dna_forecast": 1,
                "confidence_score": 0.9,
                "outcome": "Confirmed",
                "quick_note": "Self-test quick outcome",
            },
            db_path=test_db,
        )

        # Simulate the full-detail form being submitted afterwards for the same
        # session - should UPDATE, not duplicate.
        insert_or_update_contact(
            sid,
            {
                "identity_confirmed": True,
                "planning_to_attend": True,
                "further_comments": "Self-test detail form",
            },
            db_path=test_db,
        )

        log = load_contact_log(db_path=test_db)
        assert len(log) == 1, f"expected 1 row, got {len(log)}"
        assert log.iloc[0]["outcome"] == "Confirmed"
        assert log.iloc[0]["further_comments"] == "Self-test detail form"

        insert_feedback(
            {
                "cds_opa_id": "TEST123",
                "mrn": "MRN000001",
                "reporting_site": "Whipps Cross",
                "reason_text": "Self-test: patient is low risk",
                "dna_prob_forecast": 0.82,
                "dna_forecast": 1,
                "confidence_score": 0.9,
            },
            db_path=test_db,
        )

        stats = todays_impact_stats(db_path=test_db)
        assert stats["calls_made"] == 1
        assert stats["confirmed"] == 1

        print("contact_log.py self-test passed:", stats)
