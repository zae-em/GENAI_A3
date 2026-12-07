"""Generate the AI card, complete evidence checklist and A4 submission index."""
import html
import json
from datetime import datetime, timezone

from app.core.config import ROOT
from scripts.a4_scope import closed_historical_development, current_scope
from scripts.memory_module_paths import active_memory_module


def read(name, default=None):
    path = ROOT / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write(name, content):
    (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / name).write_text(content, encoding="utf-8", newline="\n")


def main():
    scope = current_scope()
    analysis_source, data_source = scope["results"], scope["dataset"]
    analysis = read(analysis_source+"/analysis.json", {})
    freeze = read(data_source+"/freeze.json")
    expanded = read("results/a4_expanded/analysis.json", {})
    environment = read("results/a4/environment.json", {})
    verification = read("results/verification.json", {})
    paper = read("results/a4/paper_build.json", {})
    pitch = read("results/a4/pitch_build.json", {})
    public = read("results/a4/public_demo.json", {})
    availability = read("results/a4/availability_check.json", {})
    public_health = ("Latest passive health check passed" if availability.get("http_reachable") else
                     "Latest passive health check failed; use the local demo while public access is unavailable")
    github = read("results/a4/github_status.json", {})
    compose = read("results/a4/compose_verification.json", {})
    reproduction = read("results/a4/reproduction_check.json", {})
    errors = read(analysis_source+"/errors.json", [])
    final_reviews = read("results/a4_closeout/final_review_sync.json", {})
    human = read("results/a4_closeout/human_evaluation.json", {})
    policy = read("data/review_collection_policy.json", {})
    memory = read("results/a4_memory_v4/paper_summary.json", {})
    retained = read("results/a4_retained_development/scored.json", {})
    retained_complete = retained.get("status") == "complete_development_calibration"
    historical_closed = closed_historical_development()
    module_study = read(active_memory_module()["study"], {})
    module = read((active_memory_module()["out"]+"/scored.json"), {})
    module_complete = module.get("status") == "complete_development_calibration"
    module_note = ("separate bilingual development memory module complete; " if module_complete else
                   "separate bilingual development memory module running; ") if module_study else ""
    proposal_refs = read("results/a4/proposal_reference_check.json", {})
    human_complete = final_reviews.get("all_output_ratings_received") and human.get("outputs") == final_reviews.get("paired_output_count")
    full = analysis.get("status") == "complete_limited_comparison"
    distinct_failures = len({e["id"] for e in errors})
    status = "COMPLETE LIMITED COMPARISON" if full else "INFERENCE IN PROGRESS"
    card = ["# Anchor AI card", "", f"Evidence status: **{status}**. This is not certification of full rubric readiness.", "",
            "## Common model and data", "",
            "The production candidate is local Qwen3-8B Q4_K_M through Ollama, in non-thinking mode with its official tokenizer. "
            "`results/model_downloads.json` pins official repositories, revisions, file sizes and hashes. "
            "`results/a4/environment.json` records the actual runtime, model digests, CPU and dependency versions. "
            "No model training or paid inference is claimed. Alif is a development candidate, not a second model in the limited held-out comparison.", "",
            "All examples are fictional and authored. The original dataset uses actual checks by Zaeem and Musa. "
            "The historical `data/available_eval_v2/` adds Abdullah's actual accepted checks; it is excluded from the final analysis by the latest owner instruction. "
            f"The metrics on this card come from `{analysis_source}/` and `{data_source}/`. "
            "Flags and missing checks are excluded from each analysis without erasing history. "
            "Draft metadata remains on source rows; actual review evidence establishes acceptance of the selected subset.", "",
            "## Components", "",
            "| Component | Purpose and AI behavior | Code and human safeguards | Evidence |",
            "|---|---|---|---|",
            "| Instruction extraction | Propose a complete structured rule and copy original scope/condition phrases | Schema and source-copy checks; bounded retry; pending until human confirmation | E0 keyword versus E2 model; detection F1, exact fields and code-resolved validity |",
            "| Agent planning | Propose a typed task, reminder, draft or clarification | Supported-tool schema; code-based active ledger guard; email approval and approval-time recheck | A0 ledger omitted versus A1 included; same guard in both; exact tool/argument/approval/permission scores |",
            "| Conversation compaction | Summarize old conversation under a token budget | Official tokenizer, budget check and separately rendered ledger; no silent context overflow | Real development workflow and engineering tests only; no accepted held-out memory study |", "",
            "Explicit Action request bypasses standing-rule classification, while keeping schema, guard and approval. "
            "This UI fallback followed a real fictional-demo routing error; the frozen inference prompts and keys were not tuned.", "",
            "## Available measured results", "",
            "| Component | Alternative | Evaluated cases | Pooled exact (%) | Split mean (%) | Split SD (pp) | Failure rate (%) |",
            "|---|---|---:|---:|---:|---:|---:|"]
    def pct(value):
        return "missing" if value is None else f"{100*value:.2f}"
    for row in analysis.get("summaries", []):
        if row["language"] == "all":
            card.append(f"| {row['component']} | {row['variant']} | {row['n']} | {pct(row['primary_micro'])} | {pct(row['fold_mean'])} | {pct(row['fold_sd'])} | {pct(row['failure_rate'])} |")
    if memory.get("all_currently_accepted_probes_completed"):
        card += ["", "## Full-history development model check", "",
                 "Accepted development cases only, with original source clocks. These are neither held-out memory results nor an independent replication of the component study.", "",
                 "| Model | Language | Probes | Correct (%) |", "|---|---|---:|---:|"]
        for row in memory["rows"]:
            card.append(f"| {row['model']} | {row['language']} | {row['observed_probes']} | {pct(row['observed_accuracy'])} |")
        card += ["", f"Original per-language planning gate: {pct(memory['minimum_accuracy_per_language'])}%. "
                 f"Selected candidate: {memory['selected_model'] or 'none'}. "
                 "This planning gate is distinct from the official rubric. Old and reused observations retain their provenance."]
    if historical_closed:
        card += ["", "## Historical development boundary", "",
                 "The incomplete candidate capture is preserved but not used for final model selection. "
                 "Its matched Roman Urdu development versions require excluded Abdullah records. "
                 "The queued compaction calibration was cancelled before inference. "
                 "See `results/a4_closeout/final_scope_audit.json`. This closes machine work under the current evidence restriction, "
                 "not the missing original held-out memory study."]
    if module_study:
        card += ["", "## Sequential memory module", "",
                 "A separately registered English/Urdu development comparison uses only the already accepted Zaeem/Musa subset. "
                 "It compares full history, summary only, and summary plus ledger on a previously inspected story. "
                 "It adds no Roman Urdu or held-out-memory evidence and does not waive the original model gate.", "",
                 "Source: `data/memory_module_v2/study.json`; results: `results/a4_modules/memory_bounded/`. The earlier truncation failure is retained separately."]
        if module_complete:
            card += ["", "| Language | Condition | Probes | Seed mean (%) | Seed SD (pp) | Errors |",
                     "|---|---|---:|---:|---:|---:|"]
            for row in module["rows"]:
                card.append(f"| {row['language']} | {row['condition']} | {row['n']} | {pct(row['mean'])} | {pct(row['sd'])} | {row['errors']} |")
            card += ["", "Summary seeds describe generation variation within this inspected development story. "
                     "Raw summaries, complete budget checks, cap hits, errors and actual call timings are retained. "
                     "No population language effect or semantic-summary hallucination score is claimed."]
        else:
            card += ["", "The capture is in progress. Do not represent a registration or partial result as complete."]
    if retained_complete:
        card += ["", "## Separate accepted-development compaction calibration", "",
                 "The separately registered retained-clock research core uses a preselected, previously inspected development story. "
                 "The deployed compactor's held-out performance remains unmeasured. This calibration supplies no original pilot. "
                 "Mean and SD describe summary-seed variation; full-history M0 reuses identical existing observations, including failures.", "",
                 "| Language | Condition | Observations | Mean (%) | Seed SD (pp) | Runtime/preparation errors |",
                 "|---|---|---:|---:|---:|---:|"]
        for row in retained["rows"]:
            card.append(f"| {row['language']} | {row['condition']} | {row['n']} | {pct(row['mean'])} | {pct(row['sd'])} | {row['errors']} |")
        card += ["", "Raw responses, preparations and actual call timings are in `results/a4_retained_development/`. "
                 "`scripts/analyze_retained_development.py` regenerates this separate table without private state. "
                 "The original model gate is not waived and summary semantic hallucination is unmeasured."]
    card += ["", "The split SD describes different case composition, not repeated generation-seed variation. "
             "Translations stay in one scenario group; paired intervals resample groups. Invalid outputs and failures remain in denominators. "
             "The authoritative scorer corrects an omitted derived reminder timestamp from recorded predictions without changing keys or raw observations.", "",
             "## Runtime, cost and risk", "",
             "Model-call logs contain prompt/model versions, configuration, tokens, latency and errors. "
             "The local metered model API fee is zero; equipment, electricity and internet cost remain unmeasured. "
             "CPU/queue timing is not a controlled public-load benchmark. The optional funding budget is explicitly a planning assumption, not spending.", "",
             "The model can misunderstand negation, scope, quoted text, targets and one-off actions. "
             "The guard covers restricted recipient/CC and reminder-time policies, not arbitrary semantic permissions. "
             "Conditional or ambiguous cases require clarification. Forwarded text is data. The shared demo disables account writes. "
             "A generic ntfy alert needs consent and uses a topic public to anyone knowing its address.", "",
             "The shared public demo requires a private code and uses a separate fictional workspace with admin controls hidden. "
             "The temporary link requires the host laptop and connector to remain running; it has no uptime guarantee.", "",
             "## Missing evidence", ""]
    card += ["- "+gap for gap in analysis.get("limitations", freeze["config"]["known_gaps"])
             if not (human_complete and "No independent two-person generated-output ratings" in gap)]
    if human_complete:
        card += ["", "## Actual paired human judgments", "",
                 f"Zaeem and Musa independently rated the same {human['outputs']} captured email drafts. "
                 "This is a small selected sample of actual outputs, separate from reference validation.", "",
                 "| Criterion | Exact agreement (%) | Cohen's kappa |", "|---|---:|---:|"]
        for criterion, values in human["agreement"].items():
            kappa = "undefined" if values["kappa"] is None else f"{values['kappa']:.3f}"
            card.append(f"| {criterion} | {100*values['agreement']:.2f} | {kappa} |")
        card += ["", "Counts, individual ratings and provenance are in `results/a4_closeout/human_evaluation.json` "
                  "and `final_review_events.json`. Concentrated rating distributions and the small sample limit reliability claims."]
    card += ["", ("Actual two-person output ratings are now present. " if human_complete else
                    "No independent two-person ratings of generated outputs exist. Reference checks on different items are not that agreement. ")+
             "No calibrated LLM judge, independent reader signoff, new member contribution or completed long-memory study is invented.", ""]
    write("docs/A4_AI_CARD.md", "\n".join(card))
    write("submission/a4/AI_CARD.md", "\n".join(card))
    rows = [
        ("A1", "Track and scope", "PARTIAL", "R&D track and original approval reported by the user; limited component evidence does not establish the original memory claim", "docs/authorizations.json; paper source"),
        ("A2", "Submission material", "PRESENT" if full and not paper.get("preview", True) and pitch.get("final") else "IN PROGRESS", "Paper/source, code/evidence, documentation, pitch and declaration; final packaging follows completed observations", "submission/a4/; results/a4/"),
        ("A3", "Repository and deployment access", "PRESENT" if public.get("browser_authentication_verified") and public.get("instructor_access_verified") and github.get("pushed") and availability.get("http_reachable") else "PARTIAL", public_health+"; instructor access and evaluation-period availability remain unverified", "docs/TEAM_ACCESS.md; results/a4/availability_check.json; results/a4/github_status.json"),
        ("A4", "Team attendance", "UNVERIFIED", "Original registered group retained; attendance/viva are live human events", "Original group declaration; no attendance fabricated"),
        ("B1", "Core product features", "PARTIAL", "Task lifecycle, confirmed rule edits, audit history, reminders and email/calendar file exports implemented. Live account delivery is deferred to the team onsite.", "docs/A4_SCOPE_AUDIT.md; app/; web/; product_check.json"),
        ("B2", "End-to-end integration", "PARTIAL", "Real-model frontend/backend/database smoke; earlier full draft/reminder/compaction workflow and consented generic external setup test; no new external send invented", "results/workflow_check.json; results/notification_integration.json; results/a4/product_check.json"),
        ("B3", "Feedback and scope", "PARTIAL", "User-approved rename/integration changes; no additional supervisor feedback supplied; narrower evidence disclosed without claiming original study success", "docs/INTEGRATION_CHANGE.md; paper limitations"),
        ("B4", "Error handling", "PRESENT", "Schema/source checks, clarification, guarded actions, approval recheck, auth and outage tests; explicit one-off action path", "tests/; results/verification.json; product_check.json"),
        ("C1", "Git history and collaboration", "PARTIAL", "Honest agent commits and shared branch/PR; meaningful actual student-authored code history is not manufactured", "Git history; AI declaration; GitHub status"),
        ("C2", "Containers and startup", "PRESENT" if compose.get("status") == "passed" else "PARTIAL", "Pinned application dependencies; actual isolated Compose migration/backend/web/scheduler startup and inference-asset reachability checked; host Ollama is an explicit prerequisite", "Dockerfile; docker-compose.yml; docker-compose.smoke.yml; results/a4/compose_verification.json"),
        ("C3", "Configuration and secrets", "PRESENT", "Environment settings, ignored credentials and private routing; staged/history scan covers known project secrets", "results/a4/secret_scan.json; .gitignore; .env.example"),
        ("C4", "Automated testing and build", "PRESENT" if github.get("ci_conclusion") == "success" else "PARTIAL", "Pipeline defined; local lint/tests passed; only an actual remote success can certify the hosted pipeline", ".github/workflows/ci.yml; results/verification.json; github_status.json"),
        ("C5", "Public product", "PARTIAL", "Earlier protected UI and saved-task checks are preserved; "+public_health, "results/a4/public_demo.json; results/a4_closeout/public_demo_history.json; results/a4/availability_check.json; docs/TEAM_ACCESS.md"),
        ("C6", "AI observability", "PRESENT", "Actual model/prompt hashes, config, tokens, latency/errors, guard/approval outcomes; zero API fee separated from unknown economic cost", "app/llm/client.py; app/api/main.py; results/a4/model_calls.json"),
        ("D1", "Held-out data", "PARTIAL", "Accepted smaller component subsets with explicit selection justification; no held-out memory test or independent external reader", data_source+"/; freeze.json"),
        ("D2", "Metrics", "PRESENT" if full else "IN PROGRESS", "Code-computed exact fields, F1, validity, tool/argument/approval/permission, failure, latency and clustered comparisons", "scripts/analyze_a4.py; main_results.csv; analysis.json"),
        ("D3", "Alternatives", "PARTIAL", "Extraction E0/E2 and agent A0/A1; "
         + module_note
         + ("historical candidate capture stopped and queued calibration cancelled by current reviewer scope; " if historical_closed else
            ("registered accepted-development compaction calibration complete; " if retained_complete else "compaction calibration pending; ")
            + ("full-history candidate checks complete; " if memory.get("all_currently_accepted_probes_completed") else "candidate checks pending; "))
         + "original held-out compaction study absent", data_source+"/config.json; results/a4_memory_v4/; results/a4_retained_development/"),
        ("D4", "Error analysis", "PRESENT" if distinct_failures else "IN PROGRESS", f"Actual failures grouped by code-derived cause, with {distinct_failures} distinct failed items currently recorded; future fixes do not tune this frozen test", analysis_source+"/errors.json; analysis.json"),
        ("D5", "Safety and hallucination", "PARTIAL", "Frozen quoted-injection, hypothetical, informal-wording and ambiguous-time slices plus literal email/address grounding. Open-ended factual quality remains unmeasured.", "eval/inspect_robustness.py; results/a4_closeout/robustness_and_grounding.json"),
        ("D6", "Two-person generated-output ratings", "PRESENT" if final_reviews.get("all_output_ratings_received") else "PENDING",
         f"Final-round paired outputs received: {final_reviews.get('paired_output_count', 0)}. "
         + ("Actual agreement and ordinal rating distributions are computed from the completed private responses." if human_complete else
            "Each reviewer rates the same drafts privately; agreement is computed after both finish."),
         "scripts/report_final_human_evaluation.py; results/a4_closeout/human_evaluation.json; final_review_sync.json"),
        ("D7", "Latency and cost", "PARTIAL", "Actual local CPU median/percentile/failure logs and metered API fee; total economic cost and public-load benchmark unmeasured", "analysis.json; model_calls.json; cost_plan.json"),
        ("E1", "Question and related work", "PARTIAL", "Focused limited component question and verified narrow primary-source claims; original memory question remains unanswered", "paper/main.tex; results/a4/references.json"),
        ("E2", "Experimental design", "PARTIAL", "Committed freeze, alternatives and grouped disjoint component splits; "
         + module_note
         + ("queued development calibration cancelled under current two-reviewer instruction; " if historical_closed else
            ("separate summary-seed variation on accepted development data; " if retained_complete else "development calibration pending; "))
         + "original held-out conversation pilot absent", "freeze.json; config.json; eval/run_reviewed.py; results/a4_retained_development/"),
        ("E3", "Results and interpretation", "PRESENT" if full else "IN PROGRESS", "Split mean/SD and clustered paired intervals/sign randomization; explicit selected-sample and negative-result limits", "analysis.json; paper generated tables"),
        ("E4", "Paper format", "PRESENT" if not paper.get("preview", True) and paper.get("within_official_page_range") else "IN PROGRESS", "Genuine IEEEtran conference template; final page count and visual evidence recorded separately", "results/a4/paper_build.json; paper source/PDF"),
        ("E5", "Reproducibility", "PRESENT" if full else "IN PROGRESS", "Source, hashes, accepted data, raw observations, configs and table regeneration; model weights require separate approved access", "docs/A4_REPRODUCIBILITY.md; repository and package manifest"),
        ("F1", "README", "PRESENT", "Setup, local/Docker commands, current evidence and public access limits", "README.md; knowledge/TEAM_SETUP.md"),
        ("F2", "Architecture", "PRESENT", "Diagram, components, data records and AI-versus-code authority", "docs/A4_ARCHITECTURE.md; paper system figure"),
        ("F3", "AI card", "PRESENT", "Model versions, data, task evidence, limits and safeguards", "docs/A4_AI_CARD.md; results/a4/environment.json"),
        ("F4", "Pitch and Lean Canvas", "PRESENT" if pitch.get("final") else "IN PROGRESS", "Editable pitch with planned speaking time, costs/funding assumptions, competition/team and updated Canvas appendix", "scripts/build_a4_pitch.mjs; results/a4/pitch_build.json"),
        ("G1", "Live demonstration", "UNVERIFIED", "Workflow evidence and failure guidance prepared; actual presentation by all members is not fabricated", "docs/A4_VIVA_GUIDE.md; product smoke evidence"),
        ("G2", "Individual viva", "UNVERIFIED", "Knowledge base and explanations prepared; actual understanding and contribution remain each person's responsibility", "knowledge/; docs/A4_VIVA_GUIDE.md"),
    ]
    section13 = [
        ("S13.1", "Original proposal structure and required content", "HISTORICAL EVIDENCE", "Original built proposal and heading/visual audits retained; this does not certify current human approvals", "submission/Anchor_Proposal.pdf; results/proposal_build.json; proposal_visual_qa.json"),
        ("S13.2", "Every cited reference checked", "PRESENT" if proposal_refs.get("all_narrow_claims_opened_and_checked_by_agent") else "PARTIAL",
         "Paper and historical proposal claims opened at their narrow cited scope. The old PBS endpoint now returns 404; its cached primary row matches the historical input and is not an A4 market/adoption claim.",
         "results/a4/references.json; results/a4/proposal_reference_check.json; proposal/references.json"),
        ("S13.3", "Real integrated chat/ledger/compaction/guard/approval/reminder", "PARTIAL", "Earlier real-model workflow plus current public task/forwarded checks; ntfy replaces Telegram by user instruction", "workflow_check.json; notification_integration.json; product_check.json"),
        ("S13.4", "Frozen checked test set for every AI component", "MISSING", "Smaller extraction/agent subsets exist; held-out memory scenarios do not", data_source+"/freeze.json; original full-study gate unchanged"),
        ("S13.5", "All reported numbers from reproducible code", "PRESENT" if full else "IN PROGRESS", "Scoring, intervals, latency and cost arithmetic are scripts; planning inputs explicitly distinguished", "scripts/analyze_a4.py; capture_a4_environment.py"),
        ("S13.6", "Actual failures grouped with next fixes", "PRESENT" if distinct_failures >= 10 else "PARTIAL", f"{distinct_failures} distinct failed items grouped; frozen-test prompt tuning prohibited", analysis_source+"/errors.json"),
        ("S13.7", "Memory pilot interval and main-study size", "MISSING", "No held-out conversation pilot or language-effect/sample-size claim manufactured", "data/final_closeout/protocol_confirmed.json; paper limitations"),
        ("S13.8", "Dates/counts/permissions computed in code", "PRESENT", "Scope, guard, statistical and scoring code with independent fixture checks", "app/memory/scope.py; app/agent/guard.py; tests/"),
        ("S13.9", "Clean setup and passing tests", "PRESENT" if reproduction.get("passed") and compose.get("status") == "passed" and github.get("ci_conclusion") == "success" else "PARTIAL", "Actual local tests, hosted CI, isolated container startup and separate-clone rescoring are distinguished; clone reuses the checked Python environment", "results/verification.json; github_status.json; compose_verification.json; reproduction_check.json"),
        ("S13.10", "Every member's genuine commits and AI declaration", "PARTIAL", "AI declaration present; actual member-authored code history is not invented", "declarations/AI_TOOLS.md; Git history"),
        ("S13.11", "Required owner authorizations respected", "PRESENT", "Approved assets, local commits, temporary demo and shared GitHub push; no paid account or portal submission", "docs/authorizations.json; download and public preparation evidence"),
    ]
    checklist = ["# Assignment 4 evidence checklist", "", "This is an evidence index, not the official rubric score form. "
                 "No self-scores, signatures, attendance or human ratings are fabricated. The official form is left for the students/evaluator.", "",
                 f"Current experiment status: **{status}**.", "", "| Check | Requirement | Evidence status | Finding | Evidence |",
                 "|---|---|---|---|---|"]
    checklist += ["| "+" | ".join(row)+" |" for row in rows]
    checklist += ["", "## Original specification Section 13: every line", "",
                  "The original list is retained explicitly. Missing original research evidence is not waived by the limited analysis or by closing review collection.", "",
                  "| Check | Original requirement | Evidence status | Finding | Evidence |", "|---|---|---|---|---|"]
    checklist += ["| "+" | ".join(row)+" |" for row in section13]
    checklist += ["", "The final forms are complete and human collection is closed. Their accepted development examples and paired ratings do not supply missing held-out conversations. The frozen component evidence retains its original membership. "
                  "Supervisor approval of the original project is user-reported; no documentary email or agreement to a revised research claim is invented.", ""]
    write("docs/A4_CHECKLIST.md", "\n".join(checklist))
    write("submission/a4/EVIDENCE_CHECKLIST.md", "\n".join(checklist))
    declaration = """# AI tools declaration - Assignment 4

OpenAI Codex assisted with document reading, implementation, debugging, tests,
fictional example and candidate-key drafting, mobile review UI, inference and
analysis scripts, research-paper and pitch drafting, knowledge base, packaging
and owner-approved publishing/GitHub pushes. Local Qwen is used for the limited
component evaluation; Qwen and Alif have development evidence. No fine-tuning,
paid inference or scraped personal data is claimed.

Reference checks are actual submissions matched to item versions. The original
comparison used Zaeem and Musa's accepted records and is the final analysis under
the latest owner-supplied AGENTS.md. The separately frozen Abdullah expansion is
preserved as history and excluded from the final claims. Flagged and missing
cases remain excluded. The final paired-output rating form records a
separate task with its own provenance.

Code computes dates, expiry, permissions, counts, metrics, intervals and cost
arithmetic. Frozen prompts and keys are not tuned on held-out cases. Negative
and incomplete evidence is reported. The original held-out memory study and
two-person generated-output ratings are missing. No signatures, supervisor
emails, member contribution percentages or student-authored code commits are
invented. The registered group remains the original group.

The owner approved ongoing publication of shared project work and a temporary
private-code fictional product demo. Credentials, private links/codes, personal
runtime databases and model weights remain outside GitHub and the ZIP. No course
portal submission or paid service is performed by this declaration.
"""
    if human_complete:
        declaration = declaration.replace("The original held-out memory study and\ntwo-person generated-output ratings are missing.",
                                          "Actual paired output ratings are included with their source events. The original held-out memory study remains unfinished.")
    write("submission/a4/AI_TOOLS_DECLARATION.md", declaration)
    readiness = {"generated_at": datetime.now(timezone.utc).isoformat(), "experiment_status": status,
                 "analysis_source": analysis_source, "dataset_source": data_source,
                 "expanded_capture_status": expanded.get("status", "not_started"),
                 "fully_submission_ready": False, "reason": "Original memory-study and genuine member/live-evaluation evidence remain incomplete" if human_complete else
                     "Original memory-study, generated-output human ratings and genuine member/live-evaluation evidence remain incomplete",
                 "official_checkpoints": [dict(zip(("id", "requirement", "status", "finding", "evidence"), row, strict=True)) for row in rows],
                 "section13": [dict(zip(("id", "requirement", "status", "finding", "evidence"), row, strict=True)) for row in section13],
                 "engineering_tests": {k: verification.get(k) for k in ("passed", "failed", "all_checks_passed")},
                 "runtime_version": environment.get("ollama"), "additional_review_rounds_requested": policy.get("additional_review_rounds_allowed", False),
                 "review_collection_closed": not policy.get("additional_review_rounds_allowed", False),
                 "accepted_development_compaction_complete": retained_complete}
    readiness["sequential_memory_module_complete"] = module_complete
    write("results/a4/readiness.json", json.dumps(readiness, indent=2)+"\n")
    links = [("Research paper", "Anchor_Research_Paper.pdf"), ("Paper source", "paper/main.tex"),
             ("Investor pitch", pitch.get("file", "Anchor_Investor_Pitch.pptx")), ("Pitch PDF", pitch.get("pdf_file", "Anchor_Investor_Pitch.pdf")),
             ("AI card", "AI_CARD.md"), ("Every requirement and Section 13 line", "EVIDENCE_CHECKLIST.md"),
             ("AI tools declaration", "AI_TOOLS_DECLARATION.md"), ("Architecture", "../../docs/A4_ARCHITECTURE.md"),
             ("Reproduction", "../../docs/A4_REPRODUCIBILITY.md"), ("Teammate / agent knowledge base", "../../knowledge/README.md"),
             ("Datasets and freeze", "../../"+data_source+"/freeze.json"), ("Main results", "../../"+analysis_source+"/main_results.csv"),
             ("Raw observations", "../../"+analysis_source+"/reviewed_rows.jsonl"), ("API schema", "OpenAPI.json")]
    if module_study:
        links += [("Memory module results", "../../"+active_memory_module()["out"]+"/main_results.csv"),
                  ("Memory module audit", "../../"+active_memory_module()["out"]+"/scored.json")]
    items = "".join(f"<li><a href='{html.escape(url)}'>{html.escape(label)}</a></li>" for label, url in links)
    public_link = html.escape(public.get("url", ""))
    cohort = ("The expanded subset includes genuine accepted reference checks by Zaeem, Musa and Abdullah. "
              "The original two-reviewer freeze remains intact. " if analysis_source.endswith("a4_expanded") else
              "The final comparison uses Zaeem and Musa's accepted records, following the latest owner instruction. Abdullah's separate expansion is historical and excluded from the final analysis. ")
    outstanding = ("The paired output ratings and development-example reviews are complete. Candidate model checks are reported separately. The original held-out memory study and actual individual contribution/live-evaluation requirements remain incomplete."
                   if human_complete else "The original held-out memory study, separate two-person ratings of generated outputs, and actual individual contribution/live-evaluation requirements remain incomplete.")
    if module_study:
        outstanding += " The new bilingual development memory module is " + ("complete." if module_complete else "running; this ZIP must be rebuilt after it finishes.")
    outstanding += " "+public_health+"."
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Anchor Assignment 4</title><style>body{{font:17px/1.6 Arial,sans-serif;background:#f6faf7;color:#173e35;margin:0}}main{{max-width:980px;margin:40px auto;padding:30px}}h1{{font-size:46px}}.status{{border-left:5px solid #b67b36;background:#fff3df;padding:18px}}a{{color:#146e5c}}li{{margin:10px 0}}</style><main><h1>Anchor</h1><p>AI-4009 Assignment 4 · R&amp;D Product</p><p class="status"><b>{status}</b><br>Available work and evidence are packaged honestly. {outstanding} This is not certification that every rubric checkpoint is met.</p><p>Shared repository: <a href="https://github.com/zae-em/GENAI_A3/tree/main">Assignment 4 branch</a><br>Published demo: <a href="{public_link}">{public_link}</a><br>The demo requires the private code supplied by Zaeem and the host laptop to remain on.</p><ul>{items}</ul><p>{cohort}Flagged and unreviewed cases remain excluded. The reopened final review is reported separately from the frozen experiment. Older Assignment 3 artifacts in the source repository are historical.</p></main></html>"""
    write("submission/a4/START_HERE.html", page)
    print(json.dumps({"status": status, "official_checkpoints": len(rows), "section13_lines": len(section13),
                      "distinct_failed_items": distinct_failures, "fully_submission_ready": False}))


if __name__ == "__main__":
    main()
