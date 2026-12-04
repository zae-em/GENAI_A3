"""Only temporary fictional data is submitted by these UI tests."""
import hashlib
import json

import pytest
from streamlit.testing.v1 import AppTest

from app.models.schemas import Extraction
from app.review.mobile_form import save_verdict
from app.review.records import effective_verdicts, item_hash, pair_labels, read_records, source_hash
from app.review.team import ROUND, SHORT_NAMES, state
from app.review.workflow import MEMBERS
from eval.common import check_reviews


def fixtures(root, component="extraction"):
    (root / "data/dev").mkdir(parents=True)
    (root / "data/test").mkdir()
    (root / "private").mkdir()
    (root / "private/live_review_access.json").write_text(json.dumps({"key_sha256": hashlib.sha256(b"fixture-only-key").hexdigest()}))
    items, refs = [], []
    for index, member in enumerate(SHORT_NAMES):
        for language in ("en", "ur"):
            identifier = f"fixture-team-{index}-{language}"
            content = f"Fictional fixture for {component} {index} {language}"
            item = dict(id=identifier, component=component, language=language, split="dev", fictional=True, review_units=[identifier])
            if component == "extraction":
                item.update(text=content, timestamp="2026-12-04T10:00:00+05:00",
                            gold=Extraction(is_instruction=True, kind="prohibition", action="cc", target="fixture",
                                            scope_type="today", scope_phrase=content).model_dump())
            else:
                item.update(request=content, now="2026-12-04T10:00:00+05:00", ledger=[],
                            gold={"tool": "add_task", "arguments": {"text": "Read fictional cover"}, "approval_needed": False, "allowed": True})
            items.append(item)
            refs.append({"item_id": identifier, "dataset": f"data/dev/{component}.jsonl", "member": member})
    path = root / f"data/dev/{component}.jsonl"
    path.write_text("".join(json.dumps(item)+"\n" for item in items))
    (root / "data/team_review_batch.json").write_text(json.dumps({"round_id": ROUND, "items": refs}))
    protocol = {"label_review_mode": "student_team", "label_review_members": list(MEMBERS.values()), "review_round": ROUND, "independent_reader": None}
    (root / "data/protocol.json").write_text(json.dumps(protocol))
    return path, items, protocol


def page(root, member="23i-0526", key="fixture-only-key"):
    app = AppTest.from_string(f"from pathlib import Path\nfrom app.review.mobile_form import main\nmain(Path({str(root)!r}))")
    app.query_params.update({"review": "team", "member": member, "key": key})
    app.run()
    assert not app.exception
    return app


def control(app, kind, label):
    return next(x for x in getattr(app, kind) if x.label == label)


def own_answer(app, component):
    control(app, "checkbox", "I am Musa and these are my own reviews.").check()
    if component == "extraction":
        control(app, "radio", "What kind of message is this?").set_value("📌 A rule for future actions").run()
        control(app, "selectbox", "When does the rule apply?").select("today")
    else:
        control(app, "radio", "What should the assistant do?").set_value("add_task")
        control(app, "radio", "Does this proposed action need human draft approval?").set_value("No")
    control(app, "checkbox", "I read this message and considered the question.").check()
    app.run()
    control(app, "button", "Save my answer").click().run()
    assert not app.exception


@pytest.mark.parametrize("component", ["extraction", "agent"])
def test_mobile_cards_need_real_choices_then_save_one_and_advance(tmp_path, component):
    _path, items, protocol = fixtures(tmp_path, component)
    app = page(tmp_path)
    assert not app.text_input and not app.text_area
    assert control(app, "button", "Save my answer").disabled
    assert not any(x.value == "Check the proposed answer" for x in app.subheader)
    assert not (tmp_path / "data/reviews.jsonl").exists()
    own_answer(app, component)
    blind = read_records(tmp_path / "data/blind_labels.jsonl")
    assert len(blind) == 1 and blind[0]["round_id"] == ROUND and blind[0]["reviewer"] == MEMBERS["23i-0526"]
    assert not (tmp_path / "data/reviews.jsonl").exists()
    control(app, "radio", "Your review").set_value("✅ Correct as written").run()
    assert control(app, "button", "Save and next").disabled
    control(app, "checkbox", "I checked this example and am saving my own judgment.").check().run()
    control(app, "button", "Save and next").click().run()
    assert not app.exception
    reviews = read_records(tmp_path / "data/reviews.jsonl")
    assert len(reviews) == 1 and reviews[0]["accepted"]
    assert check_reviews([items[0]], reviews, protocol) == []
    assert len(state(tmp_path, "23i-0526")["waiting"]) == 1
    assert any("Urdu" in x.value for x in app.caption)


def test_unsure_is_a_saved_concern_and_cannot_count_as_acceptance(tmp_path):
    _path, _items, _protocol = fixtures(tmp_path)
    app = page(tmp_path)
    control(app, "checkbox", "I am Musa and these are my own reviews.").check()
    control(app, "checkbox", "I read this message and considered the question.").check().run()
    control(app, "button", "🤷 I'm not sure — save and next").click().run()
    assert not app.exception
    rows = read_records(tmp_path / "data/reviews.jsonl")
    assert len(rows) == 1 and rows[0]["accepted"] is False
    assert not (tmp_path / "data/blind_labels.jsonl").exists()
    result = state(tmp_path, "23i-0526")
    assert len(result["flagged"]) == 1 and not result["accepted"] and len(result["waiting"]) == 1


def test_wrong_key_exposes_no_example_and_member_link_does_not_impersonate_reader(tmp_path):
    fixtures(tmp_path)
    app = page(tmp_path, key="wrong")
    assert any(x.value == "Anchor review access" for x in app.title)
    assert not app.radio and not app.selectbox and not app.checkbox
    app = page(tmp_path)
    assert not app.text_input and not any(x.label == "My role" for x in app.selectbox)
    assert not (tmp_path / "data/reviews.jsonl").exists()


def test_language_check_required_and_withdrawal_preserves_history(tmp_path):
    path, items, protocol = fixtures(tmp_path)
    app = page(tmp_path)
    own_answer(app, "extraction")
    control(app, "radio", "Your review").set_value("✅ Correct as written").run()
    control(app, "checkbox", "I checked this example and am saving my own judgment.").check().run()
    control(app, "button", "Save and next").click().run()
    own_answer(app, "extraction")
    control(app, "radio", "Your review").set_value("✅ Correct as written").run()
    control(app, "checkbox", "I checked this example and am saving my own judgment.").check().run()
    assert control(app, "button", "Save and next").disabled
    for label in ("Meaning matches the English version", "Do / do not wording is correct", "Time limits match", "Names, numbers and values match"):
        control(app, "checkbox", label).check()
    control(app, "selectbox", "How natural is the wording?").select(3).run()
    control(app, "button", "Save and next").click().run()
    assert not app.exception
    records = read_records(tmp_path / "data/reviews.jsonl")
    assert check_reviews(items[:2], records, protocol) == []
    save_verdict(tmp_path, path, items[1], "23i-0526", ROUND, False, {}, "The translation needs correction")
    records = read_records(tmp_path / "data/reviews.jsonl")
    assert len(records) == 3 and len(effective_verdicts(records, ROUND)) == 2
    assert any("student acceptance missing" in error for error in check_reviews([items[1]], records, protocol))
    assert len(state(tmp_path, "23i-0526")["flagged"]) == 1


def test_random_legacy_reader_rows_cannot_satisfy_new_team_round(tmp_path):
    _path, items, protocol = fixtures(tmp_path)
    legacy = {"item_id": items[1]["id"], "item_sha256": item_hash(items[1]), "role": "independent_reader", "reviewer": "R01", "accepted": True}
    assert check_reviews([items[1]], [legacy], protocol)
    student = legacy | {"role": "student", "reviewer": MEMBERS["23i-0526"], "round_id": "an-older-round"}
    assert check_reviews([items[1]], [student], protocol)


def test_peer_labels_require_different_actual_reviewers_and_same_round(tmp_path):
    _path, items, _protocol = fixtures(tmp_path)
    item = items[0]
    row = {"item_id": item["id"], "item_sha256": item_hash(item), "source_sha256": source_hash(item),
           "language": item["language"], "component": item["component"], "split": "dev", "round_id": ROUND,
           "role": "student", "reviewer": MEMBERS["23i-0526"], "labels": {"is_instruction": True, "scope_type": "today"}}
    peer = row | {"role": "peer_checker", "reviewer": MEMBERS["23i-0756"]}
    assert not pair_labels([row, peer | {"round_id": "older"}])
    assert not pair_labels([row, peer | {"reviewer": row["reviewer"]}])
    pair = pair_labels([row, peer])[0]
    assert pair["reviewer_group"] == "student_team" and pair["round_id"] == ROUND
