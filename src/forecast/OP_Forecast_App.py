"""Fast, single-purpose Prioritised Calling List - the primary app.

Core workflow: filter to a service, see the prioritised list, record a
contact outcome at the speed of picking a dropdown value. This replaced an
earlier version of this file (kept as OP_Forecast_App_Legacy.py for
reference/rollback - not run in production) that had become too slow for
that workflow - not because Streamlit itself is too slow, but because that
version recomputed derived columns, re-read the whole DuckDB contact log,
and re-ran three analytics tabs on *every* rerun (every filter change, every
button click, every dialog open/close). See the plan this was built from
(the-responsiveness-of-the-swirling-possum) for the full diagnosis.

What's different here, structurally, vs. OP_Forecast_App_Legacy.py:
- The forecast dataset and its derived columns (Risk, Confidence, ...) are
  loaded/computed once per process (@st.cache_resource), not per rerun.
- Everything below the sidebar filters - KPI cards, the calling list,
  pagination, and per-row contact recording - lives inside a single
  @st.fragment, so submitting a contact only reruns that fragment, not the
  sidebar filters or a fresh SQL/DuckDB read.
- Recording an outcome is an inline selectbox that saves on change, not a
  modal dialog behind a Submit button.
- Per-row "Details" (the full 20-question form) and "Explain" (SHAP) are
  toggles gated by a plain `if`, not `st.expander` - an expander's body still
  executes every rerun regardless of collapsed/expanded state (it only hides
  the DOM), which would mean building the detail form and/or running SHAP
  for all 50 rows on every fragment rerun. A plain `if` genuinely skips the
  work when a toggle is off.
- `patient_shap` (SHAP explainability - xgboost/sklearn/matplotlib/seaborn/
  shap) is imported lazily, inside the Explain toggle's own code path, not
  at module load - so this app's baseline memory footprint doesn't carry
  those libraries unless someone actually clicks Explain.
- No analytics tabs, no Excel export (~36s for the full dataset via
  openpyxl in the legacy file) - not part of the core workflow. If deeper
  analysis/export is needed, run OP_Forecast_App_Legacy.py locally.
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
# Same defensive insert OP_Forecast_App_Legacy.py uses - this file's own
# directory isn't guaranteed to be on sys.path under every Streamlit invocation.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import call_scripts
import contact_log
import ui_theme
from constants import (
    BARRIER_LABELS,
    CALL_OUTCOMES,
    DNA_RISK_THRESHOLD,
    RISK_BUCKETS,
)

from config import SQL_VIEW_SCHEMA, sql_connection_string

st.set_page_config(
    page_title="Outpatient DNA Calling List - Fast", layout="wide"
)
ui_theme.inject_css()

TABLE_NAME = "vw_Combined_Future_OP_Forecast"
CALLING_LIST_PAGE_SIZE = 50


# ── Process-wide resources - created once, survive every rerun and session ─
@st.cache_resource
def get_engine():
    return create_engine(sql_connection_string())


@st.cache_resource
def ensure_schema():
    contact_log.init_schema()
    return True


@st.cache_resource(ttl=1800, show_spinner="Loading forecast data...")
def load_calling_data():
    """Whole forecast dataset, read once per 30 minutes per process, with
    every derived column computed once here (vectorized) instead of via
    row-by-row .apply() on every rerun. @st.cache_resource (not
    @st.cache_data) so Streamlit returns the same object on every call
    instead of deep-copying a ~145k-row frame each rerun - callers must
    never mutate this in place; always derive filtered copies via
    boolean indexing.
    """
    engine = get_engine()
    query = f"SELECT * FROM [{SQL_VIEW_SCHEMA}].[{TABLE_NAME}]"
    with engine.connect() as connection:
        df = pd.read_sql(query, connection)

    bounds = [b[0] for b in RISK_BUCKETS]
    labels = [b[1] for b in RISK_BUCKETS]
    df["Risk"] = pd.cut(
        df["DNA_Prob_Forecast"], bins=[-0.01] + bounds, labels=labels
    ).astype(str)
    df["Confidence"] = pd.cut(
        df["Confidence_Score"],
        bins=[-0.01, 0.5, 0.8, 0.9, 1.01],
        labels=["Low", "Medium", "High", "Very High"],
    ).astype(str)
    # Forecast DNAs counted at DNA_RISK_THRESHOLD (0.7), not the model's raw
    # 0.5-cut DNA_Forecast 0/1 output - see constants.py. High_Risk_DNA keeps
    # its own stricter prob>0.7 & confidence>0.7 definition, matching
    # OP_Forecast_App_Legacy.py.
    df["Forecast_DNA_Flagged"] = (
        df["DNA_Prob_Forecast"] >= DNA_RISK_THRESHOLD
    ).astype(int)
    df["High_Risk_DNA"] = (
        (df["DNA_Prob_Forecast"] > 0.7) & (df["Confidence_Score"] > 0.7)
    ).astype(int)
    return df


# ── Cached DuckDB reads. Busted by the write path via a session_state
# version counter (so a user's own change shows immediately); a short TTL
# is a backstop for other concurrent users' writes. `version` is a plain
# (non-underscore-prefixed) parameter deliberately - Streamlit excludes
# underscore-prefixed params from the cache key, which would defeat the
# busting mechanism entirely. ───────────────────────────────────────────────
@st.cache_data(ttl=30)
def cached_impact_stats(site, version):
    return contact_log.todays_impact_stats(site=site)


@st.cache_data(ttl=30)
def cached_contact_log(cds_opa_ids, version):
    return contact_log.load_contact_log(cds_opa_ids=list(cds_opa_ids))


def _forecast_snapshot(row):
    return {
        "cds_opa_id": row.get("CDS_OPA_ID"),
        "mrn": row.get("MRN"),
        "reporting_site": row.get("Reporting_Site"),
        "specialty": row.get("Specialty"),
        "appointment_date": row.get("Activity_Date"),
        "mobile_telephone": row.get("Mobile Telephone"),
        "dna_prob_forecast": float(row.get("DNA_Prob_Forecast", 0) or 0),
        "dna_forecast": int(row.get("DNA_Forecast", 0) or 0),
        "confidence_score": float(row.get("Confidence_Score", 0) or 0),
    }


def _radio_bool(value, true_label):
    """None (unanswered) stays None rather than silently recording False, so
    saving without reviewing every question doesn't leave misleading answers
    on record - same rationale as OP_Forecast_App_Legacy.py's _radio_bool."""
    return None if value is None else value == true_label


def _bump_contact_log_version():
    st.session_state["contact_log_version"] = (
        st.session_state.get("contact_log_version", 0) + 1
    )


def _render_details(row, cds_opa_id):
    """The optional full-detail form - only ever constructed when the
    Details toggle is on for this specific row (see the `if show_details:`
    guard at the call site), not for every row on the page."""
    mobile = row.get("Mobile Telephone")
    if mobile:
        st.markdown(f"📞 [{mobile}](tel:{mobile}) — click to dial")
    else:
        st.caption("No contact number on file.")

    st.markdown("**Suggested script**")
    for line in call_scripts.suggested_script(row.get("Risk")):
        st.caption(line)

    note_col, note_btn_col = st.columns([4, 1])
    quick_note = note_col.text_input(
        "Note (optional)",
        key=f"quick_note::{cds_opa_id}",
        label_visibility="collapsed",
        placeholder="Note (optional)",
    )
    if note_btn_col.button("Save note", key=f"save_note::{cds_opa_id}"):
        session_id = st.session_state.setdefault(
            f"contact_session::{cds_opa_id}", contact_log.new_session_id()
        )
        contact_log.insert_or_update_contact(
            session_id,
            {
                **_forecast_snapshot(row),
                "contacted_by": "",
                "quick_note": quick_note,
            },
        )
        _bump_contact_log_version()
        st.toast("Note saved.")

    with st.form(key=f"detail_form::{cds_opa_id}"):
        st.markdown("**Patient Identity and Confirmation**")
        identity_confirmed = st.radio(
            "Can I confirm your full name, date of birth, and the appointment "
            "you're scheduled for?",
            ["Confirmed", "Not confirmed"],
            index=None,
            key=f"identity::{cds_opa_id}",
        )
        appt_details_received = st.radio(
            "Have you received your details for your upcoming appointment?",
            ["Yes", "No"],
            index=None,
            key=f"appt_details::{cds_opa_id}",
        )
        planning_to_attend = st.radio(
            "Are you planning to attend your appointment?",
            ["Yes", "No"],
            index=None,
            key=f"planning::{cds_opa_id}",
        )

        st.markdown("**Communication & Accessibility**")
        comms_support_required = st.radio(
            "Do you require any communication support (e.g. interpreter, "
            "signer, braille documentation)?",
            ["Yes", "No"],
            index=None,
            key=f"comms_req::{cds_opa_id}",
        )
        comms_support_detail = st.text_input(
            "Comms support detail", key=f"comms_detail::{cds_opa_id}"
        )
        received_clear_info = st.radio(
            "Have you received clear information about your appointment and "
            "what to expect?",
            ["Yes", "No"],
            index=None,
            key=f"clear_info::{cds_opa_id}",
        )

        st.markdown("**Economic & Logistical Barriers**")
        foresees_difficulties = st.radio(
            "Do you foresee any difficulties in attending your appointment due"
            "to travel, work, or caregiving responsibilities?",
            ["Yes", "No"],
            index=None,
            key=f"difficulties::{cds_opa_id}",
        )
        transport_support_required = st.radio(
            "Have transport arrangements been made; do you require any "
            "additional support with this?",
            ["No support required", "Transport support required"],
            index=None,
            key=f"transport::{cds_opa_id}",
        )
        st.caption(
            "Do you anticipate any of the following issues preventing you "
            "from attending?"
        )
        barrier_values = {}
        barrier_cols = st.columns(3)
        for i, (field, label) in enumerate(BARRIER_LABELS.items()):
            barrier_values[field] = barrier_cols[i % 3].checkbox(
                label, key=f"{field}::{cds_opa_id}"
            )
        barrier_other_detail = st.text_input(
            "Other (please specify)", key=f"barrier_other_detail::{cds_opa_id}"
        )

        st.markdown("**Attendance Commitment**")
        knows_contact_if_health_changes = st.radio(
            "If your health changes before the appointment date, do you know "
            "how to contact us?",
            ["Yes", "No"],
            index=None,
            key=f"contact_health::{cds_opa_id}",
        )
        knows_who_to_call_if_unwell = st.radio(
            "If you feel unwell on the day of your appointment, do you know who"
            "to call?",
            ["Yes", "No"],
            index=None,
            key=f"who_call::{cds_opa_id}",
        )
        understands_dna_discharge_policy = st.radio(
            "Do you understand that failure to attend your outpatient "
            "appointment may result in you being discharged?",
            ["Yes", "No"],
            index=None,
            key=f"dna_policy::{cds_opa_id}",
        )
        understands_ward_wait_policy = st.radio(
            "Once checked in, you may not be first on the appointment list and"
            "must remain in the OP area - if you leave you may be discharged "
            "back to your GP. Do you understand this?",
            ["Yes", "No"],
            index=None,
            key=f"ward_wait::{cds_opa_id}",
        )

        st.markdown("**Support & Follow-Up**")
        needs_further_support = st.radio(
            "Is there anything else you need from us to help you attend "
            "your appointment?",
            ["Yes", "No"],
            index=None,
            key=f"further_support::{cds_opa_id}",
        )
        further_support_detail = st.text_input(
            "Further support detail",
            key=f"further_support_detail::{cds_opa_id}",
        )

        st.markdown("**Health & Clinical Readiness**")
        clinical_readiness_pending = st.radio(
            "Will you be completing health and clinical readiness questions?",
            ["Yes", "No"],
            index=None,
            key=f"clinical_readiness::{cds_opa_id}",
        )

        st.markdown("**Any Further Questions?**")
        further_comments = st.text_area(
            "Do you have any further comments or questions relating to your "
            "ability to make your appointment?",
            key=f"further_comments::{cds_opa_id}",
        )

        if st.form_submit_button("Save full details"):
            session_id = st.session_state.setdefault(
                f"contact_session::{cds_opa_id}", contact_log.new_session_id()
            )
            record = dict(_forecast_snapshot(row))
            record["contacted_by"] = ""
            record.update(
                {
                    "identity_confirmed": _radio_bool(
                        identity_confirmed, "Confirmed"
                    ),
                    "appt_details_received": _radio_bool(
                        appt_details_received, "Yes"
                    ),
                    "planning_to_attend": _radio_bool(
                        planning_to_attend, "Yes"
                    ),
                    "comms_support_required": _radio_bool(
                        comms_support_required, "Yes"
                    ),
                    "comms_support_detail": comms_support_detail,
                    "received_clear_info": _radio_bool(
                        received_clear_info, "Yes"
                    ),
                    "foresees_difficulties": _radio_bool(
                        foresees_difficulties, "Yes"
                    ),
                    "transport_support_required": _radio_bool(
                        transport_support_required,
                        "Transport support required",
                    ),
                    "barrier_other_detail": barrier_other_detail,
                    "knows_contact_if_health_changes": _radio_bool(
                        knows_contact_if_health_changes, "Yes"
                    ),
                    "knows_who_to_call_if_unwell": _radio_bool(
                        knows_who_to_call_if_unwell, "Yes"
                    ),
                    "understands_dna_discharge_policy": _radio_bool(
                        understands_dna_discharge_policy, "Yes"
                    ),
                    "understands_ward_wait_policy": _radio_bool(
                        understands_ward_wait_policy, "Yes"
                    ),
                    "needs_further_support": _radio_bool(
                        needs_further_support, "Yes"
                    ),
                    "further_support_detail": further_support_detail,
                    "clinical_readiness_pending": _radio_bool(
                        clinical_readiness_pending, "Yes"
                    ),
                    "further_comments": further_comments,
                    **barrier_values,
                }
            )
            contact_log.insert_or_update_contact(session_id, record)
            _bump_contact_log_version()
            st.toast("Full details saved.")


def _render_explain(row, cds_opa_id):
    """SHAP explanation - only ever run when the Explain toggle is on for
    this specific row. `patient_shap` (and, transitively, xgboost/sklearn/
    matplotlib/seaborn/shap via shap_utils) is imported here, not at module
    load, so this app's baseline memory footprint doesn't carry those
    libraries unless Explain is actually used. Python caches the import
    after the first hit, so this cost is paid at most once per server
    process, not once per click."""
    try:
        import patient_shap
    except Exception as exc:  # pragma: no cover - degrade gracefully
        st.caption(f"Explainability unavailable ({exc}).")
        return

    site = row.get("Reporting_Site")
    if not (site and cds_opa_id):
        st.caption("Explainability unavailable (missing site/appointment ID).")
        return

    try:
        explanation, _raw = patient_shap.explain_patient(site, cds_opa_id)
        if explanation is None:
            st.caption(
                "No SHAP explanation available for this appointment - the "
                "local forecast data files may be out of sync with what's "
                "shown here."
            )
            return
        st.markdown("**Why this patient?**")
        for line in patient_shap.top_factors(explanation, n=3):
            st.markdown(f"- {line}")
        import matplotlib.pyplot as plt

        fig = patient_shap.render_waterfall_fig(explanation)
        st.pyplot(fig, clear_figure=True)
        plt.close(fig)
    except Exception as exc:  # model/encoder artifacts missing, etc.
        st.caption(f"Explanation unavailable for this patient ({exc}).")


ensure_schema()
st.title("Outpatient DNA Calling List — Fast")

data = load_calling_data()

# ── Sidebar filters: an infrequent, deliberate action - a full rerun here
# is fine. This is what keeps contact recording fast: it lives outside the
# fragment below, so it's the only thing that triggers one. ────────────────
st.sidebar.header("Filters")
filtered_data = data

reporting_site_options = sorted(
    filtered_data["Reporting_Site"].dropna().unique()
)
selected_reporting_site = st.sidebar.selectbox(
    "Select Reporting Site", options=["All"] + list(reporting_site_options)
)
if selected_reporting_site != "All":
    filtered_data = filtered_data[
        filtered_data["Reporting_Site"] == selected_reporting_site
    ]

specialty_options = sorted(filtered_data["Specialty"].dropna().unique())
selected_specialty = st.sidebar.selectbox(
    "Select Specialty", options=["All"] + list(specialty_options)
)
if selected_specialty != "All":
    filtered_data = filtered_data[
        filtered_data["Specialty"] == selected_specialty
    ]

clinic_options = sorted(
    filtered_data["Appointment Location Text"].dropna().unique()
)
selected_clinic = st.sidebar.selectbox(
    "Select Clinic", options=["All"] + list(clinic_options)
)
if selected_clinic != "All":
    filtered_data = filtered_data[
        filtered_data["Appointment Location Text"] == selected_clinic
    ]

resource_options = sorted(filtered_data["Resource"].dropna().unique())
selected_resource = st.sidebar.selectbox(
    "Select Resource", options=["All"] + list(resource_options)
)
if selected_resource != "All":
    filtered_data = filtered_data[
        filtered_data["Resource"] == selected_resource
    ]

appointment_type_options = sorted(
    filtered_data["Appointment Type"].dropna().unique()
)
selected_appointment_type = st.sidebar.selectbox(
    "Select Appointment Type", options=["All"] + list(appointment_type_options)
)
if selected_appointment_type != "All":
    filtered_data = filtered_data[
        filtered_data["Appointment Type"] == selected_appointment_type
    ]

risk_options = ["Low", "Medium", "High", "Very High"]
available_risks = [
    r for r in risk_options if r in filtered_data["Risk"].unique()
]
selected_dna_risk = st.sidebar.selectbox(
    "Select DNA Risk", options=["All"] + available_risks
)
if selected_dna_risk != "All":
    filtered_data = filtered_data[filtered_data["Risk"] == selected_dna_risk]

confidence_options = ["Low", "Medium", "High", "Very High"]
available_confidences = [
    c for c in confidence_options if c in filtered_data["Confidence"].unique()
]
selected_confidence = st.sidebar.selectbox(
    "Select Confidence Level", options=["All"] + available_confidences
)
if selected_confidence != "All":
    filtered_data = filtered_data[
        filtered_data["Confidence"] == selected_confidence
    ]

min_date = pd.to_datetime(filtered_data["Activity_Date"]).min()
max_date = pd.to_datetime(filtered_data["Activity_Date"]).max()
selected_date = st.sidebar.date_input(
    "Select Date",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)
if selected_date and len(selected_date) == 2:
    start_date, end_date = selected_date
    filtered_data = filtered_data[
        (
            pd.to_datetime(filtered_data["Activity_Date"])
            >= pd.to_datetime(start_date)
        )
        & (
            pd.to_datetime(filtered_data["Activity_Date"])
            <= pd.to_datetime(end_date)
        )
    ]


# ── Everything below is one fragment: submitting a contact, toggling
# Details/Explain, or paginating only reruns this function - the sidebar
# filters and the SQL/DuckDB dataset load above are untouched. ─────────────
@st.fragment
def render_calling_list(filtered_data, selected_reporting_site):
    version = st.session_state.get("contact_log_version", 0)

    impact_stats = cached_impact_stats(
        site=None
        if selected_reporting_site == "All"
        else selected_reporting_site,
        version=version,
    )
    ui_theme.impact_banner(impact_stats)

    total_bookings = len(filtered_data)
    forecast_dnas = int(filtered_data["Forecast_DNA_Flagged"].sum())
    high_risk_dnas = int(filtered_data["High_Risk_DNA"].sum())
    overall_predicted_dna_pct = (
        round(forecast_dnas / total_bookings * 100, 1)
        if total_bookings
        else 0.0
    )

    kpi_cols = st.columns(4)
    ui_theme.kpi_card(
        kpi_cols[0], "📅", "Total Bookings", f"{total_bookings:,}"
    )
    ui_theme.kpi_card(
        kpi_cols[1],
        "🚫",
        "All Forecast DNAs",
        f"{forecast_dnas:,}",
        accent=ui_theme.NHS_ORANGE,
        help=f"DNA_Prob_Forecast ≥ {DNA_RISK_THRESHOLD:.0%}",
    )
    ui_theme.kpi_card(
        kpi_cols[2],
        "🔴",
        "High-Risk DNAs",
        f"{high_risk_dnas:,}",
        accent=ui_theme.NHS_RED,
        help="Probability > 70% and confidence > 70%",
    )
    ui_theme.kpi_card(
        kpi_cols[3],
        "📊",
        "Overall Predicted DNA %",
        f"{overall_predicted_dna_pct}%",
        accent=ui_theme.NHS_BLUE,
    )

    st.subheader("Prioritised Calling List")
    show_flagged_only = st.toggle(
        f"Show only {DNA_RISK_THRESHOLD:.0%}+ risk", value=True
    )
    calling_list = filtered_data
    if show_flagged_only:
        calling_list = calling_list[calling_list["Forecast_DNA_Flagged"] == 1]
    calling_list = calling_list.sort_values(
        "DNA_Prob_Forecast", ascending=False
    ).reset_index(drop=True)

    if not calling_list.empty:
        cds_ids = tuple(calling_list["CDS_OPA_ID"].dropna().unique().tolist())
        last_contact = cached_contact_log(cds_ids, version=version)
        if not last_contact.empty:
            last_contact = (
                last_contact.sort_values("submitted_at")
                .groupby("cds_opa_id", as_index=False)
                .last()[["cds_opa_id", "outcome", "submitted_at"]]
                .rename(
                    columns={
                        "outcome": "Last Contact Outcome",
                        "submitted_at": "Last Contact At",
                    }
                )
            )
            calling_list = calling_list.merge(
                last_contact,
                left_on="CDS_OPA_ID",
                right_on="cds_opa_id",
                how="left",
            )
        else:
            calling_list["Last Contact Outcome"] = None
        calling_list["Last Contact Outcome"] = calling_list[
            "Last Contact Outcome"
        ].fillna("Not yet contacted")

    if calling_list.empty:
        st.info("No appointments match the current filters.")
        return

    export_cols = {
        "CDS_OPA_ID": "CDS_ID",
        "Activity_Date": "Appointment Date",
        "MRN": "MRN",
        "Fin Number": "Fin Number",
        "Specialty": "Specialty",
        "Appointment Location Text": "Clinic",
        "Resource": "Resource",
        "Mobile Telephone": "Contact Number",
        "DNA_Prob_Forecast": "Risk Score",
        "Risk": "Risk Tier",
        "Last Contact Outcome": "Last Contact",
    }
    csv_bytes = (
        calling_list[list(export_cols)]
        .rename(columns=export_cols)
        .to_csv(index=False)
        .encode("utf-8")
    )
    st.download_button(
        "⬇️ Download this calling list (CSV)",
        data=csv_bytes,
        file_name="prioritised_calling_list.csv",
        mime="text/csv",
        help="Exports every row matching the current filters/toggle, not just this page.",
    )

    total_rows = len(calling_list)
    total_pages = max(1, -(-total_rows // CALLING_LIST_PAGE_SIZE))  # ceil
    page = min(st.session_state.get("calling_list_page", 0), total_pages - 1)
    st.session_state["calling_list_page"] = page

    nav_cols = st.columns([1, 3, 1])
    if nav_cols[0].button(
        "⬅ Prev", disabled=(page <= 0), key="calling_list_prev"
    ):
        st.session_state["calling_list_page"] = max(0, page - 1)
        st.rerun()
    nav_cols[1].caption(
        f"Page {page + 1} of {total_pages} · {total_rows:,} patients"
    )
    if nav_cols[2].button(
        "Next ➡", disabled=(page >= total_pages - 1), key="calling_list_next"
    ):
        st.session_state["calling_list_page"] = min(total_pages - 1, page + 1)
        st.rerun()

    page_rows = calling_list.iloc[
        page * CALLING_LIST_PAGE_SIZE : (page + 1) * CALLING_LIST_PAGE_SIZE
    ]

    for _, row in page_rows.iterrows():
        cds_opa_id = row["CDS_OPA_ID"]
        _, _, badge_html = ui_theme.risk_badge_html(row["DNA_Prob_Forecast"])
        with st.container(border=True):
            info_col, risk_col, outcome_col, toggle_col = st.columns(
                [5, 2, 3, 3]
            )
            with info_col:
                appt_date = pd.to_datetime(row["Activity_Date"])
                st.markdown(
                    f"**MRN {row['MRN']}** · {row['Specialty']} · "
                    f"{row['Appointment Location Text']} · "
                    f"{appt_date.strftime('%d %b %Y') if pd.notna(appt_date) else '—'}"
                )
                st.caption(
                    f"CDS_ID {cds_opa_id} · Fin {row['Fin Number']} · "
                    f"{row['Resource']} · Last contact: "
                    f"{row['Last Contact Outcome']}"
                )
            with risk_col:
                st.markdown(badge_html, unsafe_allow_html=True)
            with outcome_col:
                saved_key = f"saved_outcome::{cds_opa_id}"
                outcome_choices = ["—"] + CALL_OUTCOMES
                current = st.session_state.get(saved_key, "—")
                choice = st.selectbox(
                    "Outcome",
                    outcome_choices,
                    index=outcome_choices.index(current)
                    if current in outcome_choices
                    else 0,
                    key=f"outcome::{cds_opa_id}",
                    label_visibility="collapsed",
                )
                # Saves on change, not behind a Submit button - this is the
                # "speed of picking a dropdown value" the app is built
                # around. Guarded against re-saving on incidental reruns
                # (e.g. paginating) by only writing when the value actually
                # differs from what was last saved for this patient.
                if choice != "—" and st.session_state.get(saved_key) != choice:
                    session_id = st.session_state.setdefault(
                        f"contact_session::{cds_opa_id}",
                        contact_log.new_session_id(),
                    )
                    record = dict(_forecast_snapshot(row))
                    record["contacted_by"] = ""
                    record["outcome"] = choice
                    contact_log.insert_or_update_contact(session_id, record)
                    st.session_state[saved_key] = choice
                    _bump_contact_log_version()
                    st.toast(f"Logged: {choice}")
            with toggle_col:
                show_details = st.toggle(
                    "Details", key=f"show_details::{cds_opa_id}"
                )
                show_explain = st.toggle(
                    "Explain", key=f"show_explain::{cds_opa_id}"
                )

            if show_details:
                _render_details(row, cds_opa_id)

            if show_explain:
                _render_explain(row, cds_opa_id)


render_calling_list(filtered_data, selected_reporting_site)
