# What we are doing

Anchor is a multilingual coordination assistant. A person can say a lasting
rule, inspect its interpretation, and confirm it. Later requests should respect
the rule only while it applies. The ledger is the database list of those rules.

The model understands text and proposes a structured rule or tool call. Python
calculates times, checks expiry, applies the confirmed rules and stores actions.
A person approves email drafts. Connected account actions require an additional
confirmation. The team deferred live account setup to onsite. Reminders
appear locally; optional consented ntfy alerts contain only a generic message.

The product supports English, Urdu script and Roman Urdu. Its frontend is
Streamlit, backend FastAPI, database SQLite, and inference an approved local
Qwen model through Ollama. It uses existing weights; it does not train a model.
Alif is retained as a development candidate with an explicitly different adapter.

The research originally asked whether a ledger helps after conversation
compaction, and whether that benefit differs by language. The available data
cannot answer that full question. The completed component work instead compares
instruction extraction against a keyword baseline and action planning with
ledger text hidden versus shown. Both action conditions retain the same guard.

The original reviewers checked fictional reference items. The final round is
complete: it supplied paired ratings of actual drafts and remaining development
acceptances. Collection is now closed. Its actual responses and agreement are
reported separately. The registered compaction calibration was cancelled before
inference under the final reviewer restriction. Its registration is not a result.

The later module-by-module request adds a separate bilingual development
experiment, registered in `data/memory_module_v2/study.json`. It compares full
conversation history, a shortened summary, and a summary with the instruction
ledger, using existing accepted English/Urdu material. Its actual status and
scores are in `results/a4_modules/memory_bounded/scored.json`. This small,
previously inspected development example does not replace the missing unseen
conversation study. All failed requests remain in the results.

Use **Action request** for a one-time task, reminder or draft. This choice
bypasses automatic standing-rule extraction while keeping the real ledger guard.
Use **My message** for normal chat or a lasting instruction. Read a pending rule
before confirming; cancel a mistaken interpretation. **Forwarded text** stores a
quoted message as data without treating it as an instruction.
