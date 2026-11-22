"""Prepare a browser inbox locally. Actual test publishing requires explicit send approval."""
import argparse
import json
from datetime import datetime, timezone

import httpx

from app.channels.notifications import BASE_URL, TEST_MESSAGE
from app.core.config import ROOT, get_settings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--user", default="demo")
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--approve-send", action="store_true", help="Student explicitly approved one generic test message")
    parser.add_argument("--accept-public-topic", action="store_true")
    args = parser.parse_args()
    if args.test and not (args.approve_send and args.accept_public_topic):
        parser.error("Before --test, obtain student approval and pass --approve-send --accept-public-topic")
    settings = get_settings()
    headers = {"X-API-Key": settings.api_key, "X-User-ID": args.user}
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "provider": BASE_URL,
              "status": "prepared_not_sent", "browser_display_confirmed": False}
    with httpx.Client(timeout=60, headers=headers) as client:
        response = client.get(settings.api_url + "/notifications")
        response.raise_for_status()
        prefs = response.json()
        if not prefs["subscribe_url"]:
            response = client.post(settings.api_url + "/notifications", json={"enabled": False})
            response.raise_for_status()
            prefs = response.json()
        print("Your browser inbox (keep this address out of the public repository):")
        print(prefs["subscribe_url"])
        print("No account or API token is needed. Generic alerts only; full reminder text stays local.")
        print("Anyone knowing the unreserved topic address can read/post there.")
        if args.test:
            print("Approved outbound test payload: " + TEST_MESSAGE)
            response = client.post(settings.api_url + "/notifications", json={
                "enabled": True, "accept_public_topic": True})
            response.raise_for_status()
            response = client.post(settings.api_url + "/notifications/test", json={"send_generic_test": True})
            response.raise_for_status()
            report.update(response.json())
            report["status"] = "verified" if report["read_back_verified"] else "accepted_readback_unconfirmed"
    destination = ROOT / "results" / "notification_integration.json"
    destination.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
