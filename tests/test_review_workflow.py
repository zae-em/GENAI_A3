"""Review interactions use isolated fictional fixtures, never real student records."""
import json

from streamlit.testing.v1 import AppTest

from app.models.schemas import Extraction
from app.review.records import blind_sample, read_records
from app.review.workflow import MEMBERS, allocate


def fixture_data(root):
    data = root / "data"
    (data / "dev").mkdir(parents=True)
    (data / "test").mkdir()
    (data / "protocol.json").write_text(json.dumps({"independent_reader": "R01"}))
    items = []
    for language in ("en", "ur"):
        for index in range(6):
            identifier = f"fixture-extraction-{index}-{language}"
            content = f"Fictional fixture instruction {index} ({language})"
            gold = Extraction(is_instruction=True, kind="prohibition", action="cc", target="fixture", scope_phrase=content)
            items.append(dict(id=identifier, component="extraction", language=language, split="dev", fictional=True,
                              text=content, timestamp="2026-11-28T10:00:00+05:00", gold=gold.model_dump(), review_units=[identifier]))
    path = data / "dev/extraction.jsonl"
    path.write_text("".join(json.dumps(item)+"\n" for item in items))
    (data / "review_assignments.json").write_text(json.dumps({"assignments": {x["id"]: "23i-0684" for x in items}}))
    return path, items


def app_for(root, mode="student"):
    # Rendering may exceed Streamlit's three-second default on the CPU-only
    # evaluation laptop, particularly while the local model is loaded.
    app = AppTest.from_string(f"from pathlib import Path\nfrom app.review.form import main\nmain(Path({str(root)!r}))", default_timeout=15)
    app.query_params["member"] = "23i-0684"
    app.query_params["review"] = mode
    app.run()
    assert not app.exception
    return app


def element(app, kind, label):
    return next(x for x in getattr(app, kind) if x.label == label)


def choose_nonblind(app, items, language="en"):
    item = next(x for x in items if x["language"] == language and not blind_sample(items, x))
    element(app, "selectbox", "Example").select(item["id"]).run()
    return item


def test_assignments_keep_languages_together_and_preserve_existing_work(tmp_path):
    path, items = fixture_data(tmp_path)
    assignments, _ = allocate([(path, x) for x in items])
    for index in range(6):
        assert assignments[f"fixture-extraction-{index}-en"] == assignments[f"fixture-extraction-{index}-ur"]
    extra = items[0] | {"id": "fixture-extraction-new-en"}
    updated, _ = allocate([(path, x) for x in [*items, extra]], assignments)
    assert all(updated[key] == owner for key, owner in assignments.items())
    assert not (tmp_path / "data/reviews.jsonl").exists()


def test_member_link_does_not_auto_accept_and_save_advances_one_example(tmp_path):
    _path, items = fixture_data(tmp_path)
    app = app_for(tmp_path)
    assert element(app, "selectbox", "My name").value == "23i-0684"
    assert not app.text_area and not app.text_input
    item = choose_nonblind(app, items)
    element(app, "selectbox", "My decision after reading").select("Correct as written").run()
    element(app, "button", "Save this example and continue").click().run()
    assert not (tmp_path / "data/reviews.jsonl").exists()
    assert app.error
    element(app, "checkbox", "I am the selected person and will submit only checks I perform myself.").check()
    element(app, "checkbox", f"I checked {item['id']}").check()
    element(app, "checkbox", "I checked every selected unit and accept this example and key as written.").check()
    element(app, "button", "Save this example and continue").click().run()
    assert not app.exception
    rows = read_records(tmp_path / "data/reviews.jsonl")
    assert len(rows) == 1 and rows[0]["reviewer"] == MEMBERS["23i-0684"] and rows[0]["item_id"] == item["id"]
    assert element(app, "selectbox", "Example").value != item["id"]


def test_blind_dropdowns_hide_proposed_key_and_do_not_grant_acceptance(tmp_path):
    _path, items = fixture_data(tmp_path)
    app = app_for(tmp_path)
    item = next(x for x in items if blind_sample(items, x))
    element(app, "selectbox", "Example").select(item["id"]).run()
    assert not app.json
    element(app, "selectbox", "Is this a lasting instruction / rule?").select("Yes").run()
    element(app, "selectbox", "When should the rule apply?").select("until_revoked").run()
    element(app, "button", "Save my labels and show the proposed key").click().run()
    assert not (tmp_path / "data/blind_labels.jsonl").exists()
    element(app, "checkbox", "I am the selected person and will submit only checks I perform myself.").check()
    element(app, "checkbox", "These are my own judgments made before seeing the proposed key.").check()
    element(app, "button", "Save my labels and show the proposed key").click().run()
    assert not app.exception
    assert len(read_records(tmp_path / "data/blind_labels.jsonl")) == 1
    assert app.json and not (tmp_path / "data/reviews.jsonl").exists()


def test_dropdown_concern_is_saved_without_accepting_or_changing_the_key(tmp_path):
    path, items = fixture_data(tmp_path)
    before = path.read_bytes()
    app = app_for(tmp_path)
    item = choose_nonblind(app, items)
    element(app, "selectbox", "My decision after reading").select("Needs correction").run()
    element(app, "multiselect", "What needs attention? Choose all that apply").select("Wrong instruction / action label")
    element(app, "checkbox", "I am the selected person and will submit only checks I perform myself.").check()
    element(app, "checkbox", "I read this example and am recording my own concern.").check()
    element(app, "button", "Save concern and continue").click().run()
    assert not app.exception
    issues = read_records(tmp_path / "data/review_issues.jsonl")
    assert len(issues) == 1 and not issues[0]["accepted"] and issues[0]["item_id"] == item["id"]
    assert path.read_bytes() == before and not (tmp_path / "data/reviews.jsonl").exists()
    assert element(app, "selectbox", "Example").value != item["id"]


def test_reader_dropdown_still_requires_every_language_check(tmp_path):
    _path, items = fixture_data(tmp_path)
    app = app_for(tmp_path, "language")
    element(app, "selectbox", "My agreed anonymous reader ID").select("R01").run()
    item = choose_nonblind(app, items, "ur")
    element(app, "selectbox", "My decision after reading").select("Correct as written").run()
    element(app, "checkbox", "I am the selected person and will submit only checks I perform myself.").check()
    element(app, "checkbox", f"I checked {item['id']}").check()
    element(app, "checkbox", "I checked every selected unit and accept this example and key as written.").check()
    element(app, "button", "Save this example and continue").click().run()
    assert not (tmp_path / "data/reviews.jsonl").exists()
    for label in ("Meaning matches the English master", "Negation is correct", "Time limits are correct", "Values are correct"):
        element(app, "checkbox", label).check()
    element(app, "selectbox", "Natural wording").select(3)
    element(app, "button", "Save this example and continue").click().run()
    assert not app.exception
    rows = read_records(tmp_path / "data/reviews.jsonl")
    assert len(rows) == 1 and rows[0]["reviewer"] == "R01" and rows[0]["language_checks"]["natural_wording"] == 3
