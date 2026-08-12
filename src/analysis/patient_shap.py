"""Per-patient SHAP explainability for the Prioritised Calling List's Patient
Action Drawer (see OP_Forecast_App.py). Builds on feature_lists.py and
shap_utils.py (docs/shap_explainability.md) rather than re-deriving the
encoding pipeline: reuses the real process_data(site) from
Outpatient_Forecast.py, so the row a member of staff clicks on is explained
with exactly the feature vector the live forecast actually scored.

Two things this deliberately is NOT:
- A retrain of anything - read-only, loads the same persisted model artifact
  the scheduled forecast job already produced.
- Fast on first use - process_data(site) reads and encodes that site's whole
  future-dataset parquet. Cached per site per Streamlit session
  (get_site_processed_features), so only the first patient explained per site
  in a session pays that cost.
"""

import sys
from pathlib import Path

# repo root (-> config) and src/forecast (-> feature_lists, Outpatient_Forecast),
# same two-insert pattern shap_utils.py already uses for the second one.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "forecast"))

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import streamlit as st
from Outpatient_Forecast import process_data
from shap_utils import (
    compute_shap_values,
    load_label_decode_map,
    parent_field_of,
)
from xgboost import XGBClassifier

from config import DATA_DIR

# Sites as Outpatient_Forecast.py's main() loop spells them - process_data() and
# the parquet filenames it reads are keyed on these exact strings. "St Barts" is
# normalised to "St Bart's" below to match, mirroring the same normalisation
# extract_data_from_sql() already does - the dashboard's Reporting_Site column
# may come through as either spelling depending on the source system, so this
# needs checking against real data once run against the Trust SQL Server.
_SITE_NAME_FIX = {"St Barts": "St Bart's"}


def _normalize_site(site):
    return _SITE_NAME_FIX.get(site, site)


# Hand-labelled for the features that show up most often in top_factors()
# output; anything else falls back to a prettified version of the raw column
# name rather than trying to hand-label every engineered feature.
FEATURE_LABELS = {
    "DNA_Last_Five_Years": "missed appointments in the last 5 years",
    "DNA_Score": "DNA risk score",
    "Attend_Score": "attendance score",
    "Attend_Last_Five_Years": "attendances in the last 5 years",
    "Days from Booking to Appointment": "days between booking and appointment",
    "Weeks from Booking to Appointment": "weeks between booking and appointment",
    "Has_Mobile_Number": "mobile number on file",
    "last_admission_flag": "recent hospital admission",
    "last_ae_flag": "recent A&E attendance",
    "drug_flag": "current medication on record",
    "img_flag": "recent imaging",
    "bloods_flag": "recent blood tests",
    "Total_Appointments_Last_Five_Years": "total appointments in the last 5 years",
    "Patient_Canx_Score": "patient-cancellation score",
    "Patient_Canx_Last_Five_Years": "patient cancellations in the last 5 years",
    "Hosp_Canx_Score": "hospital-cancellation score",
    "Hosp_Canx_Last_Five_Years": "hospital cancellations in the last 5 years",
    "Slot_Time": "appointment time of day",
    "Day_of_Week": "day of the week",
    "Month": "month of the appointment",
    "UBRN_flag": "referral (UBRN) on record",
}


def _prettify(column):
    parent = parent_field_of(column)
    if parent:
        # one-hot dummy "{field}_{category}" -> "<category> (<field>)"
        category = column[len(parent) + 1 :]
        return f"{category} ({parent})"
    return FEATURE_LABELS.get(column, column.replace("_", " ").strip())


@st.cache_resource(show_spinner="Loading model for explainability...")
def get_site_model_and_explainer(site):
    site = _normalize_site(site)
    safe_site = site.replace("'", "")
    model = XGBClassifier()
    model.load_model(f"{DATA_DIR}/xgboost_DNA_{safe_site}.json")
    return model


@st.cache_resource(
    show_spinner="Preparing this site's data for explainability "
    "(first patient explained per site each session takes longer)..."
)
def get_site_processed_features(site):
    """Runs the real process_data(site) once per site per Streamlit session,
    plus a matching read of the raw future-dataset parquet (for CDS_OPA_ID
    lookup and display fields) - same row order predict_dna() already relies
    on, since both read the same file with no intervening shuffle/filter."""
    site = _normalize_site(site)
    df_processed = process_data(site).reset_index(drop=True)
    raw = (
        pq.read_table(f"{DATA_DIR}/OP_Future_Dataset_{site}.parquet")
        .to_pandas()
        .reset_index(drop=True)
    )
    return df_processed, raw


def explain_patient(site, cds_opa_id):
    """Returns (shap.Explanation, raw_row_dict) for one appointment, or
    (None, None) if cds_opa_id isn't found in this site's current future
    dataset (e.g. the calling list's forecast is newer/older than what's on
    disk right now)."""
    import shap as _shap

    model = get_site_model_and_explainer(site)
    df_processed, raw = get_site_processed_features(site)

    matches = raw.index[raw["CDS_OPA_ID"] == cds_opa_id]
    if len(matches) == 0:
        return None, None
    row_idx = matches[0]

    model_features = model.get_booster().feature_names
    X_row = df_processed.loc[[row_idx], model_features]

    shap_values, expected_value = compute_shap_values(model, X_row)
    explanation = _shap.Explanation(
        values=shap_values[0],
        base_values=expected_value,
        data=X_row.iloc[0].to_numpy(),
        feature_names=list(model_features),
    )
    return explanation, raw.loc[row_idx].to_dict()


def top_factors(explanation, n=3):
    """Top n |SHAP value| features as short human-readable strings, decoding
    ordinal-encoded columns back to their real category where possible.
    Values are in log-odds space (see shap_utils.compute_shap_values) - only
    the sign (pushes risk up/down) is surfaced here, not the raw magnitude."""
    try:
        decode_map = load_label_decode_map(DATA_DIR)
    except FileNotFoundError:
        decode_map = {}

    order = np.argsort(-np.abs(explanation.values))[:n]
    lines = []
    for i in order:
        feature = explanation.feature_names[i]
        value = explanation.values[i]
        raw_value = explanation.data[i]
        direction = "increases risk" if value > 0 else "lowers risk"

        label = _prettify(feature)
        if feature in decode_map and not parent_field_of(feature):
            code = int(raw_value) if pd.notna(raw_value) else -1
            decoded = decode_map[feature].get(code, "Missing/Unknown")
            label = f"{label}: {decoded}"
        lines.append(f"{label} ({direction})")
    return lines


def render_waterfall_fig(explanation, max_display=12):
    """shap.plots.waterfall renders to the current matplotlib figure rather
    than returning one - grab it via plt.gcf() for st.pyplot."""
    import matplotlib.pyplot as plt
    import shap as _shap

    _shap.plots.waterfall(explanation, max_display=max_display, show=False)
    fig = plt.gcf()
    fig.tight_layout()
    return fig


if __name__ == "__main__":
    # Smoke test - needs a real Data/ dir (model + encoder + a future-dataset
    # parquet for at least one site), so this can't run in a sandbox without
    # Trust data, but documents the expected call shape and fails loudly with
    # a clear message if artifacts are missing, rather than silently.
    import glob

    candidates = glob.glob(f"{DATA_DIR}/OP_Future_Dataset_*.parquet")
    if not candidates:
        print(
            f"No OP_Future_Dataset_*.parquet found under {DATA_DIR} - run "
            "Outpatient_Forecast.py's extract_data_from_sql() against the "
            "Trust SQL Server first, then re-run this smoke test."
        )
        raise SystemExit(0)

    site_from_file = Path(candidates[0]).stem.replace("OP_Future_Dataset_", "")
    raw = pq.read_table(candidates[0]).to_pandas()
    sample_id = raw["CDS_OPA_ID"].dropna().iloc[0]

    explanation, row = explain_patient(site_from_file, sample_id)
    assert explanation is not None, (
        "explain_patient returned no match for a known CDS_OPA_ID"
    )
    print(f"Explained {site_from_file} / CDS_OPA_ID={sample_id}")
    print("Top factors:", top_factors(explanation))
    fig = render_waterfall_fig(explanation)
    print("Waterfall figure rendered:", fig is not None)
