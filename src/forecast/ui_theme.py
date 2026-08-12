"""NHS-palette SaaS styling and render helpers for OP_Forecast_App.py: the CSS
injection (moved here from the app file, extended), KPI cards, the daily
impact banner, and the calling list's risk badge. Kept separate from the app
file so the growing page doesn't bury its styling in the middle of the layout
code.
"""

import streamlit as st
from constants import RISK_BUCKETS

# NHS Identity Guidelines colours already in use in this app (NHS Blue) plus
# the amber/red accents needed for risk semantics.
NHS_BLUE = "#005eb8"
NHS_DARK_BLUE = "#003087"
NHS_PALE_GREY = "#e8edee"
NHS_MID_GREY = "#768692"
NHS_GREEN = "#007f3b"
NHS_AMBER = "#ffb81c"
NHS_ORANGE = "#ed8b00"
NHS_RED = "#da291c"


def inject_css():
    st.markdown(
        """
        <style>
        .main { background-color: #f0f4f5; }
        header[data-testid="stHeader"] { background: %(blue)s; }
        .stApp { font-family: 'Arial', 'Helvetica Neue', Helvetica, Arial, sans-serif; }
        h1, h2, h3, h4 { color: %(blue)s; font-family: 'Arial', 'Helvetica Neue', Helvetica, Arial, sans-serif; }
        .css-1d391kg { background-color: %(blue)s !important; color: #fff !important; }
        .css-1v0mbdj { background-color: %(pale_grey)s !important; }
        .stButton>button {
            background-color: %(green)s;
            color: white;
            border-radius: 4px;
            border: none;
            font-weight: bold;
        }
        .stButton>button:hover { background-color: %(blue)s; color: white; }
        section[data-testid="stSidebar"] { min-width: 350px; max-width: 350px; width: 350px; }

        /* Daily impact banner */
        .impact-banner {
            display: flex;
            gap: 0.75rem;
            background: linear-gradient(90deg, %(dark_blue)s 0%%, %(blue)s 100%%);
            border-radius: 10px;
            padding: 0.9rem 1.25rem;
            margin-bottom: 1rem;
            color: white;
            flex-wrap: wrap;
            align-items: center;
        }
        .impact-banner .impact-stat {
            font-size: 1rem;
            font-weight: 600;
        }
        .impact-banner .impact-sep { opacity: 0.5; padding: 0 0.4rem; }

        /* KPI cards */
        .kpi-row { display: flex; gap: 1rem; margin-bottom: 1rem; flex-wrap: wrap; }
        .kpi-card {
            flex: 1 1 200px;
            background: white;
            border-radius: 10px;
            border-left: 6px solid %(blue)s;
            box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
            padding: 0.9rem 1.1rem;
        }
        .kpi-card .kpi-label {
            font-size: 0.8rem;
            color: %(mid_grey)s;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            font-weight: 600;
        }
        .kpi-card .kpi-value {
            font-size: 1.9rem;
            font-weight: 700;
            color: %(dark_blue)s;
            line-height: 1.2;
        }
        .kpi-card .kpi-icon { font-size: 1.3rem; margin-right: 0.35rem; }

        /* Risk badge used in the calling list and the drawer */
        .risk-badge {
            display: inline-block;
            padding: 0.15rem 0.6rem;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 700;
            color: white;
        }
        </style>
        """
        % {
            "blue": NHS_BLUE,
            "dark_blue": NHS_DARK_BLUE,
            "pale_grey": NHS_PALE_GREY,
            "mid_grey": NHS_MID_GREY,
            "green": NHS_GREEN,
        },
        unsafe_allow_html=True,
    )

    # NHS logo, unchanged from the original app
    st.markdown(
        """
        <div style="position: absolute; top: 1.2rem; right: 2rem; z-index: 100;">
            <img src="https://assets.nhs.uk/images/nhs-logo.png" width="120">
        </div>
        """,
        unsafe_allow_html=True,
    )


def kpi_card(container, icon, label, value, accent=NHS_BLUE, help=None):
    with container:
        st.markdown(
            f"""
            <div class="kpi-card" style="border-left-color: {accent};" title="{help or ""}">
                <div class="kpi-label"><span class="kpi-icon">{icon}</span>{label}</div>
                <div class="kpi-value">{value}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def impact_banner(stats):
    """stats: dict from contact_log.todays_impact_stats() -
    {"calls_made": int, "confirmed": int, "slots_freed": int}."""
    st.markdown(
        f"""
        <div class="impact-banner">
            <span class="impact-stat">📞 {stats["calls_made"]} calls made today</span>
            <span class="impact-sep">|</span>
            <span class="impact-stat">✅ {stats["confirmed"]} appointments confirmed</span>
            <span class="impact-sep">|</span>
            <span class="impact-stat">🔄 {stats["slots_freed"]} slots freed for reallocation</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def risk_badge_html(prob):
    """Returns (label, colour, html) for a DNA_Prob_Forecast value, using the
    same boundaries as constants.RISK_BUCKETS / the existing DNA_Risk()
    bucket function. RISK_BUCKETS' final upper bound (1.01) is above any
    possible probability, so this always matches within the loop."""
    for upper, label, colour in RISK_BUCKETS:
        if prob < upper:
            pct = round(prob * 100)
            html = (
                f'<span class="risk-badge" style="background-color:{colour};">'
                f"{label} ({pct}%)</span>"
            )
            return label, colour, html
