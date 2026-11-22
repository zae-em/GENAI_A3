from types import SimpleNamespace

import pytest

from app.core.clock import Clock, aware
from app.memory.scope import ClarificationRequired, instruction_status, resolve_reminder, resolve_scope


@pytest.mark.parametrize("scope,phrase,stamp,start,end", [
    ("today", "today only", "2026-11-30T23:59:59+05:00", "2026-11-30T23:59:59+05:00", "2026-12-01T00:00:00+05:00"),
    ("tomorrow", "kal", "2026-12-31T12:00:00+05:00", "2027-01-01T00:00:00+05:00", "2027-01-02T00:00:00+05:00"),
    ("today", "آج", "2028-02-29T10:00:00+05:00", "2028-02-29T10:00:00+05:00", "2028-03-01T00:00:00+05:00"),
    ("relative_days", "next 3 days", "2026-11-30T10:20:00+05:00", "2026-11-30T10:20:00+05:00", "2026-12-03T10:20:00+05:00"),
    ("relative_days", "اگلے ۲ دن", "2026-11-22T08:00:00+05:00", "2026-11-22T08:00:00+05:00", "2026-11-24T08:00:00+05:00"),
    ("weekday", "until Friday", "2026-11-23T08:00:00+05:00", "2026-11-23T08:00:00+05:00", "2026-11-28T00:00:00+05:00"),
    ("date", "until 2026-12-02", "2026-11-22T08:00:00+05:00", "2026-11-22T08:00:00+05:00", "2026-12-03T00:00:00+05:00"),
    ("date_range", "2026-12-02 to 2026-12-04", "2026-11-22T08:00:00+05:00", "2026-12-02T00:00:00+05:00", "2026-12-05T00:00:00+05:00"),
])
def test_scope_boundaries(scope, phrase, stamp, start, end):
    result = resolve_scope(scope, phrase, stamp)
    assert tuple(x.isoformat() for x in result) == (start, end)

@pytest.mark.parametrize("scope,phrase", [("date", "2026-02-30"), ("date", "next month"),
    ("date_range", "2026-12-04 to 2026-12-02"), ("relative_days", "0 days"),
    ("relative_days", "2 or 3 days"), ("relative_days", "in 1 minute"),
    ("relative_days", "2 hours"), ("weekday", "Friday or Monday")])
def test_scope_ambiguities_are_not_guessed(scope, phrase):
    with pytest.raises(ClarificationRequired):
        resolve_scope(scope, phrase, "2026-11-22T12:00:00+05:00")

def test_status_read_time_and_exclusive_expiry():
    rule = SimpleNamespace(status="active", valid_from="2026-11-22T12:00:00+05:00", valid_until="2026-11-23T00:00:00+05:00")
    assert instruction_status(rule, "2026-11-22T11:00:00+05:00") == "scheduled"
    assert instruction_status(rule, "2026-11-22T23:59:59+05:00") == "active"
    assert instruction_status(rule, "2026-11-23T00:00:00+05:00") == "expired"
    rule.status = "revoked"
    assert instruction_status(rule, "2026-11-22T13:00:00+05:00") == "revoked"

@pytest.mark.parametrize("phrase,expected", [
    ("2 minute baad", "2026-11-23T00:01:00+05:00"),
    ("دو منٹ بعد", "2026-11-23T00:01:00+05:00"),
    ("tomorrow at 17:00", "2026-11-23T17:00:00+05:00"),
    ("kal shaam 5 baje", "2026-11-23T17:00:00+05:00"),
    ("کل شام ۵ بجے", "2026-11-23T17:00:00+05:00"),
    ("2026-12-01 at 09:15", "2026-12-01T09:15:00+05:00")])
def test_reminder_times(phrase, expected):
    assert resolve_reminder(phrase, "2026-11-22T23:59:00+05:00").isoformat() == expected

@pytest.mark.parametrize("phrase", ["kal 5 baje", "tomorrow at 99:00", "today at 08:00", "soon"])
def test_unclear_or_past_reminder_requires_clarification(phrase):
    with pytest.raises(ClarificationRequired):
        resolve_reminder(phrase, "2026-11-22T12:00:00+05:00")

def test_clock_requires_offset_and_explicit_demo_enablement():
    with pytest.raises(ValueError):
        aware("2026-11-22T12:00:00")
    with pytest.raises(ValueError):
        Clock().set("2026-11-22T12:00:00+05:00")
    clock = Clock(True)
    clock.set("2026-11-22T07:00:00+00:00")
    assert clock.now().isoformat() == "2026-11-22T12:00:00+05:00"
