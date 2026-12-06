# Agent onboarding for Anchor

Read `knowledge/README.md`, `knowledge/HANDOFF.md`, `knowledge/STATE.json` and
`docs/A4_REPRODUCIBILITY.md` before changing this project. The user wants teammates
to understand and run the same work on their own laptops. Explain choices in
plain language and preserve honest evidence.

## Current authority and scope

- The owner explicitly resumed finalization and requested that all shared work
  reach GitHub's `main` branch. Preserve Musa's historical handoff and experiment
  checkpoints. The original scope and the instruction not to involve the supervisor stand.

- Follow the official Assignment 4 brief/rubric. This is the R&D Product track:
  working product, AI evaluation, research paper, reproducibility and pitch.
- The owner now authorizes Abdullah's actual submitted reviews too. Keep the
  earlier two-reviewer freeze and observations intact. Create a separate version
  for the expanded three-member analysis. Never copy one person's answers into
  another person's name or infer independent agreement from disjoint reviews.
- The owner has now closed human collection again: use the genuinely completed
  forms and request no further checks. The final round supplied development
  acceptances and paired output ratings, not held-out memory conversations.
  Do not reuse answers under another person's name or count drafts as accepted.
  Complete machine work and packaging from valid available evidence, disclosing
  the missing original-study evidence and never fabricating its completion.
- Zaeem and Musa have now confirmed the original research plan in actual final
  review events. The derived active plan is `data/final_closeout/protocol_confirmed.json`.
  Preserve the earlier unapproved draft in `data/protocol.json` as history.
  Plan approval does not supply held-out memory scenarios or waive model gates.
- New model/dataset downloads, paid services, accounts/tokens, external sends and
  submissions require explicit user approval. The current owner authorized the
  two documented local model/tokenizer downloads, local commits, the private-code
  temporary Cloudflare demo, and ongoing GitHub pushes of shared project work.
  That does not authorize uploading secrets, model weights or private databases.
- The owner stopped standard Google Cloud setup after seeing a payment prompt.
  Do not resume it, enable billing or enter payment details. Existing Google
  adapters stay disabled until an explicitly agreed free setup or scope decision.

## Evidence and implementation rules

- The active full-history development check is now
  `data/memory_development_v4/study.json` / `eval.development_author_format`.
  Alif uses its author's linked Alpaca envelope with explicit BOS. Earlier
  generic-role Alif rows remain preserved; unchanged Qwen rows are reused with
  per-row provenance. Do not resume the superseded v3 queue or overwrite its data.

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
