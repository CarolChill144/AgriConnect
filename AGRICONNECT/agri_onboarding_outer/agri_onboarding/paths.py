# agri_onboarding/utils/paths.py
import os
BASE_DIR = os.path.dirname(os.path.abspath(__file__))         # .../agri_onboarding
PKG_ROOT = os.path.dirname(BASE_DIR) if os.path.basename(BASE_DIR) != "agri_onboarding" else BASE_DIR

DATA_DIR   = os.path.join(PKG_ROOT, "data")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
AUDIO_DIR  = os.path.join(DATA_DIR, "audios")

for _p in (DATA_DIR, UPLOAD_DIR, AUDIO_DIR):
    os.makedirs(_p, exist_ok=True)
