import gradio as gr

# (paste the i18n glue from section 0 here)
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


def build_content_tab(grmod, T):
    code = "en"
    with grmod.Column() as root:
        # Title + new notice/description
        title_md = grmod.Markdown("### " + T("content.title", code))
        content_notice = grmod.Markdown(T("content.notice", code))

        content_dd = grmod.Dropdown(
            choices=["soil_basics", "maize_best_practices", "water_management"],
            label=T("payments.content_dropdown.label", code),
        )
        payer_tb = grmod.Textbox(
            label=T("payments.payer_id.label", code),
            placeholder=T("payments.payer_id.placeholder", code),
        )
        amount_nb = grmod.Number(
            label=T("payments.amount.label", code),
            value=0.5,
            precision=2,
        )
        pay_btn = grmod.Button(T("payments.unlock_button.label", code))
        pay_status = grmod.Markdown("")
        unlocked_html = grmod.HTML(visible=False)

        payments_status_x402 = grmod.Textbox(visible=False)

    # Optional helper for live i18n updates if you want to call it from app.py later
    def i18n_update(code: str):
        return (
            gr.update(value="### " + T("content.title", code)),                # title_md
            gr.update(value=T("content.notice", code)),                        # content_notice
            gr.update(label=T("payments.content_dropdown.label", code)),       # content_dd
            gr.update(
                label=T("payments.payer_id.label", code),
                placeholder=T("payments.payer_id.placeholder", code),
            ),                                                                 # payer_tb
            gr.update(label=T("payments.amount.label", code)),                 # amount_nb
            gr.update(value=T("payments.unlock_button.label", code)),          # pay_btn
        )

    return {
        "root": root,
        "title_md": title_md,
        "content_notice": content_notice,      # 👈 new handle for the notice
        "content_dd": content_dd,
        "payer_tb": payer_tb,
        "amount_nb": amount_nb,
        "pay_btn": pay_btn,
        "pay_status": pay_status,
        "unlocked_html": unlocked_html,
        "payments_status_x402": payments_status_x402,
        "i18n_update": i18n_update,
    }
