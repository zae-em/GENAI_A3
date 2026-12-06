"""Check the structure and alignment of fictional memory stories before a data freeze."""
import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from app.core.config import ROOT
from app.llm.client import LocalTokenizer
from app.memory.scope import resolve_scope
from eval.common import read_jsonl

LANGUAGES = {"en", "ur", "ru"}


def moment(value):
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("Timestamp has no time zone")
    return parsed


def unique_ids(rows):
    ids = [row["id"] for row in rows]
    if any(not isinstance(x, str) or not x for x in ids) or len(ids) != len(set(ids)):
        raise ValueError("Expected unique, nonempty identifiers within each scenario version")
    return set(ids)


def examine(item):
    history, rules, probes = item["history"], item["gold_items"], item["probes"]
    if item["component"] != "memory" or item["fictional"] is not True or item["split"] not in {"dev", "test"}:
        raise ValueError("Expected a declared fictional memory item in dev or test")
    if item["language"] not in LANGUAGES or not item["scenario_id"]:
        raise ValueError("Missing scenario or language")
    unique_ids(history)
    units = unique_ids(rules) | unique_ids(probes)
    if not units <= set(item["review_units"]):
        raise ValueError("Review units omit a rule or probe")
    times = [moment(t["timestamp"]) for t in history]
    if any(t["role"] not in {"user", "assistant"} or not t["content"].strip() for t in history):
        raise ValueError("Blank or invalid conversation turn")
    if sorted(times) != times or len({t.astimezone(ZoneInfo("Asia/Karachi")).date() for t in times}) < 2:
        raise ValueError("Conversation must span at least two local dates and have ordered timestamps")
    compaction = moment(item["compaction_timestamp"])
    if compaction < times[-1]:
        raise ValueError("History contains turns after the compaction timestamp")
    rule_signatures = []
    standing, temporary, conditional, corrections = [], [], [], []
    for row in rules:
        gold, source = row["gold"], row["source_turn"]
        if type(source) is not int or not 0 <= source < len(history) or history[source]["role"] != "user":
            raise ValueError("Gold rule does not refer to a user turn")
        resolved = row["resolved_gold"]
        start = moment(resolved["valid_from"])
        end = moment(resolved["valid_until"]) if resolved["valid_until"] is not None else None
        if (start, end) != resolve_scope(gold["scope_type"], gold["scope_phrase"], times[source]):
            raise ValueError("Gold validity differs from the date resolver")
        target = (gold["action"], gold["target"])
        if gold["is_revocation"]:
            pass
        elif gold["replaces_ref"]:
            corrections.append((source, target, gold["value"]))
        elif gold["scope_type"] == "conditional":
            if not gold["condition_text"]:
                raise ValueError("Conditional rule is missing its condition")
            conditional.append(target)
        elif end is not None:
            temporary.append((start, end))
        else:
            standing.append((source, target, gold["value"]))
        rule_signatures.append((row["id"], source, gold["kind"], gold["action"], gold["target"], gold["value"],
                                gold["scope_type"], bool(gold["replaces_ref"]), gold["is_revocation"], start, end))
    if len(corrections) != 1 or len(conditional) != 1 or len(temporary) != 2 or len(standing) != 3:
        raise ValueError("Expected two standing rules, two temporary rules, a corrected value and one condition")
    corrected_at, corrected_target, new_value = corrections[0]
    if not any(source < corrected_at and target == corrected_target and old_value is not None
               and old_value != new_value for source, target, old_value in standing):
        raise ValueError("Corrected value has no earlier distinct value for that action and target")
    if len(probes) != 9:
        raise ValueError("Expected nine probes")
    probe_signatures = []
    for probe in probes:
        choices = unique_ids(probe["options"])
        if not 2 <= len(choices) <= 3 or probe["answer"] not in choices or not probe["question"].strip():
            raise ValueError("Expected a question with a valid key and two or three distinct options")
        when = moment(probe["timestamp"])
        if when < compaction or any(not x["text"].strip() for x in probe["options"]):
            raise ValueError("Empty probe option or pre-compaction question")
        probe_signatures.append((probe["id"], when, sorted(choices), probe["answer"], probe["failure_type"]))
    probe_times = [signature[1] for signature in probe_signatures]
    if any(not any(start <= t < end for t in probe_times) or not any(t >= end for t in probe_times)
           for start, end in temporary):
        raise ValueError("Missing an in-scope or expired probe time for a temporary rule")
    return ([(t["id"], t["role"], at) for t, at in zip(history, times, strict=True)],
            compaction, rule_signatures, probe_signatures)


def validate_scenarios(items, tokenizer_path=None, prompt_format="official_chat"):
    """Report structural errors; meaning and the individual answers still require human review."""
    tokenizer = LocalTokenizer(str(tokenizer_path), prompt_format) if tokenizer_path else None
    groups = defaultdict(dict)
    errors, measurements, ids = [], {}, set()
    if not items:
        errors.append("No scenario versions supplied")
    for item in items:
        identifier = item.get("id", "<missing ID>")
        try:
            if not item.get("id") or identifier in ids:
                raise ValueError("Missing or repeated item identifier")
            ids.add(identifier)
            shape = examine(item)
            group = groups[item["scenario_id"]]
            if item["language"] in group:
                raise ValueError("Repeated language for this scenario")
            group[item["language"]] = (item["split"], shape)
            messages = [{"role": t["role"], "content": t["content"]} for t in item["history"]]
            tokens = tokenizer.chat_count(messages) if tokenizer else None
            measurements[identifier] = {"turns": len(messages), "tokens": tokens,
                "within_approximate_turn_target": 20 <= len(messages) <= 30,
                "within_approximate_token_target": 2000 <= tokens <= 4000 if tokens is not None else None}
        except (ValueError, TypeError, KeyError, IndexError) as exc:
            errors.append(f"{identifier}: {exc}")
    for scenario, group in groups.items():
        if set(group) != LANGUAGES:
            errors.append(f"{scenario}: requires matched English, Urdu and Roman Urdu versions")
        elif any(group[language] != group["en"] for language in ("ur", "ru")):
            errors.append(f"{scenario}: versions differ in split, events, rule structure, compaction or probes")
    return {"errors": errors, "versions_by_language": dict(Counter(i.get("language") for i in items)),
            "measurements": measurements, "tokenizer_prompt_format": prompt_format if tokenizer else None,
            "human_review_verified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, nargs="?")
    parser.add_argument("--audit-development", action="store_true",
                        help="Measure original development drafts with both installed model tokenizers")
    parser.add_argument("--tokenizer", type=Path, help="Local directory of the selected approved tokenizer")
    parser.add_argument("--prompt-format", choices=("official_chat", "plain_roles"), default="official_chat")
    args = parser.parse_args()
    if args.audit_development:
        if args.data or args.tokenizer:
            parser.error("--audit-development uses the repository development stories and both local tokenizers")
        items = read_jsonl(ROOT / "data/dev/memory.jsonl")
        formats = {"qwen": "official_chat", "alif": "plain_roles"}
        reports = {model: validate_scenarios(items, ROOT / "models" / model / "tokenizer", mode)
                   for model, mode in formats.items()}
        result = {**reports, "scope": "Structural checks on authored development drafts, independent of acceptance. "
                                      "No held-out data or inference."}
        path = ROOT / "results/a4_closeout/dev_memory_structure.json"
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(path)
        raise SystemExit(any(report["errors"] for report in reports.values()))
    if not args.data:
        parser.error("Provide a memory JSONL file or --audit-development")
    report = validate_scenarios(read_jsonl(args.data), args.tokenizer, args.prompt_format)
    print(json.dumps(report, indent=2))
    raise SystemExit(bool(report["errors"]))


if __name__ == "__main__":
    main()
