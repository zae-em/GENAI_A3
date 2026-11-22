"""Human-operated annotation tool. The coding agent must never click acceptance for a student."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
MEMBERS = ["Muhammad Zaeem", "Muhammad Abdullah Masood", "Muhammad Musa Khan"]
st.set_page_config(page_title="Yaad · Human data review", layout="wide")
st.title("Human data review")
st.info("Draft labels are proposals. Only the named reviewer may record their own actual checks. This tool grants no AI-generated approvals.")
files = sorted((ROOT / "data" / "dev").glob("*.jsonl")) + sorted((ROOT / "data" / "test").glob("*.jsonl"))
if not files:
    st.stop()
path = st.selectbox("Dataset", files, format_func=lambda p: str(p.relative_to(ROOT)))
items = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
identifier = st.selectbox("Item", [x["id"] for x in items])
item = next(x for x in items if x["id"] == identifier)
role = st.radio("My role", ["student", "independent_reader"], horizontal=True)
reviewer = st.selectbox("Student", MEMBERS) if role == "student" else st.text_input("Agreed anonymous independent reviewer ID")
st.caption(f"{item['language']} · {item['component']} · {item['split']} · authored fictional data")
st.json({k: v for k, v in item.items() if k not in {"gold", "gold_items", "probes"}})
if "probes" in item:
    st.subheader("Probe and answer-key drafts")
    st.json({"gold_items": item["gold_items"], "probes": item["probes"]})
else:
    st.subheader("Proposed labels")
    st.json(item["gold"])
st.caption("Before an independent double-labeling task, work from the raw source and write your labels in data/double_labels.jsonl BEFORE opening the proposed labels here. See annotation guidelines.")
edited = st.text_area("Correct the item, language wording or answer key (JSON)", json.dumps(item, indent=2, ensure_ascii=False), height=320)
if st.button("Save corrections; existing acceptance records become stale"):
    if (ROOT / "data" / "freeze.json").exists() and item["split"] == "test":
        st.error("This test set is frozen. Do not revise it or tune prompts from its items.")
    else:
        changed = json.loads(edited)
        if changed["id"] != item["id"] or changed["split"] != item["split"]:
            st.error("Keep the item ID and split unchanged")
        else:
            items[items.index(item)] = changed
            path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in items), encoding="utf-8", newline="\n")
            st.success("Corrections saved. Review the corrected item before accepting.")
            st.rerun()
st.subheader("Check every unit")
units = item.get("review_units", [identifier])
checked = [unit for unit in units if st.checkbox(f"I checked {unit}", key=f"{identifier}-{role}-{unit}")]
checks = {}
if role == "independent_reader":
    for key, label in [("meaning_equivalent", "Meaning matches the English master"), ("negation_correct", "Negation is correct"),
                       ("time_limit_correct", "Time limits are correct"), ("value_correct", "Values are correct")]:
        checks[key] = st.checkbox(label)
    checks["natural_wording"] = st.select_slider("Natural wording (1 weak, 3 natural)", [1, 2, 3])
    st.caption("Use the same scenario ID to compare its English, Urdu and Roman Urdu versions. Rewrite unnatural lines before accepting.")
comment = st.text_area("Corrections, spelling decisions and review notes")
affirm = st.checkbox("I am the named human reviewer, checked every selected unit, and accept these labels as written.")
if st.button("Record my acceptance", type="primary"):
    if not reviewer or not affirm or set(checked) != set(units):
        st.error("Provide your identity and actually check every unit before acceptance")
    elif role == "independent_reader" and not all(checks.get(k) for k in ["meaning_equivalent", "negation_correct", "time_limit_correct", "value_correct"]):
        st.error("Resolve language problems before accepting")
    else:
        record = {"item_id": identifier, "item_sha256": hashlib.sha256(json.dumps(item, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
            "reviewer": reviewer, "role": role, "accepted": True, "checked_units": checked, "language_checks": checks,
            "comment": comment, "checked_at": datetime.now(timezone.utc).isoformat()}
        with (ROOT / "data" / "reviews.jsonl").open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        st.success("Recorded your acceptance. This does not freeze the test set or approve other items.")
