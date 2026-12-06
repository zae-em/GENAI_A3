from email import message_from_string
from types import SimpleNamespace

import pytest

from app.core.clock import aware
from app.features.exports import calendar_file, email_file


def test_eml_preserves_requested_recipients_and_unicode_without_sending():
    draft = {"to": ["fictional@example.test"], "cc": [], "subject": "Fictional update", "body": "فرضی جائزہ"}
    message = message_from_string(email_file(draft))
    assert message["To"] == "fictional@example.test" and message["Cc"] is None
    assert message.get_payload(decode=True).decode(message.get_content_charset()) == "فرضی جائزہ\n"
    with pytest.raises(ValueError):
        email_file(draft | {"subject": "Fictional\nBcc: injected@example.test"})


def test_ics_is_timezone_explicit_escaped_folded_and_stable_per_saved_event():
    row = SimpleNamespace(user_id="demo", id=4, created_at="2026-11-22T12:00:00+05:00",
                          summary="Fictional; event, title", description="فرضی " * 60 + "\nnew line",
                          start_at="2026-11-23T14:00:00+05:00", end_at="2026-11-23T15:00:00+05:00")
    result = calendar_file(row, aware("2026-11-22T13:00:00+05:00"))
    assert "DTSTART:20261123T090000Z" in result and "DTEND:20261123T100000Z" in result
    assert "SUMMARY:Fictional\\; event\\, title" in result
    assert all(len(line.encode("utf-8")) <= 75 for line in result.split("\r\n"))
    assert "ATTENDEE" not in result and result.endswith("END:VCALENDAR\r\n")
    assert "فرضی" in result.replace("\r\n ", "")
