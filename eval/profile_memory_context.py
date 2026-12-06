"""Count the model-ready prompts for accepted development probes, before any network or model call."""
import argparse
import json
from pathlib import Path
from statistics import median

from app.core.config import ROOT, Settings
from app.llm.client import LocalTokenizer
from eval.memory_gate import DIRECTORY, LANGUAGES, MODELS, accepted_items, item_hash
from eval.run_pilot import answer


class CountedRequest(Exception):
    """Stop at the original model boundary after measuring its complete request."""

    def __init__(self, tokens, output_limit):
        self.tokens = tokens
        self.output_limit = output_limit


class CountOnlyClient:
    def __init__(self, tokenizer):
        self.tokenizer = tokenizer

    def call(self, messages, *, max_tokens, **kwargs):
        if kwargs["purpose"] != "probe":
            raise ValueError("Expected a full-history probe")
        raise CountedRequest(self.tokenizer.chat_count(messages), max_tokens)


def measure(items, tokenizer, context_window):
    client = CountOnlyClient(tokenizer)
    summary, rows = {}, []
    for item in items:
        digest = item_hash(item)
        for probe in item["probes"]:
            try:
                answer(client, item["history"], "", probe, item["language"], 1)
            except CountedRequest as request:
                rows.append({"item_id": item["id"], "language": item["language"], "item_sha256": digest,
                             "probe_id": probe["id"], "input_tokens": request.tokens,
                             "output_limit": request.output_limit,
                             "fits_local_client_check": request.tokens + request.output_limit + 64 <= context_window})
            else:
                raise RuntimeError("Expected to count the prompt without an answer")
    for language in LANGUAGES:
        group = [r for r in rows if r["language"] == language]
        sizes = [r["input_tokens"] for r in group]
        summary[language] = {"probes": len(group), "minimum": min(sizes, default=None),
                             "median": median(sizes) if sizes else None, "maximum": max(sizes, default=None),
                             "over_context_limit": sum(not r["fits_local_client_check"] for r in group)}
    return {"languages": summary, "probes": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DIRECTORY / "development_prompt_sizes.json")
    args = parser.parse_args()
    items = accepted_items()
    context_window = Settings().context_window
    result = {"context_window": context_window, "reserve_tokens": 64, "models": {},
              "scope": "Local tokenizer counts used by the configured client. No generation or model calls. Accepted development inputs only."}
    for model in MODELS:
        tokenizer = LocalTokenizer(str(ROOT / "models" / model / "tokenizer"),
                                   "official_chat" if model == "qwen" else "plain_roles")
        result["models"][model] = measure(items, tokenizer, context_window)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({m: data["languages"] for m, data in result["models"].items()}, indent=2))


if __name__ == "__main__":
    main()
