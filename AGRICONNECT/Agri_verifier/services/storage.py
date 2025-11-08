# services/storage.py
import os, csv
from typing import List, Dict

# ---- Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)
DATA_DIR = os.path.join(ROOT_DIR, "data")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

# ---- Queue CSV
CSV_PRIMARY = os.path.join(DATA_DIR, "verification_queue.csv")
CSV_FALLBACK = os.path.join(ROOT_DIR, "verification_queue.csv")

def _pick_verify_file() -> str:
    if os.path.exists(CSV_PRIMARY): return CSV_PRIMARY
    if os.path.exists(CSV_FALLBACK): return CSV_FALLBACK
    return CSV_PRIMARY

VERIFY_FILE = _pick_verify_file()

CSV_FIELDS = [
    "timestamp","type","name","contact","region","crops",
    "id_file","land_file","consent_file","status",
]

def ensure_queue_exists() -> None:
    if os.path.exists(VERIFY_FILE): return
    with open(VERIFY_FILE, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(CSV_FIELDS)

def normalize_row(r: Dict) -> Dict:
    return {
        "timestamp": r.get("timestamp",""),
        "type": r.get("type",""),
        "name": r.get("name",""),
        "contact": r.get("contact",""),
        "region": r.get("region",""),
        "crops": r.get("crops",""),
        "id_file": r.get("id_file",""),
        "land_file": r.get("land_file",""),
        "consent_file": r.get("consent_file",""),
        "status": r.get("status","pending"),
    }

def write_queue(rows: List[Dict]) -> None:
    ensure_queue_exists()
    with open(VERIFY_FILE, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow(normalize_row(r))

def read_queue() -> List[Dict]:
    ensure_queue_exists()
    rows: List[Dict] = []
    with open(VERIFY_FILE, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(normalize_row(r))
    return rows

# ---- Helpers used by UI
def list_farmer_names() -> List[str]:
    labels = []
    for r in read_queue():
        if (r.get("type","").lower() != "farmer"): continue
        nm = (r.get("name") or "").strip()
        st = (r.get("status") or "pending").strip().lower()
        if not nm: continue
        if st == "verified": lab = f"{nm}  ✅ VERIFIED"
        elif st == "rejected": lab = f"{nm}  ❌ REJECTED"
        else: lab = f"{nm}  ⏳ PENDING"
        if lab not in labels: labels.append(lab)
    return labels

def undecorate_name(decorated: str) -> str:
    return (decorated or "").split("  ")[0].strip()

def get_farmer_record(clean_name: str) -> Dict | None:
    for r in read_queue():
        if (r.get("name","") or "").strip() == clean_name.strip():
            return r
    return None
