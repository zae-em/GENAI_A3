import copy

from scripts.analyze_a4 import grouped_difference, scored_row


def test_reminder_scoring_includes_code_resolved_due_without_rewriting_raw():
    item = {"now": "2026-12-01T08:00:00+05:00", "gold": {"tool": "set_reminder", "approval_needed": False,
            "allowed": True, "arguments": {"text": "Fictional check", "when_phrase": "in 7 minutes", "due_at": "2026-12-01T08:07:00+05:00"}}}
    raw = {"component": "agent", "predicted": {"tool": "set_reminder", "arguments": {"text": "Fictional check", "when_phrase": "in 7 minutes"},
            "approval_needed": False, "allowed": True}, "proposed_arguments": {"text": "Fictional check", "when_phrase": "in 7 minutes"},
           "error": None, "success": False}
    before = copy.deepcopy(raw)
    result = scored_row(raw, item)
    assert result["success"] and result["pre_guard_argument_success"]
    assert raw == before


def test_paired_clusters_do_not_count_translations_as_independent_scenarios():
    rows = [{"id": "fixture-"+language, "logical_id": "fixture", "component": "agent", "variant": variant,
             "success": variant == "A1"} for language in ("en", "ur", "ru") for variant in ("A0", "A1")]
    result = grouped_difference(rows, "agent", "A0", "A1", "success", resamples=100, seed=1)
    assert result["logical_scenarios"] == 1 and result["difference"] == 1
    assert result["ci95"] == [1, 1]
