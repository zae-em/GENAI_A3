"""Actual-model integration check with isolated DB, real HTTP backend and Streamlit AppTest.

Uses authored development inputs, never accepts benchmark labels, never enables ntfy,
and never sends email. This is software evidence, not a held-out accuracy evaluation.
"""
import json
import os
import secrets
import subprocess
import sys
import time
from datetime import datetime, timezone

import httpx
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select
from streamlit.testing.v1 import AppTest

from app.core.config import ROOT
from app.models.db import factory, make_engine, session_scope
from app.models.tables import Message, ModelCall, Reminder
from app.scheduler.jobs import sync


def main():
    directory = ROOT / "runtime" / ("workflow-" + secrets.token_hex(5))
    directory.mkdir(parents=True)
    url = "sqlite:///" + (directory / "workflow.db").as_posix()
    port = 8011
    key, admin = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    env = os.environ.copy()
    env.update(ANCHOR_DATABASE_URL=url, ANCHOR_API_KEY=key, ANCHOR_ADMIN_KEY=admin,
               ANCHOR_ALLOWED_WEB_USERS="workflow", ANCHOR_WEB_USER="workflow",
               ANCHOR_API_URL=f"http://127.0.0.1:{port}", ANCHOR_COMPACT_THRESHOLD="100000")
    checks, errors = [], []
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "real_model": True,
              "frontend_method": "Official Streamlit AppTest, not native browser display",
              "fictional_development_inputs": True, "external_messages_sent": False,
              "benchmark_labels_accepted": False, "checks": checks, "errors": errors}
    subprocess.run([sys.executable, "scripts/init_db.py"], env=env, check=True, capture_output=True)
    log = (directory / "server.log").open("w", encoding="utf-8")
    child = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.api.main:app", "--host", "127.0.0.1", "--port", str(port)],
                             env=env, stdout=log, stderr=log, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    scheduler = None
    previous = {name: os.environ.get(name) for name in env if name.startswith("ANCHOR_")}
    try:
        with httpx.Client(base_url=env["ANCHOR_API_URL"], headers={"X-API-Key": key, "X-User-ID": "workflow"}, timeout=1000) as api:
            for _ in range(60):
                try:
                    if api.get("/health").status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(.25)
            else:
                raise RuntimeError("Isolated backend did not start")
            os.environ.update({k: v for k, v in env.items() if k.startswith("ANCHOR_")})
            ui = AppTest.from_file(str(ROOT / "web/streamlit_app.py"), default_timeout=1000).run()
            assert not ui.exception
            ui.chat_input[0].set_value("Sirf aaj ke liye manager ko CC mat karna.").run()
            assert not ui.exception
            instructions = api.get("/instructions").json()
            assert instructions and instructions[-1]["status"] == "pending", instructions
            next(b for b in ui.button if b.label == "Confirm instruction").click().run()
            assert api.get("/instructions").json()[-1]["status"] == "active"
            checks.append({"name": "real_frontend_extraction_confirmation_storage", "passed": True})
            print(checks[-1]["name"], flush=True)

            start = time.perf_counter()
            response = api.post("/chat", json={"text": "Draft an email to colleague@example.invalid. CC manager@example.invalid. Subject: Fictional sketch. Body: Please review the fictional sketch.", "language": "en"})
            response.raise_for_status()
            draft = response.json()
            assert draft.get("approval_id") and draft["tool_result"]["draft"]["cc"] == [], draft
            approved = api.post(f"/approvals/{draft['approval_id']}", json={"decision": "approve"}).json()
            assert approved["approval_status"] == "approved_not_sent" and not approved["result"]["sent"]
            checks.append({"name": "real_agent_guard_draft_approval", "passed": True,
                           "latency_ms": (time.perf_counter()-start)*1000, "output": draft})
            print(checks[-1]["name"], flush=True)

            sessions = factory(make_engine(url))
            # Clearly identified authored filler fixture, not simulated model responses or test labels.
            with session_scope(sessions) as session:
                for i in range(5):
                    for role, text in [("user", f"Fictional sketch note {i}: the invented project uses blue paper."),
                                       ("assistant", "The fictional note is recorded.")]:
                        session.add(Message(user_id="workflow", role=role, channel="web", text=text,
                                            language="en", timestamp=datetime.now(timezone.utc).isoformat(), tokens=0))
            compacted = api.post("/compact")
            compacted.raise_for_status()
            summary = compacted.json()
            assert summary.get("text") and summary["tokens"] <= summary["budget"], summary
            assert api.get("/instructions").json()[-1]["status"] == "active"
            checks.append({"name": "real_compaction_ledger_survives", "passed": True, "summary": summary})
            print(checks[-1]["name"], flush=True)

            response = api.post("/chat", json={"text": "Remind me in 1 minute to review the fictional sketch.", "language": "en"})
            response.raise_for_status()
            reminder = response.json()
            assert reminder.get("tool_result", {}).get("status") == "scheduled", reminder
            reminder_id = reminder["tool_result"]["reminder_id"]
            from types import SimpleNamespace
            scheduler = BackgroundScheduler()
            scheduler.start()
            sync(scheduler, sessions, SimpleNamespace(database_url=url))
            deadline = time.monotonic()+90
            while time.monotonic() < deadline:
                with sessions() as session:
                    row = session.get(Reminder, reminder_id)
                    if row.status == "delivered":
                        assert row.notification_status == "not_requested"
                        break
                time.sleep(.5)
            else:
                raise RuntimeError("Local scheduled reminder did not arrive")
            assert any(m["text"].startswith("Reminder: ") for m in api.get("/messages").json())
            checks.append({"name": "real_scheduled_local_reminder", "passed": True, "external_notifications": "not enabled"})
            ui.radio[0].set_value("My instructions").run()
            assert not ui.exception
            checks.append({"name": "real_frontend_ledger_page", "passed": True})
            with sessions() as session:
                report["model_calls"] = [{"purpose": x.purpose, "model": x.model, "latency_ms": x.latency_ms,
                    "input_tokens": x.input_tokens, "output_tokens": x.output_tokens, "ok": x.ok,
                    "configuration": x.configuration} for x in session.scalars(select(ModelCall))]
    except Exception as exc:
        errors.append({"type": type(exc).__name__, "message": str(exc)})
        print(type(exc).__name__, str(exc), flush=True)
    finally:
        if scheduler:
            scheduler.shutdown(wait=True)
        child.terminate()
        child.wait(timeout=20)
        log.close()
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        report["all_checks_passed"] = not errors and len(checks) == 5
        (ROOT / "results/workflow_check.json").write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n", encoding="utf-8", newline="\n")
    raise SystemExit(0 if report["all_checks_passed"] else 1)


if __name__ == "__main__":
    main()
