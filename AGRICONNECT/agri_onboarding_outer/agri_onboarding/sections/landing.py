def build_landing(gr, T, SUPPORTED, LANG_CODE, landing_set_lang, choose_role_farmer, choose_role_investor, render_tagline):
    landing = gr.Group(visible=True)
    with landing:
        with gr.Row():
            with gr.Column(scale=7):
                brand_html = gr.HTML("""
                    <div style="padding:24px 16px 8px 16px;display:flex;flex-direction:column;gap:8px;color:#1B4332;font-family:'Poppins',sans-serif;">
                        <div style="font-family:'Caveat','Poppins',sans-serif;font-size:2rem;line-height:2.4rem;font-weight:600;color:#2D6A4F;display:flex;align-items:center;gap:8px;">
                            <span>🌿 AgriConnect</span>
                            <span style="background:linear-gradient(90deg,#2D6A4F 0%,#52B788 100%);color:white;font-size:0.8rem;font-weight:500;padding:4px 10px;border-radius:999px;box-shadow:0 8px 24px rgba(13,61,35,0.4);">beta</span>
                        </div>
                    </div>
                """)
                tagline_html = gr.HTML(f"""
                    <div style="font-family:'Poppins',sans-serif;font-size:0.95rem;line-height:1.4rem;font-weight:400;max-width:600px;color:#1B4332;">
                        {T("welcome_tagline", "en")}
                    </div>
                """)

            with gr.Column(scale=5):
                gr.HTML(f"""
                    <div style="margin-top:24px;margin-right:16px;background:#081C15;color:#F4FFF8;border-radius:16px;padding:16px 20px;box-shadow:0 20px 48px rgba(8,28,21,0.6);font-family:'Poppins',sans-serif;">
                        <div style="font-size:0.8rem;font-weight:500;color:#F4FFF8;opacity:0.9;">{T("impact_snapshot","en")}</div>
                        <div style="font-size:1.1rem;font-weight:600;line-height:1.4rem;color:#F4FFF8;margin-top:4px;">🌍 {T("supporting_smallholders","en")}</div>
                        <div style="display:flex;flex-wrap:wrap;gap:16px;margin-top:12px;font-size:0.8rem;color:#F4FFF8;">
                            <div style="flex:1 1 80px;"><div style="opacity:0.8;">{T("verified_farms","en")}</div><div style="font-weight:600;">12</div></div>
                            <div style="flex:1 1 80px;"><div style="opacity:0.8;">{T("active_investors","en")}</div><div style="font-weight:600;">5</div></div>
                            <div style="flex:1 1 80px;"><div style="opacity:0.8;">{T("total_hectares","en")}</div><div style="font-weight:600;">47 ha</div></div>
                        </div>
                    </div>
                """)

        gr.HTML("""
            <hr style="border:0;height:1px;background:linear-gradient(90deg,rgba(27,67,50,0) 0%,rgba(196,169,98,0.6) 50%,rgba(27,67,50,0) 100%);margin:12px 0 24px 0;" />
        """)

        welcome_big_md = gr.HTML(f"<h1 style='font-size:3rem; text-align:center; font-weight:700;'>🌿 AgriConnect — {T('welcome_header', 'en')}</h1>")
        choose_title = gr.Markdown(T("choose_lang_title", "en"))
        choose_hint = gr.Markdown(T("choose_lang_hint", "en"))

        # Safe label list builder
        if isinstance(SUPPORTED, dict):
            lang_choices = list(SUPPORTED.values())
        else:
            lang_choices = [lbl for (lbl, _) in SUPPORTED]

        lang_picker = gr.Dropdown(
            choices=lang_choices,
            value="English",
            label=T("language", "en"),
        )

        gr.Markdown(f"### {T('choose_path', 'en')}")
        role_farmer_btn = gr.Button(T("i_am_farmer", "en"), variant="primary")
        role_investor_btn = gr.Button(T("i_am_investor", "en"), variant="primary")

    return dict(
        landing=landing,
        lang_picker=lang_picker,
        welcome_big_md=welcome_big_md,
        choose_title=choose_title,
        choose_hint=choose_hint,
        role_farmer_btn=role_farmer_btn,
        role_investor_btn=role_investor_btn,
        tagline_html=tagline_html,
    )
