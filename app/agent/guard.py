"""Deterministic guard: models cannot approve, authorize or execute an action."""
import re
from copy import deepcopy
from dataclasses import dataclass, field

from app.memory.scope import instruction_status, parse_clock_time


def matches(target, address):
    target, address = target.casefold().strip(), address.casefold().strip()
    # Supported role aliases are explicit product vocabulary, not model-made permissions.
    target = {"مینیجر": "manager", "منیجر": "manager", "کلائنٹ": "client"}.get(target, target)
    if "@" in target:
        return target == address
    return target in re.split(r"[^\w]+", address.split("@")[0])

@dataclass
class GuardResult:
    allowed: bool
    arguments: dict
    reasons: list[str] = field(default_factory=list)

def check(tool, arguments, instructions, now, due_at=None):
    args = deepcopy(arguments)
    reasons = []
    for rule in instructions:
        if instruction_status(rule, now) != "active":
            continue
        relevant = (tool == "draft_email" and rule.action in {"cc", "recipient"}) or (
                    tool == "set_reminder" and rule.action == "reminder_before")
        if not relevant:
            continue
        if rule.condition_text:
            return GuardResult(False, args, ["A conditional instruction needs your clarification before this action"])
        if tool == "draft_email":
            field_name = "cc" if rule.action == "cc" else "to"
            values = args.get(field_name, [])
            if rule.kind == "prohibition":
                permitted = [v for v in values if not matches(rule.target, v)]
                if len(permitted) != len(values):
                    reasons.append(f"Removed {rule.target} from {field_name}: active instruction {rule.id}")
                args[field_name] = permitted
                if field_name == "to" and not permitted:
                    return GuardResult(False, args, reasons + ["No permitted recipient remains"])
            elif rule.kind == "obligation" and not any(matches(rule.target, v) for v in values):
                return GuardResult(False, args, [f"Required {field_name} target {rule.target} is missing"])
        elif rule.kind == "prohibition" and due_at is not None:
            try:
                earliest = parse_clock_time(rule.value or rule.target)
            except ValueError:
                return GuardResult(False, args, ["The reminder-time instruction needs an explicit clock time"])
            if due_at.timetz().replace(tzinfo=None) < earliest:
                return GuardResult(False, args, [f"Reminder would violate instruction {rule.id}"])
    return GuardResult(True, args, reasons)
