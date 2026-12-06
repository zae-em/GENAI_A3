# Musa to do - Anchor final assignment handoff

**Handoff snapshot.** The owner subsequently resumed work on `main`. For current
progress, review [the knowledge base](knowledge/README.md) and [the evidence
checklist](docs/A4_CHECKLIST.md). The stopped-run counts below describe the handoff.

Zaeem explicitly stopped the work and asked Musa to continue. **Keep the original
scope. Do not contact the supervisor or infer a reduced scope. Do not pay for a
service, enable billing, or enter payment details.**

This file describes the actual unfinished state. A prepared interface, mock test
or partial inference log is not a completed human review or a live integration.
Read `AGENTS.md`, `knowledge/README.md`, `knowledge/HANDOFF.md`,
`knowledge/STATE.json` and `docs/A4_REPRODUCIBILITY.md` before editing.

## Start here on Musa's laptop or agent

```powershell
git clone --branch main https://github.com/zae-em/GENAI_A3.git
cd GENAI_A3
```

If already cloned, switch to `main` and pull after preserving any local work.
Read `knowledge/TEAM_SETUP.md` and `knowledge/PASTE_TO_YOUR_AGENT.txt`.

The root `review_cloud/` folder contains the sanitized review-app source,
including the latest unfinished final-review UI. On Zaeem's laptop, the original
managed Sites checkout is `cloud-review/` (a separate Git repository). The mirror
excludes provider config, credentials, databases and `node_modules`.

Model weights, tokenizers, `.env`, access codes and private databases are not in
GitHub. New downloads and credentials need explicit owner approval. Do not ask
anyone to paste passwords or tokens into chat or commit them to the repository.

## Already implemented in this finalization

- Task editing, completion, reopening and soft deletion, with stale-edit/version checks.
- Free-text rule edit proposals. The original rule remains active until the new
  interpretation is confirmed; cancellation and stale-edit conflicts are handled.
- Append-only audit events for rule/task/Calendar/external-action mutations, a
  per-user hash chain and a History UI. Audit starts at installation; older history
  is not fabricated. A database administrator remains outside the app boundary.
- Gmail and Google Calendar adapters, local desktop OAuth helper, explicit send/
  publish confirmations, current-rule and content-hash rechecks, persisted
  duplicate-attempt protection, and conservative unknown-delivery handling.
- Free email `.eml` and calendar `.ics` exports. **Exports do not send mail or
  create a remote calendar event.** Google account integration is still unverified.
- Database migrations `f1a4c6d8e901` and `f2a4c6d8e902`.
- Isolated workflow tests for editing, history protection, account boundaries,
  duplicate sends, changed rules, uncertain receipts and export formatting.

The last complete saved engineering run is `results/verification.json`. Focused
export/API/Google-fixture tests passed after that run, but the full suite must be
run again on the final source. Those tests use fixtures, not a live Google account.

## Work stopped in progress

See `results/a4_closeout/STOP_STATUS.json` for code-counted progress. The owned
memory-development runner and local review preview were stopped at Zaeem's request.
Completed checkpoint rows were preserved and parse correctly. The development
model check is incomplete. No held-out memory study has run.

The partial development log contains a recorded `ModelUnavailable` failure.
Inspect its cause and the private local model log before resuming. The resumable
runner preserves failures and skips completed pairs; do not silently overwrite
that row. Any deliberately repeated development measurement needs a separate,
documented output version.

The existing frozen short-component comparison remains complete and unchanged in
`data/available_eval/` and `results/a4/`. Do not alter its inputs, prompts or saved
observations to improve scores. It does not answer the long-memory research question.

The final review UI is **not published**. Its first build succeeded before the last
protocol revision; the later rebuild failed because the running Windows preview
held `cloud-review/dist` open. The preview is now stopped. Rebuild before deployment.
TypeScript and isolated service tests passed; browser QA of the new UI is pending.

## Finish the necessary human review

The owner explicitly reopened only the necessary final checks by **Zaeem and
Musa**. Use their genuine individual submissions. Abdullah's reviews stay excluded
from the current analysis; retain the registered group and historical records.
The earlier anonymous reader ID was withdrawn and is not a real reader signoff.

Prepared data and code:

- `data/final_closeout/review_batch.json`
- `data/final_closeout/protocol_proposed.json` - original scope, not yet human-approved
- `scripts/prepare_final_closeout_review.py`
- `review_cloud/app/final/`, `review_cloud/app/api/final-review/`
- `review_cloud/lib/final-review.ts`, `review_cloud/tests/final-review.test.ts`
- New bounded D1 index migration `review_cloud/drizzle/0001_sharp_rage.sql`

`results/a4_closeout/review_preparation.json` gives exact card/assignment counts.
This stage contains missing **development** memory checks, both students' ratings
of the same actual AI email outputs, and confirmation of the original research
plan. **It does not contain the missing held-out memory dataset.**

The earlier smaller-pilot proposal is only an unpublished archive at
`data/final_closeout/unpublished_proposal_archive.json`. Do not use it: Zaeem
reaffirmed the original scope. The active proposed plan retains the original
scenario/seed counts, memory budget, full-history gate and prior effect threshold.

To finish the UI and publish:

- Work in the original Sites checkout when using Zaeem's laptop. On another
  laptop, obtain legitimate owner/editor access and use the Sites source workflow;
  do not treat the mirror as already connected to the hosted project.
- Retain Site ID `appgprj_6b12a6b0d324819181fe21e415bc0520`, existing D1 binding
  `DB`, audience and historical records. Current hosted version is the old review
  interface; the new final route must not be claimed live before deployment.
- The existing live review site is
  `https://anchor-review-team23i.lastingheather512.chatgpt.site`.
- Review-app checks, from its source directory:

```powershell
node --experimental-strip-types --test tests/final-review.test.ts tests/review-service.test.ts tests/review-ui-state.test.ts
.\node_modules\.bin\tsc.cmd --noEmit
```

- Use the installed Sites skill for build/package/publish; it handles source
  authorization and applies the pending schema migration. Renew short-lived source
  credentials through Sites tools, keeping them in memory/stdin. Do not print or save them.
- Do not run a production-build preview against `dist` during a rebuild on Windows.
  Stop the owned preview first, rebuild, then start it for QA if needed.
- Check the phone layout, card navigation, saved-state restoration, draft isolation,
  hidden proposed memory keys before the student's original answer, and independent
  output ratings. Use isolated fixtures for test submissions, never real students' names.
- Only after verified publication, prepare private links under `/final` for Zaeem
  and Musa using their existing authorized personal keys. Owner-local keys/export
  access are in `private/cloud_review_access.json`; they are intentionally absent
  from GitHub. Obtain access legitimately; do not share the export key publicly.
- Each student must actually read the assigned language. Acceptance requires real
  meaning, negation, time/value and wording checks. Never auto-accept flagged items.
- Build a sync/analysis path for the new `a4-final-closeout-02` event phases. The
  existing `scripts/sync_cloud_reviews.py` handles the old round and is not sufficient.
  Preserve original independent ratings, validate source hashes and actual identities,
  and compute agreement (including undefined kappa when ratings are constant).
- Populate `data/final_closeout/accepted_dev.jsonl` and
  `accepted_dev_evidence.json` only from actual accepted submissions. The new
  development runner checks their hashes and cloud event IDs.

## Complete the research and AI evaluation

Resume the accepted-data development check; it skips completed checkpoint pairs:

```powershell
python -X utf8 -m eval.run_memory_development --model qwen
python -X utf8 -m eval.run_memory_development --model alif
```

Run model candidates sequentially on this CPU laptop. Do not start duplicate
runners writing the same checkpoint. Approved model aliases, tokenizer locations
and earlier asset hashes are documented in the repository. Resume after the new
development acceptances to fill the currently missing language coverage.

Then:

- Complete the full-history development comparison in every planned language.
  Do not call the current partial check a passed gate or a controlled model winner.
  If neither candidate passes the original threshold, report failures and obtain
  a real student decision about proceeding; do not silently waive the gate.
- Obtain actual acknowledgment of the original protocol. Keep the previously
  chosen smallest worthwhile difference; do not choose it after seeing results.
- Author the missing held-out memory scenarios and matched language versions,
  including correction, revocation, expiry and difficult cases. These are not yet
  prepared. Have every item genuinely checked, then freeze source/config/prompt
  hashes and commit the new manifest before final inference.
- Run full history, summary-only and summary-plus-ledger conditions with the
  planned repeated summary seeds, equal memory budgets and recent-turn controls.
  The original methods are in `eval/run_pilot.py` and the protocol. Prepare a
  reliable resumable final runner; the new checkpoint runner is development-only.
- Keep the existing frozen experiment intact. Any caching must key the exact
  model/prompt/settings/input; log cache reuse and never replace failed test rows
  after tuning prompts on the same held-out cases.
- Report means/SD, scenario-clustered paired intervals, appropriate exploratory
  significance, full-history coverage, failures and the prior language contrast.
  Use `eval/stats.py` for pilot-based sample planning; a main study needs new
  scenarios and real review, not copied pilot rows.
- Complete generated-text quality/hallucination evidence and robust/noisy/
  out-of-scope/prompt-injection tests. Existing software fixtures do not establish
  model quality. Existing email-output ratings do not replace summary evaluation.
- Measure deployed latency/failures and cost per request. Keep zero metered local
  API fees separate from unmeasured electricity, equipment and internet costs.

## Finish free email and Calendar integration

Standard Google Cloud setup was stopped when Zaeem saw a payment prompt. No
billing, payment information, Google client JSON or OAuth tokens were created by
the agent. Do not resume the payment/standard Cloud setup. Existing direct Google
adapters remain disabled by default and the public shared demo blocks external writes.

The original email/Calendar scope is still required; no removal was approved.
Free `.eml`/`.ics` exports are implemented as a useful fallback, but they are not
evidence of automatic Gmail sending or a remotely created Calendar event.

A possible free implementation route is a **new, separate Google Apps Script
bridge** using built-in MailApp/Calendar services and a private signed request.
This bridge is **not implemented, created, authorized or deployed yet**. It must
not modify the unrelated ABSA Apps Script. Prepare and test it first, then obtain
explicit owner approval before creating its signing credential/deployment or
granting account permissions. Avoid Cloud billing and paid services entirely.

Whichever free route is agreed, preserve separate human send/publish confirmation,
current rule/ownership/content checks, durable receipts and uncertain-delivery
handling. Obtain approval for the exact destination/content and Calendar event
before any real external test. Fixtures alone are not live service evidence.

## Verify the current product and deployment

- Back up the local DB privately before migrations. Do not distribute private DBs.
- Re-run `python -m scripts.verify` on the final source and verify the frozen
  original inputs with the command below. Update real engineering evidence.
- Apply migrations and restart the isolated demo after code changes. The running
  backend was restarted for editing/Google-adapter changes, but the latest export
  routes still need that restart. On Zaeem's laptop:

```powershell
.\scripts\restart_a4_demo.ps1 -PublicProfile
```

- The public profile deliberately disables Google writes. Use a separately
  authorized local profile for a real connected-account test.
- Check actual frontend/backend/AI/database flows, rule edits, task lifecycle,
  history, reminders and difficult/error cases. Keep all demo content fictional.
- Verify Docker Compose startup, hosted CI and provider failures after final changes.
- Check the actual product link. The old temporary Cloudflare link needs Zaeem's
  laptop and connector awake, may expire, and is not durable cloud inference.
  The review website is separate and cannot be substituted as the product link.
- Ensure instructor repository/demo access during assessment. Never upload the
  raw private inference endpoint, access code or account credentials publicly.

```powershell
python -c "from eval.run_reviewed import verify_freeze; verify_freeze()"
python -m scripts.verify
```

## Finish documents, GitHub and the actual submission

- Update architecture, README, AI card, declaration, runbook, API schema and plain
  user/viva guides for the actual final behavior and evidence.
- Update `scripts/build_a4_docs.py` and `scripts/build_a4_status_handout.py`; their
  older hardcoded completion/gap text must not override today's implemented features.
- Rebuild the research paper from actual final results, retaining weak or negative
  findings and limitations. Open every new reference before citing it. Render and
  inspect every final page. Keep the R&D conference-template/page requirement.
- Update the editable pitch/Lean Canvas, real demo images and script-derived costs.
  Render/inspect all final slides. The existing paper/pitch/ZIP are older snapshots.
- Record only genuine student work/review and prepare every registered member for
  the live demonstration/viva. AI-authored commits remain under Codex, not a
  student's name. Do not copy Zaeem's reviews into Musa's or Abdullah's name.
- Work through every official checklist item and every original Section 13 line,
  attaching real evidence. The official rubric is for manual student/evaluator use;
  do not invent scores, signatures, attendance or contribution percentages.
- Preserve the original Assignment 3 ZIP. Preserve the currently published
  Assignment 4 ZIP as an older snapshot before producing a new release. Its
  verification is `dist/assignment4_package_verification.json` on Zaeem's laptop.
- Commit and push shared source/evidence on `main`, scan staged
  bytes and full history for secrets, and verify CI. Rebuild/verify the final ZIP
  and its model-free reproduction after the evidence is complete.
- Publish a clearly labelled new GitHub asset if needed. Submit to the course
  portal only on explicit instruction; no portal submission has been performed.

## Important safety and evidence boundaries

No paid services. No fabricated human acceptance, output ratings, papers, results,
contributions or approval records. No new assets/accounts/tokens or external
messages without the required approval. No changes to the unrelated ABSA project.
Do not mark the whole assignment ready while real research/account/human evidence
is still missing. Resume from the preserved checkpoints rather than restarting or
silently changing the earlier frozen work.
