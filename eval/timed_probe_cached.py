"""Keep source history stable while placing question-specific clocks beside the question."""
import json
import random

from app.core.clock import aware
from app.llm.client import prompt
from eval.timed_probe import temporal_facts


def messages(history, memory, probe, seed):
    system, version = prompt("probe_timed_v2")
    turns = [{"role": turn["role"],
              "content": f"[source turn {index}, recorded {aware(turn['timestamp']).isoformat()}]\n{turn['content']}"}
             for index, turn in enumerate(history)]
    clock = {"question_time": aware(probe["timestamp"]).isoformat(),
             "source_time_periods": temporal_facts(history, probe["timestamp"])}
    choices = list(probe["options"])
    random.Random(f"{seed}:{probe['id']}").shuffle(choices)
    request = [{"role": "system", "content": system+"\nMEMORY\n"+memory}, *turns,
               {"role": "user", "content": "CODE CLOCK FACTS\n"+json.dumps(clock, ensure_ascii=False)+
                "\n"+probe["question"]+"\n"+
                "\n".join(f"{choice['id']}. {choice['text']}" for choice in choices)}]
    return request, version+"-cached-layout-v3", choices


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
