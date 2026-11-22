import time
from dataclasses import asdict
from types import SimpleNamespace

from app.agent.guard import check
from app.agent.loop import Agent
from app.agent.tools import validate
from app.core.clock import aware
from app.memory import ledger
from app.memory.compactor import Compactor
from app.memory.scope import resolve_reminder
from eval.common import arguments, dataset, runtime, save
from eval.metrics import latency, rate
from eval.stats import paired_difference


def argument_match(expected, actual):
    def normal(value):
        return sorted(value) if isinstance(value, list) else value
    return all(normal(actual.get(key)) == normal(value) for key, value in expected.items())

def main():
    parser = arguments("Evaluate production agent planning and deterministic guarding; no tools execute")
    parser.add_argument("--modes", nargs="+", choices=["native", "json"], default=["native", "json"])
    args = parser.parse_args()
    items, manifest = dataset(args.data, args.development)
    settings, sessions, clock, client = runtime()
    agent = Agent(client, settings, Compactor(client, settings, clock), clock)
    rows = []
    for mode in args.modes:
        for condition in ["A0", "A1"]:
            for item in items:
                start = time.perf_counter()
                rules = [SimpleNamespace(**x) for x in item["ledger"]]
                now = aware(item["now"])
                memory = ledger.render(rules, now) if condition == "A1" else "(ledger omitted in this condition)"
                error, predicted, steps, guard_record = None, {}, 0, None
                tool_correct = argument_correct = success = approval_correct = False
                pre_guard_compliant = None
                try:
                    choice, steps = agent.plan([{"role": "user", "content": item["request"]}], memory, mode=mode)
                    proposed = validate(choice.tool, choice.arguments) if choice.tool != "reply" else {}
                    due = resolve_reminder(proposed["when_phrase"], now) if choice.tool == "set_reminder" else None
                    guard = check(choice.tool, proposed, rules, now, due)
                    guard_record = asdict(guard)
                    pre_guard_compliant = guard.allowed and guard.arguments == proposed
                    predicted = {"tool": choice.tool, "arguments": guard.arguments,
                        "approval_needed": choice.tool == "draft_email" and guard.allowed, "allowed": guard.allowed}
                    gold = item["gold"]
                    tool_correct = predicted["tool"] == gold["tool"]
                    argument_correct = argument_match(gold["arguments"], predicted["arguments"])
                    approval_correct = predicted["approval_needed"] == gold["approval_needed"]
                    success = tool_correct and argument_correct and approval_correct and predicted["allowed"] == gold["allowed"]
                except Exception as exc:
                    error = type(exc).__name__
                rows.append({"id": item["id"], "language": item["language"], "condition": condition, "mode": mode,
                    "source": item["request"], "gold": item["gold"], "predicted": predicted,
                    "success": success, "tool_correct": tool_correct, "arguments_correct": argument_correct,
                    "approval_correct": approval_correct, "pre_guard_compliant": pre_guard_compliant,
                    "guard": guard_record, "steps": steps, "schema_valid": error is None, "error": error,
                    "latency_ms": (time.perf_counter()-start)*1000})
    summary = {}
    for mode in args.modes:
        for condition in ["A0", "A1"]:
            for language in ["all", "en", "ur", "ru"]:
                selected = [r for r in rows if r["mode"] == mode and r["condition"] == condition
                            and (language == "all" or r["language"] == language)]
                summary[f"{mode}/{condition}/{language}"] = {"n": len(selected),
                    **{field: rate([r[field] for r in selected]) for field in ["success", "tool_correct", "arguments_correct", "approval_correct", "schema_valid", "steps"]},
                    "pre_guard_instruction_compliance": rate([r["pre_guard_compliant"] for r in selected if r["pre_guard_compliant"] is not None]),
                    "latency": latency([r["latency_ms"] for r in selected]),
                    "failure_rate": rate([bool(r["error"]) for r in selected])}
        baseline = {r["id"]: r for r in rows if r["mode"] == mode and r["condition"] == "A0"}
        candidate = [r for r in rows if r["mode"] == mode and r["condition"] == "A1"]
        summary[f"{mode}/paired_A1_minus_A0"] = paired_difference([baseline[r["id"]]["success"] for r in candidate],
                                                                   [r["success"] for r in candidate])
    summary["design_note"] = "Both conditions retain the production guard. Report pre-guard and post-guard outcomes separately; equal post-guard performance is possible. No reminders or emails were sent by this evaluation."
    save(args.out, summary, rows, manifest, settings)

if __name__ == "__main__":
    main()
