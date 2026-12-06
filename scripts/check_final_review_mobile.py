"""Read the real final workspace in an isolated phone-sized browser without submitting."""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--local-port", type=int, default=8787)
    args = parser.parse_args()
    access = json.loads((ROOT / "private/cloud_review_access.json").read_text(encoding="utf-8"))
    origin = f"http://127.0.0.1:{args.local_port}" if args.local else "https://anchor-review-team23i.lastingheather512.chatgpt.site"
    member = "23i-0684"
    key = access["member_keys"][member]
    blocked = []
    with sync_playwright() as playwright:
        chrome = Path(os.environ.get("ProgramFiles", "")) / "Google/Chrome/Application/chrome.exe"
        browser = playwright.chromium.launch(executable_path=str(chrome) if chrome.is_file() else None)
        page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        def read_only(route):
            if route.request.method not in {"GET", "HEAD", "OPTIONS"}:
                blocked.append(route.request.method)
                route.abort()
            else:
                route.continue_()
        page.route("**/api/**", read_only)
        # Keys stay in browser memory; the URL and test output do not contain a bearer.
        page.goto(origin + "/final", timeout=90000)
        page.evaluate("([member,key])=>sessionStorage.setItem('anchor-final-key:'+member,key)", [member, key])
        page.goto(origin + "/final?member=" + member)
        queue = page.get_by_label("Choose a card")
        queue.wait_for(timeout=60000)
        titles = queue.locator("option").all_text_contents()
        visited = {}
        for kind, text in (("memory", "development story"), ("output", "draft"), ("protocol", "research plan")):
            index = next(i for i, title in enumerate(titles) if text in title.lower())
            queue.select_option(str(index))
            card = page.locator("article")
            card.wait_for()
            if card.locator('input[type="text"],textarea,input[type="checkbox"]').count():
                raise ValueError("Unexpected typing field or checkbox")
            overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            if overflow:
                raise ValueError("The phone workspace overflows horizontally")
            visited[kind] = {"title": card.locator("h2").inner_text(), "horizontal_overflow": overflow}
        page.reload()
        queue.wait_for(timeout=60000)
        browser.close()
    if blocked:
        raise ValueError("Read-only navigation attempted a review write")
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "origin": origin,
              "viewport": [390, 844], "cards_seen": visited, "reload_restored_access": True,
              "review_writes": 0}
    suffix = "local" if args.local else "hosted"
    (ROOT / f"results/a4_closeout/review_phone_{suffix}.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
