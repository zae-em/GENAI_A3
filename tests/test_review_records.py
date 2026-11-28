import json

import pytest

from app.review.records import (
    authorized,
    item_hash,
    pair_labels,
    read_records,
    record_acceptance,
    record_blind,
    same_source,
    save_correction,
    source_hash,
)


def test_shared_review_access_rejects_absent_and_incorrect_keys():
    import hashlib
    digest = hashlib.sha256(b"fictional-test-key").hexdigest()
    assert authorized("fictional-test-key", digest)
    assert not authorized("", digest)
    assert not authorized("wrong-key", digest)


def test_adjudicating_the_answer_key_preserves_original_source_labels():
    item = {"id": "fictional", "text": "Do not CC manager today", "gold": {"scope_type": "until_revoked"}}
    original = {"source_sha256": source_hash(item), "item_sha256": item_hash(item)}
    corrected = item | {"gold": {"scope_type": "today"}}
    assert same_source(original, corrected)
    assert not same_source(original, corrected | {"text": "CC manager tomorrow"})


def test_concurrent_item_edits_do_not_overwrite_another_reviewers_correction(tmp_path):
    path = tmp_path / "fictional.jsonl"
    first, second = {"id": "a", "text": "first"}, {"id": "b", "text": "second"}
    path.write_text(json.dumps(first)+"\n"+json.dumps(second)+"\n")
    save_correction(path, first, first | {"text": "first corrected"})
    save_correction(path, second, second | {"text": "second corrected"})
    assert [r["text"] for r in read_records(path)] == ["first corrected", "second corrected"]
    with pytest.raises(ValueError, match="Another reviewer"):
        save_correction(path, first, first | {"text": "stale overwrite"})
    with pytest.raises(ValueError, match="changed"):
        record_acceptance(path, first, {"accepted": True}, tmp_path / "reviews.jsonl")
    assert not (tmp_path / "reviews.jsonl").exists()


def test_blind_records_need_two_distinct_humans_and_preserve_original_disagreement(tmp_path):
    row = {"item_id": "fictional", "item_sha256": item_hash({"id": "fictional"}),
           "language": "en", "component": "extraction", "role": "student", "reviewer": "fixture-student",
           "labels": {"is_instruction": True, "scope_type": "today"}}
    path, paired = tmp_path / "blind.jsonl", tmp_path / "paired.jsonl"
    record_blind(path, row, paired)
    assert not paired.exists()
    same_person = row | {"role": "independent_reader"}
    assert pair_labels([row, same_person]) == []
    reader = row | {"role": "independent_reader", "reviewer": "fixture-reader",
                    "labels": {"is_instruction": False, "scope_type": "until_revoked"}}
    record_blind(path, reader, paired)
    actual = read_records(paired)
    assert actual[0]["student_labels"] == row["labels"]
    assert actual[0]["reader_labels"] == reader["labels"] and actual[0]["resolution"] is None
