"""Real local model smoke test on authored development inputs, with raw outputs and timing."""
import argparse
import json
import time

from app.agent.loop import Agent
from app.core.config import ROOT
from app.memory.compactor import Compactor
from app.memory.extractor import Extractor
from eval.common import runtime


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["qwen", "alif"], default="qwen")
    args = parser.parse_args()
    settings, sessions, clock, client = runtime()
    settings.model = f"anchor-{args.model}"
    settings.tokenizer_path = str(ROOT / "models" / args.model / "tokenizer")
    if args.model == "alif":
        settings.prompt_format, settings.tool_mode = "plain_roles", "json"
    from app.llm.client import LocalTokenizer
    client.tokenizer = LocalTokenizer(settings.tokenizer_path, settings.prompt_format)
    reports = []
    for language, text in [("en", "For today only, do not CC the manager."),
                           ("ru", "Sirf aaj ke liye manager ko CC mat karna."),
                           ("ur", "صرف آج کے لیے مینیجر کو CC نہ کرنا۔")]:
        start = time.perf_counter()
        try:
            extracted, version = Extractor(client).extract(text, language, "development-smoke")
            report = {"output": extracted.model_dump(), "prompt_version": version, "error": None}
        except Exception as exc:
            report = {"error": str(exc), "invalid_attempts": getattr(exc, "attempts", [])}
        report.update({"purpose": "extraction", "language": language, "source": text,
                       "latency_ms": (time.perf_counter()-start)*1000})
        reports.append(report)
        print(json.dumps(report, ensure_ascii=False), flush=True)
    agent = Agent(client, settings, Compactor(client, settings, clock), clock)
    start = time.perf_counter()
    try:
        choice, steps = agent.plan([{"role": "user", "content": "Remind me in 2 minutes to review the fictional sketch."}],
                                  "(no active instructions)", user_id="development-smoke")
        reports.append({"purpose": "agent", "output": choice.model_dump(), "steps": steps,
                        "latency_ms": (time.perf_counter()-start)*1000, "error": None})
    except Exception as exc:
        reports.append({"purpose": "agent", "latency_ms": (time.perf_counter()-start)*1000, "error": str(exc)})
    result = {"model": settings.model, "quantization": settings.quantization, "development_only": True,
        "prompt_format": settings.prompt_format, "tool_mode": settings.tool_mode,
        "status": "smoke_test_only", "human_label_acceptance": False, "quality_score": None, "rows": reports,
        "note": "These inputs are development examples. No evaluation accuracy is claimed and no tools execute."}
    result["all_calls_completed"] = all(row.get("error") is None for row in reports)
    (ROOT / "results" / f"dev_smoke_{args.model}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    raise SystemExit(0 if result["all_calls_completed"] else 1)

if __name__ == "__main__":
    main()
