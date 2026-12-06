"""Exercise a fictional nine-part card in an isolated browser; intercept every review API call."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://anchor-review-team23i.lastingheather512.chatgpt.site"


def main():
    probes = [{"id": f"fixture-{i}", "question": f"Fictional software question {i}",
               "timestamp": "2026-01-01T12:00:00+05:00", "facts": [],
               "options": [{"id": "yes", "text": "Yes"}, {"id": "no", "text": "No"}]} for i in range(9)]
    card = {"id": "software-fixture-only", "kind": "memory", "members": ["23i-0684"], "language": "en",
            "source_sha256": "f"*64, "title": "Fictional nine-part regression fixture", "probes": probes,
            "initial": None, "saved": None, "saved_at": None, "status": "waiting", "history": [], "rules": []}
    state = {"member_id": "23i-0684", "person": {"name": "Software fixture", "short_name": "Fixture"},
             "cards": [card], "total": 1, "submitted": 0, "scope": "Isolated fixture", "later_stage": "No human record"}
    captured = []
    with sync_playwright() as playwright:
        chrome = Path(os.environ.get("ProgramFiles", "")) / "Google/Chrome/Application/chrome.exe"
        browser = playwright.chromium.launch(executable_path=str(chrome))
        page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)

        def intercept(route):
            if route.request.method == "POST":
                body = route.request.post_data_json
                captured.append(body)
                assert body["case_id"] == card["id"] and len(body["data"]["answers"]) == len(probes)
                card.update(initial=body["data"], status="answer_saved", proposed_answers={p["id"]: "no" for p in probes})
            route.fulfill(status=200, json=state)

        page.route("**/api/final-review**", intercept)
        # A non-credential fixture key is handled by the intercepted API only.
        page.goto(ORIGIN+"/final?p=zaeem#k=software-fixture-not-a-real-key", timeout=90000)
        page.get_by_label("Choose a card").wait_for(timeout=60000)
        for index in range(len(probes)):
            page.locator(".final-question select").select_option("no")
            if index < len(probes)-1:
                page.get_by_role("button", name="Next question", exact=True).click()
        submit = page.get_by_role("button", name="Save my answers and check the proposed key", exact=True)
        assert submit.is_enabled()
        submit.click()
        page.get_by_role("alert").filter(has_text="personally read").wait_for()
        assert not captured
        page.locator("#final-language-choice select").select_option("yes")
        submit.click()
        page.get_by_text("Your original answers are saved.", exact=False).wait_for()
        assert len(captured) == 1 and set(captured[0]["data"]["answers"].values()) == {"no"}
        assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
        browser.close()
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "origin": ORIGIN,
              "fixture_questions": len(probes), "missing_reader_choice_explained": True,
              "original_selections_preserved": True, "valid_fixture_save_confirmed": True,
              "production_review_writes": 0, "method": "Every review GET/POST intercepted with fictional software fixtures"}
    (ROOT / "results/a4_closeout/review_submit_regression.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
