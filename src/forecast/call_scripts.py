"""Small static library of pre-populated call prompts for the Patient Action
Drawer - short suggested lines to help staff open the call with a clear,
sensitive tone, not a dynamically generated script. Keyed by risk tier for now;
`recent_barriers` is accepted so a later pass can tailor the suggestion using a
patient's own prior contact-log barrier flags (e.g. lead with transport if
they've flagged it before) without changing the call site.
"""

_BY_RISK_TIER = {
    "Very High": [
        "This patient's model shows a high chance of missing this appointment - "
        "confirm they still want to attend and check for anything stopping them.",
        "\"Hi, I'm calling from [Clinic] about your upcoming appointment on "
        "[date]. I wanted to check everything's still OK for you to attend?\"",
    ],
    "High": [
        "\"Hi, I'm calling to confirm your appointment on [date] at [time] - "
        'is that still convenient for you?"',
    ],
    "Medium": [
        '"Hi, just a courtesy call to confirm your appointment on [date] - '
        "let us know if anything's changed.\"",
    ],
    "Low": [
        '"Hi, calling to confirm your appointment on [date] - no action needed '
        "if you're still planning to attend.\"",
    ],
}

_BARRIER_FOLLOW_UPS = {
    "barrier_financial": "They've previously mentioned cost/financial pressures - "
    "worth asking if travel or other support would help.",
    "barrier_childcare": "They've previously mentioned childcare - worth checking "
    "if that's still a barrier for this appointment.",
    "barrier_caregiving": "They've previously mentioned caregiving responsibilities - "
    "worth checking if that's still a barrier.",
    "barrier_work": "They've previously mentioned work commitments - worth asking "
    "if the appointment time still works.",
    "barrier_uncertainty": "They've previously mentioned uncertainty/anxiety about "
    "appointments - a reassuring, unhurried tone may help.",
    "barrier_other": "They've previously flagged another barrier - check the notes "
    "from their last contact before calling.",
}


def suggested_script(risk_tier: str, recent_barriers=None):
    """risk_tier: one of "Low"/"Medium"/"High"/"Very High" (matches DNA_Risk()
    in OP_Forecast_App.py). recent_barriers: barrier column names (see
    constants.BARRIER_LABELS) flagged 'true' on this patient's most recent
    contact-log row, if any."""
    lines = list(_BY_RISK_TIER.get(risk_tier, _BY_RISK_TIER["Medium"]))
    for barrier in recent_barriers or []:
        follow_up = _BARRIER_FOLLOW_UPS.get(barrier)
        if follow_up:
            lines.append(follow_up)
    return lines
