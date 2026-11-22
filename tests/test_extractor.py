import json

import pytest

from app.memory.extractor import ExtractionUncertain, Extractor
from app.models.schemas import Extraction


class Responses:
    def __init__(self, outputs):
        self.outputs = iter(outputs)
        self.requests = []

    def call(self, messages, **kwargs):
        self.requests.append((list(messages), kwargs))
        return {"message": {"content": json.dumps(next(self.outputs))}}


def test_missing_action_is_repaired_with_explicit_validation_feedback():
    bad = {"is_instruction": True, "kind": "prohibition", "target": "manager"}
    good = Extraction(is_instruction=True, kind="prohibition", action="cc", target="manager",
                      scope_type="today", scope_phrase="today").model_dump()
    client = Responses([bad, good])
    value, _ = Extractor(client).extract("Do not CC manager today", "en")
    assert value.action == "cc" and value.scope_type == "today"
    assert set(client.requests[0][1]["schema"]["required"]) == set(good)
    assert "kind, action and target" in client.requests[1][0][-1]["content"]


def test_repeated_invalid_outputs_remain_diagnosable_without_accepting_a_rule():
    bad = {"is_instruction": True}
    with pytest.raises(ExtractionUncertain) as caught:
        Extractor(Responses([bad, bad])).extract("An uncertain instruction", "en")
    assert len(caught.value.attempts) == 2
    assert json.loads(caught.value.attempts[0]["raw_output"]) == bad
