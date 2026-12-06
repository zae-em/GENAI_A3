"""Durable exact-request replay for a separately registered fictional-data study."""
import hashlib
import json
import os
from datetime import datetime, timezone

from app.llm.client import ContextBudgetError, ModelUnavailable

ERRORS = {kind.__name__: kind for kind in (ContextBudgetError, ModelUnavailable, ValueError, RuntimeError, KeyError)}


class CapturedClient:
    def __init__(self, client, path, study_sha256):
        self.client, self.path, self.identity = client, path, study_sha256
        self.saved = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                if row["study_sha256"] != study_sha256 or row["request_sha256"] in self.saved:
                    raise ValueError("Raw response cache belongs to another study or contains duplicates")
                self.saved[row["request_sha256"]] = row

    def __getattr__(self, name):
        return getattr(self.client, name)

    def call(self, messages, **kwargs):
        key = hashlib.sha256(json.dumps({"study_sha256": self.identity, "messages": messages, "parameters": kwargs},
                                        sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()
        row = self.saved.get(key)
        if row is None:
            row = {"study_sha256": self.identity, "request_sha256": key, "purpose": kwargs["purpose"],
                   "prompt_version": kwargs["prompt_version"], "recorded_at": None, "error_class": None, "response": None}
            try:
                result = self.client.call(messages, **kwargs)
                row["response"] = {k: result[k] for k in ("message", "cap_hit", "input_tokens", "output_tokens") if k in result}
            except tuple(ERRORS.values()) as exc:
                row["error_class"] = type(exc).__name__
            row["recorded_at"] = datetime.now(timezone.utc).isoformat()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True, allow_nan=False)+"\n")
                handle.flush()
                os.fsync(handle.fileno())
            self.saved[key] = row
        if row["error_class"]:
            raise ERRORS[row["error_class"]]("Recorded failed model request; no retry")
        return row["response"]
