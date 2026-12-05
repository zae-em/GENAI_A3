import hashlib
from pathlib import Path

from streamlit.testing.v1 import AppTest


def setup_gate(monkeypatch):
    monkeypatch.setenv("ANCHOR_SHARED_DEMO", "true")
    monkeypatch.setenv("ANCHOR_DEMO_ACCESS_SHA256", hashlib.sha256(b"fixture-only-access").hexdigest())
    return AppTest.from_file(str(Path(__file__).resolve().parents[1] / "web/streamlit_app.py"), default_timeout=20)


def test_unauthenticated_demo_cannot_read_api_or_reveal_workspace(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("An unauthenticated demo must not read the backend")
    monkeypatch.setattr("httpx.request", forbidden)
    app = setup_gate(monkeypatch).run()
    assert not app.exception and not app.radio
    assert app.text_input[0].label == "Demo access code"
    app.text_input[0].input("wrong-fixture-code")
    app.button[0].click().run()
    assert app.error and not app.radio and not app.exception


def test_authorized_shared_demo_does_not_render_admin_controls(monkeypatch):
    class Response:
        status_code = 200
        def __init__(self, url):
            self.url = url
        def json(self):
            return {"model_assets_ready": True} if self.url.endswith("/health") else []
    monkeypatch.setattr("httpx.request", lambda method, url, **kwargs: Response(url))
    app = setup_gate(monkeypatch)
    app.session_state["demo_authorized"] = True
    app.run()
    assert not app.exception
    assert "Evaluation" not in app.radio[0].options
    assert not any(button.label in {"Set demo clock", "Restore real clock"} for button in app.button)
