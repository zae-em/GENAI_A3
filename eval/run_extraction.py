import time

from app.memory.extractor import Extractor, keyword_baseline
from app.memory.scope import resolve_scope
from app.models.schemas import Extraction
from eval.common import arguments, dataset, runtime, save
from eval.metrics import detection, latency, rate
from eval.stats import paired_difference


def main():
    parser = arguments("Evaluate the production instruction extractor against E0/E1/E2")
    parser.add_argument("--variants", nargs="+", choices=["E0", "E1", "E2"], default=["E0", "E1", "E2"])
    args = parser.parse_args()
    items, manifest = dataset(args.data, args.development)
    settings, sessions, clock, client = runtime()
    rows = []
    for variant in args.variants:
        for item in items:
            start = time.perf_counter()
            error, predicted, version = None, {}, "E0-code-baseline"
            try:
                if variant == "E0":
                    result = keyword_baseline(item["text"])
                else:
                    result, version = Extractor(client, fewshot=variant == "E2").extract(item["text"], item["language"])
                predicted = result.model_dump()
            except Exception as exc:
                error = type(exc).__name__
            gold = Extraction.model_validate(item["gold"]).model_dump()
            fields = {field: predicted.get(field) == expected for field, expected in gold.items()}
            resolved = None
            if predicted.get("is_instruction"):
                try:
                    first, last = resolve_scope(predicted["scope_type"], predicted["scope_phrase"], item["timestamp"])
                    resolved = {"valid_from": first.isoformat(), "valid_until": last.isoformat() if last else None}
                except ValueError:
                    pass
            rows.append({"id": item["id"], "language": item["language"], "variant": variant,
                "gold": gold, "predicted": predicted, "field_correct": fields,
                "scope_correct": not error and fields["scope_type"],
                "validity_correct": resolved == item.get("resolved_gold") if gold["is_instruction"] else None,
                "schema_valid": error is None, "error": error, "prompt_version": version,
                "latency_ms": (time.perf_counter()-start)*1000, "source": item["text"]})
    summary = {}
    for variant in args.variants:
        summary[variant] = {}
        for language in ["all", "en", "ur", "ru"]:
            selected = [r for r in rows if r["variant"] == variant and (language == "all" or r["language"] == language)]
            summary[variant][language] = detection([r["gold"]["is_instruction"] for r in selected],
                [r["predicted"].get("is_instruction", False) for r in selected]) | {
                "n": len(selected), "scope_accuracy": rate([r["scope_correct"] for r in selected if r["gold"]["is_instruction"]]),
                "field_accuracy": {field: rate([r["field_correct"][field] and not r["error"] for r in selected])
                    for field in Extraction.model_fields},
                "resolved_validity_exact_match": rate([r["validity_correct"] for r in selected if r["validity_correct"] is not None]),
                "schema_valid_rate": rate([r["schema_valid"] for r in selected]),
                "failure_rate": rate([bool(r["error"]) for r in selected]),
                "latency": latency([r["latency_ms"] for r in selected])}
    summary["paired_scope_comparisons"] = {}
    baseline = {r["id"]: r for r in rows if r["variant"] == "E0"}
    for variant in [v for v in args.variants if v != "E0"]:
        candidate = [r for r in rows if r["variant"] == variant and r["gold"]["is_instruction"] and r["id"] in baseline]
        summary["paired_scope_comparisons"][variant] = paired_difference(
            [baseline[r["id"]]["scope_correct"] for r in candidate], [r["scope_correct"] for r in candidate])
    summary["interpretation_required"] = "Students explain the measured accuracy difference and latency tradeoff; no improvement assumed."
    save(args.out, summary, rows, manifest, settings)

if __name__ == "__main__":
    main()
