import json
import sqlite3
from types import SimpleNamespace

from eval.retained_clock import retained_memory
from eval.retained_experiment import collect_item
from eval.retained_probe import messages
from eval.run_memory_pilot import Journal
from eval.timed_probe_cached import messages as original_messages

OLD = [{"role": "user", "content": "Discarded sentinel: do not CC the manager today.",
        "timestamp": "2026-11-20T08:00:00+05:00"}]
RECENT = [{"role": "user", "content": "The memo concerns a fictional project.",
           "timestamp": "2026-11-21T08:00:00+05:00"}]
PROBE = {"id": "p", "timestamp": "2026-11-21T09:00:00+05:00", "question": "Is the example allowed?",
         "options": [{"id": "yes", "text": "Yes"}, {"id": "no", "text": "No"}],
         "answer": "yes", "failure_type": "inflation", "private_gold_sentinel": "never disclose this key metadata"}


def test_full_history_request_remains_the_registered_baseline():
    assert messages(OLD+RECENT, "", PROBE) == original_messages(OLD+RECENT, "", PROBE, 1)


def test_compacted_request_never_restores_discarded_text_or_periods():
    memory = retained_memory([{"source_turn": 0, "text": "A manager was mentioned."}], OLD, [],
                             PROBE["timestamp"], "M1")
    request, _, _ = messages(RECENT, memory, PROBE, source_offset=len(OLD))
    rendered = json.dumps(request)
    assert "Discarded sentinel" not in rendered
    assert "never disclose this key metadata" not in rendered
    assert "source turn 1," in request[1]["content"]
    clock = json.loads(request[-1]["content"].split("\n")[1])
    assert clock["source_time_periods"] == []
    assert json.loads(memory)["summary"][0]["code_time_periods"] == []


class ByteCounter:
    def count(self, text):
        return len(text.encode())


class FixtureClient:
    settings = SimpleNamespace(model="anchor-qwen", prompt_format="official_chat")
    tokenizer = ByteCounter()

    def __init__(self, fail_first_summary=False):
        self.calls = []
        self.fail_first_summary = fail_first_summary

    def call(self, request, **kwargs):
        self.calls.append((request, kwargs))
        if kwargs["purpose"] == "compaction":
            if self.fail_first_summary:
                self.fail_first_summary = False
                return {"message": {"content": "invalid fixture output"}, "cap_hit": False}
            text = json.dumps({"entries": [{"source_turn": 0, "text": "A memo was discussed."}]})
        elif kwargs["purpose"] == "extraction":
            text = json.dumps({"is_instruction": False})
        else:
            text = json.dumps({"answer": "yes"})
        return {"message": {"content": text}, "cap_hit": False}


def item():
    return {"id": "software-fixture", "scenario_id": "software-fixture", "language": "en",
            "history": OLD+RECENT+[dict(RECENT[0], role="assistant")],
            "probes": [PROBE, dict(PROBE, id="p2")]}


def test_conditions_share_recent_window_and_resume_without_repeating_calls():
    client = FixtureClient()
    settings = SimpleNamespace(keep_last_turns=1, memory_budget=1024)
    with sqlite3.connect(":memory:") as db:
        journal = Journal(db, {"software_fixture": True})
        collect_item(item(), client, settings, journal)
        count = len(client.calls)
        collect_item(item(), client, settings, journal)
        assert len(client.calls) == count
        rows = journal.records("probe")
        assert {(r["condition"], r["seed"]) for r in rows} == {
            ("M0", 1), ("M1", 1), ("M1", 2), ("M1", 3), ("M2", 1), ("M2", 2), ("M2", 3)}
        assert all(r["probe_seed"] == 1 for r in rows)
        compacted = [request for request, kw in client.calls if kw["purpose"] == "probe" and "retained-source" in kw["prompt_version"]]
        recent_windows = [request[1:-1] for request in compacted]
        assert all(window == recent_windows[0] for window in recent_windows)
        summary_calls = [kw for _, kw in client.calls if kw["purpose"] == "compaction"]
        assert all(kw["max_tokens"] < settings.memory_budget for kw in summary_calls)
        assert all(r["retained_memory_tokens"] <= settings.memory_budget for r in rows if r["condition"] != "M0")


def test_invalid_summary_is_a_saved_failure_never_retried_on_resume():
    client = FixtureClient(fail_first_summary=True)
    settings = SimpleNamespace(keep_last_turns=1, memory_budget=1024)
    with sqlite3.connect(":memory:") as db:
        journal = Journal(db, {"software_fixture": True})
        collect_item(item(), client, settings, journal)
        failed = [r for r in journal.records("probe") if r["condition"] == "M1" and r["seed"] == 1]
        assert len(failed) == len(item()["probes"])
        assert all(r["error"] == "JSONDecodeError" and r["correct"] is False for r in failed)
        count = len(client.calls)
        collect_item(item(), client, settings, journal)
        assert len(client.calls) == count
