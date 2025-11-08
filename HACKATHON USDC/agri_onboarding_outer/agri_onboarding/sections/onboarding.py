# agri_onboarding/onboarding.py
import gradio as gr


def build_onboarding_tab(grmod, T, get_farmer_status_map, build_cards, list_farmers, queue_df_fn):
    code = "en"  # fixed English for now

    with grmod.Column() as root:
        # ---------- Farmer form ----------
        f_name   = grmod.Textbox(label=T("form.name", code))
        f_phone  = grmod.Textbox(label=T("form.phone", code))
        f_region = grmod.Textbox(label=T("form.region", code))
        f_crops  = grmod.Textbox(label=T("form.crop", code))

        f_profile_photo = grmod.Image(
            label=T("uploads.public.farmer_photo", code),
            type="filepath",
        )
        f_farm_photo = grmod.Image(
            label=T("uploads.public.field_photo", code),
            type="filepath",
        )

        # Privacy / upload notices (new)
        uploads_notice_title = grmod.Markdown(
            "### " + T("uploads.private.notice_title", code)
        )
        uploads_notice_text = grmod.Markdown(
            T("uploads.private.notice_text", code)
        )
        form_upload_warning = grmod.Markdown(
            T("form.upload.warning", code)
        )

        # Private uploads (strictly for verifier)
        f_id_doc = grmod.File(label=T("form.id.upload", code))
        f_title_doc = grmod.File(label=T("form.land.upload", code))
        f_consent_doc = grmod.File(label=T("form.consent.upload", code))

        f_btn = grmod.Button(T("submit", code))
        f_out = grmod.Markdown("")

        # ---------- Investor form ----------
        i_name = grmod.Textbox(label=T("form.name", code))
        i_email = grmod.Textbox(label=T("form.email", code))
        i_focus = grmod.Textbox(label=T("content.title", code))
        i_profile_photo = grmod.Image(
            label=T("uploads.public.farmer_photo", code),
            type="filepath",
        )
        i_btn = grmod.Button(T("submit", code))
        i_out = grmod.Markdown("")

        # ---------- Investor catalog / payments ----------
        farmer_list_dd = grmod.Dropdown(
            choices=list_farmers() or [],
            label="Verification queue",
        )
        refresh_cards_btn = grmod.Button("Refresh catalog")
        currency_dd = grmod.Dropdown(
            choices=["USD", "ZMW", "USDC"],
            label="Amount currency",
        )
        amount_tb = grmod.Number(
            label="Amount",
            value=50,
            precision=2,
        )
        record_btn = grmod.Button("Record interest")
        record_out = grmod.Textbox(visible=False)
        record_status = grmod.Markdown("")
        payments_status_arc = grmod.Markdown("")

        catalog_cards_html = gr.HTML("")

    return {
        "root": root,

        # Farmer form
        "f_name": f_name,
        "f_phone": f_phone,
        "f_region": f_region,
        "f_crops": f_crops,
        "f_profile_photo": f_profile_photo,
        "f_farm_photo": f_farm_photo,

        # New notices + private uploads
        "uploads_notice_title": uploads_notice_title,
        "uploads_notice_text": uploads_notice_text,
        "form_upload_warning": form_upload_warning,
        "f_id_doc": f_id_doc,
        "f_title_doc": f_title_doc,
        "f_consent_doc": f_consent_doc,

        "f_btn": f_btn,
        "f_out": f_out,

        # Investor form
        "i_name": i_name,
        "i_email": i_email,
        "i_focus": i_focus,
        "i_profile_photo": i_profile_photo,
        "i_btn": i_btn,
        "i_out": i_out,

        # Catalog / payments
        "farmer_list_dd": farmer_list_dd,
        "refresh_cards_btn": refresh_cards_btn,
        "currency_dd": currency_dd,
        "amount_tb": amount_tb,
        "record_btn": record_btn,
        "record_out": record_out,
        "record_status": record_status,
        "payments_status_arc": payments_status_arc,
        "catalog_cards_html": catalog_cards_html,
    }
