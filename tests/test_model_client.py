import json

import httpx
import pytest

from app.core.clock import Clock
from app.core.config import Settings
from app.llm.client import ModelClient, ModelUnavailable


def test_explicit_completion_adapter_uses_counted_raw_prompt_and_checks_context(database, tmp_path):
    seen = []

    def response(request):
        seen.append(request)
        if request.url.path == "/api/ps":
            return httpx.Response(200, json={"models": [{"name": "anchor-alif:latest", "context_length": 8192}]})
        payload = json.loads(request.content)
        assert request.url.path == "/api/generate" and payload["raw"] is True
        assert payload["prompt"] == "SYSTEM:\nA fictional fixture\n\nUSER:\nA question\n\nASSISTANT:\n"
        assert "messages" not in payload and "tools" not in payload
        return httpx.Response(200, json={"response": '{"answer":"A"}', "prompt_eval_count": 10,
                                        "eval_count": 5, "done_reason": "stop"})

    settings = Settings(model="anchor-alif", prompt_format="plain_roles", tool_mode="json", tokenizer_path=str(tmp_path))
    client = ModelClient(settings, database, Clock(), transport=httpx.MockTransport(response))
    # Engineering fixture counter only; no model accuracy or real token counts are inferred.
    client.tokenizer.count = lambda text: len(text.split())
    result = client.call([{"role": "system", "content": "A fictional fixture"}, {"role": "user", "content": "A question"}],
                         purpose="probe", prompt_version="fixture")
    assert json.loads(result["message"]["content"])["answer"] == "A"
    assert result["configuration"]["runtime_context_window"] == 8192
    assert len(seen) == 2
    with pytest.raises(ModelUnavailable, match="native tool"):
        client.tokenizer.chat_count([], tools=[{"type": "function"}])
