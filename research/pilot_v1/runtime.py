"""Local-only Ollama capture with frozen configuration and append-only observations."""

import hashlib
import json
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from app.llm.client import LocalTokenizer

ROOT = Path(__file__).resolve().parents[2]
MODEL = "anchor-qwen:latest"
MODEL_DIGEST = "333b508559ddec646eea4717d7e59ca14fbb0e6d0d235b45141b9122f184fc61"
URL = "http://127.0.0.1:11434"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def now():
    return datetime.now(ZoneInfo("Asia/Karachi")).isoformat()


class Capture:
    def __init__(self, folder, *, context=8192, timeout=240):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.context, self.timeout = context, timeout
        self.tokenizer = LocalTokenizer(str(ROOT / "models/qwen/tokenizer"))
        self.rows_path = self.folder / "calls.jsonl"
        self.existing = {}
        if self.rows_path.exists():
            for line in self.rows_path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                if row["call_id"] in self.existing:
                    raise ValueError("Duplicate physical call identifier")
                self.existing[row["call_id"]] = row
        with httpx.Client(timeout=10) as client:
            tags = client.get(URL+"/api/tags").raise_for_status().json()
            version = client.get(URL+"/api/version").raise_for_status().json()
        match = [x for x in tags["models"] if x["name"] == MODEL and x["digest"] == MODEL_DIGEST]
        if len(match) != 1:
            raise ValueError("Approved model revision is absent or changed")
        self.runtime_version = version

    def call(self, call_id, messages, *, maximum, tools=None, schema=None, seed=1729):
        payload = {"model": MODEL, "messages": messages, "stream": False, "think": False,
                   "options": {"temperature": 0, "seed": seed, "num_ctx": self.context,
                               "num_predict": maximum, "num_thread": 4}, "keep_alive": "15m"}
        if tools:
            payload["tools"] = tools
        if schema:
            payload["format"] = schema
        request_hash = digest(payload)
        if call_id in self.existing:
            row = self.existing[call_id]
            if row["request_hash"] != request_hash:
                raise ValueError(f"Changed request for completed call: {call_id}")
            return row
        input_estimate = self.tokenizer.chat_count(messages, tools)
        if input_estimate + maximum + 64 > self.context:
            raise ValueError("Request exceeds configured context; refusing silent truncation")
        row = {"call_id": call_id, "request_hash": request_hash, "started_at": now(),
               "request": payload, "model_digest": MODEL_DIGEST,
               "runtime_version": self.runtime_version, "official_input_estimate": input_estimate,
               "response": None, "error": None, "runtime_context": None}
        start = time.perf_counter()
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(URL+"/api/chat", json=payload)
                response.raise_for_status()
                row["response"] = response.json()
                loaded = client.get(URL+"/api/ps").raise_for_status().json()
            row["runtime_context"] = loaded
            matching = [x for x in loaded.get("models", []) if x.get("digest") == MODEL_DIGEST]
            if not matching or matching[0].get("context_length", 0) < self.context:
                row["error"] = "RuntimeContextNotConfirmed"
        except Exception as exc:
            row["error"] = {"type": type(exc).__name__, "message": str(exc)}
        row["elapsed_seconds"] = time.perf_counter()-start
        row["completed_at"] = now()
        with self.rows_path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(row, ensure_ascii=False)+"\n")
            handle.flush()
        self.existing[call_id] = row
        response = row["response"] or {}
        print(json.dumps({"call_id": call_id, "seconds": row["elapsed_seconds"],
                          "input_tokens": response.get("prompt_eval_count"),
                          "output_tokens": response.get("eval_count"), "error": row["error"]}), flush=True)
        return row


def smoke():
    folder = ROOT / "results/publication/pilot_v1/runtime_smoke"
    capture = Capture(folder)
    messages = [{"role": "system", "content": "Return only the requested text."},
                {"role": "user", "content": "Return exactly READY."}]
    tools = [{"type": "function", "function": {"name": "record_status", "description": "Record status.",
              "parameters": {"type": "object", "properties": {"status": {"type": "string"}},
                             "required": ["status"]}}}]
    tool_messages = [{"role": "system", "content": "Use exactly one supplied tool. Do not answer in prose."},
                     {"role": "user", "content": "Call record_status with status READY."}]
    protocol = {"status": "runtime_smoke_only_no_research_accuracy", "model": MODEL,
                "digest": MODEL_DIGEST, "context": capture.context, "maximum": 64,
                "requests": [messages, tool_messages], "tools": tools,
                "runtime_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    target = folder / "protocol.json"
    if target.exists() and json.loads(target.read_text()) != protocol:
        raise ValueError("Smoke protocol changed; make a separately named revision")
    if not target.exists():
        target.write_text(json.dumps(protocol, indent=2)+"\n", encoding="utf-8", newline="\n")
    a = capture.call("plain", messages, maximum=64)
    b = capture.call("tool", tool_messages, maximum=64, tools=tools)
    print(json.dumps({"plain": (a["response"] or {}).get("message"),
                      "tool": (b["response"] or {}).get("message")}, indent=2))


if __name__ == "__main__":
    smoke()
