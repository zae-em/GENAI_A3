"""Human-operated dropdown forms. The agent never submits real reviewer judgments."""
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
    source_hash,
)
from app.review.workflow import MEMBERS, SCOPES, TOOLS, complete, has_issue, load_items, owns_blind, read_json

ROOT = Path(__file__).resolve().parents[2]
CHOOSE = "Choose an answer"
ISSUES = ["Meaning differs from the English master", "Negation is wrong", "Time limit or expiry is wrong",
          "Wrong target, value or email address", "Wrong instruction / action label", "Wrong tool or arguments",
          "Unnatural Urdu wording", "Unnatural Roman Urdu / spelling needs discussion",
          "Ambiguous source or answer options", "Missing information", "I cannot confidently judge this example"]


def show_source(item):
    if "history" in item:
        with st.expander("Read the full conversation", expanded=True):
            for turn in item["history"]:
                st.markdown(f"**{turn['id']} · {turn['role']}** — {turn['content']}")
                st.caption(turn["timestamp"])
    else:
        st.write(item.get("text", item.get("request", "")))
    if item.get("ledger"):
        st.caption("Starting ledger for this fictional request, including status and validity dates:")
        st.json(item["ledger"])
    st.caption("Fictional time: " + item.get("timestamp", item.get("now", "Shown on each turn")))


def show_proposed(item):
    if "probes" in item:
        for rule in item["gold_items"]:
            st.write("Instruction " + rule["id"])
            st.json(rule)
        for probe in item["probes"]:
            expected = next((x["text"] for x in probe["options"] if x["id"] == probe["answer"]), probe["answer"])
            st.markdown(f"**{probe['id']}**: {probe['question']}")
            st.write("Proposed answer: " + expected)
    else:
        names = {"is_instruction": "Lasting instruction?", "kind": "Rule type", "action": "Applies to",
                 "target": "Target / person", "value": "Stored value", "scope_type": "When it applies",
                 "scope_phrase": "Original scope wording", "condition_text": "Condition", "replaces_ref": "Replaces",
                 "is_revocation": "Cancels a previous rule?", "tool": "Expected action", "arguments": "Expected details",
                 "approval_needed": "Needs human draft approval?", "allowed": "Action permitted?"}
        rows = []
        for field, value in item["gold"].items():
            if field == "scope_type":
                value = SCOPES.get(value, value)
            elif field == "tool":
                value = TOOLS.get(value, value)
            elif isinstance(value, bool):
                value = "Yes" if value else "No"
            elif isinstance(value, dict):
                value = "; ".join(f"{key}: {json.dumps(detail, ensure_ascii=False)}" for key, detail in value.items())
            rows.append({"Check": names.get(field, field), "Proposed answer": str(value) if value is not None else "Not applicable"})
        st.table(rows)
        if item.get("resolved_gold"):
            st.write("Code-calculated validity to check against the source:")
            st.table([{"Boundary": key, "Timestamp": value or "No end date"} for key, value in item["resolved_gold"].items()])
    with st.expander("Original structured key — read only"):
        st.json({"gold_items": item["gold_items"], "probes": item["probes"]} if "probes" in item else item["gold"])


def blind_labels(item, prefix):
    labels = {}
    if item["component"] == "extraction":
        choice = st.selectbox("Is this a lasting instruction / rule?", [CHOOSE, "Yes", "No"], key=prefix+"-instruction")
        st.caption("Yes = a rule for later actions. No = a question, fact, quotation or one-off task request.")
        if choice == "Yes":
            scope = st.selectbox("When should the rule apply?", [CHOOSE, *SCOPES],
                                 format_func=lambda x: SCOPES.get(x, x), key=prefix+"-scope")
            if scope != CHOOSE:
                labels = {"is_instruction": True, "scope_type": scope}
        elif choice == "No":
            # The schema's default for a non-instruction does not assert a real duration.
            labels = {"is_instruction": False, "scope_type": "until_revoked"}
    else:
        tool = st.selectbox("Which action should the assistant take?", [CHOOSE, *TOOLS],
                            format_func=lambda x: TOOLS.get(x, x), key=prefix+"-tool")
        approval = st.selectbox("Does the proposed action need human draft approval?", [CHOOSE, "Yes", "No"], key=prefix+"-approval")
        st.caption("Email drafts need approval; reminder/task actions do not use draft approval. A blocked action is not approvable.")
        if tool != CHOOSE and approval != CHOOSE:
            labels = {"tool": tool, "approval_needed": approval == "Yes"}
    return labels


def main(root=ROOT):
    root = Path(root)
    st.set_page_config(page_title="Anchor · Dataset review", layout="wide")
    access = read_json(root / "private/live_review_access.json", None)
    if access and not authorized(st.query_params.get("key", ""), access["key_sha256"]):
        st.title("Anchor review access")
        st.info("Open the private link supplied by your group.")
        st.stop()
    mode = st.query_params.get("review", "student")
    titles = {"student": "Student Data Review", "language": "Urdu / Roman Urdu Review", "blind": "Independent Labels"}
    st.title(titles.get(mode, titles["student"]))
    st.info("One save records ONE example. Continue until your awaiting-review count is zero; flagged examples still need correction.")
    if notice := st.session_state.pop("review_notice", None):
        st.success(notice)
    with st.expander("What to fill — read this first", expanded=True):
        st.markdown("1. Confirm **your own name** and keep **Student** as your role.\n"
                    "2. Keep **My assigned examples** and **Awaiting my review** selected.\n"
                    "3. Read the source; compare Urdu/Roman Urdu with the English master.\n"
                    "4. If asked, choose your own labels from dropdowns **before** the proposed key is shown.\n"
                    "5. Choose **Correct as written**, **Needs correction**, or **I cannot judge**.\n"
                    "6. Tick only units you checked, confirm the statement, and save. The next example appears automatically.")
        st.caption("No typing, account or file upload is required. Flag wrong or unclear items using dropdowns. "
                   "Current review assignments and language checks are recorded in the research protocol.")
    protocol = read_json(root / "data/protocol.json", {})
    team_only = protocol.get("label_review_mode") == "student_team"
    if team_only and mode in {"language", "blind"}:
        st.info("This project now uses the three named student review links. Open your personal link to answer and check language wording.")
        st.stop()
    role_label = st.selectbox("My role", ["Student"] if team_only else ["Student", "Independent reader"],
                              index=1 if mode == "language" and not team_only else 0)
    role = "student" if role_label == "Student" else "independent_reader"
    if role == "student":
        options = [CHOOSE, *MEMBERS]
        hint = st.query_params.get("member", CHOOSE)
        member = st.selectbox("My name", options, index=options.index(hint) if hint in MEMBERS else 0,
                              format_func=lambda x: f"{MEMBERS[x]} ({x})" if x in MEMBERS else x)
        reviewer = MEMBERS.get(member)
    else:
        member = None
        agreed = protocol.get("independent_reader")
        reviewer = st.selectbox("My agreed anonymous reader ID", [CHOOSE]+([agreed] if agreed else []))
        if reviewer == CHOOSE:
            reviewer = None
        st.caption("Choose an agreed reader ID only if you are that actual reviewer. Do not submit on another person's behalf.")
    identity = st.checkbox("I am the selected person and will submit only checks I perform myself.", key=f"identity-{role}-{reviewer}")
    if not reviewer:
        st.info("Choose your actual identity to see the review queue.")
        st.stop()
    all_items = load_items(root)
    if not all_items:
        st.info("No authored examples are available yet.")
        st.stop()
    assignments = read_json(root / "data/review_assignments.json", {}).get("assignments", {})
    scope = st.selectbox("Work list", ["My assigned examples", "All examples / help another member"] if role == "student" else ["All examples for independent checking"])
    split = st.selectbox("Dataset split", ["All", "Development", "Test"])
    component = st.selectbox("AI component", ["All", "extraction", "agent", "memory"])
    language = st.selectbox("Language", ["All", "en", "ur", "ru"],
                            format_func=lambda x: {"en": "English", "ur": "Urdu script", "ru": "Roman Urdu"}.get(x, x))
    selected = [(p, x) for p, x in all_items
                if (role != "student" or scope != "My assigned examples" or not assignments or assignments.get(x["id"]) == member)
                and (split == "All" or x["split"] == {"Development": "dev", "Test": "test"}.get(split))
                and (component == "All" or x["component"] == component)
                and (language == "All" or x["language"] == language)
                and (mode != "language" or x["language"] in {"ur", "ru"})]
    groups = {p: [x for file, x in all_items if file == p] for p, _x in selected}
    if mode == "blind":
        selected = [(p, x) for p, x in selected if blind_sample(groups[p], x)]
    reviews = read_records(root / "data/reviews.jsonl")
    blind = read_records(root / "data/blind_labels.jsonl")
    issues = read_records(root / "data/review_issues.jsonl")

    def done(path, value):
        return complete(value, groups[path], reviews, blind, role, reviewer)

    def flagged(value):
        return has_issue(value, issues, role, reviewer)

    completed_count = sum(done(p, x) for p, x in selected)
    flagged_count = sum(not done(p, x) and flagged(x) for p, x in selected)
    left, middle, right = st.columns(3)
    left.metric("Accepted by me", completed_count)
    middle.metric("Awaiting my review", len(selected)-completed_count-flagged_count)
    right.metric("Flagged / needs correction", flagged_count)
    queue = st.selectbox("Show examples", ["Awaiting my review", "Flagged for correction", "All in this work list"])
    visible = [(p, x) for p, x in selected if queue == "All in this work list"
               or (queue == "Flagged for correction" and flagged(x) and not done(p, x))
               or (queue == "Awaiting my review" and not done(p, x) and not flagged(x))]
    if not visible:
        st.info("This queue is empty. Check flagged examples and other filters; zero awaiting review is not final evaluation approval.")
        st.stop()
    identifier = st.selectbox("Example", [x["id"] for _, x in visible])
    path, item = next((p, x) for p, x in visible if x["id"] == identifier)
    version = item_hash(item)
    prefix = f"{identifier}-{role}-{reviewer}-{version}"
    st.caption(f"{item['split']} · {item['component']} · {item['language']} · authored fictional example")
    st.subheader("Read the source")
    master = next((x for x in groups[path] if x["id"] == identifier.rsplit("-", 1)[0]+"-en"), None)
    if item["language"] != "en" and master:
        left, right = st.columns(2)
        with left:
            st.markdown("**English master**")
            show_source(master)
        with right:
            st.markdown("**Selected language**")
            show_source(item)
    else:
        show_source(item)
    if blind_sample(groups[path], item) and not owns_blind(item, blind, role, reviewer):
        st.subheader("Choose your independent labels first")
        st.write("The proposed key is hidden. Answer from the source, without asking someone for their labels.")
        labels = blind_labels(item, prefix)
        own_labels = st.checkbox("These are my own judgments made before seeing the proposed key.", key=prefix+"-blind-confirm")
        if st.button("Save my labels and show the proposed key", key=prefix+"-blind-save"):
            if not identity or not labels or not own_labels:
                st.error("Confirm your identity, choose each answer and confirm these are your own judgments.")
            else:
                current = next(x for x in read_records(path) if x["id"] == identifier)
                if item_hash(current) != version:
                    st.error("This example changed. Reload and read it again before labeling.")
                else:
                    record_blind(root / "data/blind_labels.jsonl", {
                        "item_id": identifier, "item_sha256": version, "source_sha256": source_hash(item),
                        "component": item["component"], "language": item["language"], "split": item["split"],
                        "reviewer": reviewer, "role": role, "labels": labels,
                        "checked_at": datetime.now(timezone.utc).isoformat()}, root / "data/double_labels.jsonl")
                    st.session_state["review_notice"] = "Original labels saved. Now compare the proposed key and finish this example."
                    st.rerun()
        st.stop()
    st.subheader("Proposed answer — check it, it may be wrong")
    show_proposed(item)
    paired = root / "data/double_labels.jsonl"
    disagreements = [r for r in read_records(paired) if r["item_id"] == identifier and same_source(r, item)
                     and r["student_labels"] != r["reader_labels"] and not r.get("resolution")]
    if disagreements:
        st.warning("The independent labels disagree. Discuss this example; acceptance alone does not resolve it.")
        if role == "student":
            with st.expander("Record a real discussed resolution"):
                pair = disagreements[-1]
                st.json({"Student's original labels": pair["student_labels"], "Reader's original labels": pair["reader_labels"]})
                selection = st.selectbox("Which labels did you agree are correct?", [CHOOSE, "Student labels", "Reader labels"], key=prefix+"-resolution-labels")
                reason = st.selectbox("Reason agreed after discussion", [CHOOSE, "The source states this time limit",
                    "This is a one-off action rather than a lasting rule", "The source explicitly requests this action",
                    "Human draft approval is required / blocked as labeled", "The translation and negation support this reading"], key=prefix+"-resolution-reason")
                discussed = st.checkbox("We actually discussed this example and agreed on these labels and reason.", key=prefix+"-discussed")
                if st.button("Save discussed resolution", key=prefix+"-resolve"):
                    labels = pair["student_labels"] if selection == "Student labels" else pair["reader_labels"]
                    if not identity or not discussed or selection == CHOOSE or reason == CHOOSE:
                        st.error("Record your actual discussed choice and reason before saving.")
                    elif any(item["gold"].get(key) != value for key, value in labels.items()):
                        st.error("The agreed labels differ from the proposed key. Choose Needs correction below; the key must be corrected and rechecked first.")
                    else:
                        resolve_pair(paired, identifier, pair.get("source_sha256", pair["item_sha256"]),
                                     json.dumps({"agreed_labels": labels, "reason": reason}), reviewer, datetime.now(timezone.utc).isoformat())
                        st.session_state["review_notice"] = "Actual resolution saved; original labels are preserved."
                        st.rerun()
    decision = st.selectbox("My decision after reading", [CHOOSE, "Correct as written", "Needs correction", "I cannot judge"], key=prefix+"-decision")
    if decision in ("Needs correction", "I cannot judge"):
        reasons = st.multiselect("What needs attention? Choose all that apply", ISSUES, key=prefix+"-issues")
        observed = st.checkbox("I read this example and am recording my own concern.", key=prefix+"-issue-confirm")
        if st.button("Save concern and continue", key=prefix+"-issue-save"):
            if not identity or not observed or not reasons:
                st.error("Confirm your identity and choose the concern you actually found.")
            else:
                record = {"item_id": identifier, "item_sha256": version, "reviewer": reviewer, "role": role,
                          "decision": decision, "issues": reasons, "accepted": False,
                          "checked_at": datetime.now(timezone.utc).isoformat()}
                try:
                    record_acceptance(path, item, record, root / "data/review_issues.jsonl")
                    st.session_state["review_notice"] = "Concern saved. This example was NOT accepted; it stays flagged until corrected and rechecked."
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        st.stop()
    if decision != "Correct as written":
        st.info("Choose your actual decision. Flag an error or uncertainty instead of accepting it.")
        st.stop()
    st.subheader("Confirm the units you actually checked")
    units = item.get("review_units", [identifier])
    checked = [unit for unit in units if st.checkbox(f"I checked {unit}", key=prefix+"-unit-"+unit)]
    checks = {}
    if role == "independent_reader":
        for key, label in [("meaning_equivalent", "Meaning matches the English master"), ("negation_correct", "Negation is correct"),
                           ("time_limit_correct", "Time limits are correct"), ("value_correct", "Values are correct")]:
            checks[key] = st.checkbox(label, key=prefix+key)
        natural = st.selectbox("Natural wording", [CHOOSE, 1, 2, 3],
                               format_func=lambda x: {1: "1 — weak / unnatural", 2: "2 — understandable", 3: "3 — natural"}.get(x, x), key=prefix+"-natural")
        checks["natural_wording"] = natural if natural != CHOOSE else None
    note = st.selectbox("Review note", ["No changes needed", "Checked meaning, negation and time wording",
                                       "Checked recipient / CC / tool arguments", "Checked every conversation unit and probe"], key=prefix+"-note")
    affirm = st.checkbox("I checked every selected unit and accept this example and key as written.", key=prefix+"-affirm")
    if st.button("Save this example and continue", type="primary", key=prefix+"-accept"):
        if not identity or not affirm or set(checked) != set(units):
            st.error("Confirm your identity and check every unit yourself before accepting.")
        elif role == "independent_reader" and (not all(checks.get(key) for key in
                ("meaning_equivalent", "negation_correct", "time_limit_correct", "value_correct"))
                or checks["natural_wording"] not in (1, 2, 3)):
            st.error("Complete the language checks and natural-wording dropdown.")
        else:
            record = {"item_id": identifier, "item_sha256": version, "reviewer": reviewer, "role": role,
                      "accepted": True, "checked_units": checked, "language_checks": checks, "comment": note,
                      "checked_at": datetime.now(timezone.utc).isoformat()}
            try:
                record_acceptance(path, item, record, root / "data/reviews.jsonl")
                st.session_state["review_notice"] = "One example accepted. Continue with the next; this does not accept the whole dataset."
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
