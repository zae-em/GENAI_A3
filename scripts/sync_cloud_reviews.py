"""Retrieve actual cloud responses and append validated, deduplicated human records.

Requires an explicitly approved hosted app and ignored private/cloud_review_access.json.
Never generates labels, assigns an anonymous reader, or treats concerns as acceptance.
"""
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from app.review.records import IO_LOCK, append_record, item_hash, read_records, source_hash
from app.review.team import entries, write_progress
from app.review.workflow import MEMBERS, SCOPES, TOOLS

ROOT = Path(__file__).resolve().parents[1]


def decode_event(event, round_id, lookup):
    if event.get("round_id") != round_id:
        raise ValueError("Different review round")
    member, identifier = event.get("member_id"), event.get("case_id")
    if member not in MEMBERS or identifier not in lookup or lookup[identifier][1] != member:
        raise ValueError("Unknown or wrongly assigned reviewer/example")
    item, _owner = lookup[identifier]
    if event.get("source_sha256") != item_hash(item):
        raise ValueError("Source changed; retain this response as historical, not current acceptance")
    stamp = datetime.fromisoformat(event["created_at"])
    if stamp.tzinfo is None:
        raise ValueError("Server timestamp has no time zone")
    payload = json.loads(event["payload_json"])
    if payload.get("confirmed_self") is not True or payload.get("checked_source") is not True:
        raise ValueError("Human identity/source affirmation missing")
    base = {"item_id": identifier, "item_sha256": event["source_sha256"], "reviewer": MEMBERS[member],
            "role": "student", "round_id": round_id, "component": item["component"], "language": item["language"],
            "split": item["split"], "checked_at": event["created_at"], "cloud_event_id": event["event_id"],
            "review_method": "student_team_cloud_options", "confirmed_self": True, "checked_source": True}
    base["review_context_mode"] = payload.get("review_context_mode", "full_source_or_legacy")
    if event.get("phase") == "answer":
        if item["component"] == "memory":
            answers = payload.get("probe_answers")
            if not isinstance(answers, dict) or set(answers) != {p["id"] for p in item["probes"]}:
                raise ValueError("Incomplete memory question answers")
            if any(answers[p["id"]] not in {o["id"] for o in p["options"]} for p in item["probes"]):
                raise ValueError("Invalid memory question option")
            labels = {"probe_answers": answers}
        elif item["component"] == "extraction":
            if not isinstance(payload.get("is_instruction"), bool) or payload.get("scope_type") not in SCOPES:
                raise ValueError("Invalid original instruction labels")
            labels = {key: payload[key] for key in ("is_instruction", "scope_type")}
        else:
            if payload.get("tool") not in TOOLS or not isinstance(payload.get("approval_needed"), bool):
                raise ValueError("Invalid original action labels")
            labels = {key: payload[key] for key in ("tool", "approval_needed")}
        return "blind_labels.jsonl", base | {"labels": labels, "source_sha256": source_hash(item)}
    if event.get("phase") != "review" or payload.get("decision") not in {"accept", "fix", "unsure"} or payload.get("checked") is not True:
        raise ValueError("Invalid review decision")
    accepted, checks = payload["decision"] == "accept", payload.get("language_checks", {})
    if accepted and item["language"] in {"ur", "ru"}:
        if not all(checks.get(key) is True for key in ("meaning_equivalent", "negation_correct", "time_limit_correct", "value_correct")) or checks.get("natural_wording") not in (1, 2, 3):
            raise ValueError("Incomplete actual language checks")
    return "reviews.jsonl", base | {"accepted": accepted, "decision": payload["decision"],
        "checked_units": item.get("review_units", [identifier]) if accepted else [], "language_checks": checks,
        "comment": "Checked the example and proposed key" if accepted else "Concern selected: " + str(payload.get("reason", "unsure"))}


def main():
    config_path = ROOT / "private/cloud_review_access.json"
    if not config_path.exists():
        raise SystemExit("Cloud publishing and access credentials have not been approved/configured yet")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    url = urlsplit(config["url"])
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise SystemExit("Use the exact hosted HTTPS origin, without a credential or query in the URL")
    response = httpx.get(config["url"].rstrip("/")+"/api/export", headers={"Authorization": "Bearer "+config["export_key"]}, timeout=40, follow_redirects=False)
    response.raise_for_status()
    downloaded = response.json()
    archive_dir = ROOT / "private/cloud_review_exports"
    archive_dir.mkdir(parents=True, exist_ok=True)
    when = datetime.now(timezone.utc)
    (archive_dir / (when.strftime("%Y%m%d-%H%M%S-%f")+".json")).write_text(json.dumps(downloaded, indent=2)+"\n", encoding="utf-8")
    batch, items, _groups = entries(ROOT)
    lookup = {item["id"]: (item, ref["member"]) for _path, item, ref in items}
    report = {"synced_at": when.isoformat(), "round_id": batch["round_id"], "downloaded_events": len(downloaded["events"]),
              "new_original_label_records": 0, "new_review_verdicts": 0, "already_imported": 0, "excluded_historical_or_invalid": [],
              "raw_cloud_history_preserved_privately": True, "human_records_generated_by_agent": False}
    with IO_LOCK:
        known = {row.get("cloud_event_id") for name in ("reviews.jsonl", "blind_labels.jsonl") for row in read_records(ROOT / "data" / name)}
        for event in downloaded["events"]:
            if event.get("event_id") in known:
                report["already_imported"] += 1
                continue
            try:
                filename, row = decode_event(event, batch["round_id"], lookup)
            except (ValueError, KeyError, TypeError) as exc:
                report["excluded_historical_or_invalid"].append({"event_id": event.get("event_id"), "reason": str(exc)})
                continue
            if filename == "blind_labels.jsonl":
                earlier = [r for r in read_records(ROOT / "data/blind_labels.jsonl")
                           if r.get("item_id") == row["item_id"] and r.get("reviewer") == row["reviewer"]]
                row["eligible_for_independent_agreement"] = not earlier
                row["independence_note"] = ("First recorded answer before the proposed key" if not earlier else
                                             "Revised source after a prior review; preserve answer but do not count it as a fresh blind rating")
            append_record(ROOT / "data" / filename, row)
            known.add(event["event_id"])
            report["new_original_label_records" if filename == "blind_labels.jsonl" else "new_review_verdicts"] += 1
        write_progress(ROOT)
    (ROOT / "results/cloud_review_sync.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
