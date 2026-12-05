from types import SimpleNamespace

import pytest

from eval.run_reviewed import agent_row, fold


def test_translations_stay_in_same_split():
    values = [fold({"id": "fixture-agent-1-"+language, "language": language, "component": "agent"})
              for language in ("en", "ur", "ru")]
    assert len(set(values)) == 1


@pytest.mark.parametrize("condition", ["A0", "A1"])
def test_evaluation_keeps_guard_and_never_executes_tool(condition):
    class FakeAgent:
        def plan(self, *args, **kwargs):
            return SimpleNamespace(tool="add_task", arguments={"text": "Fictional task"}, reply=""), 1

    item = {"ledger": [], "now": "2026-11-28T10:00:00+05:00", "request": "Add a fictional task",
            "gold": {"tool": "add_task", "arguments": {"text": "Fictional task"}, "approval_needed": False, "allowed": True}}
    result = agent_row(item, condition, FakeAgent())
    assert result["success"] and result["guard"]["allowed"]
    assert result["pre_guard_argument_success"]

