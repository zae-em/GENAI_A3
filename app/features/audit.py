"""Append-only application audit with a per-user hash chain; not a DB-admin security boundary."""
import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy import DDL, event, inspect, select

from app.models.tables import AuditEvent, CalendarProposal, ExternalAction, Instruction, Task

_installed = False


def fingerprint(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def snapshot(row):
    return {column.name: getattr(row, column.name) for column in row.__table__.columns}


def append_event(connection, entity_type, entity_id, user_id, before, after):
    previous = connection.scalar(select(AuditEvent.event_hash).where(AuditEvent.user_id == user_id)
                                 .order_by(AuditEvent.id.desc()).limit(1)) or ""
    record = {"user_id": user_id, "entity_type": entity_type, "entity_id": entity_id,
              "event_type": "created" if before is None else "deleted" if after is None else "updated",
              "before_json": before, "after_json": after,
              "changed_at": datetime.now(timezone.utc).isoformat(), "previous_hash": previous}
    connection.execute(AuditEvent.__table__.insert().values(**record, event_hash=fingerprint(record)))


def verify_chain(items):
    previous = ""
    for row in items:
        record = snapshot(row)
        claimed = record.pop("event_hash")
        record.pop("id")
        if record["previous_hash"] != previous or fingerprint(record) != claimed:
            return False
        previous = claimed
    return True


def before_update(mapper, connection, target):
    target._audit_before = dict(connection.execute(select(target.__table__).where(
        target.__table__.c.id == target.id)).mappings().one())


def after_update(mapper, connection, target):
    before = getattr(target, "_audit_before", None)
    after = snapshot(target)
    if before != after:
        append_event(connection, target.__tablename__, target.id, target.user_id, before, after)


def after_insert(mapper, connection, target):
    append_event(connection, target.__tablename__, target.id, target.user_id, None, snapshot(target))


def prevent_change(mapper, connection, target):
    raise ValueError("Audit events are append-only")


def install_audit_hooks():
    global _installed
    if _installed:
        return
    for table in (Instruction, Task, CalendarProposal, ExternalAction):
        event.listen(table, "before_update", before_update)
        event.listen(table, "after_update", after_update)
        event.listen(table, "after_insert", after_insert)
    event.listen(AuditEvent, "before_update", prevent_change)
    event.listen(AuditEvent, "before_delete", prevent_change)
    _installed = True


for operation in ("UPDATE", "DELETE"):
    event.listen(AuditEvent.__table__, "after_create", DDL(
        f"CREATE TRIGGER audit_no_{operation.lower()} BEFORE {operation} ON audit_events "
        "BEGIN SELECT RAISE(ABORT, 'Audit events are append-only'); END"
    ).execute_if(dialect="sqlite"))


def audit_coverage(session, user_id):
    # Existing data predates audit installation. Never manufacture historical events.
    events = list(session.scalars(select(AuditEvent).where(AuditEvent.user_id == user_id).order_by(AuditEvent.id)))
    return {"chain_valid": verify_chain(events), "events": len(events),
            "history_boundary": "Tracks ORM mutations from installation; older history is not backfilled",
            "threat_boundary": "Append-only app/SQLite triggers; a database administrator can alter the database",
            "schema_loaded": inspect(session.bind).has_table("audit_events")}
