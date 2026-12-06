"""Prepared clock-aware compacted probe interface; no study is registered here."""
import json

from app.core.clock import aware
from app.llm.client import ContextBudgetError
from eval.author_format_probe import AlifAuthorTokenizer, AuthorProbeClient
from eval.timed_probe import temporal_facts
from eval.timed_probe_cached import messages as full_history_messages


def formatted_client(client):
    """Use the same approved candidate format for every experimental AI call."""
    if client.settings.model == "anchor-alif":
        if client.settings.prompt_format != "plain_roles":
            raise ValueError("Alif requires its registered raw completion format")
        if not isinstance(client.tokenizer, AlifAuthorTokenizer):
            client.tokenizer = AlifAuthorTokenizer(client.settings.tokenizer_path, "plain_roles")
        return AuthorProbeClient(client)
    if client.settings.model != "anchor-qwen" or client.settings.prompt_format != "official_chat":
        raise ValueError("Only the documented approved candidate formats are supported")
    return client


def messages(history, memory, probe, *, source_offset=0):
    if type(source_offset) is not int or source_offset < 0:
        raise ValueError("Invalid retained source offset")
    # Probe seed and option order stay fixed while summary seeds vary.
    request, version, choices = full_history_messages(history, memory, probe, 1)
    if source_offset:
        for index, turn in enumerate(history):
            request[index+1] = {"role": turn["role"], "content":
                f"[source turn {source_offset+index}, recorded {aware(turn['timestamp']).isoformat()}]\n{turn['content']}"}
        facts = temporal_facts(history, probe["timestamp"])
        for fact in facts:
            fact["source_turn"] += source_offset
        clock = {"question_time": aware(probe["timestamp"]).isoformat(), "source_time_periods": facts}
        request[-1] = {"role": "user", "content": "CODE CLOCK FACTS\n"+json.dumps(clock, ensure_ascii=False)+
                       "\n"+probe["question"]+"\n"+
                       "\n".join(f"{choice['id']}. {choice['text']}" for choice in choices)}
        version += ":retained-source-indices-v1"
    return request, version, choices


def answer(client, history, memory, probe, *, source_offset=0, budget=None):
    if budget is not None and client.tokenizer.count(memory) > budget:
        raise ContextBudgetError("Retained summary, clocks and complete ledger exceed the memory budget")
    request, version, choices = messages(history, memory, probe, source_offset=source_offset)
    options = [choice["id"] for choice in choices]
    schema = {"type": "object", "properties": {"answer": {"type": "string", "enum": options}},
              "required": ["answer"], "additionalProperties": False}
    result = formatted_client(client).call(request, purpose="probe", prompt_version=version, schema=schema,
                                           temperature=0, max_tokens=32, seed=1)
    parsed = json.loads(result["message"].get("content", ""))
    if not isinstance(parsed, dict) or set(parsed) != {"answer"} or parsed["answer"] not in options:
        raise ValueError("Unparseable retained-context answer")
    return parsed["answer"], options
