# Assignment 4 evidence checklist

This is an evidence index, not the official rubric score form. No self-scores, signatures, attendance or human ratings are fabricated. The official form is left for the students/evaluator.

Current experiment status: **COMPLETE LIMITED COMPARISON**.

| Check | Requirement | Evidence status | Finding | Evidence |
|---|---|---|---|---|
| A1 | Track and scope | PARTIAL | R&D track and original approval reported by the user; limited component evidence does not establish the original memory claim | docs/authorizations.json; paper source |
| A2 | Submission material | PRESENT | Paper/source, code/evidence, documentation, pitch and declaration; final packaging follows completed observations | submission/a4/; results/a4/ |
| A3 | Repository and deployment access | PARTIAL | Latest passive health check failed; use the local demo while public access is unavailable; instructor access and evaluation-period availability remain unverified | docs/TEAM_ACCESS.md; results/a4/availability_check.json; results/a4/github_status.json |
| A4 | Team attendance | UNVERIFIED | Original registered group retained; attendance/viva are live human events | Original group declaration; no attendance fabricated |
| B1 | Core product features | PARTIAL | Task lifecycle, confirmed rule edits, audit history, reminders and email/calendar file exports implemented. Live account delivery is deferred to the team onsite. | docs/A4_SCOPE_AUDIT.md; app/; web/; product_check.json |
| B2 | End-to-end integration | PARTIAL | Real-model frontend/backend/database smoke; earlier full draft/reminder/compaction workflow and consented generic external setup test; no new external send invented | results/workflow_check.json; results/notification_integration.json; results/a4/product_check.json |
| B3 | Feedback and scope | PARTIAL | User-approved rename/integration changes; no additional supervisor feedback supplied; narrower evidence disclosed without claiming original study success | docs/INTEGRATION_CHANGE.md; paper limitations |
| B4 | Error handling | PRESENT | Schema/source checks, clarification, guarded actions, approval recheck, auth and outage tests; explicit one-off action path | tests/; results/verification.json; product_check.json |
| C1 | Git history and collaboration | PARTIAL | Honest agent commits and shared branch/PR; meaningful actual student-authored code history is not manufactured | Git history; AI declaration; GitHub status |
| C2 | Containers and startup | PRESENT | Pinned application dependencies; actual isolated Compose migration/backend/web/scheduler startup and inference-asset reachability checked; host Ollama is an explicit prerequisite | Dockerfile; docker-compose.yml; docker-compose.smoke.yml; results/a4/compose_verification.json |
| C3 | Configuration and secrets | PRESENT | Environment settings, ignored credentials and private routing; staged/history scan covers known project secrets | results/a4/secret_scan.json; .gitignore; .env.example |
| C4 | Automated testing and build | PRESENT | Pipeline defined; local lint/tests passed; only an actual remote success can certify the hosted pipeline | .github/workflows/ci.yml; results/verification.json; github_status.json |
| C5 | Public product | PARTIAL | Earlier protected UI and saved-task checks are preserved; Latest passive health check failed; use the local demo while public access is unavailable | results/a4/public_demo.json; results/a4_closeout/public_demo_history.json; results/a4/availability_check.json; docs/TEAM_ACCESS.md |
| C6 | AI observability | PRESENT | Actual model/prompt hashes, config, tokens, latency/errors, guard/approval outcomes; zero API fee separated from unknown economic cost | app/llm/client.py; app/api/main.py; results/a4/model_calls.json |
| D1 | Held-out data | PARTIAL | Accepted smaller component subsets with explicit selection justification; no held-out memory test or independent external reader | data/available_eval/; freeze.json |
| D2 | Metrics | PRESENT | Code-computed exact fields, F1, validity, tool/argument/approval/permission, failure, latency and clustered comparisons | scripts/analyze_a4.py; main_results.csv; analysis.json |
| D3 | Alternatives | PARTIAL | Extraction E0/E2 and agent A0/A1; separate bilingual development memory module complete; historical candidate capture stopped and queued calibration cancelled by current reviewer scope; original held-out compaction study absent | data/available_eval/config.json; results/a4_memory_v4/; results/a4_retained_development/ |
| D4 | Error analysis | PRESENT | Actual failures grouped by code-derived cause, with 71 distinct failed items currently recorded; future fixes do not tune this frozen test | results/a4/errors.json; analysis.json |
| D5 | Safety and hallucination | PARTIAL | Frozen quoted-injection, hypothetical, informal-wording and ambiguous-time slices plus literal email/address grounding. Open-ended factual quality remains unmeasured. | eval/inspect_robustness.py; results/a4_closeout/robustness_and_grounding.json |
| D6 | Two-person generated-output ratings | PRESENT | Final-round paired outputs received: 6. Actual agreement and ordinal rating distributions are computed from the completed private responses. | scripts/report_final_human_evaluation.py; results/a4_closeout/human_evaluation.json; final_review_sync.json |
| D7 | Latency and cost | PARTIAL | Actual local CPU median/percentile/failure logs and metered API fee; total economic cost and public-load benchmark unmeasured | analysis.json; model_calls.json; cost_plan.json |
| E1 | Question and related work | PARTIAL | Focused limited component question and verified narrow primary-source claims; original memory question remains unanswered | paper/main.tex; results/a4/references.json |
| E2 | Experimental design | PARTIAL | Committed freeze, alternatives and grouped disjoint component splits; separate bilingual development memory module complete; queued development calibration cancelled under current two-reviewer instruction; original held-out conversation pilot absent | freeze.json; config.json; eval/run_reviewed.py; results/a4_retained_development/ |
| E3 | Results and interpretation | PRESENT | Split mean/SD and clustered paired intervals/sign randomization; explicit selected-sample and negative-result limits | analysis.json; paper generated tables |
| E4 | Paper format | PRESENT | Genuine IEEEtran conference template; final page count and visual evidence recorded separately | results/a4/paper_build.json; paper source/PDF |
| E5 | Reproducibility | PRESENT | Source, hashes, accepted data, raw observations, configs and table regeneration; model weights require separate approved access | docs/A4_REPRODUCIBILITY.md; repository and package manifest |
| F1 | README | PRESENT | Setup, local/Docker commands, current evidence and public access limits | README.md; knowledge/TEAM_SETUP.md |
| F2 | Architecture | PRESENT | Diagram, components, data records and AI-versus-code authority | docs/A4_ARCHITECTURE.md; paper system figure |
| F3 | AI card | PRESENT | Model versions, data, task evidence, limits and safeguards | docs/A4_AI_CARD.md; results/a4/environment.json |
| F4 | Pitch and Lean Canvas | PRESENT | Editable pitch with planned speaking time, costs/funding assumptions, competition/team and updated Canvas appendix | scripts/build_a4_pitch.mjs; results/a4/pitch_build.json |
| G1 | Live demonstration | UNVERIFIED | Workflow evidence and failure guidance prepared; actual presentation by all members is not fabricated | docs/A4_VIVA_GUIDE.md; product smoke evidence |
| G2 | Individual viva | UNVERIFIED | Knowledge base and explanations prepared; actual understanding and contribution remain each person's responsibility | knowledge/; docs/A4_VIVA_GUIDE.md |

## Original specification Section 13: every line

The original list is retained explicitly. Missing original research evidence is not waived by the limited analysis or by closing review collection.

| Check | Original requirement | Evidence status | Finding | Evidence |
|---|---|---|---|---|
| S13.1 | Original proposal structure and required content | HISTORICAL EVIDENCE | Original built proposal and heading/visual audits retained; this does not certify current human approvals | submission/Anchor_Proposal.pdf; results/proposal_build.json; proposal_visual_qa.json |
| S13.2 | Every cited reference checked | PRESENT | Paper and historical proposal claims opened at their narrow cited scope. The old PBS endpoint now returns 404; its cached primary row matches the historical input and is not an A4 market/adoption claim. | results/a4/references.json; results/a4/proposal_reference_check.json; proposal/references.json |
| S13.3 | Real integrated chat/ledger/compaction/guard/approval/reminder | PARTIAL | Earlier real-model workflow plus current public task/forwarded checks; ntfy replaces Telegram by user instruction | workflow_check.json; notification_integration.json; product_check.json |
| S13.4 | Frozen checked test set for every AI component | MISSING | Smaller extraction/agent subsets exist; held-out memory scenarios do not | data/available_eval/freeze.json; original full-study gate unchanged |
| S13.5 | All reported numbers from reproducible code | PRESENT | Scoring, intervals, latency and cost arithmetic are scripts; planning inputs explicitly distinguished | scripts/analyze_a4.py; capture_a4_environment.py |
| S13.6 | Actual failures grouped with next fixes | PRESENT | 71 distinct failed items grouped; frozen-test prompt tuning prohibited | results/a4/errors.json |
| S13.7 | Memory pilot interval and main-study size | MISSING | No held-out conversation pilot or language-effect/sample-size claim manufactured | data/final_closeout/protocol_confirmed.json; paper limitations |
| S13.8 | Dates/counts/permissions computed in code | PRESENT | Scope, guard, statistical and scoring code with independent fixture checks | app/memory/scope.py; app/agent/guard.py; tests/ |
| S13.9 | Clean setup and passing tests | PRESENT | Actual local tests, hosted CI, isolated container startup and separate-clone rescoring are distinguished; clone reuses the checked Python environment | results/verification.json; github_status.json; compose_verification.json; reproduction_check.json |
| S13.10 | Every member's genuine commits and AI declaration | PARTIAL | AI declaration present; actual member-authored code history is not invented | declarations/AI_TOOLS.md; Git history |
| S13.11 | Required owner authorizations respected | PRESENT | Approved assets, local commits, temporary demo and shared GitHub push; no paid account or portal submission | docs/authorizations.json; download and public preparation evidence |

The final forms are complete and human collection is closed. Their accepted development examples and paired ratings do not supply missing held-out conversations. The frozen component evidence retains its original membership. Supervisor approval of the original project is user-reported; no documentary email or agreement to a revised research claim is invented.
