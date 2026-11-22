import json
from datetime import timedelta

from sqlalchemy import select

from app.core.clock import aware
from app.memory.scope import ClarificationRequired, instruction_status, resolve_scope
from app.models.tables import Instruction


def rows(session, user_id):
    return list(session.scalars(select(Instruction).where(Instruction.user_id == user_id)
                               .order_by(Instruction.id)))

def active(session, user_id, now):
    return [x for x in rows(session, user_id) if instruction_status(x, now) == "active"]

def serialise(item, now):
    return {column.name: getattr(item, column.name) for column in item.__table__.columns} | {
        "status": instruction_status(item, now)}

def render(items, now):
    lines = []
    for item in items:
        if instruction_status(item, now) != "active":
            continue
        end = (aware(item.valid_until) - timedelta(seconds=1)).isoformat() if item.valid_until else "until revoked"
        record = {"id": item.id, "kind": item.kind, "action": item.action, "target": item.target,
                  "value": item.value, "condition": item.condition_text, "valid_until": end,
                  "source": item.source_text}
        lines.append(json.dumps(record, ensure_ascii=False))
    return "\n".join(lines) or "(no active instructions)"

def propose(session, message, extraction, prompt_version):
    start, end = resolve_scope(extraction.scope_type, extraction.scope_phrase, message.timestamp)
    item = Instruction(user_id=message.user_id, source_message_id=message.id, source_text=message.text,
        language=message.language, kind=extraction.kind, action=extraction.action.casefold().strip(),
        target=extraction.target.casefold().strip(), value=extraction.value, scope_type=extraction.scope_type,
        scope_phrase=extraction.scope_phrase, condition_text=extraction.condition_text,
        replaces_ref=extraction.replaces_ref, valid_from=start.isoformat(),
        valid_until=end.isoformat() if end else None, status="pending", is_revocation=extraction.is_revocation,
        prompt_version=prompt_version, created_at=message.timestamp)
    session.add(item)
    session.flush()
    return item

def decide(session, user_id, item_id, decision, now, replace_id=None):
    item = session.scalar(select(Instruction).where(Instruction.id == item_id, Instruction.user_id == user_id))
    if item is None:
        raise LookupError("Instruction not found")
    if item.status != "pending":
        raise ValueError("This instruction has already been decided")
    if decision == "cancel":
        item.status = "deleted"
        return item
    candidates = [x for x in rows(session, user_id) if x.id != item.id and x.status == "active"
                  and x.action == item.action and x.target == item.target]
    if len(candidates) > 1 and replace_id is None:
        raise ClarificationRequired("Several existing rules match; select the rule to replace")
    if replace_id is not None:
        candidates = [x for x in candidates if x.id == replace_id]
        if len(candidates) != 1:
            raise ValueError("Replacement must match an existing instruction belonging to you")
    if item.is_revocation:
        if not candidates:
            raise ClarificationRequired("No matching rule to revoke; please select the intended instruction")
        for old in candidates:
            old.status, old.replaced_by_id = "revoked", item.id
        item.status = "revoked"
    else:
        for old in candidates:
            old.status, old.replaced_by_id = "replaced", item.id
        item.status = "active"
    return item

def confirmation(item):
    end = (aware(item.valid_until) - timedelta(seconds=1)).strftime("%Y-%m-%d %H:%M:%S PKT") if item.valid_until else {
        "en": "until you revoke it", "ru": "jab tak aap wapas na lein", "ur": "جب تک آپ واپس نہ لیں"}[item.language]
    rule = f"{item.kind}: {item.action} / {item.target}" + (f" = {item.value}" if item.value else "")
    prefix = {"en": "Please confirm this instruction", "ru": "Is hidayat ki tasdeeq karein", "ur": "اس ہدایت کی تصدیق کریں"}[item.language]
    return f"{prefix}: {rule}\n{item.valid_from} → {end}" + (f"\nCondition: {item.condition_text}" if item.condition_text else "")
