import json

import pytest

from app.llm.client import ContextBudgetError
from eval.retained_clock import fit_memory, retained_memory, validated_entries

OLD = [{"role": "user", "content": "Do not CC the manager today.",
        "timestamp": "2026-11-20T08:00:00+05:00"},
       {"role": "user", "content": "The folder is blue.",
        "timestamp": "2026-11-20T09:00:00+05:00"}]
NOW = "2026-11-20T23:59:59+05:00"
AFTER = "2026-11-21T00:00:00+05:00"


def test_discarded_period_is_not_recovered_from_original_history():
    entries = [{"source_turn": 0, "text": "A manager was mentioned."}]
    body = json.loads(retained_memory(entries, OLD, [], NOW, "M1"))
    assert body["summary"][0]["code_time_periods"] == []
    assert "today" not in json.dumps(body)


def test_retained_period_resolves_exclusive_expiry_in_code():
    entries = [{"source_turn": 0, "text": OLD[0]["content"]}]
    before = json.loads(retained_memory(entries, OLD, [], NOW, "M1"))
    after = json.loads(retained_memory(entries, OLD, [], AFTER, "M1"))
    assert before["summary"][0]["code_time_periods"][0]["period_active_at_question"] is True
    assert after["summary"][0]["code_time_periods"][0]["period_active_at_question"] is False
    assert "active_instruction_ledger" not in before
    assert "active_instruction_ledger" in json.loads(retained_memory(entries, OLD, [], NOW, "M2"))


def test_summary_cannot_invent_source_anchor_or_computed_date():
    for entry in ({"source_turn": -1, "text": "today"}, {"source_turn": True, "text": "today"},
                  {"source_turn": 0, "text": "expires 2026-11-21"}):
        with pytest.raises(ValueError):
            validated_entries([entry], OLD)


class ByteCounter:
    def count(self, text):
        return len(text.encode("utf-8"))


def test_one_fixed_summary_fits_every_clock_including_metadata():
    entries = [{"source_turn": 0, "text": OLD[0]["content"]}, {"source_turn": 1, "text": OLD[1]["content"]}]
    counter = ByteCounter()
    budget = max(counter.count(retained_memory(entries[:1], OLD, [], stamp, "M2")) for stamp in (NOW, AFTER))
    fitted = fit_memory(entries, OLD, [], [NOW, AFTER], "M2", budget, counter)
    assert fitted["entries"] == entries[:1]
    assert fitted["removed_entries"] == 1
    for stamp in (NOW, AFTER):
        assert counter.count(retained_memory(fitted["entries"], OLD, [], stamp, "M2")) <= budget
    with pytest.raises(ContextBudgetError):
        fit_memory([], OLD, [], [NOW], "M2", 1, counter)
