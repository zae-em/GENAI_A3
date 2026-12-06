import json

import pytest

from app.review.records import item_hash
from eval import run_expanded as runner


@pytest.fixture
def capture(tmp_path, monkeypatch):
    data = tmp_path / "data/available_eval_v2"
    out = tmp_path / "results/a4_expanded"
    original = tmp_path / "results/a4/reviewed_rows.jsonl"
    (data / "test").mkdir(parents=True)
    original.parent.mkdir(parents=True)
    item = {"id": "authored-fixture-en", "component": "extraction", "language": "en", "split": "test",
            "fictional": True, "text": "An authored software fixture", "gold": {"is_instruction": False}}
    (data / "test/extraction.jsonl").write_text(json.dumps(item)+"\n")
    (data / "test/agent.jsonl").write_text("")
    config = {"extraction_alternatives": ["E0", "E2"], "agent_alternatives": ["A0", "A1"], "generation_seed": 1}
    (data / "freeze.json").write_text(json.dumps({"config": config}))
    (data / "runner_freeze.json").write_text("{}")
    rows = [{"id": item["id"], "component": item["component"], "variant": v, "item_sha256": item_hash(item),
             "freeze_sha256": "original-fixture-freeze", "predicted": {"is_instruction": False},
             "error": None} for v in ("E0", "E2")]
    original.write_text("".join(json.dumps(row)+"\n" for row in rows))
    monkeypatch.setattr(runner, "ROOT", tmp_path)
    monkeypatch.setattr(runner, "DATA", data)
    monkeypatch.setattr(runner, "OUT", out)
    monkeypatch.setattr(runner, "verify_expanded", lambda **kwargs: {"config": config})
    monkeypatch.setattr(runner, "ModelClient", lambda *_: pytest.fail("Model-free reuse must not open a client"))
    return out / "reviewed_rows.jsonl", data


def test_exact_original_capture_is_reused_once_and_preserved(capture):
    path, _ = capture
    runner.run(0)
    first = path.read_bytes()
    runner.run(0)
    assert path.read_bytes() == first
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(rows) == 2
    assert all(row["observation_origin"]["kind"] == "exact_original_capture_reuse" for row in rows)


def test_reused_prediction_cannot_be_changed_or_relabelled_as_fresh(capture):
    path, _ = capture
    runner.run(0)
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    rows[0]["predicted"]["is_instruction"] = True
    path.write_text("".join(json.dumps(row)+"\n" for row in rows))
    with pytest.raises(ValueError, match="differs"):
        runner.run(0)
    rows[0]["observation_origin"] = {"kind": "new_inference"}
    path.write_text("".join(json.dumps(row)+"\n" for row in rows))
    with pytest.raises(ValueError, match="retain"):
        runner.run(0)


def test_changed_item_cannot_inherit_an_original_observation(capture):
    path, data = capture
    source = data / "test/extraction.jsonl"
    item = json.loads(source.read_text())
    item["text"] = "A different authored fixture"
    source.write_text(json.dumps(item)+"\n")
    with pytest.raises(ValueError, match="previously observed item changed"):
        runner.run(0)
    assert not path.exists()
