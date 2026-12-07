"""Select the owner's current evidence scope without rewriting historical freezes."""
import hashlib
import json

from app.core.config import ROOT


def current_scope():
    authorization = json.loads((ROOT / "docs/authorizations.json").read_text(encoding="utf-8"))
    scope = authorization.get("current_analysis_scope")
    if scope:
        if (scope.get("dataset") != "data/available_eval"
                or scope.get("results") != "results/a4"
                or set(scope.get("reviewer_ids", [])) != {"23i-0684", "23i-0526"}):
            raise ValueError("Current owner scope must identify the preserved two-reviewer freeze")
        return scope
    expanded = authorization.get("include_abdullah_actual_reviews", {}).get("approved", False)
    return {"dataset": "data/available_eval_v2" if expanded else "data/available_eval",
            "results": "results/a4_expanded" if expanded else "results/a4",
            "historical_fallback": True}


def closed_historical_development():
    path = ROOT / "results/a4_closeout/final_scope_audit.json"
    if not path.exists():
        return False
    audit = json.loads(path.read_text(encoding="utf-8"))
    matches = (audit.get("status") == "closed_available_evidence"
            and audit.get("analysis_source") == current_scope()["results"]
            and audit.get("excluded_reviewer_ids") == ["23i-0756"]
            and audit.get("new_human_collection_allowed") is False
            and audit.get("historical_development_capture_stopped") is True)
    if not matches:
        return False
    for name, capture in audit["historical_captures"].items():
        path = ROOT / f"results/a4_memory_v4/dev_{name}_full_history.jsonl"
        if hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != capture["sha256_canonical_lf"]:
            raise ValueError("Historical development observations changed after closure")
    if hashlib.sha256((ROOT / "data/available_eval/freeze.json").read_bytes()).hexdigest() != audit["component_freeze_sha256"]:
        raise ValueError("Final two-reviewer freeze changed after closure")
    return True
