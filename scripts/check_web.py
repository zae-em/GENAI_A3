"""Render the local Streamlit app using its testing API; never click a send/consent button."""
import json
from datetime import datetime, timezone

from streamlit.testing.v1 import AppTest

from app.core.config import ROOT


def main():
    app = AppTest.from_file(str(ROOT / "web" / "streamlit_app.py"), default_timeout=45).run()
    if app.exception:
        raise RuntimeError([entry.message for entry in app.exception])
    assert any(title.value == "What should I remember?" for title in app.title)
    app.radio[0].set_value("Reminders").run()
    if app.exception:
        raise RuntimeError([entry.message for entry in app.exception])
    assert any(heading.value == "Browser reminder alerts" for heading in app.subheader)
    labels = [button.label for button in app.button]
    assert "Send setup test" in labels or "Enable browser alerts" in labels
    if "Enable browser alerts" in labels:
        assert next(b for b in app.button if b.label == "Enable browser alerts").disabled
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "chat_page_renders": True,
        "reminders_page_renders": True, "test_method": "Streamlit AppTest against the local backend",
        "external_messages_sent_by_this_check": False, "consent_buttons_clicked": False,
        "native_browser_display_confirmed": False}
    (ROOT / "results" / "web_check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
