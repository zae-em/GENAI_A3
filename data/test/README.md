# Held-out evaluation drafts: human review required

Extraction and agent drafts were authored by `scripts/author_test_drafts.py`. They are
fictional, separate from the development messages, and explicitly unaccepted. The script
records prompt hashes before and after authoring; these prompts were not revised on test items.
Students must substantively check every item, and the agreed independent reader must check
Urdu/Roman Urdu. The review forms automatically list these datasets.

The specification requires the two-model full-history development check before authoring the
remaining research memory scenarios. Those scenarios are still pending. There are no frozen
or accepted test sets and no final test results. Do not invent approvals or labels, and do not
run `author_test_drafts.py` again over human edits. Use `scripts/check_final_evaluation.py`
to record actual readiness and the existing freeze gate's response.

Targets from the supplied spec: extraction at least 90 test messages, agent at least 60 test
requests, and 20 aligned scenarios in three languages, with nine probes per version. Any
scope fallback must be an explicit, documented decision and retain the official rubric minimum.
