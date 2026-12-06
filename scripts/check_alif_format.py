"""One fictional transport echo, not a research accuracy measurement."""
import json
from datetime import datetime, timezone

from app.core.clock import Clock
from app.core.config import ROOT, Settings
from app.llm.client import ModelClient
from app.models.db import Base, factory, make_engine
from eval.author_format_probe import AlifAuthorTokenizer, AuthorProbeClient
from eval.common import sha
from eval.development_author_format import STUDY, verify


def main():
    verify()
    settings = Settings(model="anchor-alif", tool_mode="json", prompt_format="plain_roles",
        tokenizer_path=str(ROOT / "models/alif/tokenizer"), context_window=16384, model_timeout_seconds=1200,
        database_url=f"sqlite:///{(ROOT / 'runtime/alif-author-format-smoke.db').as_posix()}")
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    client = ModelClient(settings, factory(engine), Clock())
    client.tokenizer = AlifAuthorTokenizer(settings.tokenizer_path, "plain_roles")
    request = [{"role": "system", "content": "Follow the fictional transport-check instruction. Return only the requested JSON. No action is executed."},
               {"role": "user", "content": 'Set the answer field to the string "yes".'}]
    result = AuthorProbeClient(client).call(request, purpose="format_smoke", prompt_version="fictional_transport_echo_v1",
        schema={"type": "object", "properties": {"answer": {"type": "string", "enum": ["yes", "no"]}},
                "required": ["answer"], "additionalProperties": False}, temperature=0, seed=1, max_tokens=32)
    parsed = json.loads(result["message"]["content"])
    record = {"checked_at": datetime.now(timezone.utc).isoformat(), "study_sha256": sha(STUDY),
              "purpose": "Fictional transport echo, not benchmark accuracy or student label validation",
              "expected_echo": "yes", "response": parsed, "passed": parsed == {"answer": "yes"},
              "input_tokens": result["input_tokens"], "output_tokens": result["output_tokens"],
              "research_items_used": 0, "external_actions_executed": 0}
    (ROOT / "results/a4_closeout/alif_author_format_smoke.json").write_text(json.dumps(record, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(record, indent=2))
    if not record["passed"]:
        raise SystemExit("Transport echo did not follow the instruction; inspect before research capture")


if __name__ == "__main__":
    main()
