import json

from eval.timed_probe_cached import messages


def test_changing_question_clock_keeps_the_complete_history_prefix_identical():
    history = [{"role": "user", "content": "Do not CC the manager today.",
                "timestamp": "2026-11-20T20:00:00+05:00"}]
    probe = {"id": "fixture", "question": "Is the fictional restriction active?",
             "timestamp": "2026-11-20T23:59:59+05:00", "answer": "PRIVATE_FIXTURE_GOLD",
             "options": [{"id": "yes", "text": "Yes"}, {"id": "no", "text": "No"}]}
    before, _, _ = messages(history, "", probe, 1)
    after, _, _ = messages(history, "", probe | {"timestamp": "2026-11-21T00:00:00+05:00"}, 1)
    assert before[:-1] == after[:-1]
    assert '"period_active_at_question": true' in before[-1]["content"]
    assert '"period_active_at_question": false' in after[-1]["content"]
    assert "PRIVATE_FIXTURE_GOLD" not in json.dumps(before+after)
    assert history[0]["timestamp"] in before[1]["content"]
