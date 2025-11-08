# soil_model_utils.py
# -------------------------------------------------
# Purpose:
# - Load the trained soil model (soil_model.pkl)
# - Given soil + farm info, produce:
#     • soil health score (0-100)
#     • budget estimate (ZMW)
#     • expected yield gain (%)
#     • payback time (months)
#     • readable advisory text for the UI
#
# Notes for Hugging Face Spaces:
# - We resolve the .pkl path relative to THIS file, not CWD.
# - If the pickle can't load (missing file, missing sklearn, etc.),
#   we fall back to rule-of-thumb logic so the UI still works.

import os
import numpy as np

# We try to import joblib, but we don't hard-crash if it's missing.
try:
    import joblib
except Exception:
    joblib = None

# Resolve soil_model.pkl relative to this file's directory.
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(_THIS_DIR, "soil_model.pkl")

# Try to load the trained model at import time. If anything fails
# (file missing, joblib missing, version mismatch), we just set _model = None
# and the app will use rule-based fallback.
_model = None
if os.path.exists(MODEL_PATH) and joblib is not None:
    try:
        _model = joblib.load(MODEL_PATH)
    except Exception:
        _model = None


def _compute_soil_health_score(ph, oc, cec):
    """
    Create a 0-100 "soil health score" using agronomy-ish heuristics.
    - pH near 6.5 is good
    - higher organic carbon (oc) is good
    - higher CEC is good
    """
    # pH subscore: best is ~6.5. Lose 2 points per pH unit away.
    dist = abs(ph - 6.5)
    ph_score_raw = 10 - 2 * dist
    if ph_score_raw < 0:
        ph_score_raw = 0
    if ph_score_raw > 10:
        ph_score_raw = 10

    # organic carbon subscore:
    # 0% OC -> 0 pts, ~3% OC -> ~10 pts (cap at 10)
    oc_score_raw = (oc / 3.0) * 10
    if oc_score_raw < 0:
        oc_score_raw = 0
    if oc_score_raw > 10:
        oc_score_raw = 10

    # CEC subscore:
    # 0 CEC -> 0 pts, ~40 CEC -> ~10 pts (cap at 10)
    cec_score_raw = (cec / 40.0) * 10
    if cec_score_raw < 0:
        cec_score_raw = 0
    if cec_score_raw > 10:
        cec_score_raw = 10

    # weighted blend -> scale to 0-100
    soil_health_score = (
        0.4 * ph_score_raw +
        0.3 * oc_score_raw +
        0.3 * cec_score_raw
    ) * 10.0

    # clamp just in case
    if soil_health_score < 0:
        soil_health_score = 0
    if soil_health_score > 100:
        soil_health_score = 100

    return soil_health_score


def _estimate_intervention_cost_zmw(soil_health_score, hectares):
    """
    Convert soil condition into an investment budget.
    Demo buckets:

    - score < 40:
        very degraded. Needs lime + organic matter + erosion control.
        ~6000 ZMW/ha
    - 40 <= score < 70:
        stressed but recoverable. Needs nutrients, partial liming, residue retention.
        ~3500 ZMW/ha
    - score >= 70:
        basically okay. Focus on maintenance.
        ~1200 ZMW/ha
    """
    if soil_health_score < 40:
        cost_per_ha = 6000
    elif soil_health_score < 70:
        cost_per_ha = 3500
    else:
        cost_per_ha = 1200

    total_cost = cost_per_ha * hectares
    return total_cost, cost_per_ha


def _estimate_yield_gain_and_payback(soil_health_score, last_yield_tpha, crop_name):
    """
    Estimate expected % yield improvement and rough payback time.

    Rule-of-thumb for demo:
    - lower score soils have bigger upside %, but slower payback
    - healthier soils have smaller upside %, faster payback
    """
    # Potential percentage gain in yield
    if soil_health_score < 40:
        potential_gain_pct = 40   # big upside
    elif soil_health_score < 70:
        potential_gain_pct = 25
    else:
        potential_gain_pct = 10   # already decent

    # If farmer is already yielding high for that crop,
    # don't promise crazy gains.
    if last_yield_tpha is not None:
        if crop_name and crop_name.lower() == "maize":
            if last_yield_tpha >= 4.0:
                potential_gain_pct = min(potential_gain_pct, 10)

    # How long to "earn back" the investment
    if soil_health_score < 40:
        payback_months = 18
    elif soil_health_score < 70:
        payback_months = 12
    else:
        payback_months = 8

    return potential_gain_pct, payback_months


def analyze_farmer_profile(
    ph,
    oc,
    cec,
    sand,
    silt,
    clay,
    hectares,
    crop_name,
    last_yield_tpha,
):
    """
    This is the function app.py calls.

    Inputs:
    - ph, oc, cec, sand, silt, clay: soil properties (floats)
    - hectares: hectares to improve (float)
    - crop_name: e.g. "maize"
    - last_yield_tpha: reported tons/ha last season (float or None)

    Output dict:
        soil_health_score
        cost_total_zmw
        cost_per_ha_zmw
        expected_yield_gain_pct
        expected_payback_months
        advisory_text
    """

    # 1. Fallback "rule" score
    score_rule = _compute_soil_health_score(ph, oc, cec)

    # 2. If we have a trained model, try to predict a score
    model_score = None
    if _model is not None:
        # model was trained on [ph, oc, cec, sand, silt, clay]
        feat = np.array([[ph, oc, cec, sand, silt, clay]], dtype=float)
        try:
            pred = _model.predict(feat)
            model_score = float(pred[0])
        except Exception:
            model_score = None

    # 3. Pick final score
    final_score = model_score if model_score is not None else score_rule

    # Safety clamp
    if final_score < 0:
        final_score = 0
    if final_score > 100:
        final_score = 100

    # 4. Money estimate
    total_cost_zmw, cost_per_ha_zmw = _estimate_intervention_cost_zmw(
        final_score,
        hectares
    )

    # 5. Yield / payback estimate
    gain_pct, payback_months = _estimate_yield_gain_and_payback(
        final_score,
        last_yield_tpha if last_yield_tpha is not None else None,
        crop_name if crop_name else "",
    )

    # 6. Human-readable summary message
    if final_score < 40:
        condition_label = "Needs urgent soil rehabilitation"
        focus_actions = (
            "Soil is strongly depleted. Priority: lime for acidity, "
            "organic matter (manure / compost / cover crops), erosion control."
        )
    elif final_score < 70:
        condition_label = "Moderate condition"
        focus_actions = (
            "Soil is stressed but workable. Priority: targeted nutrients, "
            "partial liming if acidic, residue retention, rotation."
        )
    else:
        condition_label = "Generally healthy"
        focus_actions = (
            "Soil is mostly okay. Focus on maintaining fertility, "
            "moisture retention, and not over-expanding too fast."
        )

    advisory_text = (
        f"Soil status: {condition_label} (score ~{final_score:.1f}/100). "
        f"Estimated rehab/optimization budget ≈ {int(total_cost_zmw)} ZMW total "
        f"({int(cost_per_ha_zmw)} ZMW/ha). Expected yield improvement ≈ {gain_pct}% "
        f"with payback ~{payback_months} months if interventions are done. "
        f"{focus_actions}"
    )

    return {
        "soil_health_score": round(final_score, 1),
        "cost_total_zmw": int(total_cost_zmw),
        "cost_per_ha_zmw": int(cost_per_ha_zmw),
        "expected_yield_gain_pct": gain_pct,
        "expected_payback_months": payback_months,
        "advisory_text": advisory_text,
    }

# --------------------------------------------
# Farmer Self-Assessment (No Lab Data Needed)
# --------------------------------------------

def suggest_crop_for_estimate(crop, ph_estimate):
    """
    Give crop guidance using the estimated pH / condition.
    This is intentionally simple and friendly.
    """
    # Basic rule of thumb messaging:
    # - pH around 5.x = acidic, needs lime for maize / some cash crops
    # - pH around 6-7 = generally OK for many crops
    # We'll just generate advice text, not block crops.
    if "5." in ph_estimate or "5" in ph_estimate:
        return (
            f"{crop}: This soil is likely on the acidic side. "
            "Apply agricultural/dolomitic lime and organic matter before planting "
            "to improve yield potential."
        )
    else:
        return (
            f"{crop}: Conditions look generally acceptable. "
            "Focus on maintaining fertility (manure / compost) and moisture."
        )


def estimate_soil_properties(answers: dict):
    """
    Turn farmer observations into rough soil characteristics + advice.
    This is rule-based for now so we can ship it fast.
    `answers` should contain:
        color: 'Red'/'Brown'/'Black'/'Grey'
        drainage: 'Yes'/'No'/'Sometimes'  (Yes = water stays on surface)
        cracks: 'Yes'/'No'/'Slightly'
        crop_health: 'Stunted'/'Yellowish'/'Healthy'
        lime_use: 'Yes'/'No'
        crop: e.g. 'Maize', 'Groundnuts', ...
    """
    color = (answers.get("color") or "").strip().lower()
    drainage = (answers.get("drainage") or "").strip().lower()
    cracks = (answers.get("cracks") or "").strip().lower()
    crop_health = (answers.get("crop_health") or "").strip().lower()
    lime_use = (answers.get("lime_use") or "").strip().lower()
    crop = answers.get("crop") or "your crop"

    est = {}

    # Texture / structure guess
    # clay-ish: red/brown + cracking
    # loamy but flooded: black + poor drainage
    # lighter/sandy: grey/brown without cracking
    if (color in ["red", "brown"]) and (cracks == "yes"):
        est["texture"] = "Likely clay-heavy / compacted"
    elif (color in ["black"]) and (drainage in ["yes", "sometimes"]):
        est["texture"] = "Rich but holds water / poor drainage"
    else:
        est["texture"] = "Likely lighter / sandy-loam mix"

    # pH / acidity guess
    # clay, reddish soils in many tropical areas trend acidic unless limed
    # black + waterlogged often ends up closer to ~6+ but low oxygen
    if est["texture"].startswith("Likely clay-heavy"):
        est["ph_estimate"] = "≈5.0–5.5 (acidic)"
    elif est["texture"].startswith("Rich but holds water"):
        est["ph_estimate"] = "≈6.0–6.5 (moderate)"
    else:
        est["ph_estimate"] = "≈6.0–7.0 (generally okay)"

    # Stress signal from crop_health
    # If user reports 'stunted' or 'yellowish', we strengthen the warning.
    needs_help = False
    if crop_health in ["stunted", "yellowish"]:
        needs_help = True

    # Lime recommendation logic:
    # - acidic range -> lime
    # - user never applied lime -> stronger suggestion
    rec_lines = []

    if "5.0" in est["ph_estimate"] or "5.5" in est["ph_estimate"] or "acidic" in est["ph_estimate"]:
        if lime_use == "no":
            rec_lines.append(
                "Soil is likely acidic. Apply dolomitic lime "
                "(~1000–1500 kg/ha) before planting to raise pH and improve roots."
            )
        else:
            rec_lines.append(
                "Soil is likely acidic, but you said you've applied lime before. "
                "Consider adding organic matter (manure/compost) to keep improving."
            )
    else:
        rec_lines.append(
            "pH looks generally acceptable. Focus on manure/compost to build fertility."
        )

    # Drainage recommendation:
    if drainage == "yes":
        rec_lines.append(
            "Water sits on the field after rain → consider shallow channels or beds "
            "to improve drainage and stop root rot."
        )

    # Crop stress recommendation:
    if needs_help:
        rec_lines.append(
            "Crops look stressed. You may be low in nitrogen or missing key nutrients. "
            "A small balanced NPK fertilizer or manure could help early growth."
        )

    # Texture / structure advice:
    if est["texture"].startswith("Likely clay-heavy"):
        rec_lines.append(
            "Clay-heavy soil: avoid over-tilling when it's wet, and add organic matter "
            "to reduce cracking."
        )
    elif est["texture"].startswith("Rich but holds water"):
        rec_lines.append(
            "Soil is rich but waterlogged. Raised beds or drainage channels will protect roots."
        )

    # Crop-specific suggestion:
    est["crop_suggestion"] = suggest_crop_for_estimate(crop, est["ph_estimate"])

    # Final combined recommendation text
    est["recommendation"] = " ".join(rec_lines)

    return est


def format_estimate_as_text(est: dict) -> str:
    """
    Turn estimate dict into a human-readable multiline block.
    Safe for direct display in Gradio.
    """
    return (
        f"Soil Type / Structure: {est.get('texture','(unknown)')}\n"
        f"Estimated Soil pH: {est.get('ph_estimate','(unknown)')}\n\n"
        f"Main Advice: {est.get('recommendation','')}\n\n"
        f"Crop Guidance: {est.get('crop_suggestion','')}\n"
        "\nNote: This is an estimate based on field observations, "
        "not a lab test. For more accuracy, send soil for testing."
    )
