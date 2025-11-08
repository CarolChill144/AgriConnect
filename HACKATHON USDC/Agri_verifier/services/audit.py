# services/audit.py
import os, csv, json
from datetime import datetime
from .storage import DATA_DIR

AUDIT_LOG = os.path.join(DATA_DIR, "audit_log.csv")
AUDIT_FIELDS = ["timestamp","action","subject_type","subject_id","details_json"]

def ensure_audit_log_exists() -> None:
    os.makedirs(os.path.dirname(AUDIT_LOG), exist_ok=True)
    if not os.path.exists(AUDIT_LOG):
        with open(AUDIT_LOG, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(AUDIT_FIELDS)

def audit_log(action: str, subject_type: str="-", subject_id: str="-", details=None) -> None:
    try:
        ensure_audit_log_exists()
        row = [
            datetime.utcnow().isoformat(timespec="seconds")+"Z",
            action, subject_type, (subject_id or "-"),
            json.dumps(details or {}, ensure_ascii=False),
        ]
        with open(AUDIT_LOG, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(row)
    except Exception:
        pass  # never break app on logging errors
