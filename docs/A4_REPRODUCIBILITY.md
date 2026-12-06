# Reproduce the available Assignment 4 evidence

The expanded scope is `data/available_eval_v2/config.json`. It includes genuine,
hash-matching accepted reviews by Zaeem, Musa and Abdullah, following the owner's
latest authorization. Flagged and unreviewed items remain unresolved. The original
two-reviewer freeze and results remain unchanged in `data/available_eval/` and
`results/a4/`. Reference validation and independent ratings of AI answers are
different evidence. Completing the original forms does not complete the latter.

## Regenerate results without inference

From the repository root, install the checked dependencies and run:

```powershell
python -m pip install -r requirements.lock
python -m pip install --no-deps -e .
python -m scripts.analyze_a4
python -m eval.inspect_robustness
python -m scripts.analyze_a4 --expanded
python -m eval.inspect_robustness --expanded
```

These commands check expected observation keys and regenerate each version's
analysis, main CSV, errors and paper tables. The expanded command writes to
`results/a4_expanded/` and `submission/a4/paper/generated_expanded/`. It refuses
an incomplete comparison. `--allow-partial` is only for progress inspection and
must never be represented as final results.

The included `results/a4/reviewed_rows.jsonl` and
`results/a4_expanded/reviewed_rows.jsonl` are append-only inference records.
The expansion reuses exact matching original observations with explicit row and
freeze hashes, then captures the additional accepted items. It never substitutes
a new prediction for an old failure. `data/available_eval_v2/runner_freeze.json`
separately pins the expanded capture implementation before its new model calls.
The analysis explicitly recomputes reminder timestamps in code. Its normalized
date scoring corrects the capture runner's omitted derived timestamp; the
captured cached success flags are not the authoritative final metrics. No
reference key or model response is changed by this correction.
Scope accuracy also requires the rule to have been detected; an undetected rule
cannot receive credit merely because a default scope field matches the key.

Model-call JSON is exported from the dedicated evaluation database on the
original laptop. That JSON is included for timings/tokens/errors; the private
database itself is not distributed. Rescoring on another machine preserves the
included call log instead of inventing a replacement measurement.

## Repeat inference

Local model/tokenizer downloads require permission. Follow the existing model
setup instructions only after obtaining it. Approved asset revisions and hashes
are in `results/model_downloads.json`; never substitute a different model and
reuse the old output path.

```powershell
python -c "from eval.run_reviewed import verify_freeze; verify_freeze()"
python -m eval.run_reviewed --out results/a4/reproduction_rows.jsonl
python -c "from eval.expanded_evidence import verify_expanded; verify_expanded(require_runner=True)"
python -m eval.run_expanded
```

The original runner permits a fresh output for a new measurement. The expanded
runner resumes its sealed capture and never overwrites a completed result. Any
new study needs its own version and registered output. Same prompts,
tokenizer, model weights, quantization, seed, decoding, context and output limits
are required for comparable results. Runtime versions and CPU load can affect
outputs and timing even with the same seed. No evaluation action is executed.

## Interpretation

The case splits group translations by logical scenario. Reported split SD is
variation across different cases, not model generation-seed variability.
Clustered bootstrap and sign randomization average translations within a
scenario before resampling. Every failed/invalid model request stays in the
task denominator. Cost reports distinguish the local metered API fee from
unmeasured equipment/electricity/internet cost.

The original full-study gate remains in `scripts/freeze_data.py`. The historical
`data/protocol.json` draft is preserved. Actual subsequent plan decisions are
derived into `data/final_closeout/protocol_confirmed.json`; neither record
fabricates missing held-out conversations. The original reference checks on
disjoint items are separate from paired generated-output judgments.
The completed final round separately provides paired actual-output ratings.
`python -m scripts.sync_final_reviews --reproduce` verifies their shared events;
`python -m scripts.report_final_human_evaluation` regenerates agreement, rating
counts, the paper table and the confirmed-plan record. No calibrated LLM judge
is claimed.

## Other reproducible checks

### Continuing the original memory study

The original frozen extraction/action study can be reproduced without the new round.
For the separate final round, each student uses their personal `/final` link.
`python -m scripts.sync_final_reviews` reads the authenticated hosted export on
the owner's laptop. `--reproduce` rechecks saved shareable evidence offline when available.
Use `python -m scripts.check_memory_scenarios --audit-development` to check source
alignment and measure the approved tokenizers' actual input lengths.

The historical full-history helper omitted source-message timestamps. This made
relative expiry ambiguous. Its saved outputs remain in `results/a4_closeout/`
for audit and are not used for model selection. The model-free request audit is
`python -m scripts.audit_memory_time_context`.

The separate corrected development version is registered in
`data/memory_development_v3/study.json`. It displays source and question times,
uses code to resolve literal day periods, and never reads gold labels to construct
the model request. Its context capacity and transport timeout also differ from
the historical capture, so their score difference is not an isolated prompt effect.
The first timed layout was cancelled before any completed observation because question-specific facts preceded the complete history. Version 3 puts those facts beside the final question, allowing reuse of the unchanged history prefix. The earlier registration and cancellation audit are preserved.
Run candidates sequentially on the inference laptop after verifying the committed
registration and approved local model digests.

```powershell
python -m eval.development_author_format run --model qwen
python -m eval.development_author_format run --model alif
python -m eval.development_author_format report
```

The v3 rows and call logs remain in `results/a4_memory_v3/`, separately from older
captures. The report checks the original per-language model gate. Only actually
accepted development versions can run. Missing human checks cannot be filled by
the runner, and development probes are not held-out memory results.

The active correction is now `data/memory_development_v4/study.json`, with output
under `results/a4_memory_v4/`. The author-linked Alif inference notebook uses an
Alpaca envelope and the approved tokenizer adds a begin-of-text token. The v3
generic-role Alif capture was stopped and preserved in its original directory.
Version 4 changes only Alif's serialization. It reuses the exact unchanged Qwen
observations, including failures, with per-row provenance, then completes the
newly accepted Urdu versions. Its trace logs include the Alif envelope hash.
The raw transport's `plain_roles` configuration names the role-labelled input;
the actual outer envelope is identified by the study and prompt-version suffix.
No held-out labels or questions are changed to obtain a better score.

On the inference Windows laptop, `scripts/run_author_development.ps1` runs both
candidates sequentially and requests awake time only while the script runs.
Do not also start an older queue. The earlier local queue was cancelled for this
separate registration. The author's notebook is read as source and is never
executed by the project.

`python -m eval.run_memory_pilot` performs preflight. Add `--run` only after
the model, student plan decisions, checked held-out scenarios and committed freeze
meet the original protocol, and the pilot's retained-context time representation
has been registered and verified. Failed requests remain in the observations.

### Accepted-development compaction calibration

The separately registered `data/retained_development_v1/study.json` fixes a small
engineering calibration on an already accepted matched development story. It
uses the production Qwen candidate and retains every failure. It neither selects
a model as passing the original gate nor substitutes for the missing held-out
pilot. Its M0 rows reuse identical recorded requests with explicit provenance.
Its summaries vary across the confirmed seeds while probe settings stay fixed.
Raw responses are retained, and an identical complete request replays its saved
response after interruption. Timing summaries count actual new model calls.

```powershell
python -c "from eval.retained_development import verify; verify()"
# On the original inference laptop, inspect its durable capture journal:
python -m eval.retained_development report
# On any checked source checkout, after the shared calibration is complete:
python -m scripts.analyze_retained_development
# Only on the approved local inference laptop, with no other evaluation active:
python -m eval.retained_development run
```

The scorer uses only shared files, without private databases or tokenizers. The
capture `report` command reads the inference laptop's journal and makes no model
request. The checked source,
observation rows and actual response/call logs are shared under
`results/a4_retained_development/`. Before any output exists, the registration
records intent only. `scripts/run_retained_after_development.ps1` can wait for
the existing parent process and run this calibration sequentially, requesting
awake time for its lifetime. Never launch another queue beside an active one.

### Engineering and deployment

```powershell
python -m scripts.verify
docker compose config --quiet
docker compose up --build -d
```

The first command uses controlled software fixtures, not real-model benchmarks.
The latter command needs Docker Engine, the local `.env`, and an already running
Ollama service with approved assets. It does not pull a new model. See the
deployment runbook for the inference prerequisite and public availability gap.

`python -m scripts.verify_a4_reproduction` creates a separate committed-source
clone and checks the freeze, model-free CSV and paper tables against the included
outputs. It reuses the current Python environment; it is a clean-source check on
this laptop, rather than a claim of verification on a second physical machine.

The pitch PDF contains snapshots of Artifact Tool's rendered slides. The PPTX
retains editable text, tables and a chart with an embedded data workbook. This
viewing-PDF fallback avoids the local vector exporter's missing browser Worker;
it does not replace the editable presentation.

The paper builder records hashes of the LaTeX source, template, generated tables
and local assets in `results/a4/paper_build.json`. Text hashes use canonical LF
newlines so a Windows checkout is portable. Visual-QA recording and ZIP packaging
refuse a changed source tree or PDF. After changing a result table, rebuild the
paper and inspect its newly rendered pages before packaging.
