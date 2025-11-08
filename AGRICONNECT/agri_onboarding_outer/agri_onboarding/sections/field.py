# agri_onboarding/field.py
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


def build_field_tab(grmod, T):
    code = "en"
    with grmod.Column() as root:
        # Translated title + description
        title = grmod.Markdown("### " + T("field.title", code))
        description = grmod.Markdown(T("field.description", code))

        # Existing controls (still English labels for now)
        color_dd = grmod.Dropdown(
            ["Dark", "Brown", "Red", "Pale"],
            label="Topsoil color",
        )
        drainage_dd = grmod.Dropdown(
            ["Ponds after rain", "Drains well"],
            label="Waterlogging",
        )
        cracks_dd = grmod.Dropdown(
            ["Cracks when dry", "No cracks"],
            label="Cracking",
        )
        crop_health_dd = grmod.Dropdown(
            ["Pale leaves", "Stunted", "Healthy"],
            label="Crop look",
        )
        lime_dd = grmod.Dropdown(
            ["Never", "Sometimes", "Often"],
            label="Liming history",
        )
        next_crop_dd = grmod.Dropdown(
            ["Maize", "Soybean", "Groundnut", "Vegetables"],
            label="Next crop",
        )
        estimate_btn = grmod.Button("Estimate")
        estimate_out = grmod.Textbox(lines=10, label="Estimated advice")
        gen_pdf_btn = grmod.Button("Generate PDF")
        pdf_dl = grmod.File(label="Download", visible=False)

    return {
        "root": root,
        "title": title,
        "description": description,
        "color_dd": color_dd,
        "drainage_dd": drainage_dd,
        "cracks_dd": cracks_dd,
        "crop_health_dd": crop_health_dd,
        "lime_dd": lime_dd,
        "next_crop_dd": next_crop_dd,
        "estimate_btn": estimate_btn,
        "estimate_out": estimate_out,
        "gen_pdf_btn": gen_pdf_btn,
        "pdf_dl": pdf_dl,
    }
