# services/worker_client.py
import json, urllib.request, urllib.error, urllib.parse
from typing import Dict, Any, List
from .auth import WORKER_URL, WEBHOOK_SECRET
from .audit import audit_log
from .storage import write_queue
import os
# ---------- ADDED: socket for DNS checks ----------
import socket
# --------------------------------------------------

PAYMENTS_WORKER_BASE = (
    os.getenv("PAYMENTS_WORKER_BASE")
    or os.getenv("PAYMENTS_WORKER_URL")
    or os.getenv("AGRICONNECT_WORKER_URL")
)

# ---------- ADDED: helpers to validate Worker base & DNS ----------
def _pick_worker_base() -> str:
    """
    Prefer WORKER_URL (from .auth). If not set, fall back to PAYMENTS_WORKER_BASE.
    May return empty string if nothing configured.
    """
    base = (WORKER_URL or "").strip() or (PAYMENTS_WORKER_BASE or "").strip()
    return base

def _extract_host(base: str) -> str:
    """
    Given 'https://abc.workers.dev/path', return 'abc.workers.dev'.
    """
    if not base:
        return ""
    try:
        return base.split("://", 1)[1].split("/", 1)[0]
    except Exception:
        return ""

def _ensure_worker_dns_ok(require_https: bool = True) -> str:
    """
    Validate that we have a plausible https:// Worker base and that DNS resolves.
    Returns the base if OK; raises AssertionError/RuntimeError with a clear message if not.
    """
    base = _pick_worker_base()
    if not base:
        raise AssertionError("Worker base URL is not configured. Set WORKER_URL or PAYMENTS_WORKER_BASE.")

    if require_https and not base.startswith("https://"):
        raise AssertionError("Set WORKER_URL/PAYMENTS_WORKER_BASE to a full https:// URL (no localhost).")

    host = _extract_host(base)
    if not host:
        raise AssertionError(f"Could not parse hostname from Worker base: '{base}'")

    # DNS resolution check
    try:
        socket.gethostbyname(host)
    except Exception as e:
        raise RuntimeError(
            f"DNS lookup failed for '{host}'. "
            f"Check your Hugging Face Space 'Allow internet access' setting and the Worker URL env var. ({e})"
        )
    return base
# -------------------------------------------------------------------

def _http_get_json(url: str, timeout=12):
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw)

def _http_post_json(url: str, payload: dict, timeout=15):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        ctype = resp.headers.get("Content-Type","")
        return json.loads(raw.decode("utf-8")) if "application/json" in (ctype or "") else \
               {"status": resp.status, "body": raw.decode("utf-8", errors="ignore")}

def fetch_remote_queue() -> List[Dict] | None:
    if not WORKER_URL or not WEBHOOK_SECRET: return None
    # ---------- ADDED: validate Worker URL & DNS before calling ----------
    try:
        _ensure_worker_dns_ok()
    except Exception as e:
        print("remote fetch DNS/URL check failed:", e)
        return None
    # --------------------------------------------------------------------
    url = f"{WORKER_URL}/verification-queue?auth={WEBHOOK_SECRET}"
    try:
        data = _http_get_json(url, timeout=12)
        rows = data.get("rows", [])
        return rows if isinstance(rows, list) else None
    except Exception as e:
        print("remote fetch error:", e)
        return None

def build_doc_link(path: str) -> str:
    if not path: return "_(not provided)_"
    if WORKER_URL and WEBHOOK_SECRET:
        return f"[open file]({WORKER_URL}/private-doc?key={path}&auth={WEBHOOK_SECRET})"
    return f"`{path}`"

def release_escrow(escrow_id: str, pay_to: str, amount_usdc: str, verified_by: str) -> str:
    if not WORKER_URL: return "⚠️ WORKER_URL is not configured."
    if not WEBHOOK_SECRET: return "⚠️ WEBHOOK_SECRET is not configured."
    # ---------- ADDED: validate Worker URL & DNS before calling ----------
    try:
        _ensure_worker_dns_ok()
    except Exception as e:
        audit_log("escrow_release", subject_type="escrow", subject_id=(escrow_id or "-"),
                  details={"error": f"preflight DNS/URL: {str(e)[:400]}"})
        return f"❌ Worker URL/DNS check failed: {e}"
    # --------------------------------------------------------------------

    escrow_id = (escrow_id or "").strip()
    pay_to = (pay_to or "").strip()
    verified_by = (verified_by or "WWF Zambia").strip()
    try:
        amt = float(amount_usdc or 0)
    except Exception:
        return "⚠️ amount_usdc must be a number."
    if not escrow_id:
        return "⚠️ Please provide an escrow_id."

    payload = {
        "escrow_id": escrow_id,
        "verified_by": verified_by,
        "verification_token": WEBHOOK_SECRET,
        "pay_to": pay_to or None,
        "amount_usdc": amt if amt > 0 else None,
    }
    url = f"{WORKER_URL}/escrow/release"
    try:
        res = _http_post_json(url, payload, timeout=20)
        status = res.get("status") if isinstance(res, dict) else "unknown"
        audit_log("escrow_release", subject_type="escrow", subject_id=escrow_id,
                  details={"status": status, "pay_to": pay_to or None, "amount_usdc": amt})
        if isinstance(res, dict) and res.get("status") in ("released","released-but-not-sent"):
            arc = res.get("arc_result", {})
            txhash = arc.get("tx") or arc.get("hash") or arc.get("txHash") or "N/A"
            mode = arc.get("mode") or ("mock" if res.get("mock") else "real")
            return (f"✅ Escrow released.\n"
                    f"- Status: **{res.get('status')}**\n"
                    f"- Network: {res.get('network')}\n"
                    f"- Pay to: `{res.get('pay_to')}`\n"
                    f"- Tx: `{txhash}` (mode: {mode})")
        return f"ℹ️ Worker response: `{json.dumps(res)}`"
    except urllib.error.HTTPError as he:
        try: body = he.read().decode("utf-8", errors="ignore")
        except Exception: body = ""
        audit_log("escrow_release", subject_type="escrow", subject_id=escrow_id,
                  details={"error": f"HTTP {he.code}", "body": body[:400]})
        return f"❌ HTTPError {he.code}: {body or he.reason}"
    except Exception as e:
        audit_log("escrow_release", subject_type="escrow", subject_id=escrow_id,
                  details={"error": str(e)[:400]})
        return f"❌ Error contacting worker: {e}"
