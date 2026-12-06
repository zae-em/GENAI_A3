"""Freeze the explicitly limited, actually accepted two-reviewer evaluation.

This does not approve the original protocol, resolve concerns, or satisfy its
missing memory study / double-rating gates. It creates a separate audit trail.
"""
import argparse
import json
from collections import Counter
from datetime import datetime, timezone

from app.core.config import ROOT
from app.review.records import effective_verdicts, item_hash, read_records
from app.review.team import state
from app.review.workflow import MEMBERS
from eval.common import check_reviews, git, sha

MEMBERS_USED = ["23i-0684", "23i-0526"]
TARGET = ROOT / "data/available_eval"


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+"\n", encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default="data/available_eval")
    parser.add_argument("--include-abdullah", action="store_true")
    args = parser.parse_args()
    target = (ROOT / args.target).resolve()
    if not target.is_relative_to((ROOT / "data").resolve()):
        raise SystemExit("The freeze must remain in this project's data directory")
    members_used = [*MEMBERS_USED, "23i-0756"] if args.include_abdullah else MEMBERS_USED
    authorization = json.loads((ROOT / "docs/authorizations.json").read_text(encoding="utf-8"))
    if args.include_abdullah and not authorization.get("include_abdullah_actual_reviews", {}).get("approved"):
        raise SystemExit("Including Abdullah requires the owner's recorded instruction")
    if (target / "freeze.json").exists():
        raise SystemExit("Already frozen. Never replace a manifest after evaluation has begun.")
    protocol = json.loads((ROOT / "data/protocol.json").read_text(encoding="utf-8"))
    names = [MEMBERS[member] for member in members_used]
    limited_protocol = protocol | {"label_review_mode": "student_team", "label_review_members": names}
    accepted, exclusions, coverage = [], [], {}
    for member in members_used:
        current = state(ROOT, member)
        accepted.extend((path, item) for path, item, _ref in current["accepted"])
        exclusions.extend({"id": item["id"], "reason": status, "owner": MEMBERS[member]}
                          for status in ("flagged", "waiting") for _, item, _ in current[status])
        coverage[MEMBERS[member]] = {key: len(current[key]) for key in ("assigned", "accepted", "flagged", "waiting")}
    records = [row for row in effective_verdicts(read_records(ROOT / "data/reviews.jsonl"), protocol["review_round"])
               if row.get("reviewer") in names]
    items = [item for _, item in accepted]
    errors = check_reviews(items, records, limited_protocol)
    if errors:
        raise SystemExit("Limited freeze refused:\n"+"\n".join(errors))
    if len({item["id"] for item in items}) != len(items):
        raise SystemExit("Duplicate reviewed identifiers")
    groups = {}
    for path, item in accepted:
        relative = path.relative_to(ROOT / "data")
        groups.setdefault(relative, []).append(item)
    protected = []
    for relative, selected in groups.items():
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text("".join(json.dumps(item, ensure_ascii=False)+"\n" for item in sorted(selected, key=lambda x: x["id"])),
                               encoding="utf-8", newline="\n")
        protected.append(destination)
    selected_ids = {item["id"] for item in items}
    evidence = [r for r in records if r.get("item_id") in selected_ids]
    review_path = target / "review_evidence.jsonl"
    review_path.write_text("".join(json.dumps(r, ensure_ascii=False)+"\n" for r in evidence), encoding="utf-8", newline="\n")
    protected.append(review_path)
    config = {
        "purpose": ("Expanded component evaluation with all three actual reviewers"
                    if args.include_abdullah else "Original limited component evaluation"),
        "reviewers": names, "excluded_reviewer_ids": [] if args.include_abdullah else ["23i-0756"],
        "authorization": ("Owner explicitly restored Abdullah's actual reviews for a versioned expanded analysis"
                          if args.include_abdullah else "Original instruction restricted this freeze to Zaeem and Musa"),
        "original_protocol_approved": bool(protocol.get("approved_by_students")),
        "original_protocol_superseded": False,
        "model": "anchor-qwen", "context_window": 8192, "max_output_tokens": 384,
        "temperature": 0.0, "generation_seed": 1,
        "extraction_alternatives": ["E0", "E2"], "agent_alternatives": ["A0", "A1"],
        "agent_mode": "native", "guard_enabled_in_both_conditions": True,
        "folds": 3, "fold_assignment": "SHA256(component + logical scenario ID) modulo folds; translations stay together",
        "repetition_note": "Disjoint evaluation splits, not repeated generation seeds or training runs",
        "no_test_prompt_tuning": True, "no_external_actions": True,
        "known_gaps": ["No held-out memory scenarios", "No independent two-person generated-output ratings",
                       "No independent reader beyond the student team", "Smaller accepted test sets than normal rubric target",
                       "Accepted-only selection can bias results", "Original complete-study gates remain unmet"],
    }
    write_json(target / "config.json", config)
    protected.append(target / "config.json")
    protected += list((ROOT / "app/llm/prompts").glob("*.md"))
    protected += [ROOT / "app/memory/extractor.py", ROOT / "app/agent/loop.py", ROOT / "app/agent/guard.py",
                  ROOT / "app/agent/tools.py", ROOT / "app/models/schemas.py", ROOT / "app/memory/scope.py",
                  ROOT / "app/llm/client.py", ROOT / "eval/run_reviewed.py"]
    # Canonical LF bytes agree with .gitattributes and committed blobs on Windows.
    for path in protected:
        path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    manifest = {
        "status": "limited_accepted_subset", "frozen_at": datetime.now(timezone.utc).isoformat(),
        "pre_freeze_commit": git("rev-parse", "HEAD"), "review_coverage": coverage,
        "counts": dict(Counter(f"{i['component']}/{i['split']}/{i['language']}" for i in items)),
        "items": [{"id": i["id"], "sha256": item_hash(i)} for i in items],
        "excluded": exclusions, "files": {p.relative_to(ROOT).as_posix(): sha(p) for p in protected},
        "config": config, "original_full_study_freeze_created": False,
    }
    write_json(target / "freeze.json", manifest)
    print(json.dumps({"counts": manifest["counts"], "review_coverage": coverage,
                      "known_gaps": config["known_gaps"]}, indent=2))


if __name__ == "__main__":
    main()
