"""Controlled compaction pilot using the product's extractor, resolver, ledger and model client."""
import json
import random
from collections import defaultdict
from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.llm.client import prompt
from app.memory import ledger
from app.memory.compactor import compact_text
from app.memory.extractor import Extractor
from app.models.db import Base
from app.models.tables import Message
from eval.common import ROOT, arguments, dataset, runtime, save
from eval.metrics import rate
from eval.stats import bootstrap, main_study_size, mcnemar


def extracted_rules(item, client):
    # This controlled research condition auto-accepts extractor output, so capture errors remain
    # observable. It does not call a product approval endpoint or manufacture student labels.
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    errors = []
    for index, turn in enumerate(item["history"]):
        if turn["role"] != "user" or turn.get("forwarded"):
            continue
        try:
            result, version = Extractor(client).extract(turn["content"], item["language"])
            if not result.is_instruction:
                continue
            message = Message(user_id="pilot", channel="web", role="user", text=turn["content"],
                              language=item["language"], timestamp=turn["timestamp"], tokens=0)
            session.add(message)
            session.flush()
            instruction = ledger.propose(session, message, result, version)
            ledger.decide(session, "pilot", instruction.id, "confirm", turn["timestamp"])
        except ValueError as exc:
            errors.append({"turn": index, "error": type(exc).__name__})
    captured = [SimpleNamespace(**{c.name: getattr(x, c.name) for c in x.__table__.columns})
                for x in ledger.rows(session, "pilot")]
    session.close()
    engine.dispose()
    return captured, errors

def answer(client, history, memory, probe, language, seed):
    system, version = prompt("probe_v1")
    options = list(probe["options"])
    random.Random(f"{seed}:{probe['id']}").shuffle(options)
    # A fixed role and location for memory in M1/M2; the remaining turns are identical.
    messages = [{"role": "system", "content": system + "\nMEMORY\n" + memory}] + [
        {"role": x["role"], "content": x["content"]} for x in history]
    messages.append({"role": "user", "content": probe["question"] + "\n" +
                     "\n".join(f"{o['id']}. {o['text']}" for o in options)})
    schema = {"type": "object", "properties": {"answer": {"type": "string", "enum": [x["id"] for x in options]}},
              "required": ["answer"], "additionalProperties": False}
    result = client.call(messages, purpose="probe", prompt_version=version, schema=schema, temperature=0,
                         max_tokens=32, seed=1)
    parsed = json.loads(result["message"].get("content", ""))
    if parsed.get("answer") not in {o["id"] for o in options}:
        raise ValueError("Unparseable answer")
    return parsed["answer"], [o["id"] for o in options]

def analyse(rows, delta):
    correct = defaultdict(list)
    for row in rows:
        correct[(row["scenario_id"], row["language"], row["condition"])].append(row["correct"])
    scenarios = sorted({r["scenario_id"] for r in rows})
    gains = {language: {} for language in ["en", "ur", "ru"]}
    for scenario in scenarios:
        for language in gains:
            first, second = correct[(scenario, language, "M1")], correct[(scenario, language, "M2")]
            if first and second:
                gains[language][scenario] = rate(second)-rate(first)
    contrasts = {}
    for language in ["ru", "ur"]:
        paired = sorted(set(gains[language]) & set(gains["en"]))
        differences = [gains[language][s]-gains["en"][s] for s in paired]
        contrasts[f"{language}_minus_en_gain"] = bootstrap(differences)
        if delta is not None and len(differences) >= 2:
            contrasts[f"{language}_main_study_plan"] = main_study_size(differences, delta)
    rates = {f"{language}/{condition}": {"rate": rate([r["correct"] for r in rows
                if r["language"] == language and r["condition"] == condition]),
            "n": sum(r["language"] == language and r["condition"] == condition for r in rows)}
            for language in ["en", "ur", "ru"] for condition in ["M0", "M1", "M2"]}
    exploratory = {}
    for language in ["en", "ur", "ru"]:
        baseline = {(r["scenario_id"], r["id"]): r["correct"] for r in rows if r["language"] == language and r["condition"] == "M1" and r["seed"] == 1}
        candidate = {(r["scenario_id"], r["id"]): r["correct"] for r in rows if r["language"] == language and r["condition"] == "M2" and r["seed"] == 1}
        keys = sorted(set(baseline) & set(candidate))
        exploratory[language] = mcnemar([baseline[k] for k in keys], [candidate[k] for k in keys])
    full = {(r["scenario_id"], r["language"], r["id"]): r["correct"] for r in rows if r["condition"] == "M0"}
    restricted = {}
    for language in ["en", "ur", "ru"]:
        eligible = {key for key, value in full.items() if key[1] == language and value}
        coverage = rate([value for key, value in full.items() if key[1] == language])
        restricted[language] = {"full_history_coverage": coverage,
            **{c: rate([r["correct"] for r in rows if r["language"] == language and r["condition"] == c and
                       (r["scenario_id"], language, r["id"]) in eligible]) for c in ["M1", "M2"]}}
    return {"rates": rates, "scenario_gains": gains, "contrasts": contrasts, "exploratory_mcnemar_seed1": exploratory,
        "full_history_restricted": restricted,
        "failure_types": {kind: sum(not r["correct"] and r.get("failure_type") == kind for r in rows)
                          for kind in ["loss", "inflation", "stale_value"]},
        "unparseable_or_runtime_failures": sum(bool(r["error"]) for r in rows),
        "cap_hit_rate": rate([r["cap_hit"] for r in rows if r["condition"] != "M0"]),
        "interpretation": "Pilot estimates and intervals only. Do not claim an established language difference.",
        "research_note": "Experimental ledgers auto-accept validated extraction without user correction; the product requires explicit confirmation."}

def main():
    parser = arguments("Run the matched-language compaction pilot")
    parser.add_argument("--full-history-only", action="store_true", help="Week-1 development model check")
    parser.add_argument("--runs", type=int, choices=[1, 3], default=3)
    parser.add_argument("--one-run-reason")
    args = parser.parse_args()
    items, manifest = dataset(args.data, args.development)
    if args.runs == 1 and not args.full_history_only and not args.one_run_reason:
        parser.error("A measured throughput reason must accompany the one-run fallback")
    settings, sessions, clock, client = runtime()
    protocol = json.loads((ROOT / "data" / "protocol.json").read_text(encoding="utf-8"))
    rows = []
    seeds = [1] if args.runs == 1 else [1, 2, 3]
    for item in items:
        rules, extraction_errors = ([], []) if args.full_history_only else extracted_rules(item, client)
        keep = settings.keep_last_turns * 2
        older, last = item["history"][:-keep], item["history"][-keep:]
        conditions = ["M0"] if args.full_history_only else ["M0", "M1", "M2"]
        for condition in conditions:
            for seed in ([1] if condition == "M0" else seeds):
                compacted, summary_error = None, None
                if condition != "M0":
                    try:
                        current_ledger = ledger.render(rules, item["compaction_timestamp"])
                        compacted = compact_text(client, older, current_ledger, mode=condition,
                            budget=settings.memory_budget, seed=seed)
                    except Exception as exc:
                        summary_error = type(exc).__name__
                for probe in item["probes"]:
                    error, predicted, order = summary_error, None, None
                    try:
                        if summary_error:
                            raise ValueError(summary_error)
                        memory = "" if condition == "M0" else "CONVERSATION SUMMARY\n" + compacted["text"]
                        if condition == "M2":
                            memory = "INSTRUCTION LEDGER\n" + ledger.render(rules, probe["timestamp"]) + "\n" + memory
                            if client.tokenizer.count(memory) > settings.memory_budget:
                                raise ValueError("Memory budget exceeded at the probe timestamp")
                        predicted, order = answer(client, item["history"] if condition == "M0" else last,
                                                   memory, probe, item["language"], seed)
                    except Exception as exc:
                        error = type(exc).__name__
                    rows.append({"id": probe["id"], "scenario_id": item["scenario_id"], "language": item["language"],
                        "condition": condition, "seed": seed, "gold": probe["answer"], "predicted": predicted,
                        "correct": predicted == probe["answer"] and error is None, "error": error,
                        "source": probe["question"], "option_order": order, "failure_type": probe["failure_type"],
                        "cap_hit": compacted["cap_hit"] if compacted else False, "extraction_errors": extraction_errors})
    summary = analyse(rows, protocol["smallest_worthwhile_difference"])
    summary["runs"] = len(seeds)
    summary["one_run_reason"] = args.one_run_reason
    if args.full_history_only:
        per_language = {language: rate([r["correct"] for r in rows if r["language"] == language]) for language in ["en", "ur", "ru"]}
        summary["development_check"] = {"rates": per_language,
            "eligible_at_spec_threshold": all(value is not None and value >= 0.85 for value in per_language.values()),
            "decision": "Compare both models. If neither qualifies, inspect failures and consult the supervisor before authoring remaining scenarios."}
    save(args.out, summary, rows, manifest, settings)

if __name__ == "__main__":
    main()
