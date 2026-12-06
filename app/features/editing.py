from sqlalchemy import select

from app.memory import ledger
from app.models.tables import Instruction, InstructionEditLink, Task


class ConflictError(ValueError):
    pass


def owned_instruction(session, user_id, identifier):
    row = session.scalar(select(Instruction).where(Instruction.id == identifier, Instruction.user_id == user_id))
    if row is None:
        raise LookupError("Instruction not found")
    return row


def update_task(session, user_id, identifier, body, now):
    row = session.scalar(select(Task).where(Task.id == identifier, Task.user_id == user_id))
    if row is None:
        raise LookupError("Task not found")
    if row.version != body.expected_version:
        raise ConflictError("This task changed. Reload before editing")
    if row.status == "deleted":
        raise ValueError("This task has been deleted")
    if body.text is not None:
        row.text = body.text.strip()
    if body.status is not None:
        row.status = body.status
        row.completed_at = now.isoformat() if body.status == "done" else None
    row.updated_at = now.isoformat()
    session.flush()
    return row


def decide_edit(session, user_id, item_id, decision):
    link = session.scalar(select(InstructionEditLink).where(
        InstructionEditLink.proposed_id == item_id, InstructionEditLink.user_id == user_id))
    if link is None:
        return None
    item = owned_instruction(session, user_id, item_id)
    if item.status != "pending":
        raise ValueError("This edit has already been decided")
    if decision == "cancel":
        item.status = "deleted"
        return item
    original = owned_instruction(session, user_id, link.original_id)
    if original.version != link.expected_version or original.status != "active":
        raise ConflictError("The original rule changed. Cancel this edit and start again")
    if item.is_revocation:
        original.status, item.status = "revoked", "revoked"
    else:
        original.status, item.status = "replaced", "active"
    original.replaced_by_id = item.id
    return item


def list_instructions(session, user_id, now):
    items = [ledger.serialise(row, now) for row in ledger.rows(session, user_id)]
    links = {row.proposed_id: row for row in session.scalars(select(InstructionEditLink).where(
        InstructionEditLink.user_id == user_id))}
    for item in items:
        if item["id"] in links:
            item["editing_instruction_id"] = links[item["id"]].original_id
    return items
