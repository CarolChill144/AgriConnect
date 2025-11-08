# app.py — AgriVerifier
import gradio as gr
from services.auth import check_credentials
from services.storage import list_farmer_names, undecorate_name, get_farmer_record, write_queue
from services.worker_client import fetch_remote_queue, build_doc_link
from services.audit import audit_log
from ui.tabs_esg import build_esg_section, build_esg_summary_tab
from ui.tabs_carbon import build_carbon_metrics_tab, build_carbon_reports_tab
from ui.tabs_logs import build_logs_tab
from ui.tabs_transactions import build_transactions_tab
from services.storage import list_farmer_names, undecorate_name, get_farmer_record, write_queue, view_farmer_details, set_status, force_refresh

# -------------------- ADDED: stdlib imports for Worker calls --------------------
import os, json, urllib.request, urllib.error
# -------------------------------------------------------------------------------

WORKER_BASE = (
    os.getenv("PAYMENTS_WORKER_BASE")
    or os.getenv("PAYMENTS_WORKER_URL")
    or "https://agriconnect-payments-worker.carolchilufya144.workers.dev"
)


# --------- Original demo block (kept; no deletions) ---------
with gr.Blocks() as demo:
    pay_to = gr.Textbox(label="Pay To (wallet, optional)")
    init_btn = gr.Button("🚀 Initiate Escrow (Client)")
    init_out = gr.JSON(label="Initiation Result (JSON)")

    # This click uses client-side JS to call the Worker directly from the browser.
    init_btn.click(
        fn=None,
        inputs=[pay_to],
        outputs=[init_out],
        js=f"""
        async (pay_to) => {{
          try {{
            const r = await fetch("{WORKER_BASE}/escrow/initiate", {{
              method: "POST",
              headers: {{ "Content-Type": "application/json" }},
              body: JSON.stringify({{ pay_to }}),
            }});
            const j = await r.json();
            return j;
          }} catch (e) {{
            return {{ ok:false, http_status:0, raw:{{ error: String(e) }} }};
          }}
        }}
        """
    )

    # -------------------- ADDED: Client-side Release Funds block --------------------
    with gr.Accordion("✅ Release Funds (Client)", open=False):
        esc_id_c = gr.Textbox(label="Escrow ID (from initiation)")
        verified_by_c = gr.Textbox(label="Verifier name / ID", placeholder="e.g., ZARI-Officer-12")
        verification_token_c = gr.Textbox(
            label="Verification Token",
            type="password",
            placeholder="VERIFICATION_SECRET"
        )
        pay_to_c = gr.Textbox(label="Pay To (wallet, optional)", placeholder="0x…")
        amount_usdc_c = gr.Textbox(label="Amount USDC (optional)", placeholder="e.g., 10")
        release_btn = gr.Button("🔓 Release Funds (Client)")
        release_out = gr.JSON(label="Release Result (JSON)")

        release_btn.click(
            fn=None,
            inputs=[esc_id_c, verified_by_c, verification_token_c, pay_to_c, amount_usdc_c],
            outputs=[release_out],
            js=f"""
            async (escrow_id, verified_by, verification_token, pay_to, amount_usdc) => {{
              try {{
                const payload = {{ escrow_id, verified_by, verification_token }};
                if (pay_to) payload.pay_to = pay_to;
                if (amount_usdc) payload.amount_usdc = Number(amount_usdc);
                const r = await fetch("{WORKER_BASE}/escrow/release", {{
                  method: "POST",
                  headers: {{ "Content-Type": "application/json" }},
                  body: JSON.stringify(payload),
                }});
                return await r.json();
              }} catch (e) {{
                return {{ ok:false, http_status:0, raw:{{ error: String(e) }} }};
              }}
            }}
            """
        )
# ----------------------------------------------------------------------------------------------


def view_farmer_details(selected_decorated):
    if not selected_decorated:
        return "Select a farmer to view details."
    clean_name = undecorate_name(selected_decorated)
    rec = get_farmer_record(clean_name)
    if not rec:
        return "⚠️ Farmer not found."
    status = (rec.get("status", "pending") or "").lower()
    badge = "🟢 VERIFIED" if status == "verified" else ("🔴 REJECTED" if status == "rejected" else "🟡 PENDING REVIEW")
    md = f"""
### Farmer: {clean_name}
**Status:** {badge}  
**Contact:** {rec.get('contact','')}  
**Region / District:** {rec.get('region','')}  
**Main Crops / Focus:** {rec.get('crops','')}  
**First Submitted:** {rec.get('timestamp','')}

---

#### Documents submitted
- National ID / NRC: {build_doc_link(rec.get('id_file',''))}
- Land ownership / title deed: {build_doc_link(rec.get('land_file',''))}
- Chief consent letter: {build_doc_link(rec.get('consent_file',''))}
""".strip()
    return md


def set_status(selected_decorated, new_status):
    from services.storage import read_queue  # avoid circular import
    clean = undecorate_name(selected_decorated)
    rows = read_queue()
    found = False
    for r in rows:
        if (r.get("name", "") or "").strip() == clean:
            r["status"] = new_status
            found = True
    if not found:
        return f"⚠️ Farmer '{clean}' not found."
    write_queue(rows)
    audit_log("set_status", subject_type="farmer", subject_id=clean, details={"new_status": new_status})
    return f"✅ {clean} marked as {new_status.upper()}."


def force_refresh():
    remote = fetch_remote_queue()
    if remote:
        write_queue(remote)
    audit_log("refresh_queue", subject_type="system", subject_id="-", details={"remote": bool(remote)})
    return gr.update(choices=list_farmer_names(), value=None)


# -------------------- Worker endpoint + auth helpers --------------------
PAY_BASE = os.environ.get("PAYMENTS_WORKER_BASE", "").rstrip("/")
PAY_URL_ENV = os.environ.get("PAYMENTS_WORKER_URL", "").rstrip("/")
DEFAULT_PAY_URL = "https://agriconnect-payments-worker.carolchilufya144.workers.dev"

if not PAY_BASE:
    PAY_BASE = PAY_URL_ENV or DEFAULT_PAY_URL

VERIF_TOKEN = (os.environ.get("VERIFICATION_SECRET") or os.environ.get("WEBHOOK_SECRET", "")).strip()
TIMEOUT = 25


def _post_json(url: str, payload: dict, headers: dict = None):
    """POST JSON to a URL; return (status_code, parsed_json_or_error)."""
    if not url.startswith("http"):
        return 0, {"error": "PAYMENTS_WORKER_BASE missing or invalid"}
    body = json.dumps(payload).encode("utf-8")
    hdrs = {"Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=body, headers=hdrs, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            data = json.loads(r.read().decode("utf-8"))
            return r.status, data
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8"))
        except Exception:
            err = {"error": str(e)}
        return e.code, err
    except Exception as e:
        return 0, {"error": str(e)}


def call_worker(endpoint: str, data: dict):
    url = f"{PAY_BASE}/{endpoint.lstrip('/')}"
    status, out = _post_json(url, data)
    return json.dumps({"http_status": status, "raw": out}, indent=2)


def initiate_escrow(investor_id, farmer_id, amount_usdc, memo, pay_to):
    payload = {
        "investor_id": (investor_id or "").strip(),
        "farmer_id": (farmer_id or "").strip(),
        "amount_usdc": float(amount_usdc or 0),
        "memo": memo or "",
        "pay_to": (pay_to or "").strip(),
    }
    url = f"{PAY_BASE}/escrow/initiate"
    status, data = _post_json(url, payload)
    out = {
        "http_status": status,
        "ok": (status == 200 and "escrow_id" in data),
        "escrow_id": data.get("escrow_id"),
        "status": data.get("status"),
        "pay_to": (data.get("price_cfg") or {}).get("pay_to"),
        "created_at": data.get("created_at"),
        "mock": data.get("mock"),
        "raw": data,
    }
    return json.dumps(out, indent=2)


def release_escrow(escrow_id, verified_by, amount_usdc, pay_to):
    payload = {
        "escrow_id": (escrow_id or "").strip(),
        "verified_by": (verified_by or "WWF Zambia").strip(),
        "verification_token": VERIF_TOKEN,
        "amount_usdc": float(amount_usdc or 0),
        "pay_to": (pay_to or "").strip(),
        "mock_mode": (os.environ.get("MOCK_MODE", "true").lower() in ("1", "true", "yes")),
    }
    url = f"{PAY_BASE}/escrow/release"
    status, data = _post_json(url, payload)
    out = {
        "http_status": status,
        "ok": (status == 200 and data.get("status") in ("released", "released-but-not-sent")),
        "escrow_id": data.get("escrow_id"),
        "status": data.get("status"),
        "pay_to": data.get("pay_to"),
        "released_at": data.get("released_at"),
        "arc_result": data.get("arc_result"),
        "mock": data.get("mock"),
        "raw": data,
    }
    return json.dumps(out, indent=2)
# -------------------------------------------------------------------------------


def build_admin_app():
    with gr.Blocks(title="Agri Verification Dashboard") as admin_app:
        logged_in = gr.State(False)
        with gr.Group(visible=True) as login_panel:
            gr.Markdown("# 🔐 Verifier Login")
            login_user = gr.Textbox(label="Username")
            login_pass = gr.Textbox(label="Password", type="password")
            login_btn = gr.Button("Sign In", variant="primary")
            login_msg = gr.Markdown("")
        with gr.Group(visible=False) as main_panel:
            gr.Markdown("# 🧾 Agri Verification Dashboard")
            with gr.Row():
                farmer_list = gr.Dropdown(choices=list_farmer_names(), label="Select Farmer to Review", interactive=True, scale=3)
                refresh_btn = gr.Button("🔄 Refresh List", scale=1)
            details_md = gr.Markdown("Select a farmer to view details and documents.")
            with gr.Row():
                verify_btn = gr.Button("🟢 Mark as VERIFIED", variant="primary")
                pending_btn = gr.Button("🟡 Mark as PENDING")
                reject_btn = gr.Button("🔴 Mark as REJECTED", variant="secondary")
            result_out = gr.Markdown("")
            with gr.Tabs():
                build_transactions_tab()
                build_esg_section()
                build_esg_summary_tab()
                build_carbon_metrics_tab()
                build_carbon_reports_tab()
                build_logs_tab()

                # -------------------- Escrow Demo tab --------------------
                with gr.Tab("Escrow Demo"):

                    # ---------- Connectivity (browser → Worker) ----------
                    with gr.Accordion("🔌 Connectivity (Ping your Worker)", open=True):
                        gr.Markdown(
                            f"**Worker base:** `{WORKER_BASE}`  \n"
                            "Use the buttons below to verify the Worker is reachable from the browser."
                        )

                        with gr.Row():
                            ping_btn = gr.Button("GET /health")
                            arc_btn  = gr.Button("GET /arc/health")
                            stat_btn = gr.Button("GET /admin/status.json")

                        ping_out = gr.JSON(label="Ping Result")

                        def _mk_js(path: str):
                            return f"""
                            async () => {{
                              try {{
                                const base = "{WORKER_BASE}";
                                const url = base.endsWith("/") ? base + "{path}" : base + "/{path}";
                                const r = await fetch(url);
                                const ct = r.headers.get("content-type") || "";
                                let data = ct.includes("application/json") ? await r.json() : await r.text();
                                return {{ ok: r.ok, status: r.status, data }};
                              }} catch (e) {{
                                return {{ ok:false, status:0, error: String(e) }};
                              }}
                            }}
                            """

                        ping_btn.click(fn=None, inputs=None, outputs=ping_out, js=_mk_js("health"))
                        arc_btn.click(fn=None,  inputs=None, outputs=ping_out, js=_mk_js("arc/health"))
                        stat_btn.click(fn=None, inputs=None, outputs=ping_out, js=_mk_js("admin/status.json"))
                    # -----------------------------------------------------

                    gr.Markdown("### 🔒 Initiate Escrow (Server — may fail on HF free tier)")
                    inv = gr.Textbox(label="Investor ID", value="WWF_Zambia")
                    fam = gr.Textbox(label="Farmer ID", value="chimwemwe_phiri")
                    amt = gr.Number(label="Amount (USDC)", value=1.00, precision=2)
                    memo = gr.Textbox(label="Memo (optional)", value="Demo escrow")
                    payto = gr.Textbox(
                        label="Pay To (wallet, optional)",
                        value=os.environ.get("PLATFORM_WALLET_ADDRESS", "")
                    )
                    btn_init = gr.Button("🚀 Initiate Escrow")
                    out_init = gr.Code(label="Initiation Result (JSON)", language="json")

                    btn_init.click(
                        fn=initiate_escrow,
                        inputs=[inv, fam, amt, memo, payto],
                        outputs=[out_init],
                    )

                    # --------------------------------------------------------------
                    # Client-side Initiate (works even if server has no internet)
                    # --------------------------------------------------------------
                    with gr.Accordion("🚀 Initiate Escrow (Client)", open=False):
                        inv_c = gr.Textbox(label="Investor ID", value="WWF_Zambia")
                        fam_c = gr.Textbox(label="Farmer ID", value="chimwemwe_phiri")
                        amt_c = gr.Textbox(label="Amount (USDC)", value="1.0")
                        memo_c = gr.Textbox(label="Memo (optional)", value="Demo escrow")
                        payto_c = gr.Textbox(label="Pay To (wallet, optional)", value=os.environ.get("PLATFORM_WALLET_ADDRESS", ""))
                        init_btn_c = gr.Button("🚀 Initiate (Client)")
                        init_out_c = gr.JSON(label="Initiation Result (JSON)")

                        init_btn_c.click(
                            fn=None, inputs=[inv_c, fam_c, amt_c, memo_c, payto_c], outputs=[init_out_c],
                            js=f"""
                            async (investor_id, farmer_id, amount_usdc, memo, pay_to) => {{
                              try {{
                                const base = "{WORKER_BASE}";
                                const url = base.endsWith("/") ? base + "escrow/initiate" : base + "/escrow/initiate";
                                const r = await fetch(url, {{
                                  method: "POST",
                                  headers: {{ "Content-Type": "application/json" }},
                                  body: JSON.stringify({{ investor_id, farmer_id, amount_usdc: Number(amount_usdc), memo, pay_to }}),
                                }});
                                return await r.json();
                              }} catch (e) {{
                                return {{ ok:false, http_status:0, raw:{{ error: String(e) }} }};
                              }}
                            }}
                            """
                        )
                    # --------------------------------------------------------------

                    gr.Markdown("### ✅ Release Funds (Verifier Only)")
                    esc_id = gr.Textbox(label="Escrow ID (from initiation above)")
                    verifier = gr.Textbox(label="Verified By", value="WWF Zambia")
                    rel_amt = gr.Number(label="Amount To Send (USDC, optional)", value=1.00, precision=2)
                    payto2 = gr.Textbox(
                        label="Pay To (wallet, optional)",
                        value=os.environ.get("PLATFORM_WALLET_ADDRESS", "")
                    )
                    btn_rel = gr.Button("🔓 Release Escrow")
                    out_rel = gr.Code(label="Release Result (JSON)", language="json")

                    btn_rel.click(
                        fn=release_escrow,
                        inputs=[esc_id, verifier, rel_amt, payto2],
                        outputs=[out_rel],
                    )
                # --------------------------------------------------------------

            refresh_btn.click(force_refresh, None, farmer_list)
            farmer_list.change(view_farmer_details, farmer_list, details_md)
            verify_btn.click(lambda name: set_status(name, "verified"), [farmer_list], result_out)
            pending_btn.click(lambda name: set_status(name, "pending"), [farmer_list], result_out)
            reject_btn.click(lambda name: set_status(name, "rejected"), [farmer_list], result_out)

        def try_login(user, pw):
            ok = check_credentials(user, pw)
            return (ok, gr.update(visible=not ok), gr.update(visible=ok), "" if ok else "❌ Invalid login")

        login_btn.click(try_login, [login_user, login_pass], [logged_in, login_panel, main_panel, login_msg])
    return admin_app


app = build_admin_app()

if __name__ == "__main__":
    app.launch(server_name="0.0.0.0", server_port=7860)
