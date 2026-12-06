"""Free local draft/event downloads. Export never sends mail or publishes an event."""
import hashlib
from datetime import timezone
from email.message import EmailMessage

from app.agent.tools import validate
from app.core.clock import aware


def email_file(draft):
    draft = validate("draft_email", draft)
    message = EmailMessage()
    message["To"] = ", ".join(draft["to"])
    if draft["cc"]:
        message["Cc"] = ", ".join(draft["cc"])
    message["Subject"] = draft["subject"]
    message.set_content(draft["body"])
    return message.as_string()


def escaped(value):
    return value.replace("\\", "\\\\").replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n").replace(";", "\\;").replace(",", "\\,")


def folded(line):
    remaining = line.encode("utf-8")
    parts = []
    while remaining:
        limit = 75 if not parts else 74
        end = min(limit, len(remaining))
        while True:
            try:
                segment = remaining[:end].decode("utf-8")
                break
            except UnicodeDecodeError:
                end -= 1
        parts.append((" " if parts else "") + segment)
        remaining = remaining[end:]
    return "\r\n".join(parts)


def calendar_file(row, now):
    uid = hashlib.sha256(f"{row.user_id}:{row.id}:{row.created_at}".encode()).hexdigest() + "@anchor.local"
    def stamp(value):
        return aware(value).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Anchor//Fictional project planner//EN",
             "CALSCALE:GREGORIAN", "BEGIN:VEVENT", "UID:" + uid, "DTSTAMP:" + stamp(now),
             "DTSTART:" + stamp(row.start_at), "DTEND:" + stamp(row.end_at),
             "SUMMARY:" + escaped(row.summary), "DESCRIPTION:" + escaped(row.description),
             "END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(folded(line) for line in lines) + "\r\n"
