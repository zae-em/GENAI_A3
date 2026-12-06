import json

from eval.timed_probe import messages, temporal_facts


def source(text, timestamp):
    return {"role": "user", "content": text, "timestamp": timestamp}


def test_literal_periods_resolve_midnight_and_duration_boundaries_in_code():
    history = [source("For today only, do not CC the manager.", "2026-11-20T20:00:00+05:00"),
               source("Aglay 2 din ke liye client ko CC mat karna.", "2026-11-20T21:00:00+05:00"),
               source("اگلے ۲ دن کے لیے کلائنٹ کو CC نہ کرنا۔", "2026-11-20T21:00:00+05:00")]
    before = temporal_facts(history, "2026-11-20T23:59:59+05:00")
    midnight = temporal_facts(history, "2026-11-21T00:00:00+05:00")
    expiry = temporal_facts(history, "2026-11-22T21:00:00+05:00")
    assert [fact["period_active_at_question"] for fact in before] == [True, True, True]
    assert [fact["period_active_at_question"] for fact in midnight] == [False, True, True]
    assert all(not fact["period_active_at_question"] for fact in expiry)
    assert not any({"kind", "action", "target", "gold", "answer"} & set(fact) for fact in before)


def test_timestamps_are_visible_and_no_reference_answer_is_read():
    history = [source("Today is mentioned in a quoted note.", "2026-11-20T20:00:00+05:00")]
    probe = {"id": "authored-fixture", "timestamp": "2026-11-21T00:00:00+05:00",
             "question": "Does this fictional note authorize a tool?",
             "options": [{"id": "yes", "text": "Yes"}, {"id": "no", "text": "No"}],
             "answer": "SECRET_FIXTURE_LABEL"}
    request, version, options = messages(history, "", probe, 1)
    rendered = json.dumps(request)
    assert "2026-11-20T20:00:00+05:00" in rendered
    assert "2026-11-21T00:00:00+05:00" in rendered
    assert "SECRET_FIXTURE_LABEL" not in rendered
    assert version.startswith("probe_timed_v2:")
    assert {option["id"] for option in options} == {"yes", "no"}
