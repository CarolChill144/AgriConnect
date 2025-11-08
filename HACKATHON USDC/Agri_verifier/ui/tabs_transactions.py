# ui/tabs_transactions.py
import gradio as gr
from ..services.worker_client import release_escrow
from ..services.audit import audit_log

# If you later add balance/send/list endpoints, wire them here similarly.

def build_transactions_tab():
    with gr.Tab("💳 Transactions"):
        gr.Markdown("### Escrow Release (WWF Verifier)")
        with gr.Row():
            escrow_id_in = gr.Textbox(label="Escrow ID", placeholder="escrow_...", scale=3)
            pay_to_in    = gr.Textbox(label="Pay To (farmer wallet - optional if route cfg provides)", scale=3)
        with gr.Row():
            amount_in    = gr.Textbox(label="Amount (USDC, optional if not sending on-chain)", value="", scale=2)
            verified_by_in = gr.Textbox(label='Verified By', value="WWF Zambia", scale=2)
            release_btn  = gr.Button("✅ Release Escrow", variant="primary", scale=1)
        release_out = gr.Markdown()
        release_btn.click(release_escrow, [escrow_id_in, pay_to_in, amount_in, verified_by_in], [release_out])
