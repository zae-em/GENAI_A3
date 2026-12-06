"""Inspect legacy request construction without running a model or modifying a capture."""
import json

from app.core.config import ROOT
from eval.memory_gate import accepted_items
from eval.run_pilot import answer


class CapturedRequest(Exception):
    pass


class Collector:
    def call(self, messages, **_kwargs):
        self.messages = messages
        raise CapturedRequest


def main():
    rows = []
    for item in accepted_items():
        client = Collector()
        try:
            answer(client, item["history"], "", item["probes"][0], item["language"], 1)
        except CapturedRequest:
            pass
        source_messages = client.messages[1:-1]
        missing = [index for index, (turn, sent) in enumerate(zip(item["history"], source_messages, strict=True))
                   if turn["timestamp"] not in sent["content"]]
        temporal_sources = {row["source_turn"] for row in item["gold_items"]
                            if row["gold"]["scope_type"] in {"today", "relative_days", "tomorrow", "date", "date_range", "weekday"}}
        rows.append({"id": item["id"], "language": item["language"], "history_turns": len(item["history"]),
                     "source_timestamps_omitted": len(missing),
                     "temporal_rule_source_times_omitted": len(temporal_sources & set(missing)),
                     "question_time_present": item["probes"][0]["timestamp"] in client.messages[-1]["content"]})
    result = {"method": "Capture the unchanged legacy answer() request before its network boundary",
              "items": rows, "model_calls": 0,
              "interpretation": "Source timestamps are dataset metadata. Omitting them makes onset of relative temporal rules under-specified. The question time is included in question text. Legacy accuracy is not a clean model-adequacy estimate."}
    (ROOT / "results/a4_closeout/memory_time_context_audit.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
