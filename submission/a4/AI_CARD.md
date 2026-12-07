# Anchor AI card

Evidence status: **COMPLETE LIMITED COMPARISON**. This is not certification of full rubric readiness.

## Common model and data

The production candidate is local Qwen3-8B Q4_K_M through Ollama, in non-thinking mode with its official tokenizer. `results/model_downloads.json` pins official repositories, revisions, file sizes and hashes. `results/a4/environment.json` records the actual runtime, model digests, CPU and dependency versions. No model training or paid inference is claimed. Alif is a development candidate, not a second model in the limited held-out comparison.

All examples are fictional and authored. The original dataset uses actual checks by Zaeem and Musa. The historical `data/available_eval_v2/` adds Abdullah's actual accepted checks; it is excluded from the final analysis by the latest owner instruction. The metrics on this card come from `results/a4/` and `data/available_eval/`. Flags and missing checks are excluded from each analysis without erasing history. Draft metadata remains on source rows; actual review evidence establishes acceptance of the selected subset.

## Components

| Component | Purpose and AI behavior | Code and human safeguards | Evidence |
|---|---|---|---|
| Instruction extraction | Propose a complete structured rule and copy original scope/condition phrases | Schema and source-copy checks; bounded retry; pending until human confirmation | E0 keyword versus E2 model; detection F1, exact fields and code-resolved validity |
| Agent planning | Propose a typed task, reminder, draft or clarification | Supported-tool schema; code-based active ledger guard; email approval and approval-time recheck | A0 ledger omitted versus A1 included; same guard in both; exact tool/argument/approval/permission scores |
| Conversation compaction | Summarize old conversation under a token budget | Official tokenizer, budget check and separately rendered ledger; no silent context overflow | Real development workflow and engineering tests only; no accepted held-out memory study |

Explicit Action request bypasses standing-rule classification, while keeping schema, guard and approval. This UI fallback followed a real fictional-demo routing error; the frozen inference prompts and keys were not tuned.

## Available measured results

| Component | Alternative | Evaluated cases | Pooled exact (%) | Split mean (%) | Split SD (pp) | Failure rate (%) |
|---|---|---:|---:|---:|---:|---:|
| extraction | E0 | 64 | 21.88 | 22.98 | 21.16 | 0.00 |
| extraction | E2 | 64 | 6.25 | 7.58 | 8.44 | 0.00 |
| agent | A0 | 50 | 80.00 | 79.63 | 8.02 | 6.00 |
| agent | A1 | 50 | 78.00 | 77.78 | 4.81 | 6.00 |

## Historical development boundary

The incomplete candidate capture is preserved but not used for final model selection. Its matched Roman Urdu development versions require excluded Abdullah records. The queued compaction calibration was cancelled before inference. See `results/a4_closeout/final_scope_audit.json`. This closes machine work under the current evidence restriction, not the missing original held-out memory study.

## Sequential memory module

A separately registered English/Urdu development comparison uses only the already accepted Zaeem/Musa subset. It compares full history, summary only, and summary plus ledger on a previously inspected story. It adds no Roman Urdu or held-out-memory evidence and does not waive the original model gate.

Source: `data/memory_module_v2/study.json`; results: `results/a4_modules/memory_bounded/`. The earlier truncation failure is retained separately.

| Language | Condition | Probes | Seed mean (%) | Seed SD (pp) | Errors |
|---|---|---:|---:|---:|---:|
| en | M0 | 9 | 66.67 | missing | 0 |
| en | M1 | 27 | 77.78 | 0.00 | 0 |
| en | M2 | 27 | 77.78 | 0.00 | 0 |
| ur | M0 | 9 | 66.67 | missing | 0 |
| ur | M1 | 27 | 44.44 | 38.49 | 9 |
| ur | M2 | 27 | 44.44 | 38.49 | 9 |

Summary seeds describe generation variation within this inspected development story. Raw summaries, complete budget checks, cap hits, errors and actual call timings are retained. No population language effect or semantic-summary hallucination score is claimed.

The split SD describes different case composition, not repeated generation-seed variation. Translations stay in one scenario group; paired intervals resample groups. Invalid outputs and failures remain in denominators. The authoritative scorer corrects an omitted derived reminder timestamp from recorded predictions without changing keys or raw observations.

## Runtime, cost and risk

Model-call logs contain prompt/model versions, configuration, tokens, latency and errors. The local metered model API fee is zero; equipment, electricity and internet cost remain unmeasured. CPU/queue timing is not a controlled public-load benchmark. The optional funding budget is explicitly a planning assumption, not spending.

The model can misunderstand negation, scope, quoted text, targets and one-off actions. The guard covers restricted recipient/CC and reminder-time policies, not arbitrary semantic permissions. Conditional or ambiguous cases require clarification. Forwarded text is data. The shared demo disables account writes. A generic ntfy alert needs consent and uses a topic public to anyone knowing its address.

The shared public demo requires a private code and uses a separate fictional workspace with admin controls hidden. The temporary link requires the host laptop and connector to remain running; it has no uptime guarantee.

## Missing evidence

- No held-out memory scenarios
- No independent reader beyond the student team
- Smaller accepted test sets than normal rubric target
- Accepted-only selection can bias results
- Original complete-study gates remain unmet
- Split SD is case-mix variation, not generation-seed uncertainty
- Structured field errors do not measure free-text factual hallucination
- Local CPU timings are not public-deployment load timings

## Actual paired human judgments

Zaeem and Musa independently rated the same 6 captured email drafts. This is a small selected sample of actual outputs, separate from reference validation.

| Criterion | Exact agreement (%) | Cohen's kappa |
|---|---:|---:|
| correctness | 66.67 | 0.000 |
| groundedness | 66.67 | 0.000 |
| clarity | 83.33 | 0.000 |

Counts, individual ratings and provenance are in `results/a4_closeout/human_evaluation.json` and `final_review_events.json`. Concentrated rating distributions and the small sample limit reliability claims.

Actual two-person output ratings are now present. No calibrated LLM judge, independent reader signoff, new member contribution or completed long-memory study is invented.
