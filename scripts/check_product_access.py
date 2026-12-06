"""Check the shared fictional product through its current tunnel, without creating data."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    path = ROOT / "results/a4/public_demo.json"
    info = json.loads(path.read_text(encoding="utf-8"))
    url = info["url"]
    host = urlsplit(url).hostname or ""
    if not host.endswith(".trycloudflare.com") or url != "https://"+host:
        raise SystemExit("Unexpected tunnel origin")
    connector = (ROOT / "runtime/cloudflared-public.log").read_text(encoding="utf-8", errors="replace")
    if url not in connector or not info.get("private_code_required"):
        raise SystemExit("Tunnel does not match the local protected demo")
    access = json.loads((ROOT / "private/a4_demo_access.json").read_text(encoding="utf-8"))
    with sync_playwright() as pw:
        chrome = Path(os.environ.get("ProgramFiles", "")) / "Google/Chrome/Application/chrome.exe"
        browser = pw.chromium.launch(executable_path=str(chrome) if chrome.is_file() else None)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        response = page.goto(url, timeout=90000)
        if not response or response.status != 200 or urlsplit(page.url).hostname != host:
            raise ValueError("Public product did not load at the issued hostname")
        page.get_by_label("Demo access code").fill(access["code"], timeout=90000)
        page.get_by_role("button", name="Open demo").click()
        tasks = page.get_by_text("Tasks", exact=True).first
        tasks.wait_for(timeout=90000)
        tasks.click()
        page.get_by_text("Inspect the fictional lantern sketch", exact=False).first.wait_for(timeout=60000)
        if page.get_by_text("Evaluation", exact=True).count():
            raise ValueError("Administrator navigation is visible")
        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_text("Inspect the fictional lantern sketch", exact=False).first.wait_for(timeout=60000)
        browser.close()
    info.update(http_status=200, connection_error=None, browser_authentication_verified=True,
                browser_verified_at=datetime.now(timezone.utc).isoformat(), saved_task_visible=True,
                admin_page_absent=True, mobile_viewport_checked={"width": 390, "height": 844})
    path.write_text(json.dumps(info, indent=2)+"\n", encoding="utf-8")
    print("Verified private-code login and the saved fictional task at "+url)


if __name__ == "__main__":
    main()
