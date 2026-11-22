"""Create ignored local credentials, never print secrets or overwrite an existing .env."""
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
destination = ROOT / ".env"
if destination.exists():
    print("Existing .env preserved")
else:
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    text = text.replace("replace-with-a-local-random-key", secrets.token_urlsafe(32))
    text = text.replace("replace-with-a-different-local-random-key", secrets.token_urlsafe(32))
    destination.write_text(text, encoding="utf-8")
    print("Created local .env with random API/admin credentials (values not displayed)")
(ROOT / "runtime").mkdir(exist_ok=True)
