"""Use Alif's author-linked Alpaca envelope without changing the frozen client."""
import hashlib
import json

from app.core.config import ROOT
from app.llm.client import LocalTokenizer
from eval.timed_probe_cached import answer as original_answer

SOURCE = ROOT / "results/a4_closeout/alif_format_source.json"


def author_template():
    evidence = json.loads(SOURCE.read_text(encoding="utf-8"))
    template = evidence["template"]
    if (hashlib.sha256(template.encode()).hexdigest() != evidence["template_sha256"]
            or template.count("{}") != 2):
        raise ValueError("Author template differs from its captured source")
    return template, evidence["template_sha256"]


class AlifAuthorTokenizer(LocalTokenizer):
    def raw_prompt(self, messages):
        roles = super().raw_prompt(messages)
        template, _ = author_template()
        # The approved tokenizer's default post-processor adds this BOS in the
        # author's notebook. Explicit raw serialization must retain it too.
        return "<|begin_of_text|>" + template.format(roles, "")


class AuthorProbeClient:
    def __init__(self, client):
        self.client = client

    def call(self, messages, **kwargs):
        _, digest = author_template()
        kwargs["prompt_version"] += ":alif-author-alpaca-bos:"+digest
        return self.client.call(messages, **kwargs)


def answer(client, history, memory, probe, language, seed):
    if client.settings.model != "anchor-alif":
        # Qwen is deliberately byte-for-byte the registered v3 request path.
        return original_answer(client, history, memory, probe, language, seed)
    if not isinstance(client.tokenizer, AlifAuthorTokenizer):
        if client.settings.prompt_format != "plain_roles":
            raise ValueError("Alif requires the explicitly registered raw completion interface")
        client.tokenizer = AlifAuthorTokenizer(client.settings.tokenizer_path, "plain_roles")
    return original_answer(AuthorProbeClient(client), history, memory, probe, language, seed)
