# app.py  (repo root)
from agri_onboarding.app import create_app

# HF Spaces/Gradio looks for a top-level gradio.Blocks object
app = create_app()

# Optional local run
if __name__ == "__main__":
    app.queue().launch(server_name="0.0.0.0", server_port=7860, show_error=True)
