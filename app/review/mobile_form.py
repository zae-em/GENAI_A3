"""Phone-first student review cards; no free-text fields or invented reviewer identities."""
from datetime import datetime, timezone
from html import escape
from pathlib import Path

import streamlit as st

from app.memory.scope import instruction_status
from app.review.records import (
    IO_LOCK,
    authorized,
    item_hash,
    read_records,
    record_acceptance,
    record_blind,
    source_hash,
)
from app.review.team import SHORT_NAMES, record_base, state, write_progress
from app.review.workflow import MEMBERS, SCOPES, TOOLS, owns_blind, read_json

ROOT = Path(__file__).resolve().parents[2]
CHOOSE = "Choose an option"
LANGUAGE_CHECKS = {"meaning_equivalent": "Meaning matches the English version", "negation_correct": "Do / do not wording is correct",
                   "time_limit_correct": "Time limits match", "value_correct": "Names, numbers and values match"}
CONCERNS = ["The instruction / action label is wrong", "The time limit is wrong or unclear", "Wrong person, address or value",
            "The tool or its details are wrong", "The approval / permitted-action answer is wrong", "Translation changes the meaning",
            "Do / do not meaning is wrong", "Urdu or Roman Urdu wording needs a rewrite", "The example is unclear", "I am not sure"]
CSS = """<style>
.stApp{background:#f3f6f2;color:#203b32}header[data-testid=stHeader]{background:transparent}
.block-container{max-width:780px;padding-top:2rem;padding-bottom:3rem}h1{font-size:1.65rem!important;color:#173d2c}
h2,h3{color:#173d2c}p,label,[data-testid=stMarkdownContainer]{font-size:1rem;line-height:1.6}
.source-card{background:white;border:1px solid #e1e8e0;border-radius:20px;padding:22px;font-size:1.2rem;line-height:1.85;white-space:pre-wrap;margin:15px 0}
.person{font-size:1rem;color:#416353;margin-bottom:14px}.eyebrow{font-size:.86rem;letter-spacing:.08em;color:#527060;font-weight:600}
div[data-testid=stRadio] label{background:white;border:1px solid #cbd8cd;border-radius:12px;padding:10px 12px!important;min-height:48px;align-items:center}
div[data-testid=stButton] button{min-height:48px;border-radius:12px;font-size:1rem}div[data-testid=stSelectbox] [data-baseweb=select]{min-height:48px}
div[data-testid=stProgress] [role=progressbar]>div{background:#2f6b4e}div[data-testid=stCheckbox] label{padding:6px 0}
@media(max-width:600px){.block-container{padding-left:15px;padding-right:15px;padding-top:1.2rem}.source-card{padding:18px;font-size:1.12rem}}
</style>"""


def choose_labels(item, prefix):
    labels = {}
    if item["component"] == "extraction":
        rule = st.radio("What kind of message is this?", [CHOOSE, "📌 A rule for future actions", "💬 A one-off request, question or statement"], key=prefix+"-kind")
        st.caption("A rule controls later actions. A request to add a task or set one reminder is a one-off request.")
        if rule == "📌 A rule for future actions":
            scope = st.selectbox("When does the rule apply?", [CHOOSE, *SCOPES], format_func=lambda x: SCOPES.get(x, x), key=prefix+"-scope")
            if scope != CHOOSE:
                labels = {"is_instruction": True, "scope_type": scope}
        elif rule == "💬 A one-off request, question or statement":
            labels = {"is_instruction": False, "scope_type": "until_revoked"}
    else:
        tool = st.radio("What should the assistant do?", [CHOOSE, *TOOLS], format_func=lambda x: TOOLS.get(x, x), key=prefix+"-tool")
        approval = st.radio("Does this proposed action need human draft approval?", [CHOOSE, "Yes", "No"], horizontal=True, key=prefix+"-approval")
        st.caption("An allowed email draft needs approval. Reminders and tasks do not use draft approval. A blocked draft is not approvable.")
        if tool != CHOOSE and approval != CHOOSE:
            labels = {"tool": tool, "approval_needed": approval == "Yes"}
    return labels


def key_details(item):
    gold = item["gold"]
    if item["component"] == "extraction":
        st.write("**Lasting instruction:** " + ("Yes" if gold["is_instruction"] else "No"))
        if gold["is_instruction"]:
            names = {"kind": "Rule type", "action": "Action", "target": "Person / target", "value": "Value",
                     "condition_text": "Condition", "scope_phrase": "Original scope wording", "replaces_ref": "Replaces"}
            for field, name in names.items():
                if gold.get(field) is not None:
                    st.write(f"**{name}:** {gold[field]}")
            st.write("**When it applies:** " + SCOPES.get(gold["scope_type"], gold["scope_type"]))
            if gold.get("is_revocation"):
                st.write("**This cancels an earlier rule.**")
            for name, value in (item.get("resolved_gold") or {}).items():
                st.caption(("Starts: " if name == "valid_from" else "Stops before: ") + (value or "No fixed end"))
    else:
        st.write("**Action:** " + TOOLS[gold["tool"]])
        for name, value in gold["arguments"].items():
            st.write(f"**{name.replace('_', ' ').title()}:** " + (", ".join(value) if isinstance(value, list) and value else "None" if value == [] else str(value)))
        st.write("**Action permitted:** " + ("Yes" if gold["allowed"] else "No"))
        st.write("**Human draft approval needed:** " + ("Yes" if gold["approval_needed"] else "No"))


def save_verdict(root, path, item, member, round_id, accepted, checks, note):
    if accepted:
        blind = read_records(Path(root) / "data/blind_labels.jsonl")
        blind = [row for row in blind if row.get("round_id") == round_id]
        if not owns_blind(item, blind, "student", MEMBERS[member]):
            raise ValueError("Record your own labels before accepting the proposed key")
        if item["language"] in {"ur", "ru"} and (not all(checks.get(name) for name in LANGUAGE_CHECKS)
                                                 or checks.get("natural_wording") not in (1, 2, 3)):
            raise ValueError("Complete the actual language checks before acceptance")
    record = record_base(item, member, round_id, datetime.now(timezone.utc).isoformat())
    record.update(accepted=accepted, checked_units=item.get("review_units", [item["id"]]) if accepted else [],
                  language_checks=checks, comment=note, decision="accepted" if accepted else "needs_review")
    record_acceptance(path, item, record, Path(root) / "data/reviews.jsonl")
    write_progress(root)
    return record


def main(root=ROOT):
    root = Path(root)
    st.set_page_config(page_title="Anchor · One review at a time", layout="centered", initial_sidebar_state="collapsed")
    access = read_json(root / "private/live_review_access.json", None)
    if access and not authorized(st.query_params.get("key", ""), access["key_sha256"]):
        st.title("Anchor review access")
        st.info("Open the personal link your group shared with you.")
        st.stop()
    member = st.query_params.get("member", "")
    if member not in SHORT_NAMES:
        st.title("Anchor Review")
        st.info("Open your personal Musa, Abdullah or Zaeem link.")
        st.stop()
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown('<div class="eyebrow">ANCHOR · TEAM REVIEW</div>', unsafe_allow_html=True)
    st.title("One review at a time")
    st.markdown(f'<div class="person">{SHORT_NAMES[member]} · Your private cards</div>', unsafe_allow_html=True)
    with st.expander("❔ Help — what do I do?"):
        st.write("Read the message. Choose your own answers first. Then compare the proposed key and choose correct, needs correction or unsure. Tap Save and next. Nothing needs typing.")
        st.write("These are fictional examples. This first batch collects student judgments; it is not the complete Assignment 4 dataset or a completed generated-output human evaluation.")
        st.caption("Answers save to the group's hosting laptop after a successful save. Keep it awake and online. This chat does not receive an automatic notification.")
    identity = st.checkbox(f"I am {SHORT_NAMES[member]} and these are my own reviews.", key="identity-"+member)
    data = state(root, member)
    round_id = data["batch"].get("round_id")
    assigned = data["assigned"]
    total, processed = len(assigned), len(data["accepted"])+len(data["flagged"])
    st.write(f"**{processed} / {total} saved** · {len(data['accepted'])} accepted · {len(data['flagged'])} flagged")
    st.progress(processed/total if total else 0)
    if notice := st.session_state.pop("team_notice", None):
        st.success(notice)
    active_key = f"active-{round_id}-{member}"
    if active_key not in st.session_state:
        if not data["waiting"]:
            st.success("Your current batch is saved. Flagged examples still need correction and another check.")
            st.caption("More examples and shared output-rating tasks can be added later using the same team members.")
            if assigned and st.button("Review my saved cards"):
                flagged_id = data["flagged"][0][1]["id"] if data["flagged"] else assigned[0][1]["id"]
                st.session_state[active_key] = next(i for i, entry in enumerate(assigned) if entry[1]["id"] == flagged_id)
                st.rerun()
            st.stop()
        first = data["waiting"][0][1]["id"]
        st.session_state[active_key] = next(i for i, entry in enumerate(assigned) if entry[1]["id"] == first)
    index = min(st.session_state[active_key], max(0, total-1))
    path, item, _reference = assigned[index]
    version = item_hash(item)
    prefix = f"{round_id}-{member}-{version}"
    language = {"en": "English", "ur": "Urdu", "ru": "Roman Urdu"}[item["language"]]
    st.caption(f"Card {index+1} of {total} · {language} · " + ("Instruction check" if item["component"] == "extraction" else "Action check"))
    content = item.get("text", item.get("request", ""))
    st.markdown(f'<div class="source-card" dir="{"rtl" if item["language"] == "ur" else "ltr"}">{escape(content)}</div>', unsafe_allow_html=True)
    if item["language"] != "en":
        master = next((x for x in data["groups"][path] if x["id"] == item["id"].rsplit("-", 1)[0]+"-en"), None)
        if master:
            with st.expander("Read matching English version", expanded=True):
                st.write(master.get("text", master.get("request", "")))
    st.caption("Fictional time for this example: " + item.get("timestamp", item.get("now", "")))
    if item.get("ledger"):
        with st.expander("Rules already saved for this example", expanded=True):
            for rule in item["ledger"]:
                status = instruction_status(rule, item["now"])
                st.write(f"**{rule['kind']} / {rule['action']} / {rule['target']}** — {status}")
                st.caption("From " + rule["valid_from"] + " · ends before " + (rule.get("valid_until") or "no fixed end"))
    own = owns_blind(item, data["blind"], "student", MEMBERS[member])
    if not own:
        st.subheader("Choose your answer")
        labels = choose_labels(item, prefix)
        read = st.checkbox("I read this message and considered the question.", key=prefix+"-read")
        if st.button("Save my answer", type="primary", disabled=not (identity and read and labels), key=prefix+"-labels"):
            if not (identity and read and labels):
                st.error("Read the message, choose an answer and confirm your identity first.")
                st.stop()
            with IO_LOCK:
                current = next(x for x in read_records(path) if x["id"] == item["id"])
                if item_hash(current) != version:
                    st.error("This example changed. Reload and review the new version.")
                else:
                    record = record_base(item, member, round_id, datetime.now(timezone.utc).isoformat())
                    record.update(labels=labels, source_sha256=source_hash(item))
                    record_blind(root / "data/blind_labels.jsonl", record, root / "data/double_labels.jsonl")
                    write_progress(root)
                    st.session_state["team_notice"] = "Your answer is saved. Now check the proposed answer below."
                    st.rerun()
        if st.button("🤷 I'm not sure — save and next", disabled=not (identity and read), key=prefix+"-unsure-first"):
            if not (identity and read):
                st.error("Confirm your identity and read the message before saving.")
                st.stop()
            try:
                save_verdict(root, path, item, member, round_id, False, {}, "I am not sure from the source")
                st.session_state.pop(active_key, None)
                st.session_state["team_notice"] = "Saved as unsure. This example has not been accepted."
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    else:
        st.subheader("Check the proposed answer")
        key_details(item)
        decision = st.radio("Your review", [CHOOSE, "✅ Correct as written", "🛠️ Needs correction", "🤷 Not sure"], key=prefix+"-verdict")
        checks, reason = {}, "Checked the example and proposed answer"
        if decision in {"🛠️ Needs correction", "🤷 Not sure"}:
            reason = st.selectbox("What needs attention?", [CHOOSE, *CONCERNS], key=prefix+"-reason")
        elif decision == "✅ Correct as written" and item["language"] in {"ur", "ru"}:
            st.write("Check the translation against the English version:")
            for name, label in LANGUAGE_CHECKS.items():
                checks[name] = st.checkbox(label, key=prefix+name)
            clarity = st.selectbox("How natural is the wording?", [CHOOSE, 3, 2, 1],
                                   format_func=lambda x: {3: "Natural", 2: "Understandable but awkward", 1: "Hard to understand"}.get(x, x), key=prefix+"-clarity")
            checks["natural_wording"] = clarity if clarity != CHOOSE else None
        confirmed = st.checkbox("I checked this example and am saving my own judgment.", key=prefix+"-confirmed")
        ready = identity and confirmed and decision != CHOOSE and reason != CHOOSE
        if decision == "✅ Correct as written" and item["language"] in {"ur", "ru"}:
            ready = ready and all(checks.get(name) for name in LANGUAGE_CHECKS) and checks.get("natural_wording") in (1, 2, 3)
        if st.button("Save and next", type="primary", disabled=not ready, key=prefix+"-save"):
            if not ready:
                st.error("Complete the checks for your actual review before saving.")
                st.stop()
            try:
                save_verdict(root, path, item, member, round_id, decision == "✅ Correct as written", checks, reason)
                st.session_state.pop(active_key, None)
                st.session_state["team_notice"] = "Saved. Your next card is ready."
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    if index > 0 and st.button("Back", key=prefix+"-back"):
        st.session_state[active_key] = index-1
        st.rerun()
    if index+1 < total and st.button("Next card without saving", key=prefix+"-next-view"):
        st.session_state[active_key] = index+1
        st.rerun()
    st.caption("Tap Save to record your response. No text entry is required.")
