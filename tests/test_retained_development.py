import pytest

from eval.memory_gate import item_hash
from eval.retained_development import export_prefix, validate_rows


def fixture():
    item = {"id": "fixture", "scenario_id": "fixture", "language": "en",
            "probes": [{"id": "p", "answer": "yes"}]}
    source = {"gold": "yes", "predicted": "no", "correct": False, "error": None,
              "option_order": ["yes", "no"], "study_sha256": "source study"}
    study = {"conditions": ["M0", "M1", "M2"], "summary_seeds": [1, 2, 3],
             "configuration": {"memory_budget": 100}, "reused_m0_rows": {"fixture/p": item_hash(source)}}
    row = {"item_id": "fixture", "condition": "M0", "seed": 1, "id": "p", "probe_seed": 1,
           "item_sha256": item_hash(item), "scenario_id": "fixture", "language": "en",
           "gold": "yes", "predicted": "no", "correct": False, "error": None,
           "option_order": ["yes", "no"],
           "reused_from": {"row_sha256": item_hash(source), "study_sha256": "source study"}}
    return item, study, row, {"fixture/p": source}


def test_source_score_and_reuse_provenance_cannot_be_replaced():
    item, study, row, sources = fixture()
    assert validate_rows([row], [item], study, sources) == 1+2*len(study["summary_seeds"])
    for bad in (dict(row, correct=True), dict(row, reused_from={}), dict(row, gold="no"), dict(row, predicted="yes", correct=True)):
        with pytest.raises(ValueError):
            validate_rows([bad], [item], study, sources)
    with pytest.raises(ValueError, match="duplicate"):
        validate_rows([row, row], [item], study, sources)


def test_success_requires_the_whole_memory_block_to_fit():
    item, study, row, sources = fixture()
    row.update(condition="M1", retained_memory_tokens=101)
    with pytest.raises(ValueError, match="budget"):
        validate_rows([row], [item], study, sources)


def test_raw_export_can_extend_but_cannot_rewrite_a_completed_row(tmp_path):
    path = tmp_path / "rows.jsonl"
    export_prefix(path, [{"id": "first", "correct": False}])
    before = path.read_bytes()
    with pytest.raises(ValueError, match="replace"):
        export_prefix(path, [{"id": "first", "correct": True}])
    assert path.read_bytes() == before
    export_prefix(path, [{"id": "first", "correct": False}, {"id": "second"}])
    assert path.read_bytes().startswith(before)
