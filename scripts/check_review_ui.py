"""Render all review modes without pressing any label, correction or acceptance button."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.review.team import SHORT_NAMES
from app.review.workflow import MEMBERS

ROOT = Path(__file__).resolve().parents[1]


def main():
    paths = [ROOT / "data" / name for name in ["reviews.jsonl", "blind_labels.jsonl", "double_labels.jsonl"]]
    before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None for p in paths}
    access = ROOT / "private/review_links.json"
    key = json.loads(access.read_text())["access_key"] if access.exists() else None
    modes = []
    for mode in ["student", "language", "blind"]:
        app = AppTest.from_file(str(ROOT / "web/review_app.py"))
        app.query_params["review"] = mode
        if key:
            app.query_params["key"] = key
        app.run()
        assert not app.exception, [entry.message for entry in app.exception]
        expected = {"student": "Student Data Review", "language": "Urdu / Roman Urdu Review", "blind": "Independent Labels"}[mode]
        assert any(t.value == expected for t in app.title)
        modes.append({"mode": mode, "renders": True, "acceptance_buttons_clicked": False})
    for member in MEMBERS:
        app = AppTest.from_file(str(ROOT / "web/review_app.py"))
        app.query_params["review"] = "team"
        app.query_params["member"] = member
        if key:
            app.query_params["key"] = key
        app.run()
        assert not app.exception, [entry.message for entry in app.exception]
        assert any(x.label == f"I am {SHORT_NAMES[member]} and these are my own reviews." for x in app.checkbox)
        assert any(x.value == "One review at a time" for x in app.title) and app.progress
        assert not app.text_input and not app.text_area
        modes.append({"mode": "member:"+member, "renders": True, "own_name_bound_to_link": True,
                      "typing_required": False, "acceptance_buttons_clicked": False})
    after = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None for p in paths}
    if key:
        locked = AppTest.from_file(str(ROOT / "web/review_app.py")).run()
        assert any(t.value == "Anchor review access" for t in locked.title)
        assert not locked.selectbox and not locked.text_area
    # A human can legitimately save reviews concurrently. This check itself never mutates them.
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "modes": modes,
              "human_records_unchanged_during_check": before == after,
              "review_records_written_by_this_check": False, "method": "Streamlit AppTest, render only"}
    (ROOT / "results/review_ui_check.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
