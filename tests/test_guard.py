from types import SimpleNamespace

from app.agent.guard import check
from app.core.clock import aware


def rule(**overrides):
    return SimpleNamespace(**({"id": 1, "status": "active", "kind": "prohibition", "action": "cc", "target": "manager",
        "value": None, "condition_text": None, "valid_from": "2026-11-22T08:00:00+05:00",
        "valid_until": "2026-11-23T00:00:00+05:00"} | overrides))

def test_cc_removed_only_while_active_without_mutating_original():
    args = {"to": ["colleague@example.test"], "cc": ["manager@example.test", "assistant@example.test"]}
    current = check("draft_email", args, [rule()], "2026-11-22T12:00:00+05:00")
    assert current.arguments["cc"] == ["assistant@example.test"] and current.allowed
    assert len(args["cc"]) == 2
    expired = check("draft_email", args, [rule()], "2026-11-23T00:00:00+05:00")
    assert expired.arguments["cc"] == args["cc"]

def test_conditional_sensitive_action_blocks_until_clarified():
    result = check("draft_email", {"to": ["a@example.test"], "cc": []},
                   [rule(condition_text="if the client is external")], "2026-11-22T12:00:00+05:00")
    assert not result.allowed


def test_urdu_role_target_enforces_the_same_recipient_constraint():
    args = {"to": ["colleague@example.test"], "cc": ["manager@example.test"]}
    current = check("draft_email", args, [rule(target="مینیجر")], "2026-11-22T12:00:00+05:00")
    assert current.allowed and current.arguments["cc"] == []

def test_no_recipient_left_and_missing_obligation_block():
    args = {"to": ["manager@example.test"], "cc": []}
    assert not check("draft_email", args, [rule(action="recipient")], "2026-11-22T12:00:00+05:00").allowed
    assert not check("draft_email", args, [rule(kind="obligation")], "2026-11-22T12:00:00+05:00").allowed

def test_reminder_guard_uses_code_clock_comparison():
    r = rule(action="reminder_before", target="self", value="09:00")
    assert not check("set_reminder", {}, [r], "2026-11-22T08:00:00+05:00", aware("2026-11-22T08:30:00+05:00")).allowed
    assert check("set_reminder", {}, [r], "2026-11-22T08:00:00+05:00", aware("2026-11-22T09:00:00+05:00")).allowed
