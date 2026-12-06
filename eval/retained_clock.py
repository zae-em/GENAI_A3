"""Prospective compacted-memory clock representation, separate from frozen captures.

This module is not a completed study. Register its source and calibrate on
development data before any held-out use. Discarded text is never a clock oracle.
"""
import json
import re

from app.core.clock import aware
from app.llm.client import ContextBudgetError, prompt
from app.memory import ledger
from eval.timed_probe import temporal_facts

ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def validated_entries(entries, older):
    if not isinstance(entries, list):
        raise ValueError("Summary must contain a list of source-bound entries")
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"source_turn", "text"}:
            raise ValueError("Unexpected summary fields")
        index, text = entry["source_turn"], entry["text"]
        if (type(index) is not int or not 0 <= index < len(older)
                or not isinstance(text, str) or not text.strip()):
            raise ValueError("Summary source reference is not a retained old turn")
        # A summary can preserve an explicit date, never invent a computed date.
        if set(ISO_DATE.findall(text)) - set(ISO_DATE.findall(older[index]["content"])):
            raise ValueError("Summary introduced a date absent from its source")
    return entries


def retained_memory(entries, older, rules, timestamp, condition):
    if condition not in {"M1", "M2"}:
        raise ValueError("Compacted conditions are M1 and M2")
    validated_entries(entries, older)
    retained = []
    for entry in entries:
        index, text = entry["source_turn"], entry["text"]
        source_time = aware(older[index]["timestamp"]).isoformat()
        # Crucially, only summary text is passed to the period resolver. The
        # discarded source text is not searched or restored at probe time.
        facts = temporal_facts([{"content": text, "timestamp": source_time}], timestamp)
        for fact in facts:
            fact["source_turn"] = index
        retained.append({"source_turn": index, "source_time": source_time,
                         "text": text, "code_time_periods": facts})
    value = {"active_instruction_ledger": ledger.render(rules, timestamp)} if condition == "M2" else {}
    value["summary"] = retained
    return encode(value)


def fit_memory(entries, older, rules, query_times, condition, budget, counter):
    """One fixed summary fits all planned clocks, without reading questions/keys."""
    validated_entries(entries, older)
    times = sorted({aware(stamp).isoformat() for stamp in query_times})
    if not times:
        raise ValueError("Planned probe clocks are required")
    kept = list(entries)
    original = len(kept)
    while True:
        sizes = [counter.count(retained_memory(kept, older, rules, stamp, condition)) for stamp in times]
        if max(sizes) <= budget:
            return {"entries": kept, "removed_entries": original-len(kept),
                    "max_retained_tokens": max(sizes), "budget": budget,
                    "budget_includes": ["summary", "retained source clocks", "retained period facts", "ledger"]}
        if not kept:
            raise ContextBudgetError("The complete code-rendered ledger and clock metadata exceed the memory budget")
        kept.pop()


def summarise(client, older, rules, query_times, condition, budget, seed):
    """Generate prose entries; the code binds each entry to an original clock."""
    system, version = prompt("summarise_timed_v1")
    schema = {"type": "object", "properties": {"entries": {"type": "array", "items": {
        "type": "object", "properties": {"source_turn": {"type": "integer", "minimum": 0,
        "maximum": len(older)-1}, "text": {"type": "string"}},
        "required": ["source_turn", "text"], "additionalProperties": False}}},
        "required": ["entries"], "additionalProperties": False}
    if not older:
        raise ValueError("No older history to compact")
    times = sorted({aware(stamp).isoformat() for stamp in query_times})
    if not times:
        raise ValueError("Planned probe clocks are required")
    base_tokens = max(client.tokenizer.count(retained_memory([], older, rules, stamp, condition)) for stamp in times)
    maximum = budget-base_tokens
    if maximum < 32:
        raise ContextBudgetError("The complete ledger and memory envelope leave too little summary space")
    source = [{"source_turn": index, "role": turn["role"], "content": turn["content"],
               "recorded_at": aware(turn["timestamp"]).isoformat()} for index, turn in enumerate(older)]
    result = client.call([{"role": "system", "content": system}, {"role": "user", "content": encode(source)}],
                         purpose="compaction", prompt_version=version, schema=schema,
                         temperature=0.7, max_tokens=maximum, seed=seed)
    body = json.loads(result["message"].get("content", ""))
    if set(body) != {"entries"}:
        raise ValueError("Unexpected summary envelope")
    fitted = fit_memory(body["entries"], older, rules, query_times, condition, budget, client.tokenizer)
    return dict(fitted, cap_hit=result["cap_hit"] or fitted["removed_entries"] > 0,
                generation_token_limit=maximum, reserved_envelope_tokens=base_tokens,
                prompt_version=version, generated_entry_count=len(body["entries"]))
