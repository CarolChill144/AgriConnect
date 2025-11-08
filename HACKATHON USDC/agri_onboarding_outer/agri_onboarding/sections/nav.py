# agri_onboarding/nav.py
import gradio as gr

# --- i18n glue (robust to missing package) ---
try:
    # Preferred if present
    from agri_onboarding.i18n import SUPPORTED as I18N_SUPPORTED, LABEL_TO_CODE, CODE_TO_LABEL
except Exception:
    # Fallback to utils_text
    from agri_onboarding.utils_text import SUPPORTED as I18N_SUPPORTED, LANG_CODE as LABEL_TO_CODE
    # Derive reverse map: code -> label
    CODE_TO_LABEL = {code: label for label, code in (LABEL_TO_CODE or {}).items()}

def _labels_list(SUPPORTED_param):
    """
    Returns a list of UI labels:
      - dict label->code            -> list(dict.keys())
      - list of (label, code) pairs -> [label, ...]
      - list of strings             -> as-is
      - otherwise                   -> ["English"]
    """
    try:
        if isinstance(SUPPORTED_param, dict):
            return list(SUPPORTED_param.keys())
        if isinstance(SUPPORTED_param, (list, tuple)):
            if SUPPORTED_param and isinstance(SUPPORTED_param[0], (list, tuple)) and len(SUPPORTED_param[0]) >= 1:
                return [lbl for (lbl, *_) in SUPPORTED_param]
            return list(SUPPORTED_param)
    except Exception:
        pass
    return ["English"]

def _code_for_label(lbl: str) -> str:
    return LABEL_TO_CODE.get(lbl or "English", "en")

def build_nav(grmod, T, SUPPORTED):
    labels = _labels_list(SUPPORTED or I18N_SUPPORTED)
    default_label = labels[0] if labels else "English"
    default_code = _code_for_label(default_label)

    with grmod.Row(variant="compact") as smartnav:
        lang_dd = grmod.Dropdown(
            choices=labels,
            value=default_label,
            label=T("language", default_code),
        )
        translate_chk = grmod.Checkbox(
            value=True,
            label=T("tooltip.language", default_code),
        )

    with grmod.Tabs() as tabs_main:
        tab_onb   = grmod.TabItem(T("nav.onboarding", default_code))
        tab_soil  = grmod.TabItem(T("nav.soil", default_code))
        tab_field = grmod.TabItem(T("nav.field", default_code))
        tab_chat  = grmod.TabItem(T("nav.chat", default_code))
        tab_cont  = grmod.TabItem(T("nav.content", default_code))
        tab_ver   = grmod.TabItem(T("nav.verifier", default_code))

    return {
        "smartnav": smartnav,
        "lang_dd": lang_dd,
        "translate_chk": translate_chk,
        "tabs_main": tabs_main,
    }
