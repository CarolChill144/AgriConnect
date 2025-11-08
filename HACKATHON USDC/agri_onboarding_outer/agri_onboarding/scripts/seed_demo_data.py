# scripts/seed_demo_data.py
import os
import csv
import json
from datetime import datetime
import argparse

DATA_DIR = "data"
SUBMISSIONS_CSV = os.path.join(DATA_DIR, "submissions.csv")
VERIF_QUEUE_CSV = os.path.join(DATA_DIR, "verification_queue.csv")
PLEDGES_CSV = os.path.join(DATA_DIR, "pledges.csv")
CHAT_LOG = os.path.join(DATA_DIR, "chat_log.jsonl")

DEMO_FARMERS = [
    {
        "role": "farmer",
        "name": "Chimwemwe Phiri",
        "contact": "+260971234567",
        "region": "Lusaka",
        "crops": "Irrigated vegetables, maize",
        "profile_photo": "public_chimwemwe.jpg",
        "farm_photo": "farm_chimwemwe.jpg",
        "id_doc": "id_chimwemwe.pdf",
        "title_doc": "title_chimwemwe.pdf",
        "consent_doc": "consent_chimwemwe.pdf",
        "status": "verified",
        "created_at": "2025-10-30",
        "notes": "Verified by demo"
    },
    {
        "role": "farmer",
        "name": "Esther Mulenga",
        "contact": "+260971000111",
        "region": "North-Western",
        "crops": "Coffee, avocado, macadamia",
        "profile_photo": "public_esther.jpg",
        "farm_photo": "farm_esther.jpg",
        "id_doc": "id_esther.pdf",
        "title_doc": "title_esther.pdf",
        "consent_doc": "consent_esther.pdf",
        "status": "verified",
        "created_at": "2025-10-30",
        "notes": "Verified by demo"
    },
    {
        "role": "farmer",
        "name": "Kingston Banda",
        "contact": "+260972222333",
        "region": "Southern",
        "crops": "Groundnuts, sorghum",
        "profile_photo": "public_kingston.jpg",
        "farm_photo": "farm_kingston.jpg",
        "id_doc": "",
        "title_doc": "",
        "consent_doc": "",
        "status": "pending",
        "created_at": "2025-10-30",
        "notes": "Pending verifier visit"
    },
    {
        "role": "farmer",
        "name": "Lwendo Women Cooperative",
        "contact": "+260973333444",
        "region": "North-Western",
        "crops": "Cassava, mixed vegetables",
        "profile_photo": "public_lwendo.jpg",
        "farm_photo": "farm_lwendo.jpg",
        "id_doc": "",
        "title_doc": "",
        "consent_doc": "",
        "status": "pending",
        "created_at": "2025-10-29",
        "notes": "Cooperative"
    },
]

DEMO_INVESTORS = [
    {
        "role": "investor",
        "name": "GreenGrowth Capital",
        "contact": "info@greengrowth.io",
        "region": "",
        "crops": "",
        "profile_photo": "logo_greengrowth.png",
        "farm_photo": "",
        "id_doc": "",
        "title_doc": "",
        "consent_doc": "",
        "status": "registered",
        "created_at": "2025-10-30",
        "notes": "Impact investor, tickets USD 2,500-5,000"
    },
    {
        "role": "investor",
        "name": "Zed Diaspora Angel",
        "contact": "zed.angel@example.com",
        "region": "",
        "crops": "",
        "profile_photo": "logo_zed.png",
        "farm_photo": "",
        "id_doc": "",
        "title_doc": "",
        "consent_doc": "",
        "status": "registered",
        "created_at": "2025-10-30",
        "notes": "Diaspora investor, tickets USD 1,000-2,000"
    },
]

DEMO_PLEDGES = [
    {
        "pledge_id": "pledge-001",
        "investor": "GreenGrowth Capital",
        "farmer": "Chimwemwe Phiri",
        "amount": 1500,
        "currency": "USDC",
        "status": "pending_escrow",
        "created_at": "2025-10-30"
    },
    {
        "pledge_id": "pledge-002",
        "investor": "Zed Diaspora Angel",
        "farmer": "Esther Mulenga",
        "amount": 750,
        "currency": "USDC",
        "status": "pending_verification",
        "created_at": "2025-10-30"
    },
]

def ensure_dir():
    os.makedirs(DATA_DIR, exist_ok=True)

def write_csv_if_missing(path, headers, rows, force=False):
    if os.path.exists(path) and not force:
        print(f"{path} exists — skipping (use --force to overwrite/append).")
        return
    mode = "w"
    with open(path, mode, newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=headers)
        w.writeheader()
        for r in rows:
            # ensure keys
            out = {k: r.get(k, "") for k in headers}
            w.writerow(out)
    print(f"Wrote {len(rows)} rows to {path}")

def append_rows_to_csv(path, headers, rows):
    exists = os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=headers)
        if not exists:
            w.writeheader()
        for r in rows:
            out = {k: r.get(k, "") for k in headers}
            w.writerow(out)
    print(f"Appended {len(rows)} rows to {path}")

def seed(args):
    ensure_dir()

    submissions_headers = [
        "role","name","contact","region","crops","profile_photo","farm_photo",
        "id_doc","title_doc","consent_doc","status","created_at","notes"
    ]
    submissions_rows = DEMO_FARMERS + DEMO_INVESTORS

    # By default, create file only if missing. Use --force to overwrite.
    write_csv_if_missing(SUBMISSIONS_CSV, submissions_headers, submissions_rows, force=args.force)

    pledges_headers = ["pledge_id","investor","farmer","amount","currency","status","created_at"]
    write_csv_if_missing(PLEDGES_CSV, pledges_headers, DEMO_PLEDGES, force=args.force)

    # small verification queue CSV (simple)
    verif_headers = ["farmer_name","queued_at","notes","status"]
    verif_rows = [
        {"farmer_name":"Kingston Banda","queued_at":"2025-10-30","notes":"Schedule field visit","status":"queued"},
        {"farmer_name":"Lwendo Women Cooperative","queued_at":"2025-10-29","notes":"Group verification","status":"queued"},
    ]
    write_csv_if_missing(VERIF_QUEUE_CSV, verif_headers, verif_rows, force=args.force)

    # small chat log entry (jsonl)
    if not os.path.exists(CHAT_LOG) or args.force:
        with open(CHAT_LOG, "w", encoding="utf-8") as f:
            sample = {
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "display_name": "DemoUser",
                "lang": "en",
                "message_en": "Welcome to AgriConnect demo chat!",
                "room": "Public Room"
            }
            f.write(json.dumps(sample) + "\n")
        print(f"Wrote chat sample to {CHAT_LOG}")
    else:
        print(f"{CHAT_LOG} exists — skipping (use --force to overwrite).")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Overwrite existing demo files")
    args = parser.parse_args()
    seed(args)
