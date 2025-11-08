# agri_onboarding/app.py

import os
from pathlib import Path
from datetime import datetime as dt
import gradio as gr

from agri_onboarding.utils_storage import (
    save_farmer,
    save_investor,
    list_registered_farmers,
    record_pledge,
    refresh_all_farmers,
)

from agri_onboarding.utils_ai import (
    run_soil_ai,
    run_self_assessment,
    on_send,
    on_send_mic,
    translate_api,
    speak_last_chat_en,
    unlock_content_via_worker,
    save_text_as_pdf,   # still available if needed later
)

# ============================================================
# THEME + CSS
# ============================================================

agri_theme = (
    gr.themes.Base(
        primary_hue="green",
        secondary_hue="lime",
        radius_size="lg",
        font=["Poppins", "Inter", "Nunito Sans", "system-ui", "sans-serif"],
        font_mono=["Nunito Sans", "ui-monospace", "SFMono-Regular", "monospace"],
    )
    .set(
        body_background_fill="#F4FFF8",
        body_text_color="#1B4332",
        body_text_color_subdued="#2D6A4F",
        block_background_fill="#FFFFFF",
        block_border_color="#95D5B2",
        block_shadow="0 16px 40px rgba(8,28,21,0.08)",
        input_background_fill="#FFFFFF",
        input_border_color="#95D5B2",
        input_border_color_focus="#52B788",
        input_shadow="0 0 8px rgba(82,183,136,0.35)",
        button_primary_background_fill="#2D6A4F",
        button_primary_background_fill_hover="#52B788",
        button_primary_text_color="#FFFFFF",
        button_primary_border_color="#2D6A4F",
        button_primary_border_color_hover="#52B788",
        button_primary_shadow="0 8px 24px rgba(13,61,35,0.4)",
        button_secondary_background_fill="#23493A",
        button_secondary_background_fill_hover="#2D6A4F",
        button_secondary_text_color="#F4FFF8",
    )
)

CUSTOM_CSS = """
/* Hide any big hero/banner blocks */
#hero_banner, .ac-hero, .banner, .highlighted-logo { display:none !important; }

/* Global padding tune */
.gradio-container { --block-padding: 8px; }

/* ---- Tabs (keep green text) ---- */
[role="tablist"] button {
  background: #E9F7F1 !important;
  color: #2D6A4F !important;
  border-color: #95D5B2 !important;
}
[role="tablist"] button[aria-selected="true"] {
  background: #D6F0E4 !important;
  color: #1B4332 !important;
  border-color: #52B788 !important;
  box-shadow: none !important;
}

/* Hide any old SmartNav */
.ac-smartnav, #smartnav, [data-testid="smartnav"], .nav-toolbar { display:none !important; }

/* Chat log table height */
#ac_chatlog_df {
  max-height: 280px;
  overflow: auto;
}
"""

# Data directory (for chat logs, CSVs, etc.)
_BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = (_BASE_DIR / "data") if (_BASE_DIR / "data").exists() else Path("data")


# ============================================================
# APP
# ============================================================

def create_app() -> gr.Blocks:
    with gr.Blocks(
        title="AgriConnect — Soil, Finance & Chat",
        theme=agri_theme,
        css=CUSTOM_CSS,
    ) as demo:

        # -------- STATE --------
        # Kept for compatibility with existing save_* helpers
        lang_state       = gr.State("en")
        translate_on     = gr.State(True)
        role_state       = gr.State(None)   # "farmer" or "investor"
        registered_state = gr.State(False)

        # =======================================================
        # LANDING PAGE (shared entry for both roles)
        # =======================================================

        with gr.Column(visible=True) as landing:
            with gr.Row():
                # Left: brand + tagline
                with gr.Column(scale=7):
                    gr.HTML("""
                        <div style="padding:24px 16px 8px 16px;display:flex;flex-direction:column;gap:8px;color:#1B4332;font-family:'Poppins',sans-serif;">
                            <div style="font-family:'Caveat','Poppins',sans-serif;font-size:2rem;line-height:2.4rem;font-weight:600;color:#2D6A4F;display:flex;align-items:center;gap:8px;">
                                <span>🌿 AgriConnect</span>
                                <span style="background:linear-gradient(90deg,#2D6A4F 0%,#52B788 100%);color:white;font-size:0.8rem;font-weight:500;padding:4px 10px;border-radius:999px;box-shadow:0 8px 24px rgba(13,61,35,0.4);">beta</span>
                            </div>
                        </div>
                    """)
                    gr.HTML(
                        """
                        <div style="font-family:'Poppins',sans-serif;font-size:0.95rem;line-height:1.4rem;font-weight:400;max-width:600px;color:#1B4332;">
                            Connecting real farmers to real capital — with transparency, traceability, and climate-smart farming. 🌱
                        </div>
                        """
                    )
                # Right: impact snapshot card
                with gr.Column(scale=5):
                    gr.HTML("""
                        <div style="margin-top:24px;margin-right:16px;background:#081C15;color:#F4FFF8;border-radius:16px;padding:16px 20px;box-shadow:0 20px 48px rgba(8,28,21,0.6);font-family:'Poppins',sans-serif;">
                            <div style="font-size:0.8rem;font-weight:500;color:#F4FFF8;opacity:0.9;">Impact Snapshot</div>
                            <div style="font-size:1.1rem;font-weight:600;line-height:1.4rem;color:#F4FFF8;margin-top:4px;">🌍 Supporting smallholders</div>
                            <div style="display:flex;flex-wrap:wrap;gap:16px;margin-top:12px;font-size:0.8rem;color:#F4FFF8;">
                                <div style="flex:1 1 80px;"><div style="opacity:0.8;">Verified farms</div><div style="font-weight:600;">12</div></div>
                                <div style="flex:1 1 80px;"><div style="opacity:0.8;">Active investors</div><div style="font-weight:600;">5</div></div>
                                <div style="flex:1 1 80px;"><div style="opacity:0.8;">Total hectares</div><div style="font-weight:600;">47 ha</div></div>
                            </div>
                        </div>
                    """)

            gr.HTML("""
                <hr style="border:0;height:1px;background:linear-gradient(90deg,rgba(27,67,50,0) 0%,rgba(196,169,98,0.6) 50%,rgba(27,67,50,0) 100%);margin:12px 0 24px 0;" />
            """)

            gr.HTML(
                "<h1 style='font-size:3rem; text-align:center; font-weight:700;'>🌿 AgriConnect — Welcome</h1>"
            )
            gr.Markdown("### Choose a path")
            gr.Markdown("You can always come back and explore the other side later.")

            with gr.Row():
                role_farmer_btn = gr.Button("👩🏾‍🌾 I am a farmer", variant="primary")
                role_investor_btn = gr.Button("💼 I am an investor", variant="secondary")

        # =======================================================
        # MAIN APP CONTAINERS (separate for farmer / investor)
        # =======================================================

        farmer_main = gr.Group(visible=False)
        investor_main = gr.Group(visible=False)

        # =======================================================
        # FARMER MAIN AREA
        # =======================================================

        with farmer_main:
            gr.Markdown("## 👩🏾‍🌾 Farmer dashboard")

            # ---------- Onboarding ----------
            with gr.Tab("Onboarding"):
                gr.Markdown("### Farmer Onboarding Form")
                gr.Markdown(
                    "Tell us about yourself and your field. Public photos are shared with supporters; "
                    "private documents go only to the independent verifier."
                )

                f_name   = gr.Textbox(label="Full name")
                f_phone  = gr.Textbox(label="Phone number")
                f_region = gr.Textbox(label="Province / District")
                f_crops  = gr.Textbox(label="Main crops / livestock")

                gr.Markdown("#### Public photos (shared with supporters)")
                f_profile_photo = gr.Image(
                    label="Profile photo (farmer or team)",
                    type="filepath",
                )
                f_farm_photo = gr.Image(
                    label="Field / farm photo",
                    type="filepath",
                )

                gr.Markdown("#### Private documents (only for independent verifier)")
                gr.Markdown(
                    "**Privacy notice:** The following documents are private and will only be shown to the "
                    "independent verifier (ID, land proof and chief consent). They will never be shared with "
                    "investors or other farmers."
                )
                gr.Markdown(
                    "Your uploaded documents are strictly private and securely transmitted. They are only visible to "
                    "the independent verifier, not to investors or other users."
                )

                f_id_doc = gr.File(label="Upload ID document")
                f_title_doc = gr.File(label="Upload land document (title / lease / proof)")
                f_consent_doc = gr.File(label="Upload consent form (chief or community)")

                f_btn = gr.Button("Submit farmer onboarding")
                f_out = gr.Markdown("")

            # ---------- Soil & Investment Analysis ----------
            with gr.Tab("Soil & Investment Analysis"):
                gr.Markdown("### Soil & Investment Analysis")
                gr.Markdown(
                    "Enter soil information for your field to estimate soil condition, rehabilitation cost (ZMW), "
                    "expected yield gain, and payback period. This is a quick AI-based approximation — "
                    "not a certified lab test."
                )

                with gr.Row():
                    ph_tb   = gr.Number(label="Soil pH", value=None)
                    oc_tb   = gr.Number(label="Organic matter (%)", value=None)
                    cec_tb  = gr.Number(label="CEC (cmol/kg)", value=None)

                with gr.Row():
                    sand_tb = gr.Number(label="Sand (%)", value=None)
                    silt_tb = gr.Number(label="Silt (%)", value=None)
                    clay_tb = gr.Number(label="Clay (%)", value=None)

                ha_tb    = gr.Number(label="Area (hectares)", value=None)
                crop_dd  = gr.Textbox(label="Main crop (e.g., maize)", value="")
                other_crop_tb = gr.Textbox(label="Other crop (optional)", value="")
                yield_tb = gr.Number(label="Last season yield (t/ha)", value=None)

                ai_btn = gr.Button("Estimate soil condition & investment")
                ai_output = gr.Textbox(
                    label="AI Soil & Investment Advice",
                    lines=12,
                )

            # ---------- Field self-assessment ----------
            with gr.Tab("Field self-assessment"):
                gr.Markdown("### Field self-assessment")
                gr.Markdown(
                    "For farmers without access to a laboratory, this tool helps you self-assess soil and field "
                    "health based on your observations. The AI gives a rough estimate using your answers, "
                    "helping you plan improvements."
                )

                color_dd = gr.Dropdown(
                    choices=["Dark brown/black", "Brown", "Light brown/sandy", "Red", "Grey"],
                    label="What color is your topsoil?",
                )
                drainage_dd = gr.Dropdown(
                    choices=[
                        "Water drains quickly",
                        "Water sits for a short time",
                        "Water sits for a long time / waterlogging",
                    ],
                    label="After heavy rain, does water sit on the field?",
                )
                cracks_dd = gr.Dropdown(
                    choices=["No visible cracks", "Small cracks", "Large wide cracks"],
                    label="When it is very dry, does the soil crack?",
                )
                crop_health_dd = gr.Dropdown(
                    choices=[
                        "Crops usually look strong and dark green",
                        "Mixed (some areas weak, some strong)",
                        "Often yellow, stunted or patchy",
                    ],
                    label="How do your crops usually look?",
                )
                lime_dd = gr.Dropdown(
                    choices=["Never", "Once", "Regularly"],
                    label="Have you ever applied lime to this field?",
                )
                next_crop_dd = gr.Textbox(
                    label="What crop do you plan to grow next?",
                    placeholder="e.g., Maize, Soybean, Groundnuts, Sunflower",
                )

                estimate_btn = gr.Button("Estimate field condition")
                estimate_out = gr.Textbox(
                    label="Estimated field condition & advice",
                    lines=10,
                )

            # ---------- Farmer Community Chat ----------
            with gr.Tab("Community Chat"):
                gr.Markdown("### Community Chat")
                gr.Markdown(
                    "In the AgriConnect Community Chat, you can exchange updates and questions with your assigned "
                    "**supporter**, **verifier**, and **investor**. Use this space to coordinate activities, ask "
                    "questions, and share updates in real time."
                )

                chat_name = gr.Textbox(label="Your name", value="")
                chat_lang = gr.Dropdown(
                    choices=["English"],
                    value="English",
                    label="Language (for translation backend)",
                )

                chat_room = gr.Dropdown(
                    choices=["Public Room", "Farmers", "Investors", "Support"],
                    value="Public Room",
                    label="Chat room",
                )

                mic = gr.Audio(
                    sources=["microphone", "upload"],
                    label="🎤 Voice message (optional)",
                    interactive=True,
                )

                chat_input = gr.Textbox(
                    label="Type your message",
                    placeholder="Type a message…",
                    lines=4,
                )
                send_btn = gr.Button("Send")
                send_mic_btn = gr.Button("Send from mic 🎤")
                speak_last_btn = gr.Button("🔊 Speak last English message")

                chat_audio = gr.Audio(
                    label="Chat audio (English)",
                    interactive=False,
                )
                chat_view = gr.Markdown("")

                test_translate_btn = gr.Button("Test translation (to English)")
                test_translate_out = gr.Markdown("")

            # ---------- Farmer Content / Knowledge Hub ----------
            with gr.Tab("Content / Knowledge Hub"):
                gr.Markdown("### Educational content")
                gr.Markdown(
                    "This section hosts educational content shared by agronomists and experienced farmers — "
                    "from soil care tips to market insights. Some materials can be unlocked via small USDC payments, "
                    "supporting the creators directly."
                )

                content_dd = gr.Dropdown(
                    choices=[
                        "soil_basics",
                        "maize_yield_boost",
                        "liming_101",
                    ],
                    label="Choose content to unlock",
                )
                payer_tb = gr.Textbox(label="Payer ID or wallet reference")
                amount_nb = gr.Number(label="Amount (USDC)", value=1.0, precision=2)
                pay_btn = gr.Button("Unlock content")
                pay_status = gr.Markdown("")
                unlocked_html = gr.HTML("")
                payments_status_x402 = gr.Markdown(visible=False)

        # =======================================================
        # INVESTOR MAIN AREA
        # =======================================================

        with investor_main:
            gr.Markdown("## 💼 Investor dashboard")

            # ---------- Investor Onboarding ----------
            with gr.Tab("Onboarding"):
                gr.Markdown("### Investor Onboarding Form")
                gr.Markdown(
                    "Tell us who you are and what kind of projects you are interested in supporting. "
                    "Your profile photo is public to farmers."
                )

                i_name = gr.Textbox(label="Full name / organisation name")
                i_email = gr.Textbox(label="Email")
                i_focus = gr.Textbox(
                    label="Investment focus / interests",
                    placeholder="Example: smallholder coffee in North-Western, soil rehab, avocado, water infrastructure…",
                )
                i_profile_photo = gr.Image(
                    label="Investor / company logo or photo",
                    type="filepath",
                )
                i_btn = gr.Button("Submit investor onboarding")
                i_out = gr.Markdown("")

                gr.Markdown("### Farmer catalog & pledges")
                farmer_list_dd = gr.Dropdown(
                    choices=list_registered_farmers() or [],
                    label="Choose a farmer to support",
                )
                refresh_cards_btn = gr.Button("🔄 Refresh farmer list")

                currency_dd = gr.Dropdown(
                    choices=["USD", "ZMW", "USDC"],
                    label="Currency",
                    value="USDC",
                )
                amount_tb = gr.Number(
                    label="Amount you wish to invest",
                    value=50,
                    precision=2,
                )
                record_btn = gr.Button("Record interest")
                record_out = gr.Textbox(visible=False)
                record_status = gr.Markdown("")
                payments_status_arc = gr.Markdown("")

            # ---------- Investor Community Chat ----------
            with gr.Tab("Community Chat"):
                gr.Markdown("### Community Chat")
                gr.Markdown(
                    "Investors can use this chat to coordinate with farmers, supporters, and verifiers. "
                    "Keep conversations respectful and focused on project success."
                )

                inv_chat_name = gr.Textbox(label="Your name", value="")
                inv_chat_lang = gr.Dropdown(
                    choices=["English"],
                    value="English",
                    label="Language (for translation backend)",
                )

                inv_chat_room = gr.Dropdown(
                    choices=["Public Room", "Investors", "Support"],
                    value="Investors",
                    label="Chat room",
                )

                inv_mic = gr.Audio(
                    sources=["microphone", "upload"],
                    label="🎤 Voice message (optional)",
                    interactive=True,
                )

                inv_chat_input = gr.Textbox(
                    label="Type your message",
                    placeholder="Type a message…",
                    lines=4,
                )
                inv_send_btn = gr.Button("Send")
                inv_send_mic_btn = gr.Button("Send from mic 🎤")
                inv_speak_last_btn = gr.Button("🔊 Speak last English message")

                inv_chat_audio = gr.Audio(
                    label="Chat audio (English)",
                    interactive=False,
                )
                inv_chat_view = gr.Markdown("")

                inv_test_translate_btn = gr.Button("Test translation (to English)")
                inv_test_translate_out = gr.Markdown("")

            # ---------- Investor Content / Knowledge Hub ----------
            with gr.Tab("Content / Knowledge Hub"):
                gr.Markdown("### Educational content")
                gr.Markdown(
                    "Browse educational content shared by agronomists and experienced farmers. "
                    "You can unlock selected materials with small USDC payments to support creators."
                )

                inv_content_dd = gr.Dropdown(
                    choices=[
                        "soil_basics",
                        "maize_yield_boost",
                        "liming_101",
                    ],
                    label="Choose content to unlock",
                )
                inv_payer_tb = gr.Textbox(label="Payer ID or wallet reference")
                inv_amount_nb = gr.Number(label="Amount (USDC)", value=1.0, precision=2)
                inv_pay_btn = gr.Button("Unlock content")
                inv_pay_status = gr.Markdown("")
                inv_unlocked_html = gr.HTML("")
                inv_payments_status_x402 = gr.Markdown(visible=False)

        # =======================================================
        # COMMUNITY CHAT LOG (hidden until role chosen)
        # =======================================================

        CHAT_LOG_CSV = DATA_DIR / "chat_log.csv"

        chatlog_group = gr.Group(visible=False)
        with chatlog_group:
            with gr.Accordion("📜 Community Chat Log", open=False):
                chatlog_info = gr.Markdown(
                    "_Shows the most recent messages across all rooms. "
                    "Click **Refresh** after sending._"
                )
                chatlog_df = gr.Dataframe(
                    headers=["time", "name", "room", "lang", "message"],
                    row_count=(5, "dynamic"),
                    interactive=False,
                    wrap=True,
                    elem_id="ac_chatlog_df",
                )
                with gr.Row():
                    refresh_chatlog_btn = gr.Button("Refresh chat log")
                    chatlog_last_updated = gr.Markdown(
                        "_🕓 Last updated: not yet loaded_"
                    )

        # =======================================================
        # CALLBACKS
        # =======================================================

        # --- Role selection: show correct main area + chat log ---
        def _choose_farmer():
            return (
                "farmer",
                False,                        # registered_state starts False
                gr.update(visible=False),     # hide landing
                gr.update(visible=True),      # show farmer_main
                gr.update(visible=False),     # hide investor_main
                gr.update(visible=True),      # show chatlog_group
            )

        def _choose_investor():
            return (
                "investor",
                False,
                gr.update(visible=False),
                gr.update(visible=False),     # hide farmer_main
                gr.update(visible=True),      # show investor_main
                gr.update(visible=True),      # show chatlog_group
            )

        role_farmer_btn.click(
            _choose_farmer,
            inputs=[],
            outputs=[role_state, registered_state, landing, farmer_main, investor_main, chatlog_group],
        )
        role_investor_btn.click(
            _choose_investor,
            inputs=[],
            outputs=[role_state, registered_state, landing, farmer_main, investor_main, chatlog_group],
        )

        # --- Farmer: save onboarding ---
        f_btn.click(
            save_farmer,
            [
                f_name, f_phone, f_region, f_crops,
                f_profile_photo, f_farm_photo,
                f_id_doc, f_title_doc, f_consent_doc,
                lang_state, translate_on,
            ],
            [f_out, registered_state],
        )

        # --- Investor: save onboarding ---
        i_btn.click(
            save_investor,
            [i_name, i_email, i_focus, i_profile_photo, lang_state, translate_on],
            [i_out, registered_state],
        )

        # --- Soil AI (farmer) ---
        def _run_soil_ai_safe(ph, oc, cec, sand, silt, clay, ha, crop, other_crop, yld):
            def _f(x):
                try:
                    return float(x)
                except Exception:
                    return 0.0

            try:
                out = run_soil_ai(
                    _f(ph), _f(oc), _f(cec),
                    _f(sand), _f(silt), _f(clay),
                    _f(ha), crop or "", other_crop or "", _f(yld),
                )
                return out or "No analysis could be made."
            except Exception as e:
                return f":warning: Soil AI error: {e}"

        ai_btn.click(
            _run_soil_ai_safe,
            [
                ph_tb, oc_tb, cec_tb,
                sand_tb, silt_tb, clay_tb,
                ha_tb, crop_dd, other_crop_tb, yield_tb,
            ],
            [ai_output],
        )

        # --- Field self-assessment (farmer) ---
        def _run_self_assessment_safe(color, drainage, cracks, crop_health, lime_use, crop):
            try:
                return run_self_assessment(color, drainage, cracks, crop_health, lime_use, crop)
            except Exception as e:
                return f":warning: Self-assessment error: {e}"

        estimate_btn.click(
            _run_self_assessment_safe,
            [color_dd, drainage_dd, cracks_dd, crop_health_dd, lime_dd, next_crop_dd],
            [estimate_out],
        )

        # --- Chat translation helper ---
        def _test_translate(text: str):
            text = (text or "").strip()
            if not text:
                return "_Type something above, then click the test button._"
            out = translate_api(text, "en")
            return f"**Translated → English:** {out}"

        # --- Chat log loader (shared) ---
        def _load_chat_log():
            """
            Read chat_log.csv (if present) and return latest messages + timestamp label.
            """
            try:
                import pandas as pd
                if not CHAT_LOG_CSV.exists():
                    ts = dt.now().strftime("🕓 Last updated: %Y-%m-%d %H:%M:%S")
                    return [], ts
                df = pd.read_csv(CHAT_LOG_CSV)

                # Tolerant column names
                cols = {c.lower(): c for c in df.columns}
                ts_col = cols.get("timestamp") or cols.get("time") or list(df.columns)[0]
                name_col = cols.get("name") or "name"
                lang_col = cols.get("lang") or cols.get("language") or "lang"
                room_col = cols.get("room") or "room"
                msg_col = cols.get("message") or cols.get("text") or "message"

                df = df[[ts_col, name_col, room_col, lang_col, msg_col]].tail(250)
                df = df.rename(columns={
                    ts_col: "time",
                    name_col: "name",
                    room_col: "room",
                    lang_col: "lang",
                    msg_col: "message",
                })
                df = df.reset_index(drop=True)
                ts = dt.now().strftime("🕓 Last updated: %Y-%m-%d %H:%M:%S")
                return df, ts
            except Exception:
                ts = dt.now().strftime("🕓 Last updated: %Y-%m-%d %H:%M:%S")
                return [], ts

        # --- Farmer chat ---
        send_btn.click(
            on_send,
            [chat_name, chat_lang, chat_input, chat_room, registered_state],
            [chat_input, chat_view],
        )
        send_btn.click(
            _load_chat_log,
            inputs=None,
            outputs=[chatlog_df, chatlog_last_updated],
        )

        send_mic_btn.click(
            on_send_mic,
            [chat_name, chat_lang, mic, chat_room, registered_state],
            [mic, chat_view],
        )
        send_mic_btn.click(
            _load_chat_log,
            inputs=None,
            outputs=[chatlog_df, chatlog_last_updated],
        )

        speak_last_btn.click(
            speak_last_chat_en,
            None,
            [chat_audio],
        )
        test_translate_btn.click(
            _test_translate,
            [chat_input],
            [test_translate_out],
        )

        # --- Investor chat ---
        inv_send_btn.click(
            on_send,
            [inv_chat_name, inv_chat_lang, inv_chat_input, inv_chat_room, registered_state],
            [inv_chat_input, inv_chat_view],
        )
        inv_send_btn.click(
            _load_chat_log,
            inputs=None,
            outputs=[chatlog_df, chatlog_last_updated],
        )

        inv_send_mic_btn.click(
            on_send_mic,
            [inv_chat_name, inv_chat_lang, inv_mic, inv_chat_room, registered_state],
            [inv_mic, inv_chat_view],
        )
        inv_send_mic_btn.click(
            _load_chat_log,
            inputs=None,
            outputs=[chatlog_df, chatlog_last_updated],
        )

        inv_speak_last_btn.click(
            speak_last_chat_en,
            None,
            [inv_chat_audio],
        )
        inv_test_translate_btn.click(
            _test_translate,
            [inv_chat_input],
            [inv_test_translate_out],
        )

        # --- Manual chat-log refresh ---
        refresh_chatlog_btn.click(
            _load_chat_log,
            inputs=None,
            outputs=[chatlog_df, chatlog_last_updated],
        )

        # Also populate once on load (even though it's hidden initially)
        demo.load(
            _load_chat_log,
            inputs=None,
            outputs=[chatlog_df, chatlog_last_updated],
        )

        # --- Investor: refresh farmer list & record pledge ---
        def _refresh_farmers():
            refreshed = list_registered_farmers() or []
            return gr.update(choices=refreshed)

        refresh_cards_btn.click(
            _refresh_farmers,
            inputs=None,
            outputs=[farmer_list_dd],
        )

        def _record_and_optionally_pay(i_name_val, farmer_choice, amount_val, currency_val):
            out = record_pledge(i_name_val, farmer_choice, amount_val, currency_val)
            status = f"✅ Interest recorded: {amount_val} {currency_val} for {farmer_choice}"
            return out, status

        record_btn.click(
            _record_and_optionally_pay,
            [i_name, farmer_list_dd, amount_tb, currency_dd],
            [record_out, record_status],
        )
        record_btn.click(
            lambda _, s: s,
            [record_out, record_status],
            [payments_status_arc],
        )

        # --- Content unlock (farmer) ---
        def _unlock_and_broadcast(slug, payer, amount):
            try:
                status_md, unlocked = unlock_content_via_worker(slug, payer, amount)
                short = f"Content '{slug}' unlock attempt by {payer}: see status above."
                return status_md, unlocked, short
            except Exception as e:
                err = f":warning: x402 unlock error: {e}"
                return err, gr.update(visible=False), err

        pay_btn.click(
            _unlock_and_broadcast,
            [content_dd, payer_tb, amount_nb],
            [pay_status, unlocked_html, payments_status_x402],
        )

        # --- Content unlock (investor) ---
        inv_pay_btn.click(
            _unlock_and_broadcast,
            [inv_content_dd, inv_payer_tb, inv_amount_nb],
            [inv_pay_status, inv_unlocked_html, inv_payments_status_x402],
        )

        # =======================================================
# FOOTER / INFO TABS (small text section)
# =======================================================

        with gr.Accordion("🌿 About AgriConnect", open=False):
            gr.Markdown("""
            **AgriConnect** is built around three principles:
            - 🌾 **Climate-smart farming:** promoting sustainable soil management and regenerative practices.  
            - 🔍 **Transparent verification:** every project is verified through independent auditors and traceable data.  
            - 💰 **Real-world finance:** linking digital pledges and escrow payments to tangible farm outcomes.

            _Verification method:_ Each farmer submission is reviewed by an independent verifier before funding is released.  
            _Version:_ Beta release — AgriConnect (November 2025)  
            """)



    return demo


app = create_app()

if __name__ == "__main__":
    app.queue().launch()
