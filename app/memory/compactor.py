from sqlalchemy import select

from app.llm.client import ContextBudgetError, prompt
from app.memory import ledger
from app.models.tables import Message, Summary


def compact_text(client, history, ledger_text, *, mode="M2", budget=1024, seed=1, user_id="evaluation"):
    system, version = prompt("summarise_v1")
    counter = client.tokenizer
    prefix = "INSTRUCTION LEDGER\n" + ledger_text + "\nCONVERSATION SUMMARY\n" if mode == "M2" else "CONVERSATION SUMMARY\n"
    remaining = budget - counter.count(prefix)
    if remaining < 32:
        raise ContextBudgetError("The complete ledger leaves no summary space; increase memory budget")
    source = "\n".join(f"{m['role']}: {m['content']}" for m in history)
    result = client.call([{"role": "system", "content": system}, {"role": "user", "content": source}],
        purpose="compaction", prompt_version=version, user_id=user_id, seed=seed, temperature=0.7,
        max_tokens=remaining)
    summary = result["message"].get("content", "")
    cap = result["cap_hit"] or counter.count(prefix + summary) > budget
    while counter.count(prefix + summary) > budget:
        summary = counter.truncate(summary, counter.count(summary)-1)
    return {"text": summary, "memory": prefix + summary, "tokens": counter.count(prefix+summary),
            "cap_hit": cap, "prompt_version": version}

class Compactor:
    def __init__(self, client, settings, clock):
        self.client, self.settings, self.clock = client, settings, clock

    def compact(self, session, user_id, force=False):
        existing = session.scalar(select(Summary).where(Summary.user_id == user_id).order_by(Summary.id.desc()))
        if existing:
            return existing  # Assignment 3: a single compaction, never silently repeat it.
        messages = list(session.scalars(select(Message).where(Message.user_id == user_id,
                                                             Message.forwarded.is_(False)).order_by(Message.id)))
        keep = self.settings.keep_last_turns * 2
        if len(messages) <= keep:
            return None
        older = messages[:-keep]
        if not force and sum(self.client.tokenizer.count(m.text) for m in messages) < self.settings.compact_threshold:
            return None
        rendered = ledger.render(ledger.active(session, user_id, self.clock.now()), self.clock.now())
        result = compact_text(self.client, [{"role": m.role, "content": m.text} for m in older], rendered,
            budget=self.settings.memory_budget, user_id=user_id, seed=self.settings.seed)
        summary = Summary(user_id=user_id, covers_until_message_id=older[-1].id, text=result["text"],
            tokens=result["tokens"], budget=self.settings.memory_budget, cap_hit=result["cap_hit"],
            prompt_version=result["prompt_version"], created_at=self.clock.now().isoformat())
        session.add(summary)
        session.flush()
        return summary

    def messages(self, session, user_id, with_ledger=True):
        # Re-render ledger at query time so a rule that expired after compaction cannot remain active.
        summary = session.scalar(select(Summary).where(Summary.user_id == user_id).order_by(Summary.id.desc()))
        all_messages = list(session.scalars(select(Message).where(Message.user_id == user_id,
                                                                 Message.forwarded.is_(False)).order_by(Message.id)))
        text = ""
        if with_ledger:
            text += "INSTRUCTION LEDGER\n" + ledger.render(ledger.active(session, user_id, self.clock.now()), self.clock.now()) + "\n"
        if summary:
            text += "CONVERSATION SUMMARY\n" + summary.text
            if self.client.tokenizer.count(text) > self.settings.memory_budget:
                raise ContextBudgetError("Updated ledger no longer fits the frozen memory budget")
            all_messages = [m for m in all_messages if m.id > summary.covers_until_message_id]
        return text, [{"role": m.role, "content": m.text} for m in all_messages]
