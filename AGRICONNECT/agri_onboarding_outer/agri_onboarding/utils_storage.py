# utils_storage.py — File saving, CSV handling, verification, and catalog helpers
# ------------------------------------------------------------------------------

import os
import csv
from datetime import datetime
import requests  # 👈 NEW: for sending files to Cloudflare Worker

# ===================== PATHS =====================
DATA_DIR = "data"
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
SUBMIT_FILE = os.path.join(DATA_DIR, "submissions.csv")
VERIFY_FILE = os.path.join(DATA_DIR, "verification_queue.csv")
PLEDGES_FILE = os.path.join(DATA_DIR, "pledges.csv")

# Worker URL for private docs (set in HF secrets / .env)
WORKER_UPLOAD_URL = os.getenv(
    "AGRICONNECT_WORKER_URL",
    "https://agriconnect-payments-worker.carolchilufya144.workers.dev/upload-private",
)

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

# ===================== BASIC CSV HELPER =====================
def save_csv(file_path, row, header=None):
    """Append a row to a CSV file, creating it with a header if missing."""
    file_exists = os.path.exists(file_path)
    with open(file_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists and header:
            writer.writerow(header)
        writer.writerow(row)

# ===================== SECURE UPLOAD → WORKER (NEW) =====================
def _upload_private_to_worker(local_path: str | None, farmer_name: str, doc_kind: str):
    """
    Try to send the private doc to Cloudflare Worker (R2).
    If it fails, return None and we will fall back to local save.
    """
    if not local_path or not os.path.exists(local_path):
        return None
    try:
        with open(local_path, "rb") as f:
            files = {"file": (os.path.basename(local_path), f, "application/octet-stream")}
            data = {"farmer": farmer_name or "unknown", "kind": doc_kind}
            resp = requests.post(WORKER_UPLOAD_URL, files=files, data=data, timeout=15)
        if resp.status_code == 200:
            data = resp.json()
            return data.get("key")
        else:
            print(f"[worker-upload] failed {resp.status_code}: {resp.text}")
            return None
    except Exception as e:
        print(f"[worker-upload] error: {e}")
        return None

# ===================== UPLOAD HELPER =====================
def _save_upload(file_path: str | None, prefix: str = "file") -> str | None:
    """
    Save ONE uploaded file to uploads/ and return the relative path.
    Gradio gives us a temp path; we copy it to our uploads folder.
    """
    if not file_path or not os.path.exists(file_path):
        return None

    base = os.path.basename(file_path)
    ts = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    new_name = f"{prefix}_{ts}_{base}"
    dest = os.path.join(UPLOAD_DIR, new_name)
    with open(file_path, "rb") as src, open(dest, "wb") as dst:
        dst.write(src.read())
    return os.path.join("data", "uploads", new_name)

# ===================== VERIFICATION QUEUE HANDLING =====================
def queue_verification_farmer(name, contact, region, crops, id_file, land_file, consent_file):
    timestamp = datetime.utcnow().isoformat()
    save_csv(
        VERIFY_FILE,
        [timestamp, "farmer", name, contact, region, crops, id_file, land_file, consent_file, "pending"],
        header=[
            "timestamp","type","name","contact","region","crops",
            "id_file","land_file","consent_file","status",
        ],
    )

def get_farmer_status_map():
    if not os.path.exists(VERIFY_FILE):
        return {}
    status_map = {}
    with open(VERIFY_FILE, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            status_map[row["name"]] = (row.get("status") or "pending").lower()
    return status_map

def list_verification_queue():
    if not os.path.exists(VERIFY_FILE):
        return []
    with open(VERIFY_FILE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def _rewrite_verify_file(rows):
    fieldnames = [
        "timestamp","type","name","contact","region","crops",
        "id_file","land_file","consent_file","status",
    ]
    with open(VERIFY_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

def mark_farmer_verified(name: str):
    if not os.path.exists(VERIFY_FILE): return False
    rows = []
    with open(VERIFY_FILE, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["name"] == name: row["status"] = "verified"
            rows.append(row)
    _rewrite_verify_file(rows)
    return True

def mark_farmer_pending(name: str):
    if not os.path.exists(VERIFY_FILE): return False
    rows = []
    with open(VERIFY_FILE, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["name"] == name: row["status"] = "pending"
            rows.append(row)
    _rewrite_verify_file(rows)
    return True

# ===================== FARMER CATALOG =====================
def list_registered_farmers():
    if not os.path.exists(SUBMIT_FILE):
        return []
    names = []
    with open(SUBMIT_FILE, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("type") == "farmer" and row.get("name"):
                names.append(row["name"])
    return names

def build_farmer_catalog_cards(status_map):
    farmers = list_registered_farmers()
    if not farmers:
        return "<div style='padding:8px;'>_No farmers registered yet._</div>"
    cards = []
    for name in farmers:
        st = status_map.get(name, "pending").lower()
        badge = (
            "<span style='background:#DCFCE7;color:#166534;padding:2px 10px;border-radius:999px;font-size:0.65rem;'>✅ VERIFIED</span>"
            if st == "verified"
            else "<span style='background:#FEE2E2;color:#991B1B;padding:2px 10px;border-radius:999px;font-size:0.65rem;'>🔴 NOT YET VERIFIED</span>"
        )
        card = f"""
        <div style="background:white;border:1px solid #E2E8F0;border-radius:14px;padding:14px 16px;margin-bottom:10px;box-shadow:0 8px 24px rgba(15,118,110,0.08);">
            <div style="display:flex;justify-content:space-between;align-items:center;">
                <div style="font-weight:600;color:#0F172A;">{name}</div>
                {badge}
            </div>
            <div style="font-size:0.75rem;color:#64748B;margin-top:4px;">
                Climate-smart smallholder • Ready for investor visit
            </div>
        </div>
        """
        cards.append(card)
    return "<div style='display:flex;flex-direction:column;gap:8px;'>" + "".join(cards) + "</div>"

def refresh_all_farmers():
    status_map = get_farmer_status_map()
    html_val = build_farmer_catalog_cards(status_map)
    farmer_names = list_registered_farmers()
    choices = []
    for n in farmer_names:
        st = status_map.get(n, "pending").lower()
        label = f"✅ VERIFIED — {n}" if st == "verified" else f"🔴 NOT YET VERIFIED — {n}"
        choices.append(label)
    return html_val, choices

# ===================== FARMER & INVESTOR SAVING =====================
def save_farmer(
    name, contact, region, crops,
    profile_photo, farm_photo,
    id_doc, title_doc, consent_doc,
    lang_state, translate_pref,
):
    """Save farmer entry and upload private docs securely. Returns (message, success_bool)."""
    # save uploads locally
    profile_rel = _save_upload(profile_photo, prefix="profile")
    farm_rel = _save_upload(farm_photo, prefix="farm")

    # upload private docs to Worker (try), fallback to local save
    id_rel = _upload_private_to_worker(id_doc, name, "id") or _save_upload(id_doc, prefix="id")
    title_rel = _upload_private_to_worker(title_doc, name, "title") or _save_upload(title_doc, prefix="title")
    consent_rel = _upload_private_to_worker(consent_doc, name, "consent") or _save_upload(consent_doc, prefix="consent")

    timestamp = datetime.utcnow().isoformat()

    # Save to submissions.csv
    save_csv(
        SUBMIT_FILE,
        [
            timestamp, "farmer", name, contact, region, crops,
            profile_rel or "", farm_rel or "",
            id_rel or "", title_rel or "", consent_rel or "",
            lang_state or "en",
        ],
        header=[
            "timestamp","type","name","contact","region","crops",
            "profile_photo","farm_photo","id_doc","title_doc","consent_doc","lang",
        ],
    )

    # Queue farmer for verification
    queue_verification_farmer(
        name, contact, region, crops,
        id_rel or "", title_rel or "", consent_rel or "",
    )

    msg = f"✅ Farmer {name or 'Unnamed'} saved and queued for verification."
    return msg, True  # <-- matches [onb["f_out"], registered_state]

def save_investor(name, email, focus, profile_photo, lang_state, translate_pref):
    """Save investor entry. Returns (message, success_bool)."""
    profile_rel = _save_upload(profile_photo, prefix="investor")
    timestamp = datetime.utcnow().isoformat()
    save_csv(
        SUBMIT_FILE,
        [
            timestamp,"investor",name,email,"",focus or "",
            profile_rel or "","","","","",lang_state or "en",
        ],
        header=[
            "timestamp","type","name","contact_or_email","region",
            "crops_or_focus","profile_photo","farm_photo",
            "id_doc","title_doc","consent_doc","lang",
        ],
    )
    msg = f"✅ Investor {name or 'Unnamed'} saved."
    return msg, True  # <-- matches [onb["i_out"], registered_state]

# ===================== INVESTOR PLEDGE RECORDING =====================
def record_pledge(investor_name, farmer_label, amount, currency):
    farmer_name = ""
    if farmer_label:
        parts = str(farmer_label).split("—")
        farmer_name = parts[1].strip() if len(parts) == 2 else farmer_label.strip()
    timestamp = datetime.utcnow().isoformat()
    save_csv(
        PLEDGES_FILE,
        [timestamp, investor_name, farmer_name, amount, currency],
        header=["timestamp","investor","farmer","amount","currency"],
    )
    return f"✅ Recorded your interest to invest: **{amount} {currency}** for **{farmer_name or 'Unknown farmer'}**."
