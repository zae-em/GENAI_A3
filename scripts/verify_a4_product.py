"""Read-only checks of the isolated real-model UI workflow; never sends alerts."""
import json
import sqlite3
from datetime import datetime, timezone

import httpx

from app.core.config import ROOT, Settings


def main():
    settings = Settings()
    with httpx.Client(base_url="http://127.0.0.1:8001", timeout=30,
                      headers={"X-API-Key": settings.api_key, "X-User-ID": "demo"}) as client:
        health = client.get("/health")
        health.raise_for_status()
        tasks = client.get("/tasks")
        tasks.raise_for_status()
        messages = client.get("/messages")
        messages.raise_for_status()
        instructions = client.get("/instructions")
        instructions.raise_for_status()
        logs = client.get("/logs")
        logs.raise_for_status()
        summary = client.get("/observability")
        summary.raise_for_status()
        unauthorized = client.get("/tasks", headers={"X-API-Key": "invalid-fixture"})
        unknown = client.get("/tasks", headers={"X-User-ID": "not-allowed"})
        schema = client.get("/openapi.json")
        schema.raise_for_status()
    target = "Inspect the fictional lantern sketch"
    checks = {"health_ok": health.status_code == 200,
              "unauthorized_task_read_denied": unauthorized.status_code == 401,
              "unknown_user_denied": unknown.status_code == 403,
              "forwarded_message_stored_as_data": any(m["text"].startswith("Forwarded text was stored as data") for m in messages.json()),
              "real_model_task_saved": any(t["text"] == target for t in tasks.json()),
              "mistaken_rule_cancelled": any(i["action"] == "task" and i["status"] == "deleted" for i in instructions.json()),
              "action_route_in_openapi": "/actions" in schema.json()["paths"]}
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "checks": checks,
              "all_checks_passed": all(checks.values()), "messages": messages.json(), "tasks": tasks.json(),
              "instructions": instructions.json(), "model_and_tool_logs": logs.json(), "observability": summary.json(),
              "scope": "Isolated fictional UI smoke workflow, not held-out accuracy or human evaluation",
              "external_messages_sent_by_this_script": False, "public_deployment_tested": False}
    # The isolated demo contains only authored fixtures. Verify notifications stayed off.
    with sqlite3.connect(f"file:{(ROOT / 'runtime/a4-demo.db').as_posix()}?mode=ro", uri=True) as connection:
        report["notification_subscription_count"] = connection.execute("select count(*) from notification_subscriptions").fetchone()[0]
    (ROOT / "results/a4/product_check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    (ROOT / "submission/a4/OpenAPI.json").write_text(json.dumps(schema.json(), indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"checks": checks, "all_checks_passed": report["all_checks_passed"],
                      "notifications": report["notification_subscription_count"]}, indent=2))


if __name__ == "__main__":
    main()
