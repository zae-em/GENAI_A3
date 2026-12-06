"""Provide source clocks and code-resolved literal periods without reading a gold label."""
import json
import random
import re

from app.core.clock import aware
from app.llm.client import prompt
from app.memory.scope import normalise, resolve_scope

RELATIVE = re.compile(r"(?<!\w)(?:next|aglay|agle|agley|اگلے)\s+(?:\d+|one|two|three|four|five|aik|ek|do|teen|chaar|paanch|ایک|دو|تین|چار|پانچ)\s+(?:days?|din|roz|دن|روز)(?!\w)")
TODAY = re.compile(r"(?<!\w)(?:today|aaj|آج)(?!\w)")


def temporal_facts(history, question_time):
    """Resolve textual periods; identify neither instruction kind nor action/target/value."""
    now = aware(question_time)
    facts = []
    for index, turn in enumerate(history):
        text = normalise(turn["content"])
        for kind, pattern in (("today", TODAY), ("relative_days", RELATIVE)):
            for match in pattern.finditer(text):
                first, last = resolve_scope(kind, match.group(), turn["timestamp"])
                facts.append({"source_turn": index, "normalized_time_phrase": match.group(),
                              "source_time": aware(turn["timestamp"]).isoformat(),
                              "period_start": first.isoformat(), "period_end": last.isoformat(),
                              "period_active_at_question": first <= now < last})
    return facts


def messages(history, memory, probe, seed):
    system, version = prompt("probe_timed_v2")
    clock = {"question_time": aware(probe["timestamp"]).isoformat(),
             "source_time_periods": temporal_facts(history, probe["timestamp"])}
    turns = [{"role": turn["role"],
              "content": f"[source turn {index}, recorded {aware(turn['timestamp']).isoformat()}]\n{turn['content']}"}
             for index, turn in enumerate(history)]
    choices = list(probe["options"])
    random.Random(f"{seed}:{probe['id']}").shuffle(choices)
    result = [{"role": "system", "content": system+"\nCODE CLOCK FACTS\n"+json.dumps(clock, ensure_ascii=False)+
               "\nMEMORY\n"+memory}, *turns,
              {"role": "user", "content": probe["question"]+"\n"+
               "\n".join(f"{choice['id']}. {choice['text']}" for choice in choices)}]
    return result, version, choices


def answer(client, history, memory, probe, language, seed):
    request, version, choices = messages(history, memory, probe, seed)
    options = [choice["id"] for choice in choices]
    schema = {"type": "object", "properties": {"answer": {"type": "string", "enum": options}},
              "required": ["answer"], "additionalProperties": False}
    result = client.call(request, purpose="probe", prompt_version=version, schema=schema,
                         temperature=0, max_tokens=32, seed=seed)
    parsed = json.loads(result["message"].get("content", ""))
    if parsed.get("answer") not in options:
        raise ValueError("Unparseable timed answer")
    return parsed["answer"], options
