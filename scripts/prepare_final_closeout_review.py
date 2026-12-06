"""Prepare required final review cards; never manufacture acceptance or ratings."""
import hashlib
import json
from collections import Counter

from app.core.config import ROOT
from app.review.records import item_hash
from scripts.export_cloud_review_batch import memory_review_probes

MEMBERS = {"23i-0684": {"name": "Muhammad Zaeem", "short_name": "Zaeem"},
           "23i-0526": {"name": "Muhammad Musa Khan", "short_name": "Musa"}}


def read_rows(name):
    return [json.loads(line) for line in (ROOT / name).read_text(encoding="utf-8").splitlines() if line]


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def main():
    auth = json.loads((ROOT / "docs/authorizations.json").read_text(encoding="utf-8"))
    if not auth.get("final_review_reopened", {}).get("approved"):
        raise SystemExit("The required final human review has not been reopened")
    directory = ROOT / "data/final_closeout"
    directory.mkdir(parents=True, exist_ok=True)
    prior_path = directory / "review_batch.json"
    prior = json.loads(prior_path.read_text(encoding="utf-8")) if prior_path.exists() else {}
    owners = {card["id"]: card["members"][0] for card in prior.get("cards", []) if card["kind"] == "memory"}
    protocol = {"status": "proposed_not_approved", "research_question": "Scope-aware instruction handling after compaction across matched English, Urdu and Roman Urdu",
                "study_plan": {"scenarios": 20, "languages": ["en", "ur", "ru"], "probes_per_language_version": 9,
                    "conditions": ["full_history", "summary_only", "summary_plus_ledger"], "summary_seeds": [1, 2, 3],
                    "scenario_splits": 3, "summary_temperature": 0.7, "other_temperature": 0,
                    "memory_budget_tokens": 1024, "keep_last_turns": 4,
                    "scope_authority": "Owner explicitly reaffirmed the original scope and instructed not to involve the supervisor. No reduced-scope decision is inferred."},
                "development_gate": {"scenarios_per_language": 5, "models": ["anchor-qwen", "anchor-alif"], "accuracy_per_language": .85},
                "smallest_worthwhile_difference": .1, "difference_choice": "Previously chosen by the student group before pilot results",
                "claims": "Pilot estimates only; no powered language-difference or population claim",
                "data_rules": "Fictional authored examples, actual student language checks, new held-out scenarios, freeze before runs, no test prompt tuning",
                "human_rating_rules": "Both named reviewers independently rate the same actual outputs; no copied ratings or automatic acceptance"}
    proposal_path = directory / "protocol_proposed.json"
    if proposal_path.exists() and json.loads(proposal_path.read_text(encoding="utf-8")) != protocol:
        raise SystemExit("Protocol proposal changed; preserve old review versions before revising")
    proposal_path.write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    cards = [{"id": "final-protocol-choice", "kind": "protocol", "members": list(MEMBERS),
              "language": "en", "title": "Choose the research plan before its results", "protocol": protocol,
              "source_sha256": digest(protocol)}]
    active_data = "available_eval_v2" if auth.get("include_abdullah_actual_reviews", {}).get("approved") else "available_eval"
    existing = {item["id"] for item in read_rows(f"data/{active_data}/dev/memory.jsonl")}
    originals = read_rows("data/dev/memory.jsonl")
    english = {item["scenario_id"]: item for item in originals if item["language"] == "en"}
    missing = sorted((item for item in originals if item["id"] not in existing), key=lambda x: digest(x))
    for i, item in enumerate(missing):
        owner = owners.get(item["id"], list(MEMBERS)[i % len(MEMBERS)])
        cards.append({"id": item["id"], "kind": "memory", "members": [owner], "language": item["language"],
                      "title": "Check a development story and its answers", "source_sha256": item_hash(item),
                      "source_item": item, "history": item["history"], "rules": item["gold_items"],
                      "probes": memory_review_probes(item, english[item["scenario_id"]]),
                      "proposed_answers": {p["id"]: p["answer"] for p in item["probes"]}})
    source = {item["id"]: item for item in read_rows("data/available_eval/test/agent.jsonl")}
    observations = read_rows("results/a4/reviewed_rows.jsonl")
    for language in ("en", "ur", "ru"):
        candidates = [row for row in observations if row["component"] == "agent" and row["language"] == language
                      and not row.get("error") and row.get("predicted", {}).get("tool") == "draft_email"
                      and row.get("predicted", {}).get("arguments", {}).get("body")]
        # Selection is fixed by a hash, not by observed correctness or preferred results.
        selected = sorted(candidates, key=lambda row: digest([row["id"], row["variant"]]))[:2]
        for index, row in enumerate(selected):
            item = source[row["id"]]
            evidence = {"observation": row, "source_item": item}
            cards.append({"id": f"final-output-{language}-{index}", "kind": "output", "members": list(MEMBERS),
                          "language": language, "title": "Rate this actual AI draft independently",
                          "source_sha256": digest(evidence), "source": item["request"], "ledger": item.get("ledger", []),
                          "output": row["predicted"]["arguments"], "rating_unit": "Generated email subject/body and requested fields",
                          "observation_id": row["id"], "variant_private": row["variant"],
                          "outcome_labels_hidden": True})
    export = {"round_id": "a4-final-closeout-02", "members": MEMBERS, "cards": cards,
              "scope": "Necessary final human review only. Existing completed reviews and old frozen results are unchanged.",
              "later_stage": "Held-out memory stories can be prepared only after the development gate and agreed protocol decision. Same links retain the real progress."}
    if prior and prior != export:
        archive = directory / ("review_batch_previous_" + digest(prior)[:12] + ".json")
        if not archive.exists():
            archive.write_text(json.dumps(prior, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    progress = ROOT / "results/a4_closeout/final_review_sync.json"
    if progress.exists():
        snapshot = json.loads(progress.read_text(encoding="utf-8"))
        if snapshot["batch_sha256"] != digest(export):
            archived = [json.loads(path.read_text(encoding="utf-8")) for path in directory.glob("review_batch_previous_*.json")]
            if snapshot["event_fingerprints"] or not any(digest(value) == snapshot["batch_sha256"] for value in archived):
                raise ValueError("A changed batch has recorded responses or lacks its prior source archive")
            progress.rename(progress.with_name("review_sync_previous_" + digest(snapshot) + ".json"))
    for name in ("data/final_closeout/review_batch.json", "cloud-review/app/data/final-review-batch.json"):
        (ROOT / name).write_text(json.dumps(export, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    report = {"cards_by_kind": dict(Counter(card["kind"] for card in cards)),
              "cards_per_person": {member: sum(member in card["members"] for card in cards) for member in MEMBERS},
              "human_records_created": False, "human_ratings_copied": False, "published": False}
    (ROOT / "results/a4_closeout").mkdir(parents=True, exist_ok=True)
    (ROOT / "results/a4_closeout/review_preparation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
