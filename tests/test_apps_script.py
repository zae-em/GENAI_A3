import json
import shutil
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from app.core.config import Settings
from app.integrations.apps_script import AppsScriptWorkspace, configured_workspace, signature
from app.integrations.google_workspace import DeliveryUnknown, GoogleUnavailable

KEY = "f" * 64
REFERENCE = "anchor" + "0" * 32
MAIL = {"to": ["reader@example.test"], "cc": [], "subject": "فرضی", "body": "A fictional message"}
URL = "https://script.google.com/macros/s/fixture/exec"


def packet(action, payload, **overrides):
    body = json.dumps({"timestamp": int(time.time()), "reference": REFERENCE, "action": action,
                       "user": "demo", "payload": payload, **overrides}, ensure_ascii=False)
    return {"body": body, "mac": signature(KEY, "request", body)}


def execute_script(requests, **options):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js runs the isolated Google Apps Script fixtures")
    runner = Path(__file__).parent / "fixtures/apps_script_runner.cjs"
    process = subprocess.run([node, str(runner)], input=json.dumps({"key": KEY, "requests": requests, **options}),
                             text=True, capture_output=True, check=True, encoding="utf-8", timeout=20)
    return json.loads(process.stdout)


def result_statuses(result):
    return [json.loads(response["body"])["result"]["status"] for response in result["responses"]]


def test_script_claims_once_and_rejects_changed_action_or_content():
    original = packet("send_email", MAIL)
    result = execute_script([original, original, packet("send_email", {**MAIL, "to": ["other@example.test"]})])
    assert result_statuses(result) == ["accepted_by_mailapp", "accepted_by_mailapp", "unknown"]
    assert result["calls"] == [{"to": MAIL["to"][0], "subject": MAIL["subject"], "body": MAIL["body"]}]
    crashed = execute_script([original, original], interrupt=True)
    assert result_statuses(crashed) == ["unknown", "unknown"] and len(crashed["calls"]) == 1


def test_script_ignores_unsigned_expired_wrong_owner_and_unsafe_requests():
    original = packet("send_email", MAIL)
    signed_invalid = [packet("send_email", MAIL, timestamp=0), packet("send_email", MAIL, user="other"),
                      packet("send_email", {**MAIL, "bcc": ["other@example.test"]}),
                      packet("send_email", {**MAIL, "to": ["one@example.test,two@example.test"]})]
    result = execute_script([{**original, "mac": "incorrect"}, *signed_invalid])
    assert result["calls"] == []
    assert result["responses"][0] == {"error": "invalid request"}
    assert all(json.loads(row["body"])["result"]["status"] == "rejected" for row in result["responses"][1:])
    assert result_statuses(execute_script([packet("check", {})], denyPermission=True)) == ["rejected"]


@pytest.fixture
def config(tmp_path):
    path = tmp_path / "bridge.json"
    path.write_text(json.dumps({"url": URL, "key": KEY, "user_id": "demo", "verified_at": "fixture-check"}))
    return Settings(google_transport="apps_script", google_bridge_path=str(path), external_actions_enabled=True)


def test_python_and_script_interoperate_via_google_content_redirect(config):
    calls, requests = [], []
    def handler(request):
        requests.append((request.method, request.url.host))
        if request.method == "POST":
            outcome = execute_script([json.loads(request.content)])
            calls.extend(outcome["calls"])
            handler.receipt = outcome["responses"][0]
            return httpx.Response(302, headers={"location": "https://script.googleusercontent.com/macros/echo"})
        assert request.content == b""
        return httpx.Response(200, json=handler.receipt)

    provider = configured_workspace(config, transport=httpx.MockTransport(handler))
    assert isinstance(provider, AppsScriptWorkspace)
    provider.check_connection()
    assert not calls
    assert provider.send_email("demo", MAIL, REFERENCE)["recipient_delivery_confirmed"] is False
    start = datetime.now(timezone.utc) + timedelta(days=1)
    event = dict(summary="Fictional event", description="", start_at=start.isoformat(),
                 end_at=(start + timedelta(hours=1)).isoformat())
    assert provider.create_event("demo", event, REFERENCE)["event_id"] == "fictional-event"
    assert calls[-1]["options"] == {"description": "", "sendInvites": False}
    assert requests == [("POST", "script.google.com"), ("GET", "script.googleusercontent.com")] * 3


def test_local_guards_and_uncertain_provider_response(config):
    visits = []
    def redirect(request):
        visits.append(request.url.host)
        return httpx.Response(307, headers={"location": "https://example.test/other"})
    provider = configured_workspace(config, transport=httpx.MockTransport(redirect))
    for user, shared in [("other", False), ("demo", True)]:
        config.shared_demo = shared
        with pytest.raises(GoogleUnavailable):
            provider.send_email(user, MAIL, REFERENCE)
    assert not visits
    config.shared_demo = False
    with pytest.raises(DeliveryUnknown):
        provider.send_email("demo", MAIL, REFERENCE)
    assert visits == ["script.google.com"]
    # An old valid response for another request still cannot prove this delivery.
    receipt = json.dumps({"request_mac": "another request", "result": {"status": "accepted_by_mailapp"}})
    forged = httpx.MockTransport(lambda request: httpx.Response(200,
        json={"body": receipt, "mac": signature(KEY, "response", receipt)}))
    with pytest.raises(DeliveryUnknown, match="different request"):
        configured_workspace(config, transport=forged).send_email("demo", MAIL, REFERENCE)
