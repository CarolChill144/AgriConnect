# agri_onboarding/soil.py
import gradio as gr

# --- i18n glue (shared pattern) ---
try:
    from agri_onboarding.i18n import SUPPORTED as I18N_SUPPORTED, LABEL_TO_CODE, CODE_TO_LABEL
except Exception:
    # Fallback to legacy utils if i18n package isn’t importable for any reason
    from agri_onboarding.utils_text import SUPPORTED as I18N_SUPPORTED, LANG_CODE as LABEL_TO_CODE
    CODE_TO_LABEL = {v: k for k, v in LABEL_TO_CODE.items()}

# prefer the SUPPORTED passed in from app.py, but keep a rescue fallback
def _labels_list(SUPPORTED_param):
    if isinstance(SUPPORTED_param, dict):  # dict{code: label}
        return list(SUPPORTED_param.values())
    return [lbl for (lbl, _) in SUPPORTED_param]  # list[(label, code)]

def _code_for_label(lbl: str) -> str:
    return LABEL_TO_CODE.get(lbl or "English", "en")


def build_soil_tab(grmod, T):
    code = "en"
    with grmod.Column() as root:
        # Translated title + description
        title = grmod.Markdown("### " + T("soil.title", code))
        description = grmod.Markdown(T("soil.description", code))

        # Existing numeric inputs (still English labels for now)
        ph_tb   = grmod.Number(label="pH")
        oc_tb   = grmod.Number(label="Organic C (%)")
        cec_tb  = grmod.Number(label="CEC (cmolc/kg)")
        sand_tb = grmod.Number(label="Sand (%)")
        silt_tb = grmod.Number(label="Silt (%)")
        clay_tb = grmod.Number(label="Clay (%)")
        ha_tb   = grmod.Number(label="Area (ha)")
        crop_dd = grmod.Dropdown(
            ["Maize", "Soybean", "Groundnut", "Other"],
            label="Target crop",
        )
        other_crop_tb = grmod.Textbox(label="If other, specify")
        yield_tb = grmod.Number(label="Last yield (t/ha)")
        ai_btn  = grmod.Button("Run Soil AI")
        ai_output = grmod.Textbox(lines=12, label="Advice")
        gen_pdf_btn = grmod.Button("Generate PDF")
        pdf_dl = grmod.File(label="Download", visible=False)

    return {
        "root": root,
        "title": title,
        "description": description,
        "ph_tb": ph_tb,
        "oc_tb": oc_tb,
        "cec_tb": cec_tb,
        "sand_tb": sand_tb,
        "silt_tb": silt_tb,
        "clay_tb": clay_tb,
        "ha_tb": ha_tb,
        "crop_dd": crop_dd,
        "other_crop_tb": other_crop_tb,
        "yield_tb": yield_tb,
        "ai_btn": ai_btn,
        "ai_output": ai_output,
        "gen_pdf_btn": gen_pdf_btn,
        "pdf_dl": pdf_dl,
    }
