# services/auth.py
import os

ADMIN_USER = (os.getenv("VERIFIER_USERNAME") or os.getenv("VERIFIER_USER") or "").strip()
ADMIN_PASS = (os.getenv("VERIFIER_PASSWORD") or os.getenv("VERIFIER_PASS") or "").strip()

WORKER_URL = (os.getenv("AGRICONNECT_WORKER_URL","").rstrip("/"))
WORKER_SECRET = os.getenv("AGRICONNECT_WORKER_SECRET","")
WEBHOOK_SECRET = (os.getenv("WEBHOOK_SECRET","").strip() or WORKER_SECRET)

def check_credentials(user: str, pw: str) -> bool:
    return (user == ADMIN_USER and pw == ADMIN_PASS and user != "")
