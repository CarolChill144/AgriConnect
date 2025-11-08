# ui/tabs_logs.py
import gradio as gr, csv
# absolute import so it works when app.py runs as a script
from services.audit import AUDIT_FIELDS, AUDIT_LOG, ensure_audit_log_exists

# Optional: use pandas if present for smoother Dataframe rendering
try:
    import pandas as pd
    _HAS_PD = True
except Exception:
    _HAS_PD = False

def build_logs_tab():
    with gr.Tab("Logs"):
        gr.Markdown("### Audit Logs\nFilter, preview, and download CSV of system actions.")
        action_dd = gr.Dropdown(
            choices=[
                "(all)", "set_status", "esg_save", "carbon_save",
                "escrow_release", "refresh_queue", "wallet_balance",
                "escrow_create", "escrow_list", "usdc_send"
            ],
            value="(all)", label="Action filter"
        )
        search_tb = gr.Textbox(label="Search (subject or details)", placeholder="type to filter…")

        # Initialize preview empty but with the right columns
        if _HAS_PD:
            preview = gr.Dataframe(interactive=False, value=pd.DataFrame(columns=AUDIT_FIELDS))
        else:
            preview = gr.Dataframe(headers=AUDIT_FIELDS, interactive=False, value=[])

        download_btn = gr.Button("Download filtered CSV")
        file_out = gr.File(label="CSV download", interactive=False)

        def _read_all_rows():
            """Return rows (list[dict]) in the correct column order."""
            ensure_audit_log_exists()
            rows = []
            try:
                with open(AUDIT_LOG, "r", newline="", encoding="utf-8") as f:
                    r = csv.DictReader(f)
                    for row in r:
                        rows.append({k: row.get(k, "") for k in AUDIT_FIELDS})
            except Exception:
                pass
            return rows

        def _filter_rows(action: str, q: str):
            rows = _read_all_rows()
            q = (q or "").strip().lower()
            out = []
            for r in rows:
                if action != "(all)" and r.get("action") != action:
                    continue
                hay = f"{r.get('subject_id','')} {r.get('details_json','')}".lower()
                if q and q not in hay:
                    continue
                out.append(r)
            return out

        # gradio expects the exact object type you initialized with; keep types consistent
        def _filtered_for_preview(action, q):
            rows = _filter_rows(action, q)
            if _HAS_PD:
                # ensure all columns exist and order is stable
                df = pd.DataFrame(rows)
                for col in AUDIT_FIELDS:
                    if col not in df.columns:
                        df[col] = ""
                return df[AUDIT_FIELDS]
            else:
                # already list[dict] in correct order
                return rows

        def refresh(action, q):
            return _filtered_for_preview(action, q)

        def download_csv(action, q):
            import tempfile
            rows = _filter_rows(action, q)
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
            tmp_path = tmp.name
            tmp.close()
            with open(tmp_path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=AUDIT_FIELDS)
                w.writeheader()
                for r in rows:
                    w.writerow(r)
            return tmp_path

        # initial load
        preview.value = _filtered_for_preview("(all)", "")

        # wire
        action_dd.change(refresh, inputs=[action_dd, search_tb], outputs=[preview])
        search_tb.change(refresh, inputs=[action_dd, search_tb], outputs=[preview])
        download_btn.click(download_csv, inputs=[action_dd, search_tb], outputs=[file_out])
