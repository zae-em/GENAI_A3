import json
from collections import Counter
from pathlib import Path

from app.core.config import ROOT, get_settings
from app.llm.client import LocalTokenizer
from eval.common import check_reviews, read_jsonl


def main():
    protocol = json.loads((ROOT / "data" / "protocol.json").read_text(encoding="utf-8"))
    records = read_jsonl(ROOT / "data" / "reviews.jsonl") if (ROOT / "data" / "reviews.jsonl").exists() else []
    files = list((ROOT / "data" / "dev").glob("*.jsonl")) + list((ROOT / "data" / "test").glob("*.jsonl"))
    report = {"files": {}, "human_review_errors": [], "drafts_are_not_accepted_test_labels": True}
    tokenizer = LocalTokenizer(get_settings().tokenizer_path)
    ready = Path(get_settings().tokenizer_path, "tokenizer.json").is_file()
    texts = {}
    for path in files:
        items = read_jsonl(path)
        entry = {"items": len(items), "languages": dict(Counter(x["language"] for x in items)),
                 "probes": sum(len(x.get("probes", [])) for x in items)}
        lengths = {}
        for item in items:
            if "history" in item and ready:
                lengths[item["id"]] = tokenizer.chat_count([{"role": x["role"], "content": x["content"]} for x in item["history"]])
            source = item.get("text", item.get("request"))
            if source:
                if source in texts and texts[source]["split"] != item["split"]:
                    report.setdefault("split_overlap_errors", []).append([texts[source]["id"], item["id"]])
                texts[source] = item
        entry["history_tokens"] = lengths or None
        report["files"][path.relative_to(ROOT).as_posix()] = entry
        report["human_review_errors"].extend(check_reviews(items, records, protocol))
    (ROOT / "results" / "data_audit.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "human_review_errors"}, indent=2))
    print(f"Human review issues: {len(report['human_review_errors'])}")

if __name__ == "__main__":
    main()
