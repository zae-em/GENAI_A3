# Anchor final handoff

Latest owner direction: Colab-only inference. The local pilot queue has been
stopped and the model unloaded; preserve its observations and timeouts and never
resume the laptop fallback. Browser control is restored. Live inspection of the
owner's signed-in Chrome Colab confirmed the T4, correct Ollama/model manifest,
and existing GPU setup report. Original verification failed because config.json
was omitted from the cloud download list; repeated bootstrap also overwrites a
running executable. The separate orchestration helper
`scripts/publication_cloud_resume.py` restores that approved, hash-pinned metadata
and reuses the server. It must not edit frozen source or merge CPU/GPU timings.
Read `publication/STATE.json` for the latest actual capture state; the older
waiting-for-access statements below describe earlier checkpoints.

Current publication pilot: the owner approved the official EAL development
download. See `publication/pilot_v1/README.txt`, `data_audit.json` and the frozen
`registration.json`. The new source is `research/pilot_v1/`; acquired reference
code is under `third_party/eal_development`. A limited local faithful-state
control is complete. The primary memory comparison has not run. The laptop
has no NVIDIA GPU and the computer-control tools failed to initialize; a pinned
free-GPU notebook is prepared. Cloud-location model/runtime downloads were
explicitly approved in `publication/pilot_v1/cloud_authorization.json`. The owner
reports that the pinned Colab notebook is running. This is an owner report,
not a live connection or verified completion; see `cloud_launch.json`. Do not
start a duplicate capture. The agent is waiting for the expected downloaded ZIP.
Do not claim a research result from setup validation. Import the actual downloaded
ZIP with `python -m scripts.receive_publication_results --archive <path>`; it
verifies the frozen protocol, preserves raw logs and rescores actual proposals.

**New owner direction: independent publication.** University grading and supervisor
involvement have ended. The current team is Zaeem, Abdullah and Musa. Continue from
`publication/STATE.json`, `publication/research_plan.json`, `publication/sources.json`
and `publication/RESEARCH_PLAN.html`. Existing assignment results remain historical;
the new paper has no new empirical results yet. The current work is a literature
and dataset-fit audit, not a resumed cancelled study or reopened review round.

The deeper focused review is `publication/literature_verdict.json`, rendered as
`publication/PUBLICATION_VERDICT.html`. ARCBench, EAL-Bench, query-critical
filtering and derived-memory-control work substantially overlap the broad idea.
EAL-Bench is now the preferred primary data candidate, with synthetic permission
labels and an explicit original-materials licence. Acquisition still needs
approval and no local compatibility has been demonstrated. Proceed only with a
justified replication/extension pilot, not a claim that the earlier sparse-store
limitation establishes a new field-wide gap. The course evidence is unchanged.

Update after the owner's sequential-module request: extraction and agent reports
are under `results/a4_modules/`. A new, separately registered bilingual memory
development module uses only already accepted Zaeem/Musa English and Urdu items.
The first attempt copied filler until its output cap and produced invalid JSON;
that failed partial capture is preserved. The active bounded revision is
`data/memory_module_v2/study.json` / `eval.memory_module_bounded`. Its registered
capture and scoring are complete; see `results/a4_modules/memory_bounded/scored.json`.
Do not start another capture or replace its failures. Both compacted modes have
the same mean accuracy on each language version. The saved Urdu summary timeout
propagates across its questions and is replayed across conditions, not rerun.
The historical cancelled studies below remain closed, collection stays closed,
and this development-only comparison does not complete the original held-out study.

Use `main` and read the actual `knowledge/STATE.json`, evidence checklist and
package manifest. The owner wants the remaining authorized work completed with
no further human checks. Do not ask for more forms or fabricate missing evidence.

The latest owner-supplied AGENTS.md restricts the final component analysis to
Zaeem and Musa's actual accepted records in `data/available_eval/`. Their complete
observations are in `results/a4/`, scored by `scripts/analyze_a4.py`. Abdullah
remains a registered member; his genuine records and the separate expanded
capture stay historical, excluded from final claims. Do not erase either freeze,
copy answers between people or invent independent agreement from disjoint items.

The final forms are complete. Actual paired ratings of the same generated drafts,
supplemental Urdu development acceptances and historical plan decisions are
preserved in `results/a4_closeout/` and `data/final_closeout/`. They do not supply
held-out memory conversations or an external reader's signoff. The original full
study is not approved under the current instruction. No current original-study
gate is waived by earlier decisions or collection closure.

The incomplete timed candidate capture was stopped, and the queued retained-clock
calibration cancelled before inference, because matched Roman Urdu development
records depended on excluded reviews. See `results/a4_closeout/final_scope_audit.json`.
Preserve all registrations, completed predictions and failure rows. Do not resume
`run_author_development.ps1`, `run_retained_after_development.ps1`, superseded
queues or a held-out pilot under this scope. The retained-clock helpers and
controlled software tests remain preparation, not measured memory evidence.

Windows recorded a battery-triggered overnight low-power interval. The historical
request affected by it retains its actual prediction and raw wall-clock latency.
The audit is `results/a4_closeout/overnight_interruption.json`. The completed
component comparison predates the interruption; do not mix those timing datasets.

The product implements visible confirmed rules, expiry/replacement/revocation,
task lifecycle, reminders, guarded drafts, approval rechecks, audit and exports.
Live Gmail/Calendar credentials and delivery are deferred onsite by the owner.
Do not resume the cancelled Google Cloud billing flow, contact the supervisor or
send an email/event. The private-code Cloudflare demo is authorized but temporary;
read `docs/TEAM_ACCESS.md` for its current issued hostname. It needs the laptop
awake. Never put its code, .env, private keys, runtime databases or weights in
GitHub or the ZIP. Keep `app/models/` source tracked.

The owner approved the documented local model/tokenizer downloads, honest Codex
commits and ongoing pushes of shared work to GitHub main. Other model/data
downloads, paid resources, accounts/tokens, external sends and course submission
require explicit authorization. The unrelated ABSA project must not be edited.

Final artifacts include paper PDF/LaTeX, editable pitch/PDF with Canvas, AI card,
declaration, source/evaluation evidence, reproducibility instructions and every
rubric/Section 13 evidence line. No scores, signatures, attendance, student code
commits or contribution percentages are fabricated. The final archive is an
available-evidence package with disclosed gaps, not certification that the full
original study or every marking criterion is complete. Keep the old A3 ZIP intact.

Useful model-free commands:

```powershell
python -m scripts.verify
python -m scripts.analyze_a4
python -m eval.inspect_robustness
python -c "from eval.run_reviewed import verify_freeze; verify_freeze()"
python -m scripts.sync_final_reviews --reproduce
python -m scripts.report_final_human_evaluation
python -m scripts.verify_a4_reproduction
```

Rebuild the paper after changing any generated table and visually inspect every
final rendered page. The packager refuses dirty source, a mismatched paper/pitch,
unverified reproduction or changed historical observations. Commit AI-authored
changes under Codex, not a student's identity.
