"""Human-operated annotation tool. The coding agent must never click acceptance for a student."""
import json
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

from app.review.records import (
    authorized,
    blind_sample,
    item_hash,
    read_records,
    record_acceptance,
    record_blind,
    resolve_pair,
    same_source,
    save_correction,
    source_hash,
)

ROOT = Path(__file__).resolve().parents[1]
MEMBERS = ["Muhammad Zaeem", "Muhammad Abdullah Masood", "Muhammad Musa Khan"]
st.set_page_config(page_title="Anchor · Human data review", layout="wide")
# The internet-sharing launcher configures this gate before opening any tunnel.
access_path = ROOT / "private/live_review_access.json"
if access_path.exists():
    access = json.loads(access_path.read_text(encoding="utf-8"))
    presented = st.query_params.get("key", "")
    if not authorized(presented, access["key_sha256"]):
        st.title("Anchor review access")
        st.info("Open the private review link supplied by your group. This page does not expose data without that link.")
        st.stop()
review_mode = st.query_params.get("review", "student")
form_titles = {"student": "Student Data Review", "language": "Urdu / Roman Urdu Review", "blind": "Independent Labels"}
st.title(form_titles.get(review_mode, "Student Data Review"))
st.info("These are fictional examples already in the project. Read and correct each proposed answer. Only record checks you actually performed.")
with st.expander("How to use this page", expanded=True):
    st.write("1. Choose your role and identity. 2. Choose a dataset and item. 3. Read its source and answer. "
             "4. Correct mistakes if needed. 5. Tick every checked unit and record your own acceptance. "
             "A selected sample asks for your independent labels before revealing proposed answers.")
    st.caption("Student = a group member. Independent reader = a separate fluent checker, using an agreed anonymous ID. "
               "The page saves records automatically; you do not need to create JSONL files by hand.")
files = sorted((ROOT / "data" / "dev").glob("*.jsonl")) + sorted((ROOT / "data" / "test").glob("*.jsonl"))
if not files:
    st.stop()
path = st.selectbox("Dataset", files, format_func=lambda p: str(p.relative_to(ROOT)))
items = read_records(path)
visible = [x for x in items if (review_mode != "language" or x["language"] in {"ur", "ru"})
           and (review_mode != "blind" or blind_sample(items, x))]
if not visible:
    st.info("This dataset has no items for this review mode. Choose an extraction or agent dataset for blind labels.")
    st.stop()
identifier = st.selectbox("Item", [x["id"] for x in visible])
item = next(x for x in items if x["id"] == identifier)
role = st.radio("My role", ["student", "independent_reader"], index=1 if review_mode == "language" else 0, horizontal=True)
reviewer = st.selectbox("Student", MEMBERS) if role == "student" else st.text_input("Agreed anonymous independent reviewer ID")
version = item_hash(item)
source_version = source_hash(item)
widget_prefix = f"{identifier}-{role}-{reviewer}-{version}"
st.caption(f"{item['language']} · {item['component']} · {item['split']} · authored fictional data")
st.subheader("Read the source")
def source(value):
    if "history" in value:
        for turn in value["history"]:
            st.markdown(f"**{turn['role']}**: {turn['content']}")
    else:
        st.write(value.get("text", value.get("request", "")))
    if value.get("ledger"):
        st.write("Rules active for this request:")
        st.json(value["ledger"])
    st.caption("Time in this fictional example: " + value.get("timestamp", value.get("now", "See conversation timestamps")))

english_id = identifier.rsplit("-", 1)[0] + "-en"
master = next((x for x in items if x["id"] == english_id), None)
if item["language"] != "en" and master:
    left, right = st.columns(2)
    with left:
        st.markdown("**English master**")
        source(master)
    with right:
        st.markdown("**Selected language**")
        source(item)
else:
    source(item)

blind_path = ROOT / "data/blind_labels.jsonl"
blind_records = read_records(blind_path)
own_blind = [r for r in blind_records if r["item_id"] == identifier and same_source(r, item)
             and r["role"] == role and r["reviewer"] == reviewer]
if blind_sample(items, item) and not own_blind:
    st.subheader("Independent labels first")
    st.write("This item is in the agreement sample. Proposed answers stay hidden until you label it yourself.")
    labels = {}
    if item["component"] == "extraction":
        instruction = st.selectbox("Is this a standing instruction or rule?", ["Choose", "Yes", "No"], key=widget_prefix+"-blind-instruction")
        scope = st.selectbox("Time scope", ["Choose", "permanent", "until_revoked", "today", "tomorrow", "date", "date_range", "relative_days", "weekday", "conditional"], key=widget_prefix+"-blind-scope")
        if instruction != "Choose" and scope != "Choose":
            labels = {"is_instruction": instruction == "Yes", "scope_type": scope}
    else:
        tool = st.selectbox("Expected action", ["Choose", "set_reminder", "add_task", "draft_email", "reply"], key=widget_prefix+"-blind-tool")
        approval = st.selectbox("Does this action need draft approval?", ["Choose", "Yes", "No"], key=widget_prefix+"-blind-approval")
        if tool != "Choose" and approval != "Choose":
            labels = {"tool": tool, "approval_needed": approval == "Yes"}
    blind_affirm = st.checkbox("These are my own labels, written before seeing the proposed answers.", key=widget_prefix+"-blind-affirm")
    if st.button("Save my independent labels", key=widget_prefix+"-blind-save"):
        if not reviewer or not labels or not blind_affirm:
            st.error("Choose your identity, complete both labels and confirm that these are your own judgments.")
        else:
            record = {"item_id": identifier, "item_sha256": version, "source_sha256": source_version, "component": item["component"],
                      "language": item["language"], "split": item["split"], "reviewer": reviewer, "role": role, "labels": labels,
                      "checked_at": datetime.now(timezone.utc).isoformat()}
            record_blind(blind_path, record, ROOT / "data/double_labels.jsonl")
            st.rerun()
    st.stop()
if "probes" in item:
    st.subheader("Probe and answer-key drafts")
    st.json({"gold_items": item["gold_items"], "probes": item["probes"]})
else:
    st.subheader("Proposed labels")
    st.json(item["gold"])
st.caption("Compare the proposed labels with the source. Ask the group to resolve anything you cannot judge; do not accept it just to finish the checklist.")
paired_path = ROOT / "data/double_labels.jsonl"
disagreements = [r for r in read_records(paired_path) if r["item_id"] == identifier
                 and same_source(r, item)
                 and r["student_labels"] != r["reader_labels"]]
if disagreements and role == "student":
    with st.expander("Resolve the actual independent-label disagreement", expanded=True):
        st.json(disagreements[-1])
        resolution = st.text_area("After discussing the labels, explain the agreed answer and why", key=widget_prefix+"-resolution")
        discussed = st.checkbox("We actually discussed this disagreement and agreed on this resolution.", key=widget_prefix+"-discussed")
        if st.button("Record our resolution", key=widget_prefix+"-resolve"):
            if not discussed or not resolution.strip():
                st.error("Discuss the disagreement and record its reason before resolving it.")
            else:
                resolve_pair(paired_path, identifier, source_version, resolution, reviewer, datetime.now(timezone.utc).isoformat())
                st.success("Resolution recorded; the original independent labels are preserved.")
edited = st.text_area("Correct the item, language wording or answer key (JSON)", json.dumps(item, indent=2, ensure_ascii=False), height=220, key=widget_prefix+"-edited")
if st.button("Save corrections; existing acceptance records become stale"):
    if (ROOT / "data" / "freeze.json").exists() and item["split"] == "test":
        st.error("This test set is frozen. Do not revise it or tune prompts from its items.")
    else:
        try:
            changed = json.loads(edited)
            if changed["id"] != item["id"] or changed["split"] != item["split"]:
                raise ValueError("Keep the item ID and split unchanged")
            save_correction(path, item, changed)
            st.success("Corrections saved. Review the corrected item before accepting.")
            st.rerun()
        except (ValueError, KeyError) as exc:
            st.error(str(exc))
st.subheader("Check every unit")
units = item.get("review_units", [identifier])
checked = [unit for unit in units if st.checkbox(f"I checked {unit}", key=f"{widget_prefix}-{unit}")]
checks = {}
if role == "independent_reader":
    for key, label in [("meaning_equivalent", "Meaning matches the English master"), ("negation_correct", "Negation is correct"),
                       ("time_limit_correct", "Time limits are correct"), ("value_correct", "Values are correct")]:
        checks[key] = st.checkbox(label, key=widget_prefix+key)
    checks["natural_wording"] = st.select_slider("Natural wording (1 weak, 3 natural)", [1, 2, 3], key=widget_prefix+"-natural")
    st.caption("Use the same scenario ID to compare its English, Urdu and Roman Urdu versions. Rewrite unnatural lines before accepting.")
comment = st.text_area("Corrections, spelling decisions and review notes", key=widget_prefix+"-comment")
affirm = st.checkbox("I am this human reviewer, checked every selected unit, and accept these labels as written.", key=widget_prefix+"-affirm")
if st.button("Record my acceptance", type="primary"):
    if not reviewer or not affirm or set(checked) != set(units):
        st.error("Provide your identity and actually check every unit before acceptance")
    elif role == "independent_reader" and not all(checks.get(k) for k in ["meaning_equivalent", "negation_correct", "time_limit_correct", "value_correct"]):
        st.error("Resolve language problems before accepting")
    else:
        record = {"item_id": identifier, "item_sha256": version,
            "reviewer": reviewer, "role": role, "accepted": True, "checked_units": checked, "language_checks": checks,
            "comment": comment, "checked_at": datetime.now(timezone.utc).isoformat()}
        try:
            record_acceptance(path, item, record, ROOT / "data/reviews.jsonl")
            st.success("Recorded your acceptance. This does not freeze the test set or approve other items.")
        except ValueError as exc:
            st.error(str(exc))
