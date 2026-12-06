import json
from uuid import uuid4

import pytest

from scripts import sync_final_reviews as sync

FIRST, SECOND = "fixture-a", "fixture-b"
TIME = "2026-01-01T12:00:00+00:00"


@pytest.fixture
def batch(monkeypatch):
    monkeypatch.setattr(sync, "MEMBERS", {FIRST: {}, SECOND: {}})
    return {"round_id": sync.ROUND, "cards": [
        {"id": "story", "kind": "memory", "members": [FIRST], "source_sha256": "s",
         "source_item": {"id": "story"}, "probes": [{"id": "p", "options": [{"id": "a"}, {"id": "b"}]}]},
        {"id": "plan", "kind": "protocol", "source_sha256": "p", "members": [FIRST, SECOND]},
        *[{"id": c, "kind": "output", "members": [FIRST, SECOND], "source_sha256": c,
           "language": "en", "variant_private": "fixture", "observation_id": c} for c in ("one", "two")]]}


def event(case, member, phase, **data):
    return {"event_id": str(uuid4()), "round_id": sync.ROUND, "case_id": case, "member_id": member,
            "phase": phase, "source_sha256": {"plan": "p", "story": "s"}.get(case, case), "created_at": TIME,
            "payload_json": json.dumps({"own_work": True, **data})}


def initial(read=True):
    return event("story", FIRST, "memory_initial", answers={"p": "a"}, can_read_language=read)


def accept():
    return event("story", FIRST, "memory_verdict", decision="accept", wording=3, language_match="all_match")


def export(*events):
    return {"generated_at": TIME, "events": list(events)}


def rate(case, member, value):
    return event(case, member, "output_rating", correctness=value, groundedness=2, clarity=value)


def test_retains_persons_original_answer_with_verdict_and_protocol_choices(batch):
    blind, verdict = initial(), accept()
    rows, evidence, report = sync.analyze(batch, export(blind, verdict,
        event("plan", FIRST, "protocol", plan="original_plan"), event("plan", SECOND, "protocol", plan="unsure")))
    assert rows == [{"id": "story"}]
    saved = evidence["items"]["story"]
    assert saved["initial"]["cloud_event_id"] == blind["event_id"]
    assert saved["cloud_event_id"] == verdict["event_id"] and saved["member_id"] == FIRST
    assert not report["both_confirm_original_plan"] and report["protocol_decisions_received"] == 2


def test_accept_only_follows_language_checks_and_both_plan_decisions(batch):
    rows, evidence, report = sync.analyze(batch, export(initial(False),
        event("story", FIRST, "memory_verdict", decision="flag", reason="language"),
        event("plan", FIRST, "protocol", plan="original_plan"), event("plan", SECOND, "protocol", plan="original_plan")))
    assert not rows and not evidence["items"]
    assert report["memory_flags"][0]["verdict"]["data"]["reason"] == "language"
    assert report["both_confirm_original_plan"]
    for invalid in (export(accept()), export(initial(False), accept()),
                    export(initial(), event("story", FIRST, "memory_verdict", decision="accept",
                                            wording="3", language_match="all_match"))):
        with pytest.raises(ValueError):
            sync.analyze(batch, invalid)


def test_wrong_sources_members_phases_and_duplicate_events_fail_closed(batch):
    blind = initial()
    for events in ([blind, blind], [blind, initial()], [blind | {"source_sha256": "different"}],
                   [blind | {"member_id": SECOND}], [blind | {"phase": "output_rating"}],
                   [rate("one", FIRST, True)], [rate("one", FIRST, 3)],
                   [event("story", FIRST, "memory_initial", answers={"extra": "a"}, can_read_language=True)]):
        with pytest.raises(ValueError):
            sync.analyze(batch, export(*events))


def test_paired_ratings_hide_scores_until_the_whole_sample_is_complete(batch):
    first = [rate("one", FIRST, 0), rate("two", FIRST, 2)]
    second = [rate("one", SECOND, 2), rate("two", SECOND, 2)]
    report = sync.analyze(batch, export(*first, second[0]))[2]
    assert report["paired_output_count"] == 1 and report["paired_outputs"] == []
    assert report["agreement_by_criterion"] is None
    report = sync.analyze(batch, export(*first, *second))[2]
    assert report["all_output_ratings_received"]
    assert report["agreement_by_criterion"]["correctness"] == {"n": 2, "agreement": .5, "kappa": 0}
    assert report["agreement_by_criterion"]["groundedness"] == {"n": 2, "agreement": 1, "kappa": None}
    assert sync.rating_statistics(report["paired_outputs"]) == report["agreement_by_criterion"]


def test_older_or_changed_export_cannot_replace_synced_data(tmp_path, batch):
    for name in ("data/final_closeout", "results/a4_closeout", "private"):
        (tmp_path / name).mkdir(parents=True)
    blind, verdict = initial(), accept()
    full = export(blind, verdict)
    sync.persist(tmp_path, batch, full)
    before = (tmp_path / "data/final_closeout/accepted_dev_evidence.json").read_bytes()
    sync.persist(tmp_path, batch, full)
    with pytest.raises(ValueError, match="Previously synced"):
        sync.persist(tmp_path, batch, export(blind))
    with pytest.raises(ValueError, match="Previously synced"):
        sync.persist(tmp_path, batch, export(blind, verdict | {"created_at": "2026-01-01T12:01:00+00:00"}))
    assert (tmp_path / "data/final_closeout/accepted_dev_evidence.json").read_bytes() == before


def test_only_complete_final_round_can_be_reproduced_from_shared_events(tmp_path, batch):
    for name in ("data/final_closeout", "results/a4_closeout", "private"):
        (tmp_path / name).mkdir(parents=True)
    events = [initial(), accept(), event("plan", FIRST, "protocol", plan="original_plan"),
              event("plan", SECOND, "protocol", plan="original_plan"),
              *[rate(c, m, 2) for c in ("one", "two") for m in (FIRST, SECOND)]]
    other_round = events[0] | {"round_id": "historic"}
    path = tmp_path / "results/a4_closeout/final_review_events.json"
    sync.persist(tmp_path, batch, export(other_round, *events[:-1]))
    assert not path.exists()
    sync.persist(tmp_path, batch, export(other_round, *events))
    recorded = json.loads(path.read_text())
    assert recorded["events"] == events and sync.analyze(batch, recorded)[2]["all_assigned_cards_submitted"]


def test_completed_export_clock_does_not_rewrite_frozen_human_evidence(tmp_path, batch):
    for name in ("data/final_closeout", "results/a4_closeout", "private"):
        (tmp_path / name).mkdir(parents=True)
    events = [initial(), accept(), event("plan", FIRST, "protocol", plan="original_plan"),
              event("plan", SECOND, "protocol", plan="original_plan"),
              *[rate(c, m, 2) for c in ("one", "two") for m in (FIRST, SECOND)]]
    sync.persist(tmp_path, batch, export(*events))
    paths = [tmp_path / "results/a4_closeout" / name for name in ("final_review_events.json", "final_review_sync.json")]
    before = [path.read_bytes() for path in paths]
    sync.persist(tmp_path, batch, {"events": events, "generated_at": "2026-01-02T12:00:00+00:00"})
    assert [path.read_bytes() for path in paths] == before
