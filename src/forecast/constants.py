"""Shared constants for the Prioritised Calling List dashboard (OP_Forecast_App.py)
and its supporting modules (contact_log.py, ui_theme.py, call_scripts.py). One
place to change the DNA risk threshold, outcome options, and barrier labels so
the KPI cards, the calling list's default population, the headline charts, and
the contact log form can't drift out of sync with each other.

Plain data only - no imports beyond the stdlib, no side effects, safe to import
from anywhere (mirrors feature_lists.py's own docstring rationale).
"""

# A forecast counts as a "DNA" for KPI/calling-list/headline purposes when its
# predicted probability is at least this - not the model's raw DNA_Forecast 0/1
# output, which uses XGBoost's default 0.5 decision threshold. Deliberately a
# single named constant rather than a literal 0.7 scattered across the app.
DNA_RISK_THRESHOLD = 0.7

# Risk badge boundaries, used by ui_theme's risk badge/progress renderer and by
# the existing DNA_Risk() bucket function in OP_Forecast_App.py.
RISK_BUCKETS = [
    (0.15, "Low", "#4c6a92"),
    (0.50, "Medium", "#ffb81c"),
    (0.80, "High", "#ed8b00"),
    (1.01, "Very High", "#da291c"),
]

# The 5 large single-click call-outcome buttons in the Patient Action Drawer.
CALL_OUTCOMES = [
    "Confirmed",
    "Rescheduled",
    "Cancelled",
    "Left Voicemail",
    "Wrong Number",
]

# The 6-way barrier checkbox group from the NHS call-script form.
BARRIER_LABELS = {
    "barrier_financial": "Financial Pressures",
    "barrier_childcare": "Childcare",
    "barrier_caregiving": "Caregiving",
    "barrier_work": "Work Commitments",
    "barrier_uncertainty": "Uncertainty or anxiety about your appointment",
    "barrier_other": "Other",
}
