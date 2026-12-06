"""Fetch the cited primary pages and record reproducible availability evidence."""
import hashlib
import html
import json
from datetime import datetime, timezone

import httpx

from app.core.config import ROOT

SOURCES = [
    ("conpact", "Lost in Context Compaction: When LLM Systems Drop Side Constraints", "https://arxiv.org/abs/2608.11242",
     "Separate per-turn constraint registry; source method read, not replicated or used as Anchor scores"),
    ("compactbench", "Compact-Bench: Measuring What Context Compaction Costs Long-Horizon Coding Agents", "https://arxiv.org/abs/2610.31710",
     "Shared-state full versus compacted continuations distinguish retained details from task success"),
    ("handoff", "When Do Summaries Become Instructions? Unsupported Policy in LLM Agents' Self-Written Handoff Summaries", "https://arxiv.org/abs/2611.06545",
     "Unsupported policy in handoffs and controlled replay; motivates external authorization, not an Anchor causal result"),
    ("lost", "Lost in the Middle: How Language Models Use Long Contexts", "https://aclanthology.org/2024.tacl-1.9/",
     "Position of relevant information affects the studied long-context tasks; not an action-safety result"),
    ("longmem", "LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory", "https://arxiv.org/abs/2410.10813",
     "Separates extraction, temporal reasoning, updates, multi-session reasoning and abstention"),
    ("multiif", "Multi-IF: Benchmarking LLMs on Multi-Turn and Multilingual Instructions Following", "https://arxiv.org/abs/2410.15553",
     "Multi-turn multilingual instruction following with human auditing; not an Urdu benchmark claim"),
    ("alif", "Alif: Advancing Urdu Large Language Models via Multilingual Synthetic Data Distillation", "https://arxiv.org/abs/2510.09051",
     "Urdu-English model with synthetic instruction data; its benchmark performance is not transferred to Anchor"),
    ("qwen", "Qwen3-8B-GGUF", "https://huggingface.co/Qwen/Qwen3-8B-GGUF",
     "Official capability and interface description; no model-card accuracy used as Anchor accuracy"),
    ("ollama", "Generate a chat message", "https://docs.ollama.com/api/chat",
     "Chat, schema, tool and timing/token response interface"),
]


def main():
    observations = []
    with httpx.Client(follow_redirects=True, timeout=60, headers={"User-Agent": "Anchor-course-reference-audit/1.0"}) as client:
        for key, title, url, supported_use in SOURCES:
            response = client.get(url)
            response.raise_for_status()
            # Title availability is a check on the fetched source, not fabricated
            # evidence of a student's reading or a supervisor's approval.
            normalized_page = " ".join(html.unescape(response.text).replace("\u2019", "'").casefold().split())
            normalized_title = " ".join(title.replace("\u2019", "'").casefold().split())
            title_present = normalized_title in normalized_page
            if not title_present:
                raise ValueError(f"Unexpected cited source title: {key}")
            observations.append({"key": key, "title": title, "url": url, "resolved_url": str(response.url),
                                 "http_status": response.status_code, "title_present": title_present,
                                 "source_sha256": hashlib.sha256(response.content).hexdigest(),
                                 "supported_use": supported_use, "metadata_and_claims_opened_in_chat": True,
                                 "checked_at": datetime.now(timezone.utc).isoformat()})
    result = {"sources": observations, "source_count": len(observations),
              "claim_scope": "Narrow descriptions read in the original papers/model and API pages; no borrowed numerical result is reported",
              "not_evidence_of_human_student_review": True}
    (ROOT / "results/a4/references.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"sources": len(observations), "all_source_titles_verified": True}))


if __name__ == "__main__":
    main()
