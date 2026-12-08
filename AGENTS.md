# Agent onboarding for Anchor

## Active phase: independent research publication

The owner's latest instruction ends the university/graded project as an active
objective. The current objective is an independent paper developed by Muhammad
Zaeem, Muhammad Abdullah Masood and Muhammad Musa Khan. Do not involve or contact
the former supervisor, add the supervisor to the new paper, or use course marks,
rubrics, demo checklists or supervisor approval as publication gates.

Read `publication/STATE.json`, `publication/research_plan.json` and
`publication/sources.json` after the onboarding files below. The research question
is provisional until the closest-work and dataset-fit checks are complete.
Published benchmark discovery and licence inspection are authorized. The standing
permission requirement still applies before downloading datasets/models, creating
accounts/tokens, using paid services or sending/submitting anything externally.

The owner explicitly approved the selected EAL-Bench development download. The
registered development pilot is `publication/pilot_v1/registration.json`, with
unchanged upstream reference files under `third_party/eal_development` and an
adapted driver under `research/pilot_v1`. Its inference source and inputs are now
frozen. Preserve every physical call and failure. New source revisions need a
separate registration; never change this version to improve observed scores.
The limited local faithful-state control is complete. The primary memory
comparison has not run. The owner subsequently approved the free Colab GPU setup
and the disclosed cloud-location model/runtime downloads; see
`publication/pilot_v1/cloud_authorization.json`. Browser control has been restored
by recreating verified missing runtime-owned temporary folders. The GPU notebook uses a
separate output directory and must not mix CPU/GPU timing. No held-out publication
test or author event-sourcing comparison is complete. Keep the original review
round closed and do not claim a paper result from setup validation.

The owner subsequently rejected laptop inference and explicitly required Colab.
The local queue was stopped and its model unloaded. Its completed calls and
timeouts remain historical; do not resume `scripts/run_publication_pilot_local.ps1`.
See `publication/pilot_v1/local_stopped.json`. Live Colab inspection confirmed the
original GPU setup, a repeated-extraction Text-file-busy error, and omitted frozen
tokenizer metadata. `scripts/publication_cloud_resume.py` repairs setup and exposes
progress without altering frozen inference source or relaxing model/hash gates.
Keep CPU/GPU captures and timing separate and preserve every completed call.

The assignment rules and evidence below remain historical reproduction rules.
Keep their frozen prompts, accepted cohorts, raw observations, failures and ZIPs
intact. Do not relabel old development results as new publication test evidence.
All three members can perform new research; record actual work without copying
past reviews, inventing contributions or changing the archived reviewer cohort.
The old review round remains closed. No new human collection is started by a
literature/dataset search. Any new publication study needs its own protocol,
data provenance, source/config freeze and honest evaluation.

Read `knowledge/README.md`, `knowledge/HANDOFF.md`, `knowledge/STATE.json` and
`docs/A4_REPRODUCIBILITY.md` before changing this project. The user wants teammates
to understand and run the same work on their own laptops. Explain choices in
plain language and preserve honest evidence.

## Historical assignment authority and scope

- The owner explicitly resumed finalization and requested that all shared work
  reach GitHub's `main` branch. Preserve Musa's historical handoff and experiment
  checkpoints. The original scope and the instruction not to involve the supervisor stand.

- Follow the official Assignment 4 brief/rubric. This is the R&D Product track:
  working product, AI evaluation, research paper, reproducibility and pitch.
- The latest owner-supplied AGENTS.md restricts final analysis to actual accepted
  Zaeem/Musa records in `data/available_eval/`. Exclude Abdullah's reviews from
  final claims while preserving his authentic submissions, the historical
  expansion and the registered group. Never copy one person's answers into
  another person's name or infer independent agreement from disjoint reviews.
- The owner has now closed human collection again: use the genuinely completed
  forms and request no further checks. The final round supplied development
  acceptances and paired output ratings, not held-out memory conversations.
  Do not reuse answers under another person's name or count drafts as accepted.
  Complete machine work and packaging from valid available evidence, disclosing
  the missing original-study evidence and never fabricating its completion.
- The original full study is not approved under the latest instruction. Actual
  earlier plan decisions in `data/final_closeout/protocol_confirmed.json` remain
  historical and do not override current scope, supply held-out memory scenarios
  or waive model gates.
- New model/dataset downloads, paid services, accounts/tokens, external sends and
  submissions require explicit user approval. The current owner authorized the
  two documented local model/tokenizer downloads, local commits, the private-code
  temporary Cloudflare demo, and ongoing GitHub pushes of shared project work.
  That does not authorize uploading secrets, model weights or private databases.
- The owner stopped standard Google Cloud setup after seeing a payment prompt.
  Do not resume it, enable billing or enter payment details. Existing Google
  adapters stay disabled until an explicitly agreed free setup or scope decision.

## Evidence and implementation rules

- The owner's later request, "Do the experiments do the modules one by one",
  authorizes the separately registered development-only
  English/Urdu comparison. It uses only `data/available_eval/` and existing local
  assets. The first revision's summary-cap/JSON failure is preserved under
  `results/a4_modules/memory/`. The active bounded revision is
  `eval.memory_module_bounded`, registered in `data/memory_module_v2/study.json`
  with output in `results/a4_modules/memory_bounded/`. Keep cancelled studies closed, request
  no new checks, and make no original held-out or Roman Urdu claim from this run.

- The historical full-history development check is
  `data/memory_development_v4/study.json` / `eval.development_author_format`.
  Alif uses its author's linked Alpaca envelope with explicit BOS. Earlier
  generic-role Alif rows remain preserved; unchanged Qwen rows are reused with
  per-row provenance. It was stopped under the final reviewer restriction; the
  queued retained-development calibration was cancelled before inference. Do not
  resume either queue, alter its registration or overwrite completed data. See
  `results/a4_closeout/final_scope_audit.json`. No new human collection is allowed.

- Do not modify frozen prompts, keys or inference source to improve test scores.
  `data/available_eval/freeze.json` pins inputs; `eval/run_reviewed.py` verifies Git
  blobs. Never overwrite completed observation rows. New studies need a separate
  version and legitimate data authorization.
- The expanded capture has its own `data/available_eval_v2/runner_freeze.json`.
  Corrected development is separately pinned by `data/memory_development_v3/study.json`.
  Preserve both registrations and every completed row. The historical memory
  pilot remains blocked until its retained-context clock representation is repaired
  and registered. The corrected development run does not approve that pilot.
- `scripts/analyze_a4.py` is the authoritative scorer. It corrects the capture
  runner's omitted derived reminder timestamp using code, without altering raw
  output or gold keys. Do not use the raw runner's cached agent success flags.
- Dates, counts, expiry, permissions, statistics and cost arithmetic are code.
  AI interprets language and proposes actions; people confirm rules and drafts.
- Report failures, small samples and absent ratings. Do not invent citations,
  human acceptance, signatures, member contributions or positive results.
- Commit AI-authored work under an honest agent identity, not a student's name.
- Never edit the unrelated ABSA project or its reference Google Apps Script.

## Useful commands

```text
python -m scripts.verify
python -m scripts.analyze_a4
python -c "from eval.run_reviewed import verify_freeze; verify_freeze()"
python -m eval.run_reviewed --out results/a4/reproduction_rows.jsonl
docker compose config --quiet
docker compose up --build -d
```

Inference needs approved assets and a running Ollama service; unit tests and
rescoring do not download a model. Private access codes, `.env`, `private/`,
`runtime/` databases and root `models/` stay off GitHub. The application source
directory `app/models/` must remain tracked.
