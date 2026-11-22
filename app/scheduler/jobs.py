"""Run one dedicated scheduler process; never share its APScheduler job store."""
import logging
import time
from datetime import datetime

from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select, update

from app.channels.notifications import NotificationUnavailable, NtfyClient, permitted_topic
from app.core.clock import TZ, aware
from app.core.config import ROOT, get_settings
from app.models.db import factory, make_engine, session_scope
from app.models.tables import Message, Reminder

log = logging.getLogger(__name__)

def deliver(reminder_id, database_url, notifier=None, now=None):
    settings = get_settings()
    sessions = factory(make_engine(database_url))
    moment = aware(now) if now is not None else datetime.now(TZ)
    with session_scope(sessions) as session:
        claimed = session.execute(update(Reminder).where(Reminder.id == reminder_id, Reminder.status == "queued",
                                                         Reminder.due_at <= moment.isoformat())
                                  .values(status="dispatching"))
        if claimed.rowcount != 1:
            return
    with sessions() as session:
        row = session.get(Reminder, reminder_id)
        user_id, text, channel, topic = row.user_id, row.text, row.channel, row.notification_topic
    try:
        if channel != "web":
            raise ValueError("Unsupported reminder channel")
        with session_scope(sessions) as session:
            session.add(Message(user_id=user_id, role="assistant", channel="web", text=f"Reminder: {text}",
                language="en", timestamp=moment.isoformat(), tokens=0))
        notification_status, receipt, notification_error = "not_requested", None, None
        if topic:
            with sessions() as session:
                permitted = settings.permits_user(user_id) and permitted_topic(session, user_id, topic)
            if not permitted:
                notification_status = "disabled"
            else:
                try:
                    receipt = (notifier or NtfyClient()).publish(topic)
                    notification_status = "accepted_by_service"
                except NotificationUnavailable:
                    notification_status, notification_error = "unconfirmed", "NotificationUnavailable"
        with session_scope(sessions) as session:
            row = session.get(Reminder, reminder_id)
            row.status, row.delivered_at = "delivered", moment.isoformat()
            row.notification_status, row.notification_error = notification_status, notification_error
            row.notification_receipt = receipt.message_id if receipt else None
    except Exception as exc:
        with session_scope(sessions) as session:
            row = session.get(Reminder, reminder_id)
            row.status, row.error = "delivery_unconfirmed", type(exc).__name__
        log.warning("Reminder %s delivery unconfirmed (%s)", reminder_id, type(exc).__name__)

def sync(scheduler, sessions, settings):
    with sessions() as session:
        queued = list(session.scalars(select(Reminder).where(Reminder.status == "queued")))
        for row in queued:
            job_id = f"reminder-{row.id}"
            if scheduler.get_job(job_id) is None:
                scheduler.add_job(deliver, "date", run_date=aware(row.due_at), id=job_id,
                                  args=[row.id, settings.database_url], misfire_grace_time=300,
                                  coalesce=True, max_instances=1)

def main():
    settings = get_settings()
    sessions = factory(make_engine(settings.database_url))
    scheduler = BackgroundScheduler(timezone=TZ, jobstores={"default": SQLAlchemyJobStore(
        url=f"sqlite:///{(ROOT / 'runtime' / 'scheduler.db').as_posix()}")})
    scheduler.start()
    try:
        while True:
            sync(scheduler, sessions, settings)
            time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        scheduler.shutdown(wait=True)

if __name__ == "__main__":
    main()
