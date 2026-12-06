"""Import the two students' actual final-round reviews from the authorized Sites export."""
import argparse
import json
import os
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID

import httpx

from app.core.config import ROOT
from app.review.records import item_hash, read_records
from eval.metrics import agreement
from scripts.export_cloud_review_batch import memory_review_probes
from scripts.prepare_final_closeout_review import MEMBERS

ROUND = "a4-final-closeout-02"
ORIGIN = "https://anchor-review-team23i.lastingheather512.chatgpt.site"
CRITERIA = ("correctness", "groundedness", "clarity")
PHASES = {"memory": {"memory_initial", "memory_verdict"}, "output": {"output_rating"}, "protocol": {"protocol"}}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_batch(root):
    """Check what the reviewers saw against the original inputs and captured outputs."""
    folder = root / "data/final_closeout"
    batch = read_json(folder / "review_batch.json")
    require(batch["round_id"] == ROUND and batch["members"] == MEMBERS, "Unexpected round or reviewers")
    require(batch == read_json(root / "review_cloud/app/data/final-review-batch.json"),
            "Review source and shared server batch differ")
    cards = {c["id"]: c for c in batch["cards"]}
    require(len(cards) == len(batch["cards"]), "Duplicate card ID")
    originals = {x["id"]: x for x in read_records(root / "data/dev/memory.jsonl")}
    english = {x["scenario_id"]: x for x in originals.values() if x["language"] == "en"}
    active = "available_eval_v2" if (root / "data/available_eval_v2/freeze.json").exists() else "available_eval"
    accepted_ids = {x["id"] for x in read_records(root / f"data/{active}/dev/memory.jsonl")}
    requests = {x["id"]: x for x in read_records(root / "data/available_eval/test/agent.jsonl")}
    observations = {(x["id"], x["variant"]): x for x in read_records(root / "results/a4/reviewed_rows.jsonl")
                    if x["component"] == "agent"}
    protocol = read_json(folder / "protocol_proposed.json")
    seen_outputs = set()
    require(sum(c["kind"] == "protocol" for c in cards.values()) == 1, "Expected one protocol card")
    for card in cards.values():
        owners = card["members"]
        if card["kind"] == "memory":
            item = originals.get(card["id"])
            require(len(owners) == 1 and owners[0] in MEMBERS, "Wrong memory assignment")
            require(item and item["split"] == "dev" and item["id"] not in accepted_ids, "Unexpected memory item")
            require(card["source_item"] == item and card["source_sha256"] == item_hash(item)
                    and card["language"] == item["language"] and card["history"] == item["history"]
                    and card["rules"] == item["gold_items"], "Memory source changed")
            require(card["probes"] == memory_review_probes(item, english[item["scenario_id"]])
                    and card["proposed_answers"] == {p["id"]: p["answer"] for p in item["probes"]},
                    "Displayed memory probes, comparison or key changed")
            continue
        require(len(owners) == len(MEMBERS) and set(owners) == set(MEMBERS), "Both reviewers must share this card")
        if card["kind"] == "protocol":
            require(card["protocol"] == protocol and card["source_sha256"] == item_hash(protocol),
                    "Protocol source changed")
            continue
        require(card["kind"] == "output", "Unknown card kind")
        key = (card["observation_id"], card["variant_private"])
        require(key not in seen_outputs, "Repeated output observation")
        seen_outputs.add(key)
        item, observation = requests[key[0]], observations[key]
        require(card["source_sha256"] == item_hash({"source_item": item, "observation": observation})
                and card["source"] == item["request"] and card["ledger"] == item.get("ledger", [])
                and card["language"] == item["language"] and not observation.get("error")
                and observation["predicted"]["tool"] == "draft_email"
                and card["output"] == observation["predicted"]["arguments"], "Actual output or source changed")
    return batch


def decode(card, phase, data, initial):
    require(isinstance(data, dict) and data.get("own_work") is True, "Missing personal affirmation")
    if phase == "protocol":
        require(set(data) == {"own_work", "plan"} and data["plan"] in ("original_plan", "unsure"),
                "Invalid plan response")
    elif phase == "output_rating":
        require(set(data) == {*CRITERIA, "own_work"} and
                all(type(data[k]) is int and data[k] in (0, 1, 2) for k in CRITERIA), "Invalid output rating")
    elif phase == "memory_initial":
        answers = data.get("answers")
        require(set(data) == {"own_work", "answers", "can_read_language"}
                and type(data["can_read_language"]) is bool and isinstance(answers, dict)
                and set(answers) == {p["id"] for p in card["probes"]}
                and all(answers[p["id"]] in {o["id"] for o in p["options"]} for p in card["probes"]),
                "Incomplete original memory answers")
    else:
        require(initial is not None, "Memory verdict precedes the student's own answers")
        require(set(data) <= {"own_work", "decision", "language_match", "wording", "reason"},
                "Unexpected memory verdict field")
        if data.get("decision") == "accept":
            require(initial["data"]["can_read_language"] and data.get("language_match") == "all_match"
                    and type(data.get("wording")) is int and data["wording"] in (2, 3),
                    "Acceptance lacks required language and wording checks")
        else:
            require(data.get("decision") == "flag" and data.get("reason") in
                    ("answer", "time", "language", "rule", "unsure"), "Invalid memory concern")


def validate_events(batch, exported):
    cards = {c["id"]: c for c in batch["cards"]}
    events, fingerprints = {}, {}
    require(isinstance(exported.get("events"), list), "Incomplete review export")
    require(datetime.fromisoformat(exported["generated_at"]).tzinfo is not None, "Missing export timestamp offset")
    for row in exported["events"]:  # The authorized endpoint returns database insertion order.
        if row["round_id"] != ROUND:
            continue
        member, case, phase = row["member_id"], row["case_id"], row["phase"]
        card = cards.get(case)
        require(card and member in MEMBERS and member in card["members"] and phase in PHASES[card["kind"]],
                "Wrong reviewer, assignment or phase")
        require(card["source_sha256"] == row["source_sha256"], "Review source hash changed")
        identifier = row["event_id"]
        require(str(UUID(identifier)) == identifier.lower() and identifier not in fingerprints
                and (member, case, phase) not in events, "Duplicate or invalid review event")
        when = datetime.fromisoformat(row["created_at"])
        require(when.tzinfo is not None, "Event time must include an offset")
        data = json.loads(row["payload_json"])
        initial = events.get((member, case, "memory_initial"))
        decode(card, phase, data, initial)
        if phase == "memory_verdict":
            require(when >= datetime.fromisoformat(initial["checked_at"]), "Verdict timestamp precedes original answer")
        events[member, case, phase] = {"cloud_event_id": identifier, "checked_at": row["created_at"], "data": data}
        fingerprints[identifier] = item_hash(row)
    return events, fingerprints


def rating_statistics(rows):
    """Exact agreement and unweighted Cohen's kappa on the same outputs and same criterion."""
    return {k: agreement(*[[row["ratings"][member]["data"][k] for row in rows] for member in MEMBERS])
            for k in CRITERIA}


def analyze(batch, exported):
    events, fingerprints = validate_events(batch, exported)
    accepted, evidence, paired, decisions = [], {}, [], {}
    pending_ratings = Counter()
    flags = []
    for card in batch["cards"]:
        case, digest = card["id"], card["source_sha256"]
        responses = {m: events[m, case, "output_rating"] for m in MEMBERS if (m, case, "output_rating") in events}
        if card["kind"] == "output":
            for member in card["members"]:
                if member not in responses:
                    pending_ratings[member] += 1
            if len(responses) == len(MEMBERS):
                paired.append({"case_id": case, "source_sha256": digest, "language": card["language"],
                               "observation_id": card["observation_id"], "variant": card["variant_private"],
                               "ratings": responses})
        elif card["kind"] == "protocol":
            decisions = {m: events[m, case, "protocol"] for m in MEMBERS if (m, case, "protocol") in events}
        else:
            member, = card["members"]
            verdict = events.get((member, case, "memory_verdict"))
            if not verdict:
                continue
            if verdict["data"]["decision"] == "flag":
                flags.append({"case_id": case, "item_sha256": digest, "member_id": member, "verdict": verdict})
                continue
            accepted.append(card["source_item"])
            evidence[case] = {"accepted": True, "item_sha256": digest, "member_id": member,
                              "cloud_event_id": verdict["cloud_event_id"], "verdict": verdict,
                              "initial": events[member, case, "memory_initial"]}
    ratings_complete = not pending_ratings and bool(paired)
    expected = Counter((c["kind"], member) for c in batch["cards"] for member in c["members"])
    received = Counter(({"memory_verdict": "memory", "output_rating": "output", "protocol": "protocol"}[phase], member)
                       for member, case, phase in events if phase != "memory_initial")
    report = {"round_id": ROUND, "batch_sha256": item_hash(batch), "origin": ORIGIN,
              "exported_at": exported["generated_at"], "event_fingerprints": fingerprints,
              "event_counts": dict(Counter(phase for member, case, phase in events)), "memory_flags": flags,
              "accepted_dev_items": len(accepted), "protocol_decisions_received": len(decisions),
              "protocol_source_sha256": next(c["source_sha256"] for c in batch["cards"] if c["kind"] == "protocol"),
              "both_confirm_original_plan": len(decisions) == len(MEMBERS) and
              all(d["data"]["plan"] == "original_plan" for d in decisions.values()),
              "protocol_decisions": decisions if len(decisions) == len(MEMBERS) else {},
              "paired_output_count": len(paired), "pending_ratings_by_member": dict(pending_ratings),
              "all_output_ratings_received": ratings_complete,
              "all_assigned_cards_submitted": expected == received,
              "paired_outputs": paired if ratings_complete else [],
              "agreement_by_criterion": rating_statistics(paired) if ratings_complete else None,
              "groundedness_rating_counts": {m: dict(Counter(r["ratings"][m]["data"]["groundedness"] for r in paired))
                                            for m in MEMBERS} if ratings_complete else None,
              "interpretation": "Individual ratings and agreement appear after both reviewers finish the full sample. "
                                "An undefined kappa is null. The reviewers are members of the student team."}
    return accepted, {"round_id": ROUND, "items": evidence}, report


def replace_text(path, content):
    with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=path.parent, delete=False) as stream:
        name = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            name.unlink(missing_ok=True)
            raise
    try:
        name.replace(path)
    finally:
        name.unlink(missing_ok=True)


def persist(root, batch, exported):
    accepted, evidence, report = analyze(batch, exported)
    directory = root / "data/final_closeout"
    report_path = root / "results/a4_closeout/final_review_sync.json"
    # Serialize local updates; a delayed older export must never retract a saved response.
    with sqlite3.connect(root / "private/final_review_sync_lock.db", isolation_level=None) as lock:
        lock.execute("BEGIN IMMEDIATE")
        if report_path.exists():
            previous = read_json(report_path)
            require(previous["batch_sha256"] == report["batch_sha256"] and
                    previous["event_fingerprints"].items() <= report["event_fingerprints"].items(),
                    "Previously synced event missing or changed, or batch changed")
            completed_export = report_path.with_name("final_review_events.json")
            if (previous.get("all_assigned_cards_submitted") and completed_export.exists()
                    and previous["event_fingerprints"] == report["event_fingerprints"]):
                # A later export clock must not rewrite an already completed evidence version.
                accepted, evidence, report = analyze(batch, read_json(completed_export))
                require(json.loads(json.dumps(report)) == previous, "Completed review evidence changed")
        # Record the full set first. A retry following an interrupted derived-file write can
        # repair it from the identical or newer export, but cannot publish an older subset.
        replace_text(report_path, json.dumps(report, indent=2, ensure_ascii=False) + "\n")
        if accepted:
            replace_text(directory / "accepted_dev_evidence.json", json.dumps(evidence, indent=2) + "\n")
            replace_text(directory / "accepted_dev.jsonl",
                         "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in accepted))
        if report["all_assigned_cards_submitted"]:
            # Only the final two students' records, after everyone has finished. Export secrets,
            # unrelated rounds and raw incomplete ratings stay in the private archive.
            rows = [r for r in exported["events"] if r["round_id"] == ROUND]
            final_export = {"generated_at": report["exported_at"], "events": rows}
            replace_text(report_path.with_name("final_review_events.json"),
                         json.dumps(final_export, ensure_ascii=False, indent=2) + "\n")
    return report


def main():
    from eval.run_reviewed import verify_freeze

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reproduce", action="store_true",
                        help="Verify completed shared ratings and acceptance records offline")
    args = parser.parse_args()
    verify_freeze()
    batch = check_batch(ROOT)
    if args.reproduce:
        directory = ROOT / "results/a4_closeout"
        path = directory / "final_review_events.json"
        if not path.exists():
            raise SystemExit("Complete independent responses are required before publishing a reproducible event export.")
        accepted, evidence, report = analyze(batch, read_json(path))
        require(json.loads(json.dumps(report)) == read_json(directory / "final_review_sync.json"),
                "Derived report differs from the shared final events")
        data_dir = ROOT / "data/final_closeout"
        require(accepted == read_records(data_dir / "accepted_dev.jsonl"), "Accepted memory items differ")
        if accepted:
            require(evidence == read_json(data_dir / "accepted_dev_evidence.json"), "Acceptance records differ")
        print(json.dumps(report["agreement_by_criterion"], indent=2))
        return
    config = read_json(ROOT / "private/cloud_review_access.json")
    require(config["url"].rstrip("/") == ORIGIN, "Review export origin differs from the approved site")
    response = httpx.get(ORIGIN + "/api/export", headers={"Authorization": "Bearer " + config["export_key"]},
                         timeout=40, follow_redirects=False)
    response.raise_for_status()
    archive = ROOT / "private/cloud_review_exports"
    archive.mkdir(exist_ok=True)
    name = datetime.now(timezone.utc).strftime("final-%Y%m%dT%H%M%S%fZ.json")
    with (archive / name).open("xb") as stream:
        stream.write(response.content)
    report = persist(ROOT, batch, response.json())
    print(json.dumps({key: report[key] for key in ("exported_at", "event_counts", "accepted_dev_items",
          "protocol_decisions_received", "paired_output_count", "all_output_ratings_received")}, indent=2))


if __name__ == "__main__":
    main()
