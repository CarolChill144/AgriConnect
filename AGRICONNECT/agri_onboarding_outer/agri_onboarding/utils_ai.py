# utils/utils_ai.py
# ------------------------------------------------------------
# AI helpers for AgriConnect:
# - translation (now via Cloudflare Worker → AIMLAPI → Meta Llama)
# - transcription (mic → text)
# - text-to-speech (ElevenLabs, multilingual) + Worker proxy fallback
# - soil AI / self-assessment stubs
# - community chat helpers
# - micropayments (call Cloudflare Worker from app.py)
# ------------------------------------------------------------

import os
import json
import uuid
import time
try:
    import requests
except Exception:
    requests = None
import gradio as gr
from datetime import datetime
from agri_onboarding.soil_model_utils import estimate_soil_properties, format_estimate_as_text

# ---- Chat persistence (JSONL) + in-memory buffer ----
from collections import deque

CHAT_DIR = "data"
os.makedirs(CHAT_DIR, exist_ok=True)

# Persistent JSONL log (still saved to disk)
CHAT_LOG = os.path.join(CHAT_DIR, "chat_log.jsonl")

# NEW: CSV mirror for the UI table in app.py
CHAT_LOG_CSV = os.path.join(CHAT_DIR, "chat_log.csv")

# Fast in-memory cache for the current session
CHAT_BUFFER = deque(maxlen=1000)  # keeps last 1000 messages for quick UI updates


# --------- PDF helper (robust, works on Spaces) ----------
def save_text_as_pdf(text: str, filename_prefix: str = "AgriConnect_Report") -> str:
    """
    Returns a path to a generated PDF (under /tmp so it works on Hugging Face).
    Tries reportlab, then fpdf. Falls back to a .txt if neither is installed.
    """
    import os, time
    safe_prefix = "".join(c for c in filename_prefix if c.isalnum() or c in ("_", "-")) or "AgriConnect_Report"
    out_path_pdf = f"/tmp/{safe_prefix}_{int(time.time())}.pdf"

    # 1) Try reportlab (best quality)
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        from reportlab.lib.units import mm
        from reportlab.lib.utils import simpleSplit

        c = canvas.Canvas(out_path_pdf, pagesize=A4)
        W, H = A4
        x, y = 20 * mm, H - 25 * mm
        title = "AgriConnect — AI Soil Report / Investment Notes"
        c.setFont("Helvetica-Bold", 14); c.drawString(x, y, title); y -= 10 * mm
        c.setFont("Helvetica", 11)

        # wrap long text
        for line in text.splitlines() or ["(empty)"]:
            for chunk in simpleSplit(line, "Helvetica", 11, W - 40 * mm):
                if y < 20 * mm:
                    c.showPage()
                    y = H - 20 * mm
                    c.setFont("Helvetica", 11)
                c.drawString(x, y, chunk)
                y -= 6 * mm
        c.save()
        return out_path_pdf
    except Exception:
        pass

    # 2) Try fpdf
    try:
        from fpdf import FPDF
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", size=12)
        for line in text.splitlines() or ["(empty)"]:
            pdf.multi_cell(0, 8, txt=line)
        pdf.output(out_path_pdf)
        return out_path_pdf
    except Exception:
        pass

    # 3) Fallback to .txt (still downloadable)
    out_txt = out_path_pdf.replace(".pdf", ".txt")
    with open(out_txt, "w", encoding="utf-8") as f:
        f.write(text or "(empty)")
    return out_txt


# --- Global offline toggle (for HF Spaces without outbound net) ---
AGRI_OFFLINE = os.getenv("AGRI_OFFLINE", "").strip().lower() in ("1", "true", "yes")

# Worker info (we use it for payments AND optionally for translation/tts)
WORKER_URL = os.getenv(
    "AGRICONNECT_WORKER_URL",
    "https://agriconnect-payments-worker.carolchilufya144.workers.dev/",
)
WORKER_SECRET = os.getenv("AGRICONNECT_WORKER_SECRET", "")

# Allow a dedicated translate proxy if you want to split traffic later
TRANSLATE_WORKER_URL = os.getenv("TRANSLATE_WORKER_URL", WORKER_URL)

# ============================================================
# 1. TRANSLATION  ✅ UPDATED
# ============================================================

def _translate_via_worker(text: str, target_lang: str = "en") -> str | None:
    """
    Try to call our Cloudflare Worker /translate endpoint.
    Worker side is already locked to Meta/AIMLAPI, so we don't pass model names here.
    """
    if AGRI_OFFLINE:
        # No network on this runtime → skip
        return None

    if not TRANSLATE_WORKER_URL:
        return None

    if requests is None:
        # behave as offline if requests isn't available
        return None

    url = TRANSLATE_WORKER_URL.rstrip("/") + "/translate"
    headers = {"content-type": "application/json"}
    if WORKER_SECRET:
        headers["x-agri-secret"] = WORKER_SECRET

    payload = {
        "text": text,
        "target_lang": target_lang or "en",
    }

    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=10)
        if resp.status_code != 200:
            return None
        data = resp.json()
        # AIMLAPI-style response: choices[0].message.content
        if isinstance(data, dict):
            # v1/chat/completions style
            choices = data.get("choices") or []
            if choices and "message" in choices[0]:
                return choices[0]["message"].get("content", "").strip()
            # or simple echo
            if "text" in data:
                return str(data["text"]).strip()
        return None
    except Exception:
        return None


def translate_api(text: str, target_lang: str = "en") -> str:
    """
    Main translation function used everywhere in the app.
    1. Try Cloudflare Worker → Meta translation.
    2. If it fails, fall back to the old fake translation so UI never crashes.
    """
    if not text:
        return ""
    target_lang = (target_lang or "en").lower()

    # 1) try real Worker
    worker_answer = _translate_via_worker(text, target_lang)
    if worker_answer:
        return worker_answer

    # 2) fallback — don't break chat if Worker is down or offline
    if target_lang in ("en", "english"):
        return text
    return f"[{target_lang}] {text}"


# ============================================================
# 2. TRANSCRIPTION (MIC → TEXT)
# ============================================================

def transcribe_audio_bytes(audio_path: str, lang: str = "en") -> str:
    """
    Transcribe speech from a local audio file.
    Primary: call Cloudflare Worker → AIMLAPI/Whisper.
    Fallback: local whisper if available.
    Last fallback: mock string for smoke tests.
    """
    if not audio_path or not os.path.exists(audio_path):
        return ""

    try:
        # === Primary: Cloudflare Worker ===
        worker_url = os.getenv("WORKER_TRANSCRIBE_URL", "").strip()
        if worker_url and requests is not None:
            with open(audio_path, "rb") as f:
                files = {"file": (os.path.basename(audio_path), f, "audio/wav")}
                data = {"lang": lang}
                r = requests.post(worker_url, files=files, data=data, timeout=25)
                if r.status_code == 200:
                    try:
                        j = r.json()
                        if isinstance(j, dict) and "text" in j:
                            return (j["text"] or "").strip()
                        if isinstance(j, str):
                            return j.strip()
                    except Exception:
                        return (r.text or "").strip()

        # === Fallback: local Whisper ===
        try:
            import whisper
            model = whisper.load_model("tiny")
            result = model.transcribe(audio_path, language=lang)
            return (result.get("text") or "").strip()
        except Exception:
            pass

        # === Final mock fallback ===
        return f"(transcribed speech from {os.path.basename(audio_path)})"

    except Exception as e:
        return f":warning: Transcription error: {e}"


# ============================================================
# Helper: resolve language labels or codes for mic/chat flows
# ============================================================

def _lang_code_from_label_or_code(label_or_code: str) -> str:
    """
    Accepts either a human label like 'Bemba' or a code like 'bemba' and returns a code.
    Tries i18n first, then utils_text, then a tiny built-in map.
    """
    try:
        from agri_onboarding.i18n import LABEL_TO_CODE as _L2C
        if label_or_code in _L2C:   # label → code
            return _L2C[label_or_code]
    except Exception:
        pass

    try:
        from agri_onboarding.utils_text import SUPPORTED
        if isinstance(SUPPORTED, dict):
            if label_or_code in SUPPORTED:
                return label_or_code
            for c, lbl in SUPPORTED.items():
                if lbl == label_or_code:
                    return c
        else:
            for lbl, c in SUPPORTED:
                if label_or_code == lbl or label_or_code == c:
                    return c
    except Exception:
        pass

    fallback = {
        "English": "en", "Bemba": "bemba", "Nyanja/Chichewa": "nyanja",
        "Lunda (North-Western)": "lunda", "Lozi (Silozi)": "lozi",
        "Tonga (Zambia)": "tonga", "Nederlands (Dutch)": "nl",
        "en": "en", "bemba": "bemba", "nyanja": "nyanja", "lunda": "lunda",
        "lozi": "lozi", "tonga": "tonga", "nl": "nl",
    }
    return fallback.get(label_or_code, "en")


# ============================================================
# Mic send handler (audio → text → chat)
# ============================================================

def on_send_mic(name: str, lang_label_or_code: str, audio_path: str, room: str, is_registered: bool):
    """
    Mic flow:
      1) Transcribe audio to text
      2) Reuse on_send(...) to append/save & render
      3) Reset mic input and return updated chat view
    """
    try:
        code = _lang_code_from_label_or_code(lang_label_or_code)
        text = transcribe_audio_bytes(audio_path, code).strip() if audio_path else ""

        if not text:
            # Reset mic, keep chat, show a tiny notice inline
            md = render_chat_markdown([{
                "name": name or "Unknown",
                "lang": code,
                "room": room or "Public Room",
                "text": "_(no speech detected)_"
            }]) if 'render_chat_markdown' in globals() else "_(no speech detected)_"
            return gr.update(value=None), md

        # Delegate all logging/markdown to the same on_send used by text messages
        reset_text, chat_md = on_send(name, code, text, room, is_registered)

        # For mic, reset the Audio input instead of the Textbox
        return gr.update(value=None), chat_md

    except Exception as e:
        # Reset mic; show error in the chat panel
        return gr.update(value=None), f":warning: Mic send error: {e}"

# ============================================================
# 3. TEXT-TO-SPEECH (ELEVENLABS, MULTILINGUAL)
# ============================================================

ELEVEN_API_KEY = os.getenv("ELEVEN_API_KEY", "")
ELEVEN_VOICE_ID = os.getenv("ELEVEN_VOICE_ID", "")  # set in HF/Cloud env

def _call_worker_tts(text: str, voice_id: str | None = None) -> str | None:
    """
    Worker-proxied TTS fallback: POST /tts {text, voice_id?, model_id?}
    Returns local mp3 path if Worker streams back audio (base64 or binary).
    """
    if AGRI_OFFLINE:
        return None
    if not WORKER_URL:
        return None
    if requests is None:
        return None

    url = WORKER_URL.rstrip("/") + "/tts"
    headers = {}
    if WORKER_SECRET:
        headers["x-agri-secret"] = WORKER_SECRET

    payload = {
        "text": text,
        "voice_id": voice_id or ELEVEN_VOICE_ID or "21m00Tcm4TlvDq8ikWAM",
        "model_id": "eleven_multilingual_v2",
        "format": "mp3_44100_128",
    }

    try:
        r = requests.post(url, json=payload, headers=headers, timeout=20)
        if r.status_code != 200:
            return None

        # Support either binary audio or json {audio_b64: "..."}
        ctype = r.headers.get("content-type", "")
        out_path = f"/tmp/tts_{uuid.uuid4().hex}.mp3"

        if ctype.startswith("audio/"):
            with open(out_path, "wb") as f:
                f.write(r.content)
            return out_path

        # json base64 shape
        data = r.json()
        b64 = data.get("audio_b64")
        if b64:
            import base64
            with open(out_path, "wb") as f:
                f.write(base64.b64decode(b64))
            return out_path

        return None
    except Exception:
        return None


def _call_elevenlabs_tts(text: str, voice_id: str | None = None) -> str | None:
    """
    Low-level ElevenLabs call.
    Returns path to a local MP3 file that Gradio can play.
    """
    if not text:
        return None

    # If native key isn’t available (or we’re offline), try Worker proxy
    if not ELEVEN_API_KEY or AGRI_OFFLINE:
        return _call_worker_tts(text, voice_id=voice_id)

    voice_id = voice_id or ELEVEN_VOICE_ID
    if not voice_id:
        # still allow a default test voice (ElevenLabs usually needs an ID)
        return _call_worker_tts(text, voice_id=None)

    if requests is None:
        # if requests isn't available in this environment, fall back as well
        return _call_worker_tts(text, voice_id=voice_id)

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": ELEVEN_API_KEY,
        "accept": "audio/mpeg",
        "content-type": "application/json",
    }
    payload = {
        "text": text,
        # multilingual model → works with Bemba/Nyanja/Nyanja-as-Bantu-ish
        "model_id": "eleven_multilingual_v2",
    }

    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=20)
        if resp.status_code != 200:
            # fallback to Worker proxy if direct fails
            return _call_worker_tts(text, voice_id=voice_id)

        out_path = f"/tmp/tts_{uuid.uuid4().hex}.mp3"
        with open(out_path, "wb") as f:
            f.write(resp.content)
        return out_path
    except Exception:
        # fallback to Worker if direct call errors
        return _call_worker_tts(text, voice_id=voice_id)


def tts_elevenlabs_en(text: str) -> str | None:
    """
    Backwards-compatible name for app.py — speaks in English
    (or whatever voice the env is set to).
    """
    return _call_elevenlabs_tts(text, voice_id=ELEVEN_VOICE_ID)

def _read_last_chat_message() -> dict | None:
    """
    Read the last JSON line from CHAT_LOG.
    Back-compat: accepts old keys (ts, text, text_en) and normalizes to:
      {"timestamp": "...", "name": "...", "room": "...", "lang": "en",
       "message": "...", "message_en": "..."}
    """
    if not os.path.exists(CHAT_LOG):
        return None
    last = None
    with open(CHAT_LOG, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except Exception:
                continue
            last = obj

    if not last:
        return None

    # ---- normalize old → new keys
    if "message" not in last and "text" in last:
        last["message"] = last.get("text") or ""
    if "message_en" not in last and "text_en" in last:
        last["message_en"] = last.get("text_en") or ""
    if "timestamp" not in last and "ts" in last:
        last["timestamp"] = last.get("ts")

    return last


def speak_last_chat_en() -> str | None:
    """
    Speak the last chat message (prefers English if available).
    """
    last_msg = _read_last_chat_message()
    if not last_msg:
        return None
    text = last_msg.get("message_en") or last_msg.get("message") or ""
    if not text:
        return None
    return tts_elevenlabs_en(text)


def speak_last_chat_in_lang(lang: str = "en") -> str | None:
    """
    Speak the last chat message in a target language (translates if needed).
    """
    last_msg = _read_last_chat_message()
    if not last_msg:
        return None
    text = last_msg.get("message") or ""
    if not text:
        return None
    if lang and lang != "en":
        text = translate_api(text, lang)
    return _call_elevenlabs_tts(text)

# ============================================================
# 4. SOIL AI + SELF-ASSESSMENT
# ============================================================

def run_soil_ai(
    ph,
    oc,
    cec,
    sand,
    silt,
    clay,
    hectares,
    crop,
    other_crop,
    last_yield,
):
    """
    This is the function your 'Soil & Investment Analysis' tab calls.
    Keep it robust — if user leaves fields blank, don't crash.
    """
    # safe parsing
    def _to_float(v, default=0.0):
        try:
            return float(v)
        except Exception:
            return default

    ph_val = _to_float(ph, 0.0)
    oc_val = _to_float(oc, 0.0)
    cec_val = _to_float(cec, 0.0)
    ha_val = _to_float(hectares, 1.0)

    crop_name = other_crop.strip() if (crop == "Other (please specify below)" and other_crop) else crop

    # naive soil health score
    score = 50
    if 5.5 <= ph_val <= 6.8:
        score += 15
    if oc_val >= 1.5:
        score += 10
    if cec_val >= 10:
        score += 10
    score = max(0, min(100, score))

    # rehab budget estimate (very rough, demo-level)
    # say 180 USD/ha equivalent
    rehab_usd_per_ha = 180
    total_rehab = rehab_usd_per_ha * ha_val

    # build report
    report = [
        f"🧪 **Soil health score (rough):** {score}/100",
        f"🌾 **Target crop:** {crop_name}",
        f"📐 **Hectares to improve:** {ha_val}",
        f"💰 **Estimated rehab budget:** ~USD {total_rehab:,.2f}",
        "",
        "Notes:",
        "- This is a non-lab estimate. Please submit lab results where possible.",
        "- Budget includes lime + organic matter inputs + basic fertilizer correction.",
        "- Investors will see VERIFIED farmers first.",
    ]
    return "\n".join(report)


def run_self_assessment(*args, **kwargs) -> str:
    """
    Flexible wrapper for the Field Self-Assessment button.
    Accepts either:
      • run_self_assessment({"color": "...", "drainage": "...", "cracks": "...",
                             "crop_health": "...", "lime_use": "...", "crop": "..."})
      • run_self_assessment(color, drainage, cracks, crop_health, lime_use, crop)
      • run_self_assessment from a list of UI values in any order; we auto-detect.
    Returns a human-readable multiline string for a Textbox/Markdown.
    """
    # 1) If kwargs already has keys, prefer that.
    keys = {"color", "drainage", "cracks", "crop_health", "lime_use", "crop"}
    if any(k in kwargs for k in keys):
        answers = {k: kwargs.get(k) for k in keys}
        est = estimate_soil_properties(answers)
        return format_estimate_as_text(est)

    # 2) If a single dict was passed as first arg.
    if len(args) == 1 and isinstance(args[0], dict):
        est = estimate_soil_properties(args[0])
        return format_estimate_as_text(est)

    # 3) If exactly six positional values in canonical order.
    if len(args) == 6:
        color, drainage, cracks, crop_health, lime_use, crop = args
        answers = {
            "color": color, "drainage": drainage, "cracks": cracks,
            "crop_health": crop_health, "lime_use": lime_use, "crop": crop,
        }
        est = estimate_soil_properties(answers)
        return format_estimate_as_text(est)

    # 4) Auto-detect from a bag of values (robust to UI wiring order).
    #    We classify by option vocabularies.
    def norm(x):
        return (str(x or "")).strip().lower()

    COLORS = {"red", "brown", "black", "grey", "gray"}
    YESNO = {"yes", "no", "sometimes", "slightly"}
    HEALTH = {"stunted", "yellowish", "healthy"}

    answers = {"color": None, "drainage": None, "cracks": None,
               "crop_health": None, "lime_use": None, "crop": None}

    remaining = []
    for v in args:
        s = norm(v)
        if not s:
            continue
        if s in COLORS and answers["color"] is None:
            answers["color"] = v
        elif s in {"yes", "no", "sometimes"} and answers["drainage"] is None:
            answers["drainage"] = v
        elif s in {"yes", "no", "slightly"} and answers["cracks"] is None:
            answers["cracks"] = v
        elif s in HEALTH and answers["crop_health"] is None:
            answers["crop_health"] = v
        elif s in {"yes", "no"} and answers["lime_use"] is None:
            answers["lime_use"] = v
        else:
            remaining.append(v)

    # Whatever is left is likely the crop name
    if answers["crop"] is None and remaining:
        answers["crop"] = remaining[-1]

    # If still too little info, return a friendly nudge.
    filled = [answers[k] for k in answers if answers[k]]
    if not filled:
        return ("Please answer the field questions above, then click the button.\n"
                "Tip: set soil color, drainage, cracks, crop health, lime use, and crop.")

    est = estimate_soil_properties(answers)
    return format_estimate_as_text(est)

# ============================================================
# 5. CHAT HELPERS  (standardized schema)
# ============================================================

def build_chat_record(name: str, lang: str, message: str, message_en: str,
                      room: str = "Public Room") -> dict:
    return {
        "timestamp": datetime.utcnow().isoformat(),
        "name": name or "Guest",
        "room": room or "Public Room",
        "lang": (lang or "en"),
        "message": message or "",
        "message_en": message_en or "",
    }

def _append_chat_mem(ts: str, name: str, room: str, lang: str, message: str, message_en: str = ""):
    CHAT_BUFFER.append({
        "timestamp": ts,
        "name": name or "Guest",
        "room": room or "Public Room",
        "lang": (lang or "en"),
        "message": message or "",
        "message_en": message_en or "",
    })

def _append_chat_file(ts: str, name: str, room: str, lang: str, message: str, message_en: str = ""):
    rec = {
        "timestamp": ts,
        "name": name or "Guest",
        "room": room or "Public Room",
        "lang": (lang or "en"),
        "message": message or "",
        "message_en": message_en or "",
    }
    # JSONL (existing)
    with open(CHAT_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    # NEW: CSV mirror for the UI Dataframe
    try:
        _append_chat_csv(ts, name, room, lang, message)
    except Exception:
        pass

def _append_chat_csv(ts: str, name: str, room: str, lang: str, message: str):
    import csv
    first = not os.path.exists(CHAT_LOG_CSV)
    with open(CHAT_LOG_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if first:
            w.writerow(["timestamp", "name", "room", "lang", "message"])
        w.writerow([ts, name or "Guest", room or "Public Room", lang or "en", message or ""])


def get_chat_rows(room: str | None = None, limit: int = 250):
    """
    Returns [[time, name, room, lang, message], ...] from the JSONL file.
    Falls back to the in-memory buffer if the file is missing/empty.
    """
    rows = []
    if os.path.exists(CHAT_LOG):
        try:
            with open(CHAT_LOG, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    if room and obj.get("room") != room:
                        continue
                    rows.append([
                        obj.get("timestamp") or "",
                        obj.get("name") or "Guest",
                        obj.get("room") or "",
                        obj.get("lang") or "en",
                        obj.get("message") or "",     # show original in the grid
                    ])
        except Exception:
            pass

    if not rows and CHAT_BUFFER:
        for rec in CHAT_BUFFER:
            if room and rec.get("room") != room:
                continue
            rows.append([
                rec.get("timestamp") or "",
                rec.get("name") or "Guest",
                rec.get("room") or "",
                rec.get("lang") or "en",
                rec.get("message") or "",
            ])

    return rows[-limit:]

def render_chat_markdown(room: str = "Public Room") -> str:
    """
    Read chat log and return Markdown for Gradio.
    Prefers English if message_en exists; otherwise shows original.
    """
    if not os.path.exists(CHAT_LOG):
        return "_No messages yet._"

    lines = []
    with open(CHAT_LOG, "r", encoding="utf-8") as f:
        for line in f:
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if obj.get("room") != room:
                continue
            nm   = obj.get("name") or "Guest"
            lang = obj.get("lang") or "en"
            txt  = obj.get("message_en") or obj.get("message") or ""
            lines.append(f"**{nm}** ({lang}): {txt}")

    if not lines:
        return "_No messages yet._"
    return "\n\n".join(lines)

def on_send(name, lang, text, room, registered_state):
    """
    Text send handler used by Gradio .click(...)
    Returns: (cleared_textbox_value, markdown_chat_view)
    """
    # If user isn't registered, don't log—just render the current view
    if not registered_state:
        return "", render_chat_markdown(room)

    # Normalize language and message
    code = _lang_code_from_label_or_code(lang)
    message = (text or "").strip()
    if not message:
        return "", render_chat_markdown(room)

    # English copy for moderation/search; noop if already English
    message_en = translate_api(message, "en") if code not in ("English", "en") else message

    # Build record and persist to CSV/JSONL
    rec = build_chat_record(name, code, message, message_en, room=room)
    _append_chat_file(rec["timestamp"], rec["name"], rec["room"], rec["lang"],
                      rec["message"], rec.get("message_en", ""))
    # keep compatibility if you use the mem log elsewhere
    try:
        _append_chat_mem(rec["timestamp"], rec["name"], rec["room"], rec["lang"],
                         rec["message"], rec.get("message_en", ""))
    except Exception:
        pass

    # Clear textbox + refresh chat view
    return "", render_chat_markdown(room)


def on_send_mic(name, lang, audio_path, room, registered_state):
    """
    Transcribe mic audio, translate to English (if needed), and log.
    Returns: (reset_mic_update, markdown_chat_view)
    """
    if not registered_state:
        # Not registered? Just render current chat and do nothing.
        return gr.update(value=None), render_chat_markdown(room or "Public Room")

    # Normalize language (accepts 'Bemba', 'Lozi (Silozi)', 'en', etc.)
    code = _lang_code_from_label_or_code(lang)

    # 1) Transcribe
    message = transcribe_audio_bytes(audio_path, lang=code) or ""

    # 1a) If nothing was detected, reset mic and just re-render the room
    if not message.strip():
        return gr.update(value=None), render_chat_markdown(room or "Public Room")

    # 2) Translate to English for the log (if needed)
    message_en = translate_api(message, "en") if code not in ("English", "en") else message

    # 3) Build record and persist (JSONL + memory; CSV if you added _append_chat_csv)
    rec = build_chat_record(name, code, message, message_en, room=room)

    _append_chat_file(rec["timestamp"], rec["name"], rec["room"], rec["lang"],
                      rec["message"], rec.get("message_en", ""))

    _append_chat_mem(rec["timestamp"], rec["name"], rec["room"], rec["lang"],
                     rec["message"], rec.get("message_en", ""))

    # If you're mirroring to CSV too:
    # _append_chat_csv(rec["timestamp"], rec["name"], rec["room"], rec["lang"], rec["message"])

    # 4) Reset the mic input and refresh the chat panel
    return gr.update(value=None), render_chat_markdown(room or "Public Room")


# ============================================================
# X. REPORT EXPORT (no external deps)  — advanced writer
# (Renamed funcs to avoid clashing with the simple save_text_as_pdf above)
# ============================================================

def _escape_pdf_text(s: str) -> str:
    # Escape parentheses and backslashes for PDF literal strings
    return (s or "").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

def _write_minimal_pdf(path: str, title: str, lines: list[str]) -> None:
    """
    Very small PDF writer (1+ pages, basic text). No images, no styling.
    Each page prints up to ~48 lines (12pt) with 14pt leading.
    """
    # Page geometry
    page_w, page_h = 595, 842  # A4 (approx) in points
    left, top = 50, 770
    font_size = 12
    leading = 14
    max_lines_per_page = 48

    # Split into pages
    pages = [lines[i:i + max_lines_per_page] for i in range(0, len(lines), max_lines_per_page)] or [[]]

    # Build objects
    objects = []
    xref = []
    def add_obj(b: bytes):
        offset = sum(len(o) for o in objects) + len(b"%PDF-1.4\n")
        xref.append(offset)
        objects.append(b)

    # 1) Fonts (Helvetica)
    font_obj_num = 1
    add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\n")

    # 2) Page contents streams (one per page)
    content_obj_nums = []
    for page in pages:
        # Build content stream
        stream = "BT\n/F1 {} Tf\n".format(font_size)
        stream += f"{left} {top} Td\n"
        stream += "1 0 0 1 0 0 Tm\n"
        stream += "14 TL\n"  # leading
        first = True
        for line in page:
            txt = _escape_pdf_text(line)
            if first:
                stream += f"({txt}) Tj\n"
                first = False
            else:
                stream += f"T* ({txt}) Tj\n"
        stream += "ET\n"
        stream_bytes = stream.encode("latin-1", errors="replace")
        content = b"<< /Length %d >>\nstream\n" % len(stream_bytes) + stream_bytes + b"\nendstream\n"
        content_obj_nums.append(len(xref) + 2)  # predict number after adding font
        add_obj(content)

    # 3) Pages (list of /Page)
    pages_obj_num = len(xref) + 2
    kids = []
    for i, _ in enumerate(pages):
        kids.append(len(xref) + 3 + i)  # will be assigned as we add page objects

    # 4) Page objects
    page_obj_nums = []
    for i, content_num in enumerate(content_obj_nums):
        page_num = len(xref) + 2  # next object number
        page_obj_nums.append(page_num)
        add_obj(f"<< /Type /Page /Parent {pages_obj_num} 0 R /MediaBox [0 0 {page_w} {page_h}] /Contents {content_num} 0 R /Resources << /Font << /F1 {font_obj_num} 0 R >> >> >>\n".encode())
    # 5) Pages dictionary
    kids_refs = " ".join(f"{n} 0 R" for n in page_obj_nums)
    add_obj(f"<< /Type /Pages /Kids [ {kids_refs} ] /Count {len(page_obj_nums)} >>\n".encode())

    # 6) Catalog
    catalog_obj_num = len(xref) + 2
    add_obj(f"<< /Type /Catalog /Pages {pages_obj_num} 0 R >>\n".encode())

    # Write file
    with open(path, "wb") as f:
        f.write(b"%PDF-1.4\n")
        for o in objects:
            f.write(f"{xref[objects.index(o)]+1} 0 obj\n".encode())  # object numbers are 1-based here
            f.write(o)
            f.write(b"endobj\n")
        # xref table
        xref_start = f.tell()
        f.write(b"xref\n")
        f.write(f"0 {len(objects)+1}\n".encode())
        f.write(b"0000000000 65535 f \n")
        offset = len(b"%PDF-1.4\n")
        running = 0
        for o in objects:
            entry_offset = offset + running
            f.write(f"{entry_offset:010d} 00000 n \n".encode())
            running += len(o) + len(b"endobj\n") + len(f"{xref[objects.index(o)]+1} 0 obj\n".encode())
        # trailer
        f.write(b"trailer\n")
        f.write(f"<< /Size {len(objects)+1} /Root {catalog_obj_num} 0 R >>\n".encode())
        f.write(b"startxref\n")
        f.write(f"{xref_start}\n".encode())
        f.write(b"%%EOF")

# Optional wrapper that saves into /data/reports using the cross-platform helper
def save_text_as_pdf_advanced(title: str, body: str,
                              out_dir: str = "data/reports",
                              prefix: str = "report") -> str:
    import os, shutil, tempfile, time
    os.makedirs(out_dir, exist_ok=True)

    # Use the robust helper to create the PDF in the system temp dir
    safe_prefix = "".join(c for c in (prefix or "report") if c.isalnum() or c in ("_", "-"))
    safe_title  = "".join(c for c in (title or "Report") if c.isalnum() or c in ("_", "-"," ")).strip().replace(" ", "_")
    tmp_pdf = save_text_as_pdf((title or "AgriConnect Report") + "\n\n" + (body or ""),
                               filename_prefix=f"{safe_prefix}_{safe_title}")

    # Move into /data/reports with a stable name
    ts = int(time.time())
    final_pdf = os.path.join(out_dir, f"{safe_prefix}_{safe_title}_{ts}.pdf")
    try:
        shutil.move(tmp_pdf, final_pdf)
    except Exception:
        # If tmp_pdf is already in the right place or move fails, just copy
        shutil.copyfile(tmp_pdf, final_pdf)
    return final_pdf



# ============================================================
# 6. MICROPAYMENTS / WORKER
# ============================================================

def unlock_content_via_worker(content_id: str, user_id: str = "demo-user", amount: float = 1.0):
    """
    Call the Cloudflare Worker from Gradio to unlock x402 content.
    Returns:
      - status markdown
      - gr.HTML.update(...)
    so app.py can do: status_md, html_box = unlock_content_via_worker(...)
    """
    if not content_id:
        return "⚠️ Please choose content to unlock.", gr.update(visible=False)

    # Offline demo-mode: simulate success so judges can click through
    if AGRI_OFFLINE:
        demo_html = f"<p>✅ (offline demo) <b>{content_id}</b> unlocked for <i>{user_id}</i> — amount {amount} USDC</p>"
        return ("✅ Payment confirmed (offline demo).", gr.update(value=demo_html, visible=True))

    if requests is None:
        return (
            "❌ Error talking to Worker: Python 'requests' module not available.",
            gr.update(visible=False),
        )

    payload = {
        "action": "x402_pay",
        "content_id": content_id,
        "user": user_id,
        "amount": amount,
        "currency": "USDC",
    }

    try:
        headers = {}
        if WORKER_SECRET:
            headers["x-agri-secret"] = WORKER_SECRET

        resp = requests.post(WORKER_URL, json=payload, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        if data.get("ok"):
            return (
                "✅ Payment confirmed.",
                gr.update(
                    value=data.get("html", f"<p>{content_id} unlocked.</p>"),
                    visible=True,
                ),
            )
        else:
            return (
                f"❌ Payment rejected: {data}",
                gr.update(visible=False),
            )
    except Exception as e:
        return (
            f"❌ Error talking to Worker: {e}",
            gr.update(visible=False),
        )
