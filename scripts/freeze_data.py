"""A final-run gate, not a mechanism for granting human approval."""
import hashlib
import json
import math
from collections import defaultdict

from app.review.records import same_source
from eval.common import ROOT, check_reviews, git, read_jsonl, sha


def main():
    protocol_path = ROOT / "data" / "protocol.json"
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    if not protocol.get("approved_by_students") or not protocol.get("delta_chosen_by") or protocol.get("smallest_worthwhile_difference") is None:
        raise SystemExit("Freeze refused: students must approve the protocol and choose delta before the pilot")
    record_path = ROOT / "data" / "reviews.jsonl"
    if not record_path.exists():
        raise SystemExit("Freeze refused: human checker records are missing")
    records = read_jsonl(record_path)
    files = list((ROOT / "data" / "test").glob("*.jsonl"))
    items = [x for path in files for x in read_jsonl(path)]
    errors = check_reviews(items, records, protocol)
    counts = {"extraction": 0, "agent": 0, "memory": 0}
    for item in items:
        counts[item["component"]] += len(item.get("probes", [])) if item["component"] == "memory" else 1
    minimum = protocol.get("minimum_test_examples_per_component", 50)
    for key, count in counts.items():
        if count < minimum:
            errors.append(f"{key}: fewer than {minimum} labelled examples")
    groups = defaultdict(list)
    for item in items:
        groups[(item["component"], item["language"])].append(item)
    for language in protocol["languages"]:
        for component, minimum in [("extraction", 30), ("agent", 20), ("memory", protocol["pilot_scenarios"])]:
            if len(groups[(component, language)]) < minimum:
                errors.append(f"{component}/{language}: fewer than the planned {minimum} items")
    for item in items:
        if item["component"] == "memory" and len(item.get("probes", [])) != 9:
            errors.append(f"{item['id']}: each scenario version needs nine checked probes")
    double_path = ROOT / "data" / "double_labels.jsonl"
    independent = read_jsonl(double_path) if double_path.exists() else []
    for (component, _language), group in groups.items():
        if component not in {"extraction", "agent"}:
            continue
        selected = sorted(group, key=lambda x: hashlib.sha256(x["id"].encode()).hexdigest())[:math.ceil(len(group)/4)]
        for item in selected:
            if protocol.get("label_review_mode") == "student_team":
                members = set(protocol.get("label_review_members", []))
                labelled = [r for r in independent if r.get("item_id") == item["id"]
                            and r.get("round_id") == protocol.get("review_round") and r.get("reviewer_group") == "student_team"
                            and r.get("student") in members and r.get("reader") in members and r["student"] != r["reader"]]
            else:
                labelled = [r for r in independent if r.get("item_id") == item["id"] and r.get("reader") == protocol["independent_reader"]]
            if not labelled:
                errors.append(f"{item['id']}: original independent double labels missing")
            elif labelled[-1].get("item_sha256") and not same_source(labelled[-1], item):
                errors.append(f"{item['id']}: original double labels refer to a changed item")
            elif labelled[-1].get("student_labels") != labelled[-1].get("reader_labels") and not labelled[-1].get("resolution"):
                errors.append(f"{item['id']}: original label disagreement must be resolved and logged")
    if errors:
        raise SystemExit("Freeze refused:\n" + "\n".join(errors))
    protected = files + [protocol_path, record_path, double_path] + list((ROOT / "app" / "llm" / "prompts").glob("*.md"))
    blind_path = ROOT / "data/blind_labels.jsonl"
    if blind_path.exists():
        protected.append(blind_path)
    # Match .gitattributes before hashing; canonical review hashes concern item content,
    # while freeze hashes must match the exact committed UTF-8/LF bytes on Windows too.
    for path in protected:
        path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    hashes = {p.relative_to(ROOT).as_posix(): sha(p) for p in protected}
    manifest = {"files": hashes, "counts": counts, "pre_freeze_commit": git("rev-parse", "HEAD"),
                "protocol": protocol, "purpose": "Final held-out runs only; commit this manifest before running"}
    (ROOT / "data" / "freeze.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8", newline="\n")
    (ROOT / "data" / "HASHES.txt").write_text("\n".join(f"{h}  {p}" for p, h in hashes.items()) + "\n", encoding="utf-8", newline="\n")
    print("Freeze manifest written. Review and commit it and all protected files before final runs.")

if __name__ == "__main__":
    main()
