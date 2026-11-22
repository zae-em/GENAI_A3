from datetime import datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Karachi")

def aware(value: datetime | str) -> datetime:
    result = datetime.fromisoformat(value) if isinstance(value, str) else value
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("An explicit timezone offset is required")
    return result.astimezone(TZ)

class Clock:
    def __init__(self, demo_enabled: bool = False):
        self.demo_enabled = demo_enabled
        self.override: datetime | None = None

    def now(self) -> datetime:
        return self.override or datetime.now(TZ)

    def set(self, value: datetime | str | None):
        if not self.demo_enabled:
            raise ValueError("Demo clock is disabled")
        self.override = aware(value) if value is not None else None
