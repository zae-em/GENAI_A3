"""Read-only end-to-end form render check through the actual public Streamlit socket.

Initializes fresh sessions using Streamlit's own protobuf protocol. Never sends widget
states, save clicks, labels or acceptance. Detects errors in the long-running server,
including cached-module import errors that an isolated AppTest would not reproduce.
"""
import json
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

from streamlit.proto.BackMsg_pb2 import BackMsg
from streamlit.proto.ForwardMsg_pb2 import ForwardMsg
from websockets.sync.client import connect

from app.review.workflow import MEMBERS

ROOT = Path(__file__).resolve().parents[1]


def main():
    sharing = json.loads((ROOT / "private/review_links.json").read_text(encoding="utf-8"))
    expected = {"student": "Student Data Review", "language": "Urdu / Roman Urdu Review", "blind": "Independent Labels"}
    results = []
    targets = [(mode, title, sharing["links"][mode], None) for mode, title in expected.items()]
    targets += [("member:"+member, "Student Data Review", url, member) for member, url in sharing.get("member_links", {}).items()]
    targets.append(("unauthorized", "Anchor review access", sharing["hostname"]+"/", None))
    for mode, title, url, member in targets:
        request = BackMsg()
        request.rerun_script.query_string = urllib.parse.urlsplit(url).query
        request.rerun_script.context_info.url = url
        request.rerun_script.context_info.timezone = "Asia/Karachi"
        request.rerun_script.context_info.locale = "en-US"
        headings, errors, dropdowns, text_fields = [], [], [], []
        member_preselected = None
        finished = False
        with connect(sharing["hostname"].replace("https://", "wss://")+"/_stcore/stream",
                     origin=sharing["hostname"], subprotocols=["streamlit"], open_timeout=20) as socket:
            socket.send(request.SerializeToString())
            deadline = time.monotonic()+45
            while time.monotonic() < deadline:
                data = socket.recv(timeout=15)
                if not isinstance(data, bytes):
                    continue
                message = ForwardMsg()
                message.ParseFromString(data)
                kind = message.WhichOneof("type")
                if kind == "delta" and message.delta.WhichOneof("type") == "new_element":
                    element = message.delta.new_element
                    if element.WhichOneof("type") == "heading":
                        headings.append(element.heading.body)
                    if element.WhichOneof("type") == "exception":
                        errors.append(element.exception.type+": "+element.exception.message)
                    if element.WhichOneof("type") == "selectbox":
                        dropdowns.append(element.selectbox.label)
                        if member and element.selectbox.label == "My name":
                            options = list(element.selectbox.options)
                            default = element.selectbox.default
                            member_preselected = 0 <= default < len(options) and MEMBERS[member] in options[default]
                    if element.WhichOneof("type") in {"text_input", "text_area"}:
                        text_fields.append(element.WhichOneof("type"))
                if kind == "script_finished":
                    finished = True
                    break
        results.append({"mode": mode, "rendered_title": title in headings,
                        "server_errors": errors, "script_finished": finished,
                        "member_preselected": member_preselected,
                        "example_dropdown_visible": "Example" in dropdowns,
                        "text_entry_fields": len(text_fields)})
        print(mode, "rendered:", title in headings, "errors:", len(errors), flush=True)
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "transport": "Public HTTPS/WSS tunnel to the actual review process",
              "forms": results, "all_forms_rendered": all(r["rendered_title"] and not r["server_errors"] and r["script_finished"]
                  and (not r["mode"].startswith("member:") or (r["member_preselected"] and r["example_dropdown_visible"] and not r["text_entry_fields"]))
                  and (r["mode"] != "unauthorized" or not r["example_dropdown_visible"]) for r in results),
              "reviewer_actions_submitted": False, "human_acceptance_generated": False}
    (ROOT / "results/live_review_check.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    raise SystemExit(0 if report["all_forms_rendered"] else 1)


if __name__ == "__main__":
    main()
