"""Bounded development revision after the preserved first-summary truncation."""
import hashlib
import json

from app.core.clock import aware
from app.core.config import ROOT
from app.llm.client import ContextBudgetError
from eval.retained_clock import encode, fit_memory, retained_memory

MAX_ENTRIES = 6
MAX_CHARACTERS = 64
MAX_GENERATION_TOKENS = 512
PROMPT = ROOT / "eval/prompts/summarise_bounded_v1.md"


def summarise(client, older, rules, query_times, condition, budget, seed):
    system = PROMPT.read_text(encoding="utf-8")
    version = "summarise_bounded_v1:"+hashlib.sha256(PROMPT.read_bytes()).hexdigest()[:12]
    schema = {"type": "object", "properties": {"entries": {"type": "array", "maxItems": MAX_ENTRIES,
              "items": {"type": "object", "properties": {
                  "source_turn": {"type": "integer", "minimum": 0, "maximum": len(older)-1},
                  "text": {"type": "string", "maxLength": MAX_CHARACTERS}},
                  "required": ["source_turn", "text"], "additionalProperties": False}}},
              "required": ["entries"], "additionalProperties": False}
    times = sorted({aware(stamp).isoformat() for stamp in query_times})
    if not older or not times:
        raise ValueError("Older history and planned clocks are required")
    base = max(client.tokenizer.count(retained_memory([], older, rules, stamp, condition)) for stamp in times)
    maximum = min(MAX_GENERATION_TOKENS, budget-base)
    if maximum < 32:
        raise ContextBudgetError("Complete ledger leaves insufficient summary space")
    source = [{"source_turn": index, "role": turn["role"], "content": turn["content"],
               "recorded_at": aware(turn["timestamp"]).isoformat()} for index, turn in enumerate(older)]
    result = client.call([{"role": "system", "content": system}, {"role": "user", "content": encode(source)}],
                         purpose="compaction", prompt_version=version, schema=schema,
                         temperature=0.7, max_tokens=maximum, seed=seed)
    body = json.loads(result["message"].get("content", ""))
    if (not isinstance(body, dict) or set(body) != {"entries"} or not isinstance(body["entries"], list)
            or len(body["entries"]) > MAX_ENTRIES
            or any(not isinstance(entry, dict) or not isinstance(entry.get("text"), str)
                   or len(entry["text"]) > MAX_CHARACTERS for entry in body["entries"])):
        raise ValueError("Summary violates the registered bounded shape")
    fitted = fit_memory(body["entries"], older, rules, query_times, condition, budget, client.tokenizer)
    return dict(fitted, cap_hit=result["cap_hit"] or fitted["removed_entries"] > 0,
                generation_token_limit=maximum, reserved_envelope_tokens=base,
                prompt_version=version, generated_entry_count=len(body["entries"]))
