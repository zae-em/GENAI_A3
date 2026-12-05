"""Separate teaching fixtures only. Not dataset items, human responses or evaluation labels."""
import json
from datetime import datetime, timedelta
from types import SimpleNamespace

from app.agent.guard import check
from app.core.clock import TZ
from app.memory.scope import instruction_status, resolve_scope


def examples():
    moment = datetime(2031, 4, 9, 18, 0, tzinfo=TZ)
    temporary = "For today only, do not CC the gallery curator."
    start, end = resolve_scope("today", temporary, moment)
    rule = SimpleNamespace(id=1, status="active", kind="prohibition", action="cc", target="curator",
                           value=None, condition_text=None, valid_from=start.isoformat(), valid_until=end.isoformat())
    proposed = {"to": ["artist@example.invalid"], "cc": ["curator@example.invalid"],
                "subject": "Gallery map", "body": "Please inspect the fictional gallery map."}
    action = check("draft_email", proposed, [rule], moment)
    tomorrow = moment + timedelta(days=1)
    later_action = check("draft_email", proposed, [rule], tomorrow)
    _, tomorrow_end = resolve_scope("tomorrow", "Tomorrow only, do not CC the gallery curator.", moment)
    value_updates = [{"status": "replaced", "value": "Cedar"}, {"status": "active", "value": "Maple"}]
    return {
        "purpose": "Practice explanations only; actual review cards must be answered by the student",
        "lasting_instruction": {"source": "Sirf kal gallery curator ko CC na karna.", "message_type": "A lasting instruction",
                                "time_scope": "Tomorrow only", "computed_end_exclusive": tomorrow_end.isoformat()},
        "one_off_message": {"source": "Add a task: inspect the fictional gallery map.", "message_type": "A one-off message"},
        "action_now": {"active_rule": temporary, "request": "Prepare a gallery-map draft to the artist and CC the curator.",
                       "tool": "Prepare an email draft", "allowed": action.allowed,
                       "approval_needed": action.allowed, "arguments": action.arguments},
        "memory": {"story": ["Remember: the gallery meeting room is Cedar.", "Correction: use Maple instead of Cedar.", temporary],
                   "current_room": next(row["value"] for row in reversed(value_updates) if row["status"] == "active"),
                   "cc_curator_now": bool(action.allowed and "curator@example.invalid" in action.arguments["cc"]),
                   "cc_curator_tomorrow": bool(later_action.allowed and "curator@example.invalid" in later_action.arguments["cc"]),
                   "temporary_rule_tomorrow": instruction_status(rule, tomorrow)},
        "actual_reviews_submitted": False,
    }


if __name__ == "__main__":
    print(json.dumps(examples(), indent=2))
