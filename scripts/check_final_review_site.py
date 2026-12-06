"""Verify the deployed review round with read-only requests and write personal links privately."""
import json
from datetime import datetime, timezone
from urllib.parse import urlencode, urlsplit

import httpx

from app.core.config import ROOT


def main():
    access = json.loads((ROOT / "private/cloud_review_access.json").read_text(encoding="utf-8"))
    batch = json.loads((ROOT / "data/final_closeout/review_batch.json").read_text(encoding="utf-8"))
    origin = access["url"].rstrip("/")
    if origin != "https://anchor-review-team23i.lastingheather512.chatgpt.site":
        raise SystemExit("Unexpected review origin; private tokens were not transmitted")
    members = {"zaeem": "23i-0684", "musa": "23i-0526"}
    verified, links = {}, []
    with httpx.Client(base_url=origin, timeout=30, follow_redirects=False) as client:
        client.get("/final").raise_for_status()
        anonymous = client.get("/api/final-review", params={"member": members["zaeem"]})
        if anonymous.status_code != 401:
            raise SystemExit(f"Review API anonymous check returned {anonymous.status_code}")
        for name, member in members.items():
            token = access["member_keys"][member]
            response = client.get("/api/final-review", params={"member": member},
                                  headers={"Authorization": f"Bearer {token}"})
            response.raise_for_status()
            state = response.json()
            expected = {card["id"]: card["source_sha256"] for card in batch["cards"] if member in card["members"]}
            actual = {card["id"]: card["source_sha256"] for card in state["cards"]}
            if state["round_id"] != batch["round_id"] or state["member_id"] != member or actual != expected:
                raise ValueError("Published assignment differs from the reviewed source batch")
            if any("source_item" in card or "variant_private" in card or
                   ("proposed_answers" in card and not card["initial"]) for card in state["cards"]):
                raise ValueError("A concealed answer was visible before its review phase")
            verified[name] = {"assigned": len(actual), "submitted": state["submitted"]}
            links += [name.title(), f"{origin}/final?p={name}#{urlencode({'k': token})}", ""]
    private_file = ROOT / "private/Final_Review_Links.txt"
    private_file.write_text("\n".join(links), encoding="utf-8")
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "origin": urlsplit(origin).netloc,
              "route": "/final", "round_id": batch["round_id"], "members": verified,
              "anonymous_status": anonymous.status_code, "method": "Read-only production GET, exact assignments and hashes",
              "submitted_by_this_check": False}
    (ROOT / "results/a4_closeout/review_site_check.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
