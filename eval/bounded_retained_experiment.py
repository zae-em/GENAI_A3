"""Prepared memory-experiment core, not an authorized or registered study runner.

The historical CLI stays blocked. A registered development calibration may use
accepted development examples only. A future held-out orchestrator must verify
the model gate, accepted held-out data, plan, source hashes and model assets.
Neither software fixtures nor development observations satisfy those gates.
"""
from functools import partial
from types import SimpleNamespace

from eval.bounded_retained_clock import summarise
from eval.memory_gate import item_hash
from eval.retained_clock import retained_memory
from eval.retained_probe import answer, formatted_client
from eval.run_memory_pilot import capture_rules, measure


def preparation(client, older, rules, times, condition, budget, seed):
    # The proxy adds Alif's format identifier without changing its logical input.
    proxy = formatted_client(client)
    if proxy is not client:
        # Summarisation needs a counter in addition to the traced call method.
        proxy.tokenizer = client.tokenizer
    return summarise(proxy, older, rules, times, condition, budget, seed)


def observation(item, probe, client, settings, recent, older, condition, seed, summary, prep_error, rules, errors):
    predicted, order, error = None, None, prep_error
    retained_tokens = None
    if error is None:
        def ask():
            nonlocal retained_tokens
            memory = "" if condition == "M0" else retained_memory(
                summary["entries"], older, rules, probe["timestamp"], condition)
            retained_tokens = client.tokenizer.count(memory)
            history = item["history"] if condition == "M0" else recent
            offset = 0 if condition == "M0" else len(older)
            return answer(client, history, memory, probe, source_offset=offset,
                          budget=None if condition == "M0" else settings.memory_budget)
        measured = measure(ask)
        error = measured["error"]
        if error is None:
            predicted, order = measured["value"]
    # Reference fields are read only after constructing/calling the AI request.
    return {"id": probe["id"], "item_id": item["id"], "item_sha256": item_hash(item),
            "scenario_id": item["scenario_id"], "language": item["language"],
            "condition": condition, "seed": seed, "probe_seed": 1,
            "gold": probe["answer"], "predicted": predicted,
            "correct": error is None and predicted == probe["answer"], "error": error,
            "source": probe["question"], "option_order": order,
            "failure_type": probe["failure_type"], "cap_hit": summary["cap_hit"] if summary else False,
            "retained_memory_tokens": retained_tokens, "extraction_errors": errors}


def collect_item(item, client, settings, journal):
    """Checkpoint each preparation/result once; callers must supply a sealed identity."""
    keep = settings.keep_last_turns*2
    if keep <= 0 or len(item["history"]) <= keep:
        raise ValueError("Need older history and a nonempty common recent window")
    formatted_client(client)
    older, recent = item["history"][:-keep], item["history"][-keep:]
    times = [probe["timestamp"] for probe in item["probes"]]
    for condition in ("M0", "M1", "M2"):
        rules, errors, ledger_error = [], [], None
        if condition == "M2":
            proxy = formatted_client(client)
            captured = journal.once(["ledger", item["id"]], partial(measure, partial(capture_rules, item, proxy)))
            ledger_error = captured["error"]
            if ledger_error is None:
                rules = [SimpleNamespace(**rule) for rule in captured["value"]["rules"]]
                errors = captured["value"]["validation_errors"]
        for seed in ([1] if condition == "M0" else [1, 2, 3]):
            prefix = [item["id"], condition, seed]
            summary, prep_error = None, ledger_error
            if condition != "M0" and prep_error is None:
                operation = partial(preparation, client, older, rules, times, condition, settings.memory_budget, seed)
                measured = journal.once(["summary", *prefix], partial(measure, operation))
                summary, prep_error = measured["value"], measured["error"]
            for probe in item["probes"]:
                operation = partial(observation, item, probe, client, settings, recent, older,
                                    condition, seed, summary, prep_error, rules, errors)
                journal.once(["probe", *prefix, probe["id"]], operation)


if __name__ == "__main__":
    raise SystemExit("No retained-clock study is registered. The model/data gates and development calibration are required before inference.")
