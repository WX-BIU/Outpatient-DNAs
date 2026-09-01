# ARCHIVED - not run in production. Kept for reference/rollback only.
#
# Superseded by OP_Forecast_App.py (2026-09), which rebuilds the same
# Prioritised Calling List workflow for responsiveness - the modal
# Contact/Explain dialogs below re-executed derived-column computation, a
# full DuckDB contact-log read, and three analytics tabs on every single
# rerun, which made recording a contact outcome too slow in daily use. See
# the-responsiveness-of-the-swirling-possum plan for the full diagnosis.
#
# This file still has functionality the fast rewrite intentionally dropped
# (the analytics tabs - Headlines/Weekly Summary/Raw Data - and Excel
# export) and can still be run directly (`streamlit run
# src/forecast/OP_Forecast_App_Legacy.py`) for that deeper analysis work,
# against the same live SQL Server view and DuckDB contact log.
import io
import sys
from pathlib import Path

import matplotlib
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from matplotlib.colors import to_hex
from sqlalchemy import create_engine

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
# This file's own directory isn't guaranteed to be on sys.path under every
# Streamlit script-runner invocation (confirmed via streamlit.testing.v1.AppTest,
# which doesn't add it) - explicit insert, same defensive pattern shap_utils.py
# and patient_shap.py already use, needed here now this file imports siblings
# (ui_theme, contact_log, call_scripts, constants) rather than only `config`.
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

try:
    import patient_shap

    _SHAP_AVAILABLE = True
except (
    Exception
) as _shap_import_error:  # pragma: no cover - degrade gracefully
    _SHAP_AVAILABLE = False
    _SHAP_IMPORT_ERROR = _shap_import_error

st.set_page_config(page_title="Outpatient DNA Calling List", layout="wide")

ui_theme.inject_css()
contact_log.init_schema()

# Database connection details
table_name = "vw_Combined_Future_OP_Forecast"
engine = create_engine(sql_connection_string())


@st.cache_data
def load_data():
    query = f"SELECT * FROM [{SQL_VIEW_SCHEMA}].[{table_name}]"
    with engine.connect() as connection:
        data = pd.read_sql(query, connection)
    return data


def DNA_Risk(prob):
    for upper, label, _colour in RISK_BUCKETS:
        if prob < upper:
            return label
    return "Very High"


def Confidence_Score_Txt(confidence):
    if confidence < 0.5:
        return "Low"
    elif confidence < 0.8:
        return "Medium"
    elif confidence < 0.9:
        return "High"
    else:
        return "Very High"


# Streamlit re-executes every `with tab:` block on every rerun (tabs only
# hide/show already-rendered content, they don't defer execution) - building
# an Excel export eagerly on the "Raw Data" tab was costing 30s+ on every
# single interaction anywhere in the app (confirmed: ~36s for openpyxl over
# 145k rows with far fewer columns than the real dataset). @st.cache_data
# means repeat calls with the same filtered data are instant, but the first
# call is still genuinely slow - callers must also gate this behind an
# explicit button so it isn't triggered by every unrelated rerun.
@st.cache_data(
    show_spinner="Building Excel export (large exports can take a while)..."
)
def _build_excel_bytes(df):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Forecast Data")
    return buffer.getvalue()


@st.cache_data(show_spinner="Building CSV export...")
def _build_csv_bytes(df):
    return df.to_csv(index=False).encode("utf-8")


# Streamlit app
st.title("Outpatient DNA Calling List")

data = load_data()

data["Risk"] = data["DNA_Prob_Forecast"].apply(DNA_Risk)
data["Confidence"] = data["Confidence_Score"].apply(Confidence_Score_Txt)

# Forecast DNAs are counted at DNA_RISK_THRESHOLD (0.7), not the model's raw
# 0.5-cut DNA_Forecast 0/1 output - see constants.py. High_Risk_DNA keeps its
# existing, stricter prob>0.7 & confidence>0.7 definition for its own card.
data["Forecast_DNA_Flagged"] = (
    data["DNA_Prob_Forecast"] >= DNA_RISK_THRESHOLD
).astype(int)
condition = (data["DNA_Prob_Forecast"] > 0.7) & (
    data["Confidence_Score"] > 0.7
)
data["High_Risk_DNA"] = condition.astype(int)
data["Probabilty"] = data["DNA_Prob_Forecast"] * 100

# ── Sidebar filters (mechanism unchanged - cascading selectbox, "All" sentinel
# skips filtering, later filters computed from the already-filtered data) ──
st.sidebar.header("Filters")
filtered_data = data.copy()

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

# Relabelled "Clinic" for the new brief - same underlying column
# (Appointment Location Text) as before, cosmetic only.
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

# New: Resource filter, sourced from the "Resource" column already present in
# the forecast output. Checked against live data: this is a bookable
# resource/room slot, not a clean one-row-per-consultant field - e.g. the same
# clinician appears as several distinct entries ("...Collinson, Mr Jason -
# PHYS REMOTE 1" vs "...PHYS REMOTE 2"), which is also why it has ~3,000
# options. Labelled "Resource" rather than "Consultant" so the filter doesn't
# imply a mapping it doesn't have; a real consultant-only filter would need a
# parsed/deduped field upstream in the pipeline.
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

filtered_data["DNA_Forecast_Text"] = filtered_data["DNA_Forecast"].replace(
    {1: "Yes", 0: "No"}
)

# ── Daily impact banner + KPI cards ─────────────────────────────────────────
impact_stats = contact_log.todays_impact_stats(
    site=None if selected_reporting_site == "All" else selected_reporting_site
)
ui_theme.impact_banner(impact_stats)

total_bookings = len(filtered_data)
forecast_dnas = int(filtered_data["Forecast_DNA_Flagged"].sum())
high_risk_dnas = int(filtered_data["High_Risk_DNA"].sum())
overall_predicted_dna_pct = (
    round(forecast_dnas / total_bookings * 100, 1) if total_bookings else 0.0
)

kpi_cols = st.columns(4)
ui_theme.kpi_card(kpi_cols[0], "📅", "Total Bookings", f"{total_bookings:,}")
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

# ── The Prioritised Calling List ────────────────────────────────────────────
st.subheader("Prioritised Calling List")

show_flagged_only = st.toggle(
    f"Show only {DNA_RISK_THRESHOLD:.0%}+ risk", value=True
)
calling_list = filtered_data.copy()
if show_flagged_only:
    calling_list = calling_list[calling_list["Forecast_DNA_Flagged"] == 1]
calling_list = calling_list.sort_values(
    "DNA_Prob_Forecast", ascending=False
).reset_index(drop=True)

if not calling_list.empty:
    last_contact = contact_log.load_contact_log(
        cds_opa_ids=calling_list["CDS_OPA_ID"].dropna().unique().tolist()
    )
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

# Captured once per script run (always defined, even when calling_list is
# empty, so the dialog-dispatch check further down never risks a NameError)
# and compared against what was captured at dialog-open time - see the
# dispatch check near the bottom of the file for why: st.dialog has no
# on_dismiss hook in this Streamlit version, so this is how a filter/toggle/
# pagination change is told apart from an intentional dialog interaction.
current_page_context = (
    selected_reporting_site,
    selected_specialty,
    selected_clinic,
    selected_resource,
    selected_appointment_type,
    selected_dna_risk,
    selected_confidence,
    tuple(selected_date) if selected_date else None,
    show_flagged_only,
    st.session_state.get("calling_list_page", 0),
)

CALLING_LIST_PAGE_SIZE = 50

if calling_list.empty:
    st.info("No appointments match the current filters.")
else:
    # A data-grid (st.dataframe) is deliberately NOT used for this list.
    # Two Streamlit-level issues ruled it out: LinkColumn only has confirmed,
    # documented support for http(s) links (a "tel:" href rendered as styled
    # text with no real click-through), and routing "act on this row" through
    # dataframe row-selection + a button + st.dialog + st.rerun() hits a
    # confirmed Streamlit bug (streamlit#10212) where selection state doesn't
    # reliably reset around dialogs closing via rerun. Real per-row widgets
    # (st.link_button, st.button) sidestep both - neither is a grid feature.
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
        "Next ➡",
        disabled=(page >= total_pages - 1),
        key="calling_list_next",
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
            info_col, risk_col, action_col = st.columns([5, 2, 2])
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
            with action_col:
                # Dialing itself (VOIP/CTI integration) is separate work with
                # ICT, not built here - no call button on the row for now;
                # the number is still shown as a tel: link inside the Contact
                # dialog for now.
                btn_cols = st.columns(2)
                if btn_cols[0].button(
                    "📞 Contact", key=f"contact::{cds_opa_id}"
                ):
                    st.session_state["open_contact_for"] = cds_opa_id
                    st.session_state.pop("open_explain_for", None)
                    st.session_state["selected_patient_row"] = row.to_dict()
                    st.session_state["active_contact_session_id"] = (
                        contact_log.new_session_id()
                    )
                    st.session_state["dialog_context"] = current_page_context
                if btn_cols[1].button(
                    "🔍 Explain", key=f"explain::{cds_opa_id}"
                ):
                    st.session_state["open_explain_for"] = cds_opa_id
                    st.session_state.pop("open_contact_for", None)
                    st.session_state["selected_patient_row"] = row.to_dict()
                    st.session_state["dialog_context"] = current_page_context


def _radio_bool(value, true_label):
    """None (unanswered - st.radio's index=None default) stays None rather
    than silently recording False, so a staff member saving the form without
    reviewing every question doesn't leave misleading answers on record."""
    return None if value is None else value == true_label


def _close_dialogs():
    """Clears every piece of session_state either dialog uses. Called both
    on an explicit Close button press and when the reopen-on-unrelated-
    rerun check (see the dispatch code at the bottom of the file) decides a
    filter/toggle/pagination change should be treated as an implicit
    dismiss."""
    st.session_state.pop("open_contact_for", None)
    st.session_state.pop("open_explain_for", None)
    st.session_state.pop("dialog_context", None)
    st.session_state.pop("active_contact_session_id", None)


def _forecast_snapshot(patient):
    return {
        "cds_opa_id": patient.get("CDS_OPA_ID"),
        "mrn": patient.get("MRN"),
        "reporting_site": patient.get("Reporting_Site"),
        "specialty": patient.get("Specialty"),
        "appointment_date": patient.get("Activity_Date"),
        "mobile_telephone": patient.get("Mobile Telephone"),
        "dna_prob_forecast": float(patient.get("DNA_Prob_Forecast", 0) or 0),
        "dna_forecast": int(patient.get("DNA_Forecast", 0) or 0),
        "confidence_score": float(patient.get("Confidence_Score", 0) or 0),
    }


def _patient_header(patient, cds_opa_id):
    st.markdown(
        f"**MRN {patient.get('MRN', '—')}** · {patient.get('Specialty', '—')} · "
        f"{patient.get('Appointment Location Text', '—')} · "
        f"{pd.to_datetime(patient.get('Activity_Date')).strftime('%d %b %Y') if patient.get('Activity_Date') else '—'}"
    )
    st.caption(f"CDS_ID: {cds_opa_id}")


# ── Contact dialog: logging only ────────────────────────────────────────────
@st.dialog("Contact Patient", width="large")
def contact_dialog(patient):
    cds_opa_id = patient.get("CDS_OPA_ID")

    # A single active-session slot, not cached per-patient - generated fresh
    # each time "📞 Contact" is clicked (see the calling list loop above), so
    # two separate contact attempts for the same patient are two distinct
    # DuckDB rows. Cleared by _close_dialogs() once an outcome or the full
    # form is actually submitted, so a stale id can't leak into a later,
    # unrelated contact attempt.
    session_id = st.session_state.get("active_contact_session_id")
    if not session_id:
        session_id = contact_log.new_session_id()
        st.session_state["active_contact_session_id"] = session_id

    forecast_snapshot = _forecast_snapshot(patient)

    _patient_header(patient, cds_opa_id)
    mobile = patient.get("Mobile Telephone")
    if mobile:
        st.markdown(f"📞 [{mobile}](tel:{mobile}) — click to dial")
    else:
        st.caption("No contact number on file.")

    risk_tier = DNA_Risk(forecast_snapshot["dna_prob_forecast"])
    st.markdown("**Suggested script**")
    for line in call_scripts.suggested_script(risk_tier):
        st.caption(line)

    # Quick outcome - a single radio group (not pre-selected, so a submit
    # can't accidentally log an outcome nobody actually chose) + one submit
    # button, rather than several always-visible single-click buttons.
    st.markdown("**Log call outcome**")
    outcome_choice = st.radio(
        "Outcome",
        CALL_OUTCOMES,
        index=None,
        key=f"outcome_radio::{cds_opa_id}",
    )
    quick_note = st.text_input(
        "Note (optional)", key=f"quick_note::{cds_opa_id}"
    )
    if st.button(
        "Submit outcome",
        key=f"submit_outcome::{cds_opa_id}",
        disabled=outcome_choice is None,
    ):
        record = dict(forecast_snapshot)
        record["contacted_by"] = ""
        record["outcome"] = outcome_choice
        record["quick_note"] = quick_note
        contact_log.insert_or_update_contact(session_id, record)
        st.toast(f"Logged: {outcome_choice}")
        _close_dialogs()
        st.rerun()

    # Optional full detail form
    with st.expander("Add full details"):
        with st.form(key=f"detail_form::{cds_opa_id}"):
            st.markdown("**Patient Identity and Confirmation**")
            identity_confirmed = st.radio(
                "Can I confirm your full name, date of birth, and the procedure "
                "you're scheduled for?",
                ["Confirmed", "Not confirmed"],
                index=None,
                key=f"identity::{cds_opa_id}",
            )
            appt_details_received = st.radio(
                "Have you received your appointment details for your upcoming "
                "procedure?",
                ["Yes", "No"],
                index=None,
                key=f"appt_details::{cds_opa_id}",
            )
            planning_to_attend = st.radio(
                "Are you planning to attend your scheduled procedure?",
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
                "Have you received clear information about your procedure and "
                "what to expect?",
                ["Yes", "No"],
                index=None,
                key=f"clear_info::{cds_opa_id}",
            )

            st.markdown("**Economic & Logistical Barriers**")
            foresees_difficulties = st.radio(
                "Do you foresee any difficulties in attending your procedure due "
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
                "Do you anticipate any of the following issues preventing you from attending?"
            )
            barrier_values = {}
            barrier_cols = st.columns(3)
            for i, (field, label) in enumerate(BARRIER_LABELS.items()):
                barrier_values[field] = barrier_cols[i % 3].checkbox(
                    label, key=f"{field}::{cds_opa_id}"
                )
            barrier_other_detail = st.text_input(
                "Other (please specify)",
                key=f"barrier_other_detail::{cds_opa_id}",
            )

            st.markdown("**Attendance Commitment**")
            knows_contact_if_health_changes = st.radio(
                "If your health changes before the procedure date, do you know "
                "how to contact us?",
                ["Yes", "No"],
                index=None,
                key=f"contact_health::{cds_opa_id}",
            )
            knows_who_to_call_if_unwell = st.radio(
                "If you feel unwell on the day of admission, do you know who to "
                "call?",
                ["Yes", "No"],
                index=None,
                key=f"who_call::{cds_opa_id}",
            )
            understands_dna_discharge_policy = st.radio(
                "Do you understand that failure to attend your procedure "
                "appointment may result in you being discharged?",
                ["Yes", "No"],
                index=None,
                key=f"dna_policy::{cds_opa_id}",
            )
            understands_ward_wait_policy = st.radio(
                "Once admitted, you may not be first on the theatre list and "
                "must remain on the ward - if you leave you may be discharged "
                "back to your GP. Do you understand this?",
                ["Yes", "No"],
                index=None,
                key=f"ward_wait::{cds_opa_id}",
            )

            st.markdown("**Support & Follow-Up**")
            needs_further_support = st.radio(
                "Is there anything else you need from us to help you attend "
                "your procedure appointment?",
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
                "Do you have any further comments or questions relating to "
                "your ability to make your appointment?",
                key=f"further_comments::{cds_opa_id}",
            )

            if st.form_submit_button("Save full details"):
                record = dict(forecast_snapshot)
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
                st.toast("Full details saved.")
                _close_dialogs()
                st.rerun()

    st.divider()
    if st.button("✖ Close", key=f"contact_close::{cds_opa_id}"):
        _close_dialogs()
        st.rerun()


# ── Explain dialog: model transparency only ─────────────────────────────────
@st.dialog("Explain Forecast", width="large")
def explain_dialog(patient):
    site = patient.get("Reporting_Site")
    cds_opa_id = patient.get("CDS_OPA_ID")
    forecast_snapshot = _forecast_snapshot(patient)

    _patient_header(patient, cds_opa_id)

    _, _, badge_html = ui_theme.risk_badge_html(
        forecast_snapshot["dna_prob_forecast"]
    )
    st.markdown(badge_html, unsafe_allow_html=True)

    if not _SHAP_AVAILABLE:
        st.caption(f"Explainability unavailable ({_SHAP_IMPORT_ERROR}).")
    elif not (site and cds_opa_id):
        st.caption("Explainability unavailable (missing site/appointment ID).")
    else:
        # One try/except around the whole explain+render chain, not just the
        # lookup - a failure in top_factors()/render_waterfall_fig() used to
        # be uncaught and would crash the dialog outright, and a clean "not
        # found" (no exception, explain_patient returns None) used to render
        # nothing at all with no indication why. Both now surface a message.
        try:
            explanation, _raw = patient_shap.explain_patient(site, cds_opa_id)
            if explanation is None:
                st.caption(
                    "No SHAP explanation available for this appointment - "
                    "the local forecast data files may be out of sync with "
                    "what's shown here. Try re-running the forecast pipeline "
                    "to refresh Data/."
                )
            else:
                st.markdown("**Why this patient?**")
                for line in patient_shap.top_factors(explanation, n=3):
                    st.markdown(f"- {line}")
                with st.expander("See full explanation (SHAP waterfall)"):
                    import matplotlib.pyplot as plt

                    fig = patient_shap.render_waterfall_fig(explanation)
                    st.pyplot(fig, clear_figure=True)
                    plt.close(fig)
        except Exception as exc:  # model/encoder artifacts missing, etc.
            st.caption(f"Explanation unavailable for this patient ({exc}).")

    # Disagree with this forecast - a plain, always-visible button (not
    # tucked in an expander) so it's a first-class action, not a hidden
    # afterthought. Lives here rather than in the Contact dialog since
    # disagreeing with *why* the model flagged this patient is a model-
    # transparency action, not a call outcome.
    st.markdown("**Disagree with this forecast?**")
    disagree_cols = st.columns([3, 1])
    disagree_reason = disagree_cols[0].text_input(
        "Reason (optional)",
        key=f"flag_reason::{cds_opa_id}",
        label_visibility="collapsed",
        placeholder="Why does this look wrong? (optional)",
    )
    if disagree_cols[1].button(
        "👎 Disagree", key=f"flag_submit::{cds_opa_id}"
    ):
        contact_log.insert_feedback(
            {
                "flagged_by": "",
                "cds_opa_id": cds_opa_id,
                "mrn": patient.get("MRN"),
                "reporting_site": site,
                "reason_text": disagree_reason,
                "dna_prob_forecast": forecast_snapshot["dna_prob_forecast"],
                "dna_forecast": forecast_snapshot["dna_forecast"],
                "confidence_score": forecast_snapshot["confidence_score"],
            }
        )
        st.toast("Feedback recorded - thank you.")

    st.divider()
    if st.button("✖ Close", key=f"explain_close::{cds_opa_id}"):
        _close_dialogs()
        st.rerun()


if (
    st.session_state.get("open_contact_for")
    or st.session_state.get("open_explain_for")
) and not calling_list.empty:
    if st.session_state.get("dialog_context") != current_page_context:
        # Something outside the dialog changed since it was opened (a
        # filter, the risk toggle, or pagination) - st.dialog has no
        # on_dismiss hook in this Streamlit version and dismissing it (X,
        # ESC, click-outside) doesn't trigger a rerun, so without this check
        # a stale open flag would silently reopen the dialog on the next
        # unrelated interaction. Treat the mismatch as an implicit dismiss.
        _close_dialogs()
    elif st.session_state.get("open_contact_for"):
        contact_dialog(st.session_state["selected_patient_row"])
    elif st.session_state.get("open_explain_for"):
        explain_dialog(st.session_state["selected_patient_row"])

# ── Analytics tabs (de-emphasised, sit below the calling list) ─────────────
tab_headlines, tab_weekly, tab_raw = st.tabs(
    ["📊 Headlines", "📅 Weekly Summary", "📄 Raw Data / Export"]
)

with tab_headlines:
    if filtered_data.empty:
        st.info("No appointment data available for the selected filters.")
    else:
        trend = filtered_data.copy()
        trend["Activity_Date"] = pd.to_datetime(trend["Activity_Date"])
        weekly = (
            trend.set_index("Activity_Date")
            .resample("W-MON")
            .agg(
                Bookings=("Forecast_DNA_Flagged", "size"),
                Forecast_DNAs=("Forecast_DNA_Flagged", "sum"),
            )
            .reset_index()
        )
        weekly["DNA_Rate_Pct"] = (
            weekly["Forecast_DNAs"]
            / weekly["Bookings"].replace(0, pd.NA)
            * 100
        )

        fig_bookings = px.bar(
            weekly,
            x="Activity_Date",
            y="Bookings",
            title="Future Bookings by Week",
        )
        fig_bookings.update_traces(marker_color=ui_theme.NHS_BLUE)
        fig_bookings.update_layout(
            xaxis_title="Week", yaxis_title="Bookings", showlegend=False
        )
        fig_bookings.update_xaxes(showgrid=False)
        fig_bookings.update_yaxes(gridcolor="rgba(0,0,0,0.06)")
        st.plotly_chart(fig_bookings, use_container_width=True)

        fig_dnas = px.bar(
            weekly,
            x="Activity_Date",
            y="Forecast_DNAs",
            title=f"Forecast DNAs by Week ({DNA_RISK_THRESHOLD:.0%}+ risk)",
        )
        fig_dnas.update_traces(marker_color=ui_theme.NHS_ORANGE)
        fig_dnas.update_layout(
            xaxis_title="Week", yaxis_title="Forecast DNAs", showlegend=False
        )
        fig_dnas.update_xaxes(showgrid=False)
        fig_dnas.update_yaxes(gridcolor="rgba(0,0,0,0.06)")
        st.plotly_chart(fig_dnas, use_container_width=True)

        fig_rate = go.Figure()
        fig_rate.add_trace(
            go.Scatter(
                x=weekly["Activity_Date"],
                y=weekly["DNA_Rate_Pct"],
                mode="lines+markers",
                line=dict(color=ui_theme.NHS_BLUE, width=2),
                marker=dict(size=8),
                name="DNA rate",
            )
        )
        fig_rate.update_layout(
            title="DNA Rate Trend",
            xaxis_title="Week",
            yaxis_title="DNA rate (%)",
            showlegend=False,
        )
        fig_rate.update_xaxes(showgrid=False)
        fig_rate.update_yaxes(gridcolor="rgba(0,0,0,0.06)")
        st.plotly_chart(fig_rate, use_container_width=True)

with tab_weekly:
    st.markdown(
        "Appointments | DNAs (Forecast DNA Rate %). Below 8% = Green over 20% = Red"
    )

    if not filtered_data.empty:
        pivot_df = filtered_data.copy()
        pivot_df["Activity_Date"] = pd.to_datetime(pivot_df["Activity_Date"])
        pivot_df["Day of Week"] = pivot_df["Activity_Date"].dt.day_name()
        pivot_df["Weekending"] = (
            pivot_df["Activity_Date"]
            .dt.to_period("W-SUN")
            .apply(lambda r: r.end_time)
            .dt.strftime("%d-%b-%Y")
        )

        days_of_week = [
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday",
        ]
        pivot_df["Day of Week"] = pd.Categorical(
            pivot_df["Day of Week"], categories=days_of_week, ordered=True
        )

        pivot_table = pd.pivot_table(
            pivot_df,
            values="High_Risk_DNA",
            index="Weekending",
            columns="Day of Week",
            aggfunc=["count", "sum"],
        )

        counts = (
            pivot_table.get("count", pd.DataFrame())
            .reindex(columns=days_of_week, fill_value=0)
            .fillna(0)
            .astype(int)
        )
        sums = (
            pivot_table.get("sum", pd.DataFrame())
            .reindex(columns=days_of_week, fill_value=0)
            .fillna(0)
            .astype(int)
        )
        dna_rate = (sums / counts).fillna(0)

        def style_dna_rate(val):
            cmap = matplotlib.cm.get_cmap("RdYlGn_r")
            norm = matplotlib.colors.Normalize(vmin=0.08, vmax=0.20)
            font_color = "black"
            bg_color = "white"
            if pd.isna(val) or val == 0:
                return f"background-color: {bg_color}; color: {font_color};"
            if val < 0.08:
                bg_color = "#198754"
                font_color = "white"
            elif val > 0.20:
                bg_color = "#dc3545"
                font_color = "white"
            else:
                bg_color = to_hex(cmap(norm(val)))
            return f"background-color: {bg_color}; color: {font_color};"

        style_df = dna_rate.applymap(style_dna_rate)

        formatted_table = pd.DataFrame(
            "", index=counts.index, columns=counts.columns
        )
        for r in formatted_table.index:
            for c in formatted_table.columns:
                count = counts.loc[r, c]
                dna_sum = sums.loc[r, c]
                rate = dna_rate.loc[r, c]
                if count > 0:
                    formatted_table.loc[r, c] = (
                        f"{count} | {dna_sum} ({rate:.0%})"
                    )
                else:
                    formatted_table.loc[r, c] = "0 | 0 (0%)"

        formatted_table = formatted_table.sort_index(ascending=False)
        style_df = style_df.loc[formatted_table.index]
        styler = formatted_table.style.apply(lambda x: style_df, axis=None)

        st.dataframe(styler, use_container_width=True)
    else:
        st.info("No appointment data available for the selected filters.")

with tab_raw:
    st.markdown(
        "The full filtered dataset (sidebar filters only - not the calling "
        "list's risk toggle or pagination), unedited, for browsing or export."
    )
    if filtered_data.empty:
        st.info("No appointment data available for the selected filters.")
    else:
        # CDS_OPA_ID -> CDS_ID is a display/export label only, applied to a
        # copy - the pipeline's own column name (CDS_OPA_ID) is left alone
        # everywhere else in the app that still reads it by that name.
        raw_display = filtered_data.rename(columns={"CDS_OPA_ID": "CDS_ID"})
        st.dataframe(raw_display, use_container_width=True, hide_index=True)

        st.caption(
            f"{len(raw_display):,} rows match the current filters. "
            "Export files are built on demand, not automatically - a full "
            "Excel export in particular can take upwards of a minute for "
            "the largest filter combinations."
        )
        if st.button("🔄 Prepare export files", key="prepare_raw_export"):
            st.session_state["raw_csv_bytes"] = _build_csv_bytes(raw_display)
            st.session_state["raw_excel_bytes"] = _build_excel_bytes(
                raw_display
            )

        if "raw_csv_bytes" in st.session_state:
            dl_cols = st.columns(2)
            dl_cols[0].download_button(
                "⬇️ Download CSV",
                data=st.session_state["raw_csv_bytes"],
                file_name="outpatient_dna_forecast_raw.csv",
                mime="text/csv",
            )
            dl_cols[1].download_button(
                "⬇️ Download Excel",
                data=st.session_state.get("raw_excel_bytes", b""),
                file_name="outpatient_dna_forecast_raw.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                disabled="raw_excel_bytes" not in st.session_state,
            )

engine.dispose()
