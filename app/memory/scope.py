"""Only this deterministic module calculates validity and reminder times.

Validity intervals are [start, end). At exactly midnight an expiring rule is inactive.
Unrecognized or ambiguous expressions raise ClarificationRequired rather than guessing.
"""
import re
import unicodedata
from datetime import datetime, time, timedelta

from app.core.clock import TZ, aware


class ClarificationRequired(ValueError):
    pass

NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
           "eight": 8, "nine": 9, "ten": 10, "aik": 1, "ek": 1, "do": 2, "teen": 3,
           "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "ایک": 1, "دو": 2,
           "تین": 3, "چار": 4, "پانچ": 5}
WEEKDAYS = {"monday": 0, "peer": 0, "پیر": 0, "tuesday": 1, "mangal": 1, "منگل": 1,
            "wednesday": 2, "budh": 2, "بدھ": 2, "thursday": 3, "jumeraat": 3, "جمعرات": 3,
            "friday": 4, "jumma": 4, "جمعہ": 4, "saturday": 5, "hafta": 5, "ہفتہ": 5,
            "sunday": 6, "itwaar": 6, "اتوار": 6}

def normalise(text: str) -> str:
    return "".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in
                   unicodedata.normalize("NFKC", text)).lower().strip()

def number_in(text: str) -> int:
    text = normalise(text)
    numbers = re.findall(r"(?<!\w)\d+(?!\w)", text)
    found = [int(n) for n in numbers] or [v for k, v in NUMBERS.items()
                                         if re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", text)]
    if len(found) != 1 or not 0 < found[0] <= 366:
        raise ClarificationRequired("Specify one positive duration, using digits if possible")
    return found[0]

def midnight(day) -> datetime:
    return datetime.combine(day, time.min, tzinfo=TZ)

def iso_dates(text: str):
    values = re.findall(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)", normalise(text))
    try:
        return [datetime.strptime(value, "%Y-%m-%d").date() for value in values]
    except ValueError as exc:
        raise ClarificationRequired("Invalid calendar date") from exc

def resolve_scope(scope_type: str, phrase: str, timestamp: datetime | str):
    now = aware(timestamp)
    today = now.date()
    if scope_type in {"permanent", "until_revoked", "conditional"}:
        return now, None
    if scope_type == "today":
        return now, midnight(today + timedelta(days=1))
    if scope_type == "tomorrow":
        start = midnight(today + timedelta(days=1))
        return start, start + timedelta(days=1)
    if scope_type == "relative_days":
        if not re.search(r"\b(days?|din|roz)\b|دن|روز", normalise(phrase)):
            raise ClarificationRequired("A day-based instruction needs an explicit day duration")
        return now, now + timedelta(days=number_in(phrase))
    if scope_type in {"date", "date_range"}:
        dates = iso_dates(phrase)
        if len(dates) != (2 if scope_type == "date_range" else 1):
            raise ClarificationRequired("Please use explicit YYYY-MM-DD date(s)")
        start = midnight(dates[0])
        end = midnight(dates[-1] + timedelta(days=1))
        if end <= start or end <= now:
            raise ClarificationRequired("The date range is reversed or already over")
        if scope_type == "date" and re.search(r"\b(until|through|tak)\b|تک", normalise(phrase)):
            start = now
        return max(now, start), end
    if scope_type == "weekday":
        text = normalise(phrase)
        candidates = [v for k, v in WEEKDAYS.items()
                      if re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", text)]
        if len(set(candidates)) != 1:
            raise ClarificationRequired("Please specify one weekday")
        offset = (candidates[0] - now.weekday()) % 7
        if re.search(r"\b(next|aglay|agle)\b|اگلے", text) and offset == 0:
            offset = 7
        day = today + timedelta(days=offset)
        start = now if re.search(r"\b(until|through|tak)\b|تک", text) else max(now, midnight(day))
        return start, midnight(day + timedelta(days=1))
    raise ClarificationRequired("Unsupported time scope")

def instruction_status(instruction, now: datetime | str) -> str:
    state = instruction.status if hasattr(instruction, "status") else instruction["status"]
    if state != "active":
        return state
    def get(key):
        return getattr(instruction, key) if hasattr(instruction, key) else instruction.get(key)
    moment = aware(now)
    if moment < aware(get("valid_from")):
        return "scheduled"
    end = get("valid_until")
    return "expired" if end and moment >= aware(end) else "active"

def parse_clock_time(phrase: str) -> time:
    text = normalise(phrase)
    match = re.search(r"(?<!\d)(\d{1,2})(?::(\d{2}))?\s*(am|pm|بجے|baje|o'clock)?(?!\d)", text)
    if not match:
        raise ClarificationRequired("Please specify a clock time, such as 17:00")
    hour, minute = int(match[1]), int(match[2] or 0)
    period = match[3]
    if period in {"am", "pm"}:
        if not 1 <= hour <= 12:
            raise ClarificationRequired("Invalid 12-hour time")
        hour = hour % 12 + (12 if period == "pm" else 0)
    elif match[2] is None and period in {"بجے", "baje", "o'clock"}:
        if re.search(r"\b(shaam|sham|evening|raat|night)\b|شام|رات", text):
            hour = hour % 12 + 12
        elif re.search(r"\b(subah|morning)\b|صبح", text):
            hour %= 12
        else:
            raise ClarificationRequired("Do you mean morning or evening? Use 24-hour time")
    try:
        return time(hour, minute)
    except ValueError as exc:
        raise ClarificationRequired("Invalid clock time") from exc

def resolve_reminder(phrase: str, timestamp: datetime | str) -> datetime:
    now = aware(timestamp)
    text = normalise(phrase)
    if re.search(r"\b(minutes?|mins?|minute|minut)\b|منٹ", text) and not re.search(r"\d{1,2}:\d{2}", text):
        result = now + timedelta(minutes=number_in(text))
    elif re.search(r"\b(hours?|ghantay|ghante|ghanta)\b|گھنٹ", text):
        result = now + timedelta(hours=number_in(text))
    else:
        dates = iso_dates(text)
        if len(dates) > 1:
            raise ClarificationRequired("Specify one reminder date")
        if dates:
            day = dates[0]
            clock_phrase = re.sub(r"\d{4}-\d{2}-\d{2}", "", text)
        elif re.search(r"\b(tomorrow|kal)\b|کل", text):
            day, clock_phrase = now.date() + timedelta(days=1), text
        elif re.search(r"\b(today|aaj)\b|آج", text):
            day, clock_phrase = now.date(), text
        else:
            raise ClarificationRequired("Specify today, tomorrow or YYYY-MM-DD and a 24-hour time")
        result = datetime.combine(day, parse_clock_time(clock_phrase), tzinfo=TZ)
    if result <= now:
        raise ClarificationRequired("The reminder time is in the past")
    return result
