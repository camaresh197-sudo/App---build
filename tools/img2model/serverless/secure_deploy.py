#!/usr/bin/env python3
"""Put a key on both live Modal apps. Run on a computer already logged in to Modal:

    python tools/img2model/serverless/secure_deploy.py          # keeps the saved key, or makes one
    python tools/img2model/serverless/secure_deploy.py --new    # replaces the key

The key is made here, saved to ~/.img2model_key (outside the repo) and never printed.
"""
import os
import secrets
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEY_FILE = Path.home() / ".img2model_key"
APPS = (("img2model-gpu", "trellis2"), ("img2model-hunyuan21", "hunyuan21"))


def modal(*args, **env):
    subprocess.run([sys.executable, "-m", "modal", *args], check=True,
                   env=dict(os.environ, PYTHONUTF8="1", **env))


def main():
    key = KEY_FILE.read_text().strip() if KEY_FILE.exists() and "--new" not in sys.argv else ""
    if not key:
        key = secrets.token_urlsafe(32)
        KEY_FILE.write_text(key + "\n")
        KEY_FILE.chmod(0o600)
    modal("secret", "create", "--force", "img2model-api-key", "IMG2MODEL_API_KEY=" + key)
    for app, flavor in APPS:
        modal("deploy", str(HERE / "modal_app.py"), IMG2MODEL_MODAL_APP=app, IMG2MODEL_GPU_FLAVOR=flavor)
    print(f"\nDone. Both apps now need the key in {KEY_FILE}.")
    print("Check: open each app's /health address; it must say \"auth_required\":true.")


if __name__ == "__main__":
    main()
