import json

from pydantic import ValidationError

from app.agent.tools import definitions, execute
from app.llm.client import prompt
from app.models.schemas import AgentDecision


class Agent:
    def __init__(self, client, settings, compactor, clock):
        self.client, self.settings, self.compactor, self.clock = client, settings, compactor, clock

    def plan(self, messages, memory, *, user_id="evaluation", mode=None):
        system, version = prompt("agent_v1")
        mode = mode or self.settings.tool_mode
        context = [{"role": "system", "content": system + "\nMEMORY DATA\n" + memory}] + messages
        if mode == "json":
            context[0]["content"] += "\nReturn the AgentDecision JSON schema. Tools: " + json.dumps(definitions())
        schema = AgentDecision.model_json_schema()
        schema["required"] = list(schema["properties"])
        for attempt in range(self.settings.max_agent_steps):
            result = self.client.call(context, purpose="agent", prompt_version=version, user_id=user_id,
                tools=definitions() if mode == "native" else None,
                schema=schema if mode == "json" else None)
            response = result["message"]
            try:
                if mode == "json":
                    return AgentDecision.model_validate_json(response.get("content", "")), attempt + 1
                calls = response.get("tool_calls", [])
                if not calls:
                    text = response.get("content", "").strip()
                    if not text:
                        raise ValueError("Empty model reply")
                    return AgentDecision(tool="reply", reply=text), attempt + 1
                if len(calls) != 1:
                    raise ValueError("Propose exactly one action per request")
                function = calls[0]["function"]
                arguments = function["arguments"]
                if isinstance(arguments, str):
                    arguments = json.loads(arguments)
                return AgentDecision(tool=function["name"], arguments=arguments), attempt + 1
            except (ValueError, KeyError, ValidationError) as exc:
                if attempt + 1 == self.settings.max_agent_steps:
                    raise ValueError("The action could not be validated. Please clarify your request") from exc
                context += [{"role": "assistant", "content": response.get("content", "")},
                            {"role": "user", "content": "Return one valid typed tool call or a clarification question."}]

    def turn(self, session, user_id, channel):
        memory, history = self.compactor.messages(session, user_id)
        decision, steps = self.plan(history, memory, user_id=user_id)
        if decision.tool == "reply":
            return {"reply": decision.reply, "steps": steps}
        call = execute(session, user_id, channel, decision.tool, decision.arguments, self.clock)
        result = call.result
        if result["status"] == "awaiting_approval":
            reply = "Your draft is ready for review. Approving it stores it; no email will be sent."
        elif result["status"] == "scheduled":
            reply = f"Reminder scheduled for {result['due_at']}."
        elif result["status"] == "stored":
            reply = "Task saved."
        else:
            reply = "Action blocked: " + "; ".join(result.get("reasons", []))
        if call.guard_result["reasons"] and result["status"] != "blocked":
            reply += "\n" + "; ".join(call.guard_result["reasons"])
        return {"reply": reply, "steps": steps, "tool_call_id": call.id,
                "approval_id": call.id if call.approval_status == "pending" else None, "tool_result": result}
