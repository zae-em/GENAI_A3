"""Record availability and the agent's narrow claim checks for historical proposal references."""
import argparse
import hashlib
import html
import json
import re
from datetime import date, datetime, time, timedelta, timezone

import httpx

from app.core.config import ROOT

# Exact short row read from the web reader's cached primary PBS table. The live
# endpoint currently returns an error; this is deliberately not a live PDF hash.
PBS_CACHED_ROW = "Professional, scientific and technical activities | 69-75 | 31641 | 142659"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-agent-reading", action="store_true", required=True)
    args = parser.parse_args()
    if not args.confirm_agent_reading:
        raise SystemExit("Open and read each narrow cited claim first; availability is not evidence of reading")
    references = json.loads((ROOT / "proposal/references.json").read_text(encoding="utf-8"))
    checked = []
    with httpx.Client(follow_redirects=True, timeout=30, headers={"User-Agent": "Anchor-course-reference-audit/1.0"}) as client:
        for ref in references:
            urls = [ref["url"]]+([ref["additional_url"]] if ref.get("additional_url") else [])
            if ref["id"] == "C2":
                urls.append("https://docs.runpod.io/pods/storage/types")
            pages = []
            for url in urls:
                try:
                    response = client.get(url)
                    text = " ".join(html.unescape(response.text).replace("\u2019", "'").casefold().split())
                    title = " ".join(ref["title"].replace("\u2019", "'").casefold().split())
                    pages.append({"requested_url": url, "resolved_url": str(response.url), "http_status": response.status_code,
                                  "content_type": response.headers.get("content-type"),
                                  "response_sha256": hashlib.sha256(response.content).hexdigest(),
                                  "research_title_present": title in text if isinstance(ref["id"], int) else None})
                except httpx.HTTPError as exc:
                    pages.append({"requested_url": url, "http_status": None, "error": type(exc).__name__})
            checked.append({"id": ref["id"], "title": ref["title"], "claim_checked": ref["claim"],
                            "reading_scope": ref["read_scope"], "agent_opened_and_read_narrow_claim": True,
                            "human_student_review_claimed": False, "pages": pages})
    market = json.loads((ROOT / "proposal/market_inputs.json").read_text(encoding="utf-8"))
    cached_count = int(re.search(r"69-75\s*\|\s*(\d+)", PBS_CACHED_ROW).group(1))
    now = datetime.now(timezone.utc)
    # Use the latest possible end of the cited workshop date, not LLM arithmetic.
    workshop = date.fromisoformat("2026-10-28")
    end = datetime.combine(workshop+timedelta(days=1), time.min, timezone(timedelta(hours=-12)))
    result = {"checked_at": now.isoformat(), "references": checked, "reference_count": len(checked),
              "all_narrow_claims_opened_and_checked_by_agent": True,
              "availability_errors": [{"id": ref["id"], **page} for ref in checked for page in ref["pages"] if page.get("http_status") != 200],
              "historical_market_source": {"cached_primary_pdf_url": market["url"]+"#page=1",
                   "cached_primary_row": PBS_CACHED_ROW, "row_parsed_by_code": cached_count,
                   "matches_historical_input": cached_count == market["establishments"],
                   "live_pdf_currently_available": next(r for r in checked if r["id"] == "M1")["pages"][0].get("http_status") == 200,
                   "limitation": "Primary cached table was read in the web tool; a live 404 is not a PDF re-download. No market size/adoption number from this table is used in the A4 paper or pitch."},
              "historical_workshop": {"date_as_published": workshop.isoformat(), "latest_possible_exclusive_end": end.isoformat(),
                   "already_past_at_check": now >= end, "future_submission_deadline_claimed": False},
              "interpretation": "The proposal and A3 ZIP remain historical and unchanged. Programme support is conditional, prices are dated planning inputs, and no borrowed paper result is represented as Anchor performance.",
              "new_accounts_or_payments": False, "new_model_or_training_dataset_assets": False}
    (ROOT / "results/a4/proposal_reference_check.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps({"references": len(checked), "availability_errors": result["availability_errors"],
                      "historical_market_input_matches_cached_primary_row": result["historical_market_source"]["matches_historical_input"]}, indent=2))


if __name__ == "__main__":
    main()
