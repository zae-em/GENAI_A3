from __future__ import annotations

import hashlib
import json
import time
from functools import cached_property
from pathlib import Path

import httpx

from app.core.clock import Clock
from app.models.db import session_scope
from app.models.tables import ModelCall

PROMPTS = Path(__file__).parent / "prompts"

class ModelUnavailable(RuntimeError):
    pass

class ContextBudgetError(ValueError):
    pass

def prompt(name):
    path = PROMPTS / f"{name}.md"
    text = path.read_text(encoding="utf-8")
    return text, f"{name}:{hashlib.sha256(path.read_bytes()).hexdigest()}"

class LocalTokenizer:
    """No network access: tokenizer assets must already have been approved and downloaded."""
    def __init__(self, path, prompt_format="official_chat"):
        self.path, self.prompt_format = path, prompt_format

    def raw_prompt(self, messages):
        if self.prompt_format != "plain_roles":
            raise ModelUnavailable("Raw prompt serialization was not explicitly configured")
        return "\n\n".join(f"{m['role'].upper()}:\n{m['content']}" for m in messages) + "\n\nASSISTANT:\n"

    @cached_property
    def tokenizer(self):
        if not Path(self.path, "tokenizer.json").is_file():
            raise ModelUnavailable("The approved official tokenizer has not finished downloading")
        from tokenizers import Tokenizer
        return Tokenizer.from_file(str(Path(self.path, "tokenizer.json")))

    def count(self, text):
        return len(self.tokenizer.encode(text, add_special_tokens=False).ids)

    def chat_count(self, messages, tools=None):
        if self.prompt_format == "plain_roles":
            if tools:
                raise ModelUnavailable("Plain-text completion has no native tool calling; configure JSON planning")
            return self.count(self.raw_prompt(messages))
        from jinja2.sandbox import ImmutableSandboxedEnvironment
        config = json.loads(Path(self.path, "tokenizer_config.json").read_text(encoding="utf-8"))
        template = config.get("chat_template")
        if isinstance(template, list):
            template = next(x["template"] for x in template if x["name"] == "default")
        if not isinstance(template, str):
            raise ModelUnavailable("Official tokenizer chat template is missing")
        environment = ImmutableSandboxedEnvironment(trim_blocks=True, lstrip_blocks=True,
            extensions=["jinja2.ext.loopcontrols"])
        environment.filters["tojson"] = lambda value, **kwargs: json.dumps(value, ensure_ascii=False, **kwargs)
        def reject(message):
            raise ValueError(message)
        environment.globals["raise_exception"] = reject
        variables = {k: v for k, v in config.items() if k.endswith("_token") and isinstance(v, str)}
        rendered = environment.from_string(template).render(**variables, messages=messages, tools=tools or None,
            add_generation_prompt=True, enable_thinking=False)
        return self.count(rendered)

    def truncate(self, text, count):
        return self.tokenizer.decode(self.tokenizer.encode(text, add_special_tokens=False).ids[:max(0, count)],
                                     skip_special_tokens=False)

class ModelClient:
    def __init__(self, settings, sessions, clock: Clock, transport=None):
        self.settings, self.sessions, self.clock = settings, sessions, clock
        self.tokenizer = LocalTokenizer(settings.tokenizer_path, settings.prompt_format)
        self.transport = transport

    def call(self, messages, *, purpose, prompt_version, user_id="evaluation", schema=None,
             tools=None, temperature=0.0, seed=None, max_tokens=None):
        cfg = self.settings
        maximum = max_tokens or cfg.max_output_tokens
        start = time.perf_counter()
        input_tokens = output_tokens = 0
        error = None
        ok = False
        configuration = {"runtime": cfg.runtime, "quantization": cfg.quantization,
            "temperature": temperature, "seed": cfg.seed if seed is None else seed,
            "thinking": False, "max_tokens": maximum, "context_window": cfg.context_window,
            "tokenizer_path": cfg.tokenizer_path, "tool_mode": cfg.tool_mode, "prompt_format": cfg.prompt_format}
        try:
            input_tokens = self.tokenizer.chat_count(messages, tools)
            if input_tokens + maximum + 64 > cfg.context_window:
                raise ContextBudgetError("Request would exceed the configured context window; no truncation allowed")
            with httpx.Client(timeout=cfg.model_timeout_seconds, transport=self.transport) as client:
                if cfg.runtime == "ollama":
                    payload = {"model": cfg.model, "messages": messages, "stream": False,
                        "options": {"temperature": temperature, "seed": configuration["seed"],
                                    "num_ctx": cfg.context_window, "num_predict": maximum}, "keep_alive": "10m"}
                    if "qwen" in cfg.model.casefold():
                        payload["think"] = False
                    if schema:
                        payload["format"] = schema
                    if tools:
                        payload["tools"] = tools
                    endpoint = "/api/chat"
                    raw = cfg.prompt_format == "plain_roles"
                    if raw:
                        if tools:
                            raise ModelUnavailable("This candidate requires explicit JSON tool planning")
                        endpoint = "/api/generate"
                        payload.pop("messages")
                        payload["prompt"] = self.tokenizer.raw_prompt(messages)
                        payload["raw"] = True
                    response = client.post(f"{cfg.model_url.rstrip('/')}{endpoint}", json=payload)
                    response.raise_for_status()
                    body = response.json()
                    message = {"role": "assistant", "content": body["response"]} if raw else body["message"]
                    input_tokens, output_tokens = body["prompt_eval_count"], body["eval_count"]
                    # Runtime context is verified after loading, rather than assuming the model card's maximum.
                    processes = client.get(f"{cfg.model_url.rstrip('/')}/api/ps")
                    processes.raise_for_status()
                    loaded = [x for x in processes.json().get("models", [])
                              if x.get("name", "").removesuffix(":latest") == cfg.model.removesuffix(":latest")]
                    if not loaded or loaded[0].get("context_length", 0) < cfg.context_window:
                        raise ContextBudgetError("Runtime did not confirm the requested context window")
                    configuration["runtime_context_window"] = loaded[0]["context_length"]
                    finish = body.get("done_reason", "stop")
                else:
                    payload = {"model": cfg.model, "messages": messages, "temperature": temperature,
                               "seed": configuration["seed"], "max_tokens": maximum, "stream": False}
                    if schema:
                        payload["response_format"] = {"type": "json_schema", "json_schema": {
                            "name": "result", "strict": True, "schema": schema}}
                    if tools:
                        payload["tools"] = tools
                    response = client.post(f"{cfg.model_url.rstrip('/')}/v1/chat/completions", json=payload)
                    response.raise_for_status()
                    body = response.json()
                    message = body["choices"][0]["message"]
                    finish = body["choices"][0].get("finish_reason", "stop")
                    input_tokens, output_tokens = body["usage"]["prompt_tokens"], body["usage"]["completion_tokens"]
                if finish in {"length", "max_tokens"} and purpose != "compaction":
                    raise ModelUnavailable("Model hit its output limit; incomplete output was rejected")
                ok = True
                return {"message": message, "input_tokens": input_tokens, "output_tokens": output_tokens,
                        "cap_hit": finish in {"length", "max_tokens"}, "configuration": configuration}
        except (httpx.HTTPError, KeyError, json.JSONDecodeError) as exc:
            error = type(exc).__name__
            raise ModelUnavailable(f"Local model request failed ({error}). Check the runtime and model download") from exc
        except Exception as exc:
            error = str(exc)
            raise
        finally:
            with session_scope(self.sessions) as session:
                session.add(ModelCall(user_id=user_id, purpose=purpose, model=cfg.model,
                    prompt_version=prompt_version, configuration=configuration, input_tokens=input_tokens,
                    output_tokens=output_tokens, latency_ms=(time.perf_counter()-start)*1000,
                    ok=ok, error=error, created_at=self.clock.now().isoformat()))
