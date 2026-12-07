"""Capture the actual Windows overnight power interruption without editing model observations."""
import json
import re
import sqlite3
import subprocess
from contextlib import closing
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.core.clock import aware
from app.core.config import ROOT

QUERY = r"""
$wake = Get-WinEvent -FilterHashtable @{LogName='System';ProviderName='Microsoft-Windows-Power-Troubleshooter';Id=1} -MaxEvents 1
[xml]$wakeXml = $wake.ToXml()
$fields = @{}
foreach ($field in $wakeXml.Event.EventData.Data) { $fields[$field.Name] = $field.'#text' }
$events = @(Get-WinEvent -FilterHashtable @{LogName='System';ProviderName='Microsoft-Windows-Kernel-Power';Id=42} -MaxEvents 5 |
    ForEach-Object { @{recorded_at_utc=$_.TimeCreated.ToUniversalTime().ToString('o'); id=$_.Id; message=$_.Message} })
$battery = Get-CimInstance -Namespace root/wmi -ClassName BatteryStatus | Select-Object PowerOnline,Charging,Discharging
@{ wake_fields=$fields; sleep_events=$events; current_battery=$battery } | ConvertTo-Json -Depth 5
"""


def main():
    raw = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", QUERY], text=True, encoding="utf-8")
    captured = json.loads(raw)
    start, end = (aware(captured["wake_fields"][key]).astimezone(timezone.utc) for key in ("SleepTime", "WakeTime"))
    event = min(captured["sleep_events"], key=lambda e: abs((aware(e["recorded_at_utc"])-start).total_seconds()))
    reason = re.search(r"Sleep Reason:\s*([^\r\n]+)", event["message"])
    duration = (end-start).total_seconds()
    timings = []
    database = ROOT / "runtime/a4-memory-v4.db"
    with closing(sqlite3.connect(database.as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for row in db.execute("SELECT id,model,created_at,latency_ms,ok,error FROM model_calls ORDER BY latency_ms DESC LIMIT 3"):
            item = dict(row)
            completed = aware(item["created_at"]).astimezone(timezone.utc)
            estimated_start = completed-timedelta(milliseconds=item["latency_ms"])
            item.update(inferred_start_from_reported_latency=estimated_start.isoformat(),
                        overlaps_sleep_by_reported_duration=estimated_start < end and completed > start)
            timings.append(item)
    report = {"captured_at": datetime.now(timezone.utc).isoformat(), "source": "Windows System event log, Power-Troubleshooter ID 1 and matching Kernel-Power ID 42",
              "sleep_start_utc": start.isoformat(), "wake_utc": end.isoformat(),
              "sleep_start_local": start.astimezone(ZoneInfo("Asia/Karachi")).isoformat(),
              "wake_local": end.astimezone(ZoneInfo("Asia/Karachi")).isoformat(),
              "duration_seconds": duration, "duration_hours": duration/3600,
              "duration_display": f"{int(duration//3600)} h {int(duration%3600//60)} min",
              "matching_sleep_event": event, "reported_reason": reason.group(1) if reason else None,
              "current_battery": captured["current_battery"], "longest_raw_development_calls": timings,
              "raw_observations_or_latencies_modified": False,
              "interpretation": "A real host low-power interruption, not completed overnight compute. Preserve all captured predictions and raw timings; do not silently remove the interrupted request or claim uninterrupted latency."}
    (ROOT / "results/a4_closeout/overnight_interruption.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
