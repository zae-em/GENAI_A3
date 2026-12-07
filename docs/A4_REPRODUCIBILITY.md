# Reproduce the available Assignment 4 evidence

The final analysis uses `data/available_eval/` and `results/a4/`: genuine
hash-matching accepted Zaeem/Musa reviews only, under the latest owner-supplied
AGENTS.md. The earlier three-member expansion stays historical. No new human
checks are requested. Actual paired draft ratings by Zaeem and Musa are separate
from reference validation and are included with their source events.

## Regenerate results without inference

From the repository root, install the checked dependencies and run:

```powershell
python -m pip install -r requirements.lock
python -m pip install --no-deps -e .
python -m scripts.analyze_a4
python -m eval.inspect_robustness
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

### New sequential memory module

The owner's later module-by-module request authorizes a separately registered
English/Urdu development comparison on the existing Zaeem/Musa subset. It does
not resume the cancelled registrations below. The first module attempt hit its summary cap; its raw truncated response and failed observations remain preserved. The active revision is `data/memory_module_v2/study.json`, with bounded entries and output, under `results/a4_modules/memory_bounded/`. The selection is the first matching
accepted development story by identifier, never by model score. M0 reuses exact
recorded full-history answers; M1/M2 use the retained-clock core across the
registered summary seeds. This is a development experiment, not the missing
held-out study or a Roman Urdu claim. No new reviews or assets are needed.

```powershell
python -c "from eval.memory_module_bounded import verify; verify()"
# Read progress on the original inference laptop without a model request:
python -m scripts.memory_module_progress
# Only after all shared observations are complete, on any checked checkout:
python -m scripts.analyze_memory_module
```

The original-laptop command was `scripts/run_memory_module.ps1`. Its registered
capture and scoring are complete. Do not restart it to replace a failure. The
shared observations, preparations, raw responses and physical-call logs are under
the active module directory. The scorer verifies these files without private
journals, model weights or a running model service. Earlier checkpoint archives
predate the completed bilingual capture; use the newly verified package.

### Historical memory registrations: do not resume

The final owner instruction excludes Abdullah's reviews and closes collection.
The matched Roman Urdu development records came from that excluded cohort.
The incomplete timed candidate capture was stopped, and the separate retained-clock
calibration was cancelled before inference. See
`results/a4_closeout/final_scope_audit.json`. Registrations and every completed
observation remain preserved; none is a completed held-out memory result or
current model-selection result. The original full-study protocol is not approved
under the current instruction. Actual historical plan decisions remain preserved
without overriding it.

The historical helper omitted source clocks; subsequent registered corrections
and controlled retained-clock software tests are documented in
`docs/MEMORY_CLOCK_METHOD.md`. They do not supply the missing held-out scenarios.
A Windows battery-triggered low-power interval affected a historical request;
`results/a4_closeout/overnight_interruption.json` preserves the actual event times
and raw latency. The completed component comparison predates that interruption.

Only model-free audit commands should be used for those historical captures:

```powershell
python -c "from eval.development_author_format import verify; verify()"
python -c "from eval.retained_development import verify; verify()"
python -m scripts.sync_final_reviews --reproduce
python -m scripts.report_final_human_evaluation
```

The hypothetical retained-development scorer requires complete shared observations
and intentionally refuses this unexecuted calibration. Do not turn its registration
or pending tables into a result. The active main-results command remains
`python -m scripts.analyze_a4`.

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
