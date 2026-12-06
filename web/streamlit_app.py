import hashlib
import hmac
import os
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
st.set_page_config(page_title="Anchor · Your instructions, remembered", page_icon="✦", layout="wide")
SHARED_DEMO = os.getenv("ANCHOR_SHARED_DEMO", "false").lower() == "true"
if SHARED_DEMO:
    expected = os.getenv("ANCHOR_DEMO_ACCESS_SHA256", "")
    if not expected:
        st.error("Demo access is not configured.")
        st.stop()
    if not st.session_state.get("demo_authorized"):
        st.title("Anchor evaluation demo")
        st.write("Enter the private demo access code supplied by the team.")
        with st.form("demo_access"):
            supplied = st.text_input("Demo access code", type="password")
            submitted = st.form_submit_button("Open demo")
        if submitted:
            if supplied and hmac.compare_digest(hashlib.sha256(supplied.encode()).hexdigest(), expected):
                st.session_state.demo_authorized = True
                st.rerun()
            else:
                st.error("The access code is incorrect.")
        st.stop()
    st.info("Shared fictional demo: use made-up details. All visitors share this demo workspace. Email is never sent.")
st.markdown("""<style>
.stApp {background:#f7faf9;color:#162f2a} h1,h2,h3 {color:#163f36}
[data-testid="stSidebar"] {background:#e9f1ed} .block-container {max-width:1140px;padding-top:2.5rem}
[data-testid="stMetric"] {background:white;padding:1rem;border-radius:14px;border:1px solid #dbe6df}
.eyebrow {font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:#53766b}
.brand {font-size:40px;font-weight:750;letter-spacing:-2px;color:#164d3e}
</style>""", unsafe_allow_html=True)

API = os.getenv("ANCHOR_API_URL", "http://127.0.0.1:8000")
KEY = os.getenv("ANCHOR_API_KEY", "")
user_id = os.getenv("ANCHOR_WEB_USER", "demo")

def request(method, path, body=None, admin=False):
    headers = {"X-API-Key": KEY, "X-User-ID": user_id}
    if admin:
        headers["X-Admin-Key"] = os.getenv("ANCHOR_ADMIN_KEY", "")
    try:
        response = httpx.request(method, API+path, json=body, headers=headers, timeout=1200)
        if response.status_code >= 400:
            st.error(response.json().get("detail", "The request could not be completed"))
            return None
        return response.json()
    except httpx.HTTPError:
        st.error("Anchor cannot reach its local service. Start the backend and try again.")
        return None

with st.sidebar:
    st.markdown('<div class="brand">anchor<span style="color:#d79849">.</span></div>', unsafe_allow_html=True)
    st.caption("Your instructions, remembered.")
    st.divider()
    pages = ["Chat", "My instructions", "Draft approvals", "Reminders", "Tasks", "Calendar", "History", "Call log"]
    if not SHARED_DEMO:
        pages.insert(-1, "Evaluation")
    page = st.radio("Workspace", pages,
                    label_visibility="collapsed")
    st.divider()
    st.caption("English · اردو · Roman Urdu")
    st.caption("Local AI. You confirm rules and external actions.")

def instruction_card(item):
    with st.container(border=True):
        st.markdown(f"**{item['action']} · {item['target']}**")
        st.write(item["source_text"])
        st.caption(f"{item['status'].upper()} · {item['valid_from']} → {item['valid_until'] or 'until revoked'}")
        if item["status"] == "pending":
            if item.get("editing_instruction_id"):
                st.info(f"This edits rule {item['editing_instruction_id']}. The old rule stays in effect until you confirm.")
            matches = [old for old in (request("GET", "/instructions") or [])
                       if old["id"] != item["id"] and old["status"] in {"active", "expired", "scheduled"}
                       and old["action"] == item["action"] and old["target"] == item["target"]]
            replacement = None
            if item.get("editing_instruction_id"):
                matches = []
            if len(matches) > 1:
                options = {old["id"]: old for old in matches}
                replacement = st.selectbox("Choose the existing rule to replace or revoke", list(options),
                    format_func=lambda identifier: f"Rule {identifier}: {options[identifier]['source_text']}",
                    key=f"replace-{item['id']}")
            elif matches:
                st.caption(f"Confirming replaces or revokes rule {matches[0]['id']}: {matches[0]['source_text']}")
            left, right = st.columns(2)
            if left.button("Confirm instruction", key=f"confirm-{item['id']}", use_container_width=True):
                if request("POST", f"/instructions/{item['id']}/decision", {"decision": "confirm", "replace_id": replacement}):
                    st.rerun()
            if right.button("Cancel", key=f"cancel-{item['id']}", use_container_width=True):
                if request("POST", f"/instructions/{item['id']}/decision", {"decision": "cancel"}):
                    st.rerun()
            st.caption("To correct the wording, cancel and send the corrected instruction in chat.")
        elif item["status"] != "deleted":
            if item["status"] in {"active", "scheduled", "expired"}:
                with st.expander("Edit this rule"):
                    with st.form(f"edit-rule-{item['id']}"):
                        edited = st.text_area("Write the corrected instruction", value=item["source_text"])
                        if st.form_submit_button("Interpret edited rule"):
                            result = request("POST", f"/instructions/{item['id']}/edit", {
                                "text": edited, "language": item["language"], "expected_version": item["version"]})
                            if result:
                                st.rerun()
                    st.caption("Check the proposed interpretation before confirming. Deletion and changes remain in the history.")
            if st.button("Delete instruction", key=f"delete-{item['id']}"):
                if request("DELETE", f"/instructions/{item['id']}"):
                    st.rerun()

if page == "Chat":
    st.markdown('<div class="eyebrow">A little less repetition</div>', unsafe_allow_html=True)
    st.title("What should I remember?")
    st.write("Set a rule, plan a reminder, or prepare a draft. You can always see what Anchor remembers.")
    language = st.selectbox("Conversation language", ["Roman Urdu", "English", "اردو"], label_visibility="collapsed")
    message_kind = st.selectbox("Message type", ["My message", "Action request", "Forwarded text (store only)"])
    st.caption("Choose Action request for a one-time task, reminder or draft. Choose My message to give a lasting rule.")
    health = request("GET", "/health")
    if health and not health["model_assets_ready"]:
        st.info("The local model is being prepared. Chat will be available after its approved download completes.")
    messages = request("GET", "/messages") or []
    if not messages:
        st.caption('Try: “Sirf aaj ke liye manager ko CC mat karna.”')
    for msg in messages:
        with st.chat_message(msg["role"]):
            st.write(msg["text"])
    pending = [x for x in (request("GET", "/instructions") or []) if x["status"] == "pending"]
    for item in pending:
        instruction_card(item)
    if text := st.chat_input("Write in English, Urdu or Roman Urdu…"):
        with st.spinner("Anchor is reading your message…"):
            result = request("POST", "/actions" if message_kind == "Action request" else "/chat", {"text": text, "language": {"English": "en", "اردو": "ur", "Roman Urdu": "ru"}[language],
                                              "forwarded": message_kind == "Forwarded text (store only)"})
        if result:
            st.rerun()
elif page == "My instructions":
    st.title("My instructions")
    st.write("A visible record of your rules, their source and how long they apply.")
    items = request("GET", "/instructions") or []
    if not items:
        st.info("Your confirmed instructions will appear here.")
    else:
        a, b, c = st.columns(3)
        a.metric("Active", sum(x["status"] == "active" for x in items))
        b.metric("Awaiting confirmation", sum(x["status"] == "pending" for x in items))
        c.metric("Expired", sum(x["status"] == "expired" for x in items))
        selected = st.multiselect("Show status", sorted({x["status"] for x in items}),
                                 default=[x for x in ["active", "pending", "scheduled", "expired"] if any(i["status"] == x for i in items)])
        for item in reversed(items):
            if item["status"] in selected:
                instruction_card(item)
elif page == "Draft approvals":
    st.title("A final look, then your decision")
    st.write("Review recipients and wording. Approval saves the draft. Sending through a connected Gmail account is a separate explicit action.")
    google = request("GET", "/integrations/google") or {}
    items = request("GET", "/approvals") or []
    if not items:
        st.info("Ask Anchor to draft an email and it will appear here.")
    for item in items:
        with st.container(border=True):
            draft = item["arguments_json"]
            st.subheader(draft["subject"])
            st.caption(f"TO {', '.join(draft['to'])} · CC {', '.join(draft['cc']) or 'none'}")
            st.write(draft["body"])
            for reason in item["guard_result"].get("reasons", []):
                st.info(reason)
            st.caption(item["approval_status"].replace("_", " ").upper())
            if item["approval_status"] == "approved_not_sent":
                if st.button("Prepare free email file", key=f"export-mail-{item['id']}"):
                    exported = request("GET", f"/approvals/{item['id']}/export")
                    if exported:
                        st.download_button("Download email draft (.eml)", data=exported["content"],
                            file_name=exported["filename"], mime=exported["mime"], key=f"eml-{item['id']}")
                        st.caption("Download only. Open it in a compatible mail app and decide there whether to send.")
            if item["approval_status"] == "pending":
                a, b = st.columns(2)
                for column, decision, label in [(a, "approve", "Approve draft"), (b, "reject", "Reject")]:
                    if column.button(label, key=f"{decision}-{item['id']}", use_container_width=True):
                        if request("POST", f"/approvals/{item['id']}", {"decision": decision}):
                            st.rerun()
            elif item["approval_status"] == "approved_not_sent" and google.get("external_actions_enabled") and google.get("gmail_authorized"):
                with st.popover("Send this approved draft through Gmail"):
                    st.write("This sends the displayed message to the displayed recipients. Check them before continuing.")
                    if st.button("Confirm and send email", key=f"send-{item['id']}"):
                        result = request("POST", f"/approvals/{item['id']}/send", {
                            "confirm_external_action": True, "review_hash": item["review_hash"]})
                        if result:
                            st.session_state["last_external_result"] = result
                            st.rerun()
    if not google.get("gmail_authorized") or not google.get("external_actions_enabled"):
        st.info("Gmail sending is not enabled here. Drafting and approval still work. Local account setup is documented in docs/GOOGLE_SETUP.md.")
    if st.session_state.get("last_external_result"):
        st.json(st.session_state["last_external_result"])
elif page == "Reminders":
    st.title("A nudge at the right time")
    st.write("Create reminders through chat. Read their full text here and receive a gentle alert in your browser inbox.")
    prefs = request("GET", "/notifications")
    if prefs:
        with st.container(border=True):
            st.subheader("Browser reminder alerts")
            if prefs["enabled"]:
                st.success("Browser alerts are enabled for new reminders.")
                st.link_button("Open reminder inbox", prefs["subscribe_url"], use_container_width=True)
                st.caption("On the inbox page, click Subscribe if asked. Keep that tab open for the demo. Browser popup permission is optional; messages also appear in the inbox.")
                left, right = st.columns(2)
                if left.button("Send setup test", use_container_width=True):
                    with st.spinner("Checking the external inbox…"):
                        result = request("POST", "/notifications/test", {"send_generic_test": True})
                    if result:
                        if result["read_back_verified"]:
                            st.success("The setup message reached your external inbox. Open it to see the message.")
                        else:
                            st.warning("The service accepted the message, but inbox read-back is not confirmed.")
                if right.button("Turn off browser alerts", use_container_width=True):
                    if request("POST", "/notifications", {"enabled": False}):
                        st.rerun()
            else:
                st.write("No signup, bot or API key needed. ntfy will show a generic alert; the reminder text stays in Anchor.")
                consent = st.checkbox("Allow generic alerts through ntfy. I understand that anyone with the inbox address can read or post there.")
                if st.button("Enable browser alerts", disabled=not consent, use_container_width=True):
                    if request("POST", "/notifications", {"enabled": True, "accept_public_topic": True}):
                        st.rerun()
    items = request("GET", "/reminders") or []
    if items:
        st.dataframe([{key: item.get(key) for key in ("text", "due_at", "status", "notification_status")}
                      for item in items], hide_index=True, use_container_width=True)
    else:
        st.info("No reminders yet. Try asking for one in a few minutes.")
elif page == "Tasks":
    st.title("Tasks")
    st.write("Ask Anchor in chat to add a task. Your saved tasks appear here.")
    items = request("GET", "/tasks") or []
    visible = [item for item in items if item["status"] != "deleted"]
    if visible:
        for item in visible:
            with st.container(border=True):
                st.write(item["text"])
                st.caption(item["status"].upper())
                with st.form(f"task-{item['id']}"):
                    text = st.text_input("Task text", value=item["text"])
                    status = st.selectbox("Status", ["todo", "done", "deleted"],
                                          index=["todo", "done", "deleted"].index(item["status"]))
                    if st.form_submit_button("Save task"):
                        if request("PATCH", f"/tasks/{item['id']}", {"text": text, "status": status,
                                                                   "expected_version": item["version"]}):
                            st.rerun()
    else:
        st.info("No saved tasks yet.")
elif page == "Calendar":
    st.title("Calendar")
    st.write("Prepare an event, check its dates and publish only after an explicit confirmation. No guests are invited.")
    timezone = ZoneInfo("Asia/Karachi")
    today = datetime.now(timezone).date()
    with st.form("calendar-event"):
        title = st.text_input("Event title")
        description = st.text_area("Notes", value="Fictional project event")
        left, right = st.columns(2)
        start_day = left.date_input("Start date", value=today + timedelta(days=1), min_value=today)
        start_time = left.time_input("Start time (Asia/Karachi)", value=time(14, 0))
        end_day = right.date_input("End date", value=today + timedelta(days=1), min_value=today)
        end_time = right.time_input("End time (Asia/Karachi)", value=time(15, 0))
        if st.form_submit_button("Prepare event for review"):
            result = request("POST", "/calendar", {"summary": title, "description": description,
                "start_at": datetime.combine(start_day, start_time, timezone).isoformat(),
                "end_at": datetime.combine(end_day, end_time, timezone).isoformat()})
            if result:
                st.rerun()
    google = request("GET", "/integrations/google") or {}
    if not google.get("calendar_authorized") or not google.get("external_actions_enabled"):
        st.info("Google Calendar publishing is disabled until local account setup. Prepared events stay in Anchor.")
    for item in request("GET", "/calendar") or []:
        with st.container(border=True):
            st.subheader(item["summary"])
            st.caption(f"{item['start_at']} to {item['end_at']} | {item['status'].upper()}")
            st.write(item["description"])
            if st.button("Prepare free calendar file", key=f"export-event-{item['id']}"):
                exported = request("GET", f"/calendar/{item['id']}/export")
                if exported:
                    st.download_button("Download calendar event (.ics)", data=exported["content"].encode("utf-8"),
                        file_name=exported["filename"], mime=exported["mime"], key=f"ics-{item['id']}")
                    st.caption("Download only. Import this file into your calendar yourself. No payment or account connection is needed in Anchor.")
            if item["status"] == "pending" and google.get("external_actions_enabled") and google.get("calendar_authorized"):
                if st.button("Confirm and publish to my Google Calendar", key=f"publish-event-{item['id']}"):
                    result = request("POST", f"/calendar/{item['id']}/publish", {
                        "confirm_external_action": True, "review_hash": item["review_hash"]})
                    if result:
                        st.session_state["last_external_result"] = result
                        st.rerun()
    if st.session_state.get("last_external_result"):
        st.json(st.session_state["last_external_result"])
elif page == "History":
    st.title("Change history")
    st.write("Rule and task changes recorded since audit installation. Earlier history is not reconstructed.")
    result = request("GET", "/audit")
    if result:
        if result["verification"]["chain_valid"]:
            st.success("Stored history chain verified.")
        else:
            st.error("The stored history chain does not match. Ask the local administrator to investigate.")
        for item in reversed(result["events"]):
            with st.expander(f"{item['entity_type']} {item['entity_id']} - {item['event_type']} - {item['changed_at']}"):
                st.json({"before": item["before_json"], "after": item["after_json"]})
elif page == "Evaluation":
    st.title("Evidence, not guesses")
    st.write("Results appear only after their scripts run. Final evaluation requires checked, frozen test sets.")
    results = request("GET", "/admin/results", admin=True) or {}
    if not results:
        st.info("No evaluation results have been generated yet.")
    for name, result in results.items():
        with st.expander(name, expanded=True):
            if isinstance(result, dict) and result.get("status") == "blocked":
                st.warning(result.get("reason", "Human review is pending"))
            st.json(result)
else:
    st.title("Call log")
    st.caption("Model and tool calls for this user, with measured latency and validation outcomes.")
    summary = request("GET", "/observability")
    if summary:
        st.json(summary, expanded=False)
    logs = request("GET", "/logs") or {}
    for name, items in logs.items():
        st.subheader(name.replace("_", " ").title())
        if items:
            st.dataframe(items, hide_index=True, use_container_width=True)
        else:
            st.caption("No calls recorded.")

with st.sidebar.expander("Demo controls", expanded=False):
    if SHARED_DEMO:
        st.caption("Administrative controls are unavailable in the shared demo.")
        st.stop()
    st.caption("For rehearsals only. The demo clock is disabled unless explicitly enabled in local configuration.")
    moment = st.text_input("Clock override (ISO date/time with offset)", placeholder="YYYY-MM-DDTHH:MM:SS+05:00")
    if st.button("Set demo clock"):
        request("POST", "/admin/clock", {"now": moment}, admin=True)
    if st.button("Restore real clock"):
        request("POST", "/admin/clock", {"now": None}, admin=True)
    if st.button("Compact older chat"):
        with st.spinner("Compacting…"):
            result = request("POST", "/compact")
        if result:
            st.success("Compaction checked. Active instructions remain in the ledger.")
