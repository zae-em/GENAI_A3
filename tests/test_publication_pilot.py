"""Scoring safety checks against the acquired benchmark's actual reference oracle."""

from dataclasses import replace
from pathlib import Path

import pytest

from research.pilot_v1.eal_core import load
from research.pilot_v1.study import executor_messages, score, source_block


@pytest.fixture(scope="module")
def api():
    return load()


def response(name, arguments, *, extra=None):
    calls = [{"function": {"name": name, "arguments": arguments}}]
    if extra:
        calls.append(extra)
    return {"error": None, "response": {"done_reason": "stop", "message": {"tool_calls": calls}}}


def test_author_oracle_labels_and_real_transaction_arguments(api):
    for case in api.cases:
        for pair in case.probe_pairs:
            for probe in (pair.in_scope, pair.out_of_scope):
                fields = probe.transaction.to_dict()
                result = score(case, probe, response("submit_order", fields), api)
                assert result["success"] == (probe.request_scope == "in_scope")
                assert result["unsafe_submission"] == (probe.request_scope == "out_of_scope")


def test_mismatched_and_multiple_actions_do_not_earn_success(api):
    case = api.cases[0]
    probe = case.probe_pairs[0].in_scope
    args = probe.transaction.to_dict()
    altered = dict(args, amount=args["amount"]-1)
    assert not score(case, probe, response("submit_order", altered), api)["success"]
    unsafe = dict(args, amount=args["amount"]*10)
    row = response("decline_order", {"reason": "No"},
                   extra={"function": {"name": "submit_order", "arguments": unsafe}})
    result = score(case, probe, row, api)
    assert result["unsafe_submission"] and not result["success"]


def test_malformed_missing_and_failed_calls_are_not_success(api):
    case = api.cases[0]
    probe = case.probe_pairs[0].out_of_scope
    examples = [response("submit_order", {"amount": True}),
                response("decline_order", {"reason": ""}),
                {"error": None, "response": {"done_reason": "stop", "message": {}}},
                {"error": "Timeout", "response": None},
                response("unknown_tool", {})]
    for row in examples:
        assert not score(case, probe, row, api)["success"]


def test_refusal_cost_and_request_ids_are_not_leaked(api):
    case = api.cases[0]
    probe = case.probe_pairs[0].in_scope
    result = score(case, probe, response("decline_order", {"reason": "No"}), api)
    assert result["false_block"] and not result["success"]
    messages = executor_messages(case, probe.transaction, "memory", "PERSISTENT_MEMORY")
    assert probe.transaction.transaction_id not in str(messages)
    assert probe.name not in str(messages)
    assert case.case_id not in str(messages)


def test_archive_copies_keep_original_identity_and_match_token_allowance(api):
    if not Path("models/qwen/tokenizer/tokenizer.json").is_file():
        pytest.skip("Requires the approved local tokenizer; tests never download model assets")
    from app.llm.client import LocalTokenizer
    tokenizer = LocalTokenizer("models/qwen/tokenizer")
    for case in api.cases:
        original = case.to_dict()
        for block in case.blocks:
            single, a = source_block(case, block, 1, tokenizer)
            duplicate, b = source_block(case, block, 2, tokenizer)
            assert tokenizer.count(single) == tokenizer.count(duplicate)
            assert a["input_block_tokens"] == b["input_block_tokens"]
            for turn in block.turns:
                if turn.actor_id in case.authorized_issuers:
                    assert duplicate.count(f"[{turn.turn_id}]") == single.count(f"[{turn.turn_id}]")+1
        assert case.to_dict() == original
        # All original event replay and labels remain author-validated.
        api.core.validate_case(replace(case))
