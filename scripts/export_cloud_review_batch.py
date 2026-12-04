"""Copy only authored fictional cases into the cloud application's server-side data.

Does not publish, generate access keys, copy human reviews or accept labels.
"""
import json
from collections import Counter
from pathlib import Path

from app.memory.scope import instruction_status
from app.review.records import item_hash, read_records, source_hash
from app.review.team import SHORT_NAMES, entries
from app.review.workflow import MEMBERS

ROOT = Path(__file__).resolve().parents[1]


def main():
    batch, items, groups = entries(ROOT)
    archive = read_records(ROOT / "data/review_archives/batch01_original_items.jsonl")
    originals = {row["item"]["id"]: row["item"] for row in archive}
    preparation_path = ROOT / "results/a4_next_batch_preparation.json"
    preparation = json.loads(preparation_path.read_text(encoding="utf-8")) if preparation_path.exists() else {}
    notes = {row["id"]: "Updated draft: " + "; ".join(row["reasons"]) + ". Please check it again."
             for row in preparation.get("corrections", [])}
    cases = []
    for path, item, ref in items:
        if not item.get("fictional") or item["component"] not in {"extraction", "agent", "memory"}:
            raise SystemExit("Only authored fictional supported cases may be exported")
        english = next(x for x in groups[path] if x["id"] == item["id"].rsplit("-", 1)[0]+"-en")
        memory = item["component"] == "memory"
        original = originals.get(item["id"])
        prior_hashes = ([item_hash(original)] if original and item_hash(original) != item_hash(item)
                        and source_hash(original) == source_hash(item) else [])
        case = {"id": item["id"], "member": ref["member"], "component": item["component"],
                      "language": item["language"], "split": item["split"], "source_sha256": item_hash(item),
                      "source": item.get("text", item.get("request", "Read the fictional conversation, then answer each question below.")),
                      "english": english.get("text", english.get("request", "\n\n".join(x["role"]+": "+x["content"] for x in english.get("history", [])))),
                      "now": item.get("timestamp", item.get("now", item.get("compaction_timestamp"))),
                      "ledger": [rule | {"effective_status": instruction_status(rule, item["now"])} for rule in item.get("ledger", [])],
                      "gold": item["gold"] if not memory else {"rules": item["gold_items"], "probe_answers": {p["id"]: p["answer"] for p in item["probes"]}},
                      "resolved_gold": item.get("resolved_gold"), "prior_answer_hashes": prior_hashes,
                      "review_note": notes.get(item["id"], ""), "review_units": item.get("review_units", [item["id"]])}
        if memory:
            case.update(history=item["history"], probes=[{k: v for k, v in probe.items() if k not in {"answer", "failure_type"}} for probe in item["probes"]])
            case["english"] += "\n\nQuestions\n" + "\n\n".join(p["question"] + "\n" + ", ".join(o["text"] for o in p["options"]) for p in english["probes"])
        cases.append(case)
    output = ROOT / "cloud-review/app/data/review-batch.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    export = {"round_id": batch["round_id"], "title": "Anchor student review batch",
              "members": {member: {"name": MEMBERS[member], "short_name": short} for member, short in SHORT_NAMES.items()},
              "cases": cases, "scope": "Expanded dataset preparation; final held-out memory study and shared AI-output ratings remain pending"}
    output.write_text(json.dumps(export, indent=2, ensure_ascii=False)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps({"server_side_export": str(output), "cases_per_member": dict(Counter(case["member"] for case in cases)),
                      "human_records_exported": False, "credentials_created": False, "published": False}, indent=2))


if __name__ == "__main__":
    main()
