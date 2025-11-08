from agri_onboarding.utils_text import labels_list as _labels_list
# --- code lookup (robust to i18n package missing) ---
from agri_onboarding.utils_ai import on_send, on_send_mic

try:
    from agri_onboarding.i18n import LABEL_TO_CODE  # preferred
except Exception:
    from agri_onboarding.utils_text import LANG_CODE as LABEL_TO_CODE  # fallback


def _code_for_label(lbl: str) -> str:
    try:
        return (LABEL_TO_CODE or {}).get(lbl or "English", "en")
    except Exception:
        return "en"


# --- i18n helpers (local fallbacks for chat) ---
try:
    # If you have a canonical list in your i18n package, use it
    from agri_onboarding.i18n import SUPPORTED as I18N_SUPPORTED
except Exception:
    I18N_SUPPORTED = []


def build_chat_tab(grmod, T, SUPPORTED, private_choices_provider, registered_state):
    labels = _labels_list(SUPPORTED or I18N_SUPPORTED)

    # 🔧 Normalize in case it's a list of (label, code) pairs
    if labels and isinstance(labels[0], (list, tuple)):
        labels = [lbl for (lbl, *_) in labels]

    default_label = labels[0] if labels else "English"
    code = _code_for_label(default_label)

    with grmod.Column() as root:
        # 🧾 Title + notice for Community Chat
        chat_title = grmod.Markdown(f"### {T('chat.title', code)}")
        chat_notice = grmod.Markdown(T("chat.notice", code))

        # Public chat
        chat_name = grmod.Textbox(label=T("full_name", code), value="")
        chat_lang = grmod.Dropdown(
            choices=labels,
            value=default_label,
            label=T("language", code)
        )

        chat_room = grmod.Dropdown(
            choices=["Public Room", "Farmers", "Investors", "Support"],
            value="Public Room",
            label=T("chat.title", code),
        )

        # ✅ Microphone input for voice messages
        mic = grmod.Audio(
            sources=["microphone", "upload"],
            label=T("chat.mic", "en"),  # you can switch to `code` once key exists in all langs
            interactive=True,
        )

        chat_input = grmod.Textbox(
            label=T("chat.title", code),
            placeholder=T("chat.input.placeholder", code),
            lines=4,
        )
        send_btn = grmod.Button(T("chat.send", code))
        send_mic_btn = grmod.Button(T("chat.send", code) + " 🎤")   # (optional, not wired)
        speak_last_btn = grmod.Button(T("chat.voice_tools", code))  # (optional, wired in app.py)

        # 🔊 audio output for TTS of last English message
        chat_audio_label = T("chat.audio.label", code)
        chat_audio = grmod.Audio(
            label=chat_audio_label or "Chat audio (English)",
            interactive=False,
        )

        chat_view = grmod.Markdown("")

        # ---- Wire up chat interactions (correct component names) ----
        send_btn.click(
            fn=on_send,
            inputs=[chat_name, chat_lang, chat_input, chat_room, registered_state],
            outputs=[chat_input, chat_view],
        )

        mic.change(
            fn=on_send_mic,
            inputs=[chat_name, chat_lang, mic, chat_room, registered_state],
            outputs=[mic, chat_view],
        )

        # Private chat (UI only; wire later if you like)
        pm_recipient = grmod.Dropdown(
            choices=private_choices_provider(),
            label=T("chat.private_chat.recipient", code),
        )
        pm_input = grmod.Textbox(
            label=T("chat.private_chat.title", code),
            placeholder=T("chat.input.placeholder", code),
        )
        pm_send = grmod.Button(T("chat.send_private", code))
        pm_view = grmod.Markdown("")

        test_translate_btn = grmod.Button(T("chat.test_translation", code))
        test_translate_out = grmod.Markdown("")

    return {
        "root": root,
        "chat_title": chat_title,          # ✅ new: explicit title component
        "chat_notice": chat_notice,        # ✅ notice already added
        "chat_name": chat_name,
        "chat_lang": chat_lang,
        "chat_room": chat_room,
        "mic": mic,
        "chat_input": chat_input,
        "send_btn": send_btn,
        "send_mic_btn": send_mic_btn,
        "speak_last_btn": speak_last_btn,
        "chat_audio": chat_audio,
        "chat_view": chat_view,
        "pm_recipient": pm_recipient,
        "pm_input": pm_input,
        "pm_send": pm_send,
        "pm_view": pm_view,
        "test_translate_btn": test_translate_btn,
        "test_translate_out": test_translate_out,
    }
