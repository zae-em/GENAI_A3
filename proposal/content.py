"""Editable proposal text. Quantities here are plans; measured values are loaded from results."""


def pages(costs, references):
    cloud = costs["price_inputs"]["optional_cloud_scenario"]
    result = [
        [
            ("title", "Anchor", "A visible instruction ledger for multilingual assistants"),
            ("p", "<b>Track: R&amp;D Product</b><br/>AI-4009 Generative AI - Assignment 3<br/>National University of Computer and Emerging Sciences (FAST-NUCES)"),
            ("h", "1. Title and Team"),
            ("table", "Project summary", ["Item", "Details"], [
                ["Team", "Muhammad Zaeem (23i-0684)<br/>Muhammad Abdullah Masood (23i-0756)<br/>Muhammad Musa Khan (23i-0526)"],
                ["Supervisor", "Akhter Jameel"],
                ["Product", "Local web assistant for reminders, tasks and email drafts in English, Urdu script and Roman Urdu."],
                ["Research", "Compare full history, summary only and summary plus scope-aware ledger on matched conversations."],
                ["Repository", "https://github.com/zae-em/GENAI_A3"],
            ], [90, 415]),
            ("h", "2. Problem and Motivation"),
            ("p", "A long assistant conversation is often shortened into a summary. A temporary rule can disappear or become permanent. For example, 'Sirf aaj ke liye manager ko CC mat karna' means not to CC the manager today; carrying it into tomorrow is also wrong. Users need to see what the assistant remembers, correct it and know when it expires."),
            ("p", "The target users are freelancers and small teams coordinating work in English, Urdu or Roman Urdu. They can repeat instructions manually, but this adds effort and hides inconsistent memory. AI is useful for understanding varied natural-language rules and drafting text. Exact time boundaries and permission decisions belong in code."),
            ("table", "Existing approaches and the proposed distinction", ["Approach", "What it contributes / remaining question"], [
                ["ChatGPT memory [P1]", "Documented preference memory and review/correction/removal controls. Anchor studies explicit time scope and post-compaction actions in matched languages; no claim is made about undocumented internals."],
                ["Compaction research [1-4,8]", "Constraint retention, inspectability and false authority motivate a separate ledger with source text and confirmation."],
                ["Multilingual / memory work [5,9,10]", "Provides relevant evaluation ideas. Their existence does not establish Anchor's performance in Urdu or Roman Urdu."],
            ], [130, 375]),
            ("h", "3. Product Overview and Features"),
            ("p", "An end user chats, checks instructions and approves email drafts. A local administrator reviews evaluation evidence and call logs. Table 3 defines the full product scope so that Assignment 3 implementation is judged against a concrete boundary."),
        ],
        [
            ("table", "Core and extended feature scope", ["ID", "User-visible feature", "Assignment 3 boundary"], [
                ["F1", "Multilingual chat", "Web chat; ntfy browser inbox replaces Telegram at the user's request."],
                ["F2", "Visible instruction ledger", "View, delete, replace and revoke; general editing deferred."],
                ["F3", "Confirm interpreted rules", "Confirm/cancel with absolute validity; correction requires a new proposal."],
                ["F4", "Conversation compaction", "Single compaction with summary and active ledger; repeated compaction deferred."],
                ["F5", "Scheduled reminders", "Persistent local delivery and consented generic ntfy alert."],
                ["F6", "Task management", "Add task; listing/completion deferred."],
                ["F7", "Email workflow", "Generate, guard and approve draft; Gmail sending deferred."],
                ["F8", "Calendar workflow", "Google Calendar deferred."],
                ["F9", "Admin evidence", "Evaluation files and model/tool call log; full audit history deferred."],
                ["X1-4", "Extended work", "Voice, WhatsApp, code mixing/spelling sensitivity and LoRA; not Assignment 3 deliverables."],
            ], [38, 142, 325]),
            ("p", "The assignment target is about 40-45% of the final product. This is a planning boundary, not a measured completion percentage: partial task/email/ledger features do not count as fully delivered. Actual acceptance and research gaps are recorded in the accompanying evidence checklist."),
            ("diagram", "workflow"),
            ("h", "4. System Components and Architecture"),
            ("diagram", "architecture"),
            ("p", "Streamlit calls a localhost FastAPI service with separate API/admin keys. SQLite stores messages, confirmed rules, drafts, tasks, reminders and call logs; Alembic tracks schema changes. The AI client calls a local Ollama model. APScheduler restores pending work after restart. The external ntfy service receives only a fixed generic alert, never the reminder body."),
            ("table", "AI and deterministic responsibilities", ["Task", "AI", "Code / human"], [
                ["Instruction", "Extract kind, action, target and original time phrase", "Validate schema; resolve times; user confirms"],
                ["Memory", "Summarize older turns", "Budget/count tokens; filter active rules; preserve recent turns"],
                ["Action", "Choose typed tool and draft content", "Check ownership, recipients, expiry and consent; approve draft"],
                ["Evidence", "No model judging primary answers", "Score checked keys; compute intervals, latency and costs"],
            ], [72, 203, 230]),
        ],
        [
            ("h", "5. Generative AI Techniques"),
            ("table", "Technique choices and implementation", ["Technique", "Where used", "Why it is needed"], [
                ["Prompt engineering", "Versioned extractor, summary, probe and planner prompts; authored few-shot examples", "Express the schema and task; test zero-shot against few-shot rather than assume improvement."],
                ["Structured generation", "JSON schema and Pydantic validation", "Make language interpretation inspectable; malformed results cause repair/clarification."],
                ["Agentic tool use", "Typed reminder, task and email-draft tools", "Turn language into proposed actions, with a separate executor guard."],
                ["Context engineering", "Budgeted summary plus a confirmed ledger", "Keep durable rules distinct from lossy conversational memory."],
            ], [112, 208, 185]),
            ("p", "No fine-tuning or vector database is required for the initial product. The ledger is structured storage and filtering, not a claim of embedding-based RAG. The qualifying advanced technique is agentic tool calling. AI generates language and proposals; it never supplies authoritative dates or permissions."),
            ("h", "6. Technical Alternatives"),
            ("table", "Alternatives and decision rules", ["Decision", "Alternatives", "Evidence to choose"], [
                ["Model", "Qwen3-8B vs Urdu-English Alif-1.0-8B-Instruct [12,P2,P3]", "Full-history development check in every language; choose higher mean only if each reaches the protocol threshold."],
                ["Extraction", "E0 keyword baseline; E1 zero-shot; E2 few-shot", "Held-out instruction F1, exact-field accuracy and scope resolution; latency also reported."],
                ["Action planning", "A0 agent without ledger; A1 with ledger", "Same production guard in both; distinguish proposed tool correctness from guarded outcome."],
                ["Memory", "M0 full history; M1 summary; M2 summary + ledger", "Paired correct-action gain with equal total memory budget and prompt position."],
                ["Hosting", "Existing CPU laptop vs optional rented GPU", "Measured throughput and permission before any cloud expense."],
            ], [84, 206, 215]),
            ("h", "7. Data"),
            ("p", "Only fictional, authored conversations are used; no personal chats or scraped datasets. Separate development and held-out files cover permanent, temporary, conditional, replaced and revoked rules, negatives and injection-like quoted text. A student accepts every item; Urdu-script and Roman Urdu also require independent fluent checking. Original blind double labels are retained for the prescribed quarter-sample; disagreements and per-language agreement are reported."),
            ("p", "Planned held-out sets: 90 extractor examples, 60 agent requests and 20 matched memory scenarios in three languages, with nine probes per version. Each implemented AI component must have at least 50 checked examples. Current development drafts are not accepted test labels. Hashes, prompts and protocol are committed before final runs; no test item is used for prompt revision."),
            ("h", "8. Evaluation Plan"),
            ("p", "Extraction: instruction F1, exact fields and date-scope accuracy against E0/E1. Agent: tool/argument accuracy, pre-guard and post-guard correctness against A0. Memory: action probes before/after expiry, correction and revocation against M0/M1. Secondary measures cover omission, scope inflation, stale values and unsafe actions. Report all parse/runtime failures, grouped error examples, per-language latency and token use; scripts compute every result. Section 13 specifies the pilot statistics."),
            ("p", "System measures include median and 95th-percentile latency, cost per request, tool success, request failure and clarification/fallback rates. To measure user benefit, compare the same fictional coordination tasks completed manually and with Anchor: elapsed time, repeated instructions, corrections and correctly completed actions. Retain task-level logs and human ratings; no time saving or usability benefit is claimed before that study."),
            ("h", "9. Deployment Plan"),
            ("p", "Start locally from README with a Python virtual environment, migrations, Ollama and separate backend/web/scheduler processes. Model files and private keys are excluded from Git and the ZIP; approved download scripts record official revisions and hashes. Docker Compose is an alternative deployment path, pending a successful Docker run. A later hosted pilot would add TLS, managed secrets, PostgreSQL, authentication and backups before real user data."),
        ],
        [
            ("h", "10. Funding and Business Model"),
            ("p", "Anchor targets freelancers and small professional teams needing language-flexible coordination and visible temporary rules. As a contextual market proxy, Pakistan's Economic Census 2023 reports " + costs["market_establishments_formatted"] + " professional, scientific and technical establishments [M1]. This includes firms outside the initial target; it is not a count of individual users or paying customers. Language use, team size and willingness to pay still require discovery."),
            ("p", "The MVP is local chat, visible confirmed instructions, timed reminders and guarded email drafts. A future paid team subscription could support shared administration and managed private hosting; a free local edition could support adoption. No selling price, conversion rate or revenue forecast is asserted without customer evidence. Interviews and a consented pilot should test usefulness, retention and willingness to pay before setting a price."),
            ("table", "Operating cost: local pilot and optional cloud scenario", ["Item", "Planning input", "Monthly amount (USD)"], [
                ["Local model API / hosting", "Owned laptop; no paid model API", "0 incremental subscription fees"],
                ["Local SQLite / logs", "Existing disk and local monitoring", "0 incremental subscription fees"],
                ["External notifications [C3]", "ntfy public free tier; no paid plan", costs["price_inputs"]["ntfy_public_tier_monthly_usd"]],
                ["Domain", "Localhost pilot; no purchase", "Not applicable"],
                ["Optional A40 compute [C1]", f"{cloud['gpu_hours_per_month_assumption']} GPU hours x ${cloud['gpu_usd_per_hour']}/hour", costs["cloud_gpu_monthly_usd"]],
                ["Optional network volume [C2]", f"{cloud['network_volume_gb_assumption']} GB x ${cloud['network_volume_usd_per_gb_month']}/GB/month", costs["cloud_network_volume_monthly_usd"]],
                ["Cloud listed subtotal", "Compute plus network volume only", costs["cloud_listed_subtotal_usd"]],
            ], [153, 221, 131]),
            ("p", "The optional cloud quantities are explicit assumptions, not usage measurements. Prices were checked on " + costs["price_inputs"]["prices_checked_on"] + ". This subtotal excludes container disk, tax, backups, idle resources, domain, internet, electricity and hardware depreciation. Total economic cost is therefore unknown. No cloud resources have been purchased. The repository script calculate_costs.py reproduces Table 7."),
            ("table", "Researched support options and application fit", ["Programme", "Eligibility / process", "Anchor's current position"], [
                ["Google for Startups Cloud Program [F1]", "Start tier expects a recent startup, working MVP, business model and venture plans. Apply with a billing ID, matching business email and active website. Education institutions are excluded.", "Potential future cloud credits, not a cash award. Student-group eligibility is not established; no application or billing account created."],
                ["Microsoft for Startups [F2]", "Private for-profit software-product company; eligible geography, funding stage and prior-credit limits apply. Application needs account/identity, business and payment details; investor route needs a referral.", "Potential future Azure credits. Institutional coursework alone does not establish eligibility. Card-backed usage can incur charges; enrollment requires permission."],
            ], [133, 211, 161]),
            ("p", "These programmes are contingent infrastructure support, not committed funding. The local pilot does not depend on either. If the product becomes a registered startup, the group can verify its fit, obtain consent for account/payment steps and apply through the official programme pages. Table 9 presents the complete Lean Canvas."),
        ],
        [
            ("kicker", "BUSINESS MODEL / CONTINUED"),
            ("canvas", [
                ("Problem", "Temporary rules are lost or overextended after compaction.<br/><br/>Users repeat preferences and cannot inspect the assistant's interpretation.<br/><br/>Manual checking slows daily coordination."),
                ("Customer segments", "Freelancers and small teams using English, Urdu script or Roman Urdu.<br/><br/>Early adopters: users willing to review rules and drafts in a local pilot.<br/><br/>Demand has not yet been measured."),
                ("Unique value proposition", "See what your assistant remembers, for how long, and why an action was blocked.<br/><br/>Language understanding paired with explicit confirmation and code-enforced boundaries."),
                ("Solution", "Visible instruction ledger with expiry, replacement and revocation.<br/><br/>Reminders, tasks and guarded email drafts.<br/><br/>Compaction that keeps confirmed rules separate from summaries."),
                ("Channels", "Course and professional networks for consented discovery.<br/><br/>Repository and a later product website.<br/><br/>Referrals after demonstrated usefulness; no unapproved outreach."),
                ("Revenue streams", "Proposed paid team subscription and optional managed private hosting.<br/><br/>Free local edition for individual use.<br/><br/>Pricing remains a research question, not a fabricated sales forecast."),
                ("Cost structure", "Local hardware, electricity and maintenance.<br/><br/>Optional GPU compute, storage, backups and hosting.<br/><br/>Human checking, support and privacy operations; Table 7 separates known prices from unknown costs."),
                ("Key metrics", "Correct-action rate after compaction; scope and expiry errors.<br/><br/>End-to-end latency, reminder delivery and user correction frequency.<br/><br/>Later: retention, task completion and willingness to pay."),
                ("Unfair advantage", "No defensible commercial moat is claimed yet.<br/><br/>Potential asset: a checked paired-language instruction dataset and transparent evaluation protocol.<br/><br/>Both need real validation before being called an advantage."),
            ]),
            ("p", "Validation order: establish correct handling of rules, check usefulness with consented users, then decide pricing and hosting. Local inference and generic notifications reduce outbound content, but do not replace authentication or operational privacy review."),
        ],
        [
            ("h", "11. Risks and Responsible AI"),
            ("table", "Failure modes, safeguards and human decisions", ["Risk", "Safeguard", "Human decision"], [
                ["Wrong rule or translation", "Show interpreted fields, original phrase and absolute validity; ambiguity asks for clarification.", "User confirms/cancels; independent language checking for evaluation."],
                ["Stale or overbroad memory", "Code computes expiry/replacement; summaries cannot modify ledger status.", "User can revoke or delete; no implicit confirmation."],
                ["Prompt injection / false authority [4,8]", "Quoted/forwarded commands excluded; typed schemas, ownership and code guard remain outside model text.", "Draft approval never grants a new external permission."],
                ["Notification privacy / outage", "Random unreserved public topic, generic text only, consent, separate local/external states; no blind retry.", "Opt in to external alerts; browser permissions are user-controlled."],
                ["CPU delay / model failure", "Bounded output, timeout and explicit error; preserve failure logs and avoid silent model substitution.", "Approve paid/cloud changes before use."],
                ["Research bias / leakage", "Draft/accepted states, blind double labels, committed hashes and held-out sets.", "Students approve protocol and labels before final evaluation."],
            ], [112, 245, 148]),
            ("p", "Only fictional data is permitted in the research. Keys and local databases are excluded from release archives. Approved email drafts are stored as approved_not_sent; there is no production sending tool. The group must understand and review AI-authored code and disclose assistance, rather than claim the assistant's work as individual contributions."),
            ("h", "12. Work Plan and Team Roles"),
            ("table", "Milestones without invented dates", ["Stage", "Engineering", "Research / acceptance"], [
                ["Foundation", "Local model, DB, resolver and interface", "Guidelines and development examples; verify references"],
                ["Working slice", "Ledger, compactor, tools, guard and alerts", "Both-model full-history check; inspect failures"],
                ["Assignment 3 closeout", "Reproducible package and evidence dashboard", "Human checks, freeze, final runs, error analysis and proposal approval"],
                ["Assignment 4", "Complete tasks, sending, Calendar, audit and hosting", "New main-study scenarios, ablations and research paper"],
            ], [110, 187, 208]),
            ("table", "Planned ownership; actual reviews must be recorded separately", ["Member", "Engineering responsibility", "AI / evaluation responsibility"], [
                ["Muhammad Zaeem", "Memory, ledger and scope resolver", "Extractor prompts, data and extraction analysis"],
                ["Muhammad Abdullah Masood", "Tools, guard and scheduler", "Agent comparison and latency measurements"],
                ["Muhammad Musa Khan", "API, web app and packaging", "Paired scenarios, pilot statistics and dashboard"],
            ], [141, 173, 191]),
            ("h", "13. Track-Specific Plan"),
            ("p", "<b>Research question.</b> When an 8B model compacts a conversation, does a scope-aware ledger improve correct handling of time-limited, corrected and revoked instructions as much in Roman Urdu and Urdu script as in matched English? The expected contribution is a reproducible paired-language study plus an inspectable product memory design. These are proposed contributions, not established findings."),
            ("p", "<b>Hypothesis and endpoint.</b> Ledger gain should be positive within each language. The primary endpoint is correct-action rate. The primary contrast is the scenario-average difference between Roman Urdu and English ledger gains: d = (M2 - M1)<sub>ru</sub> - (M2 - M1)<sub>en</sub>. Urdu-script contrast is secondary. No direction or significance of a language difference is presumed."),
        ],
        [
            ("kicker", "13. TRACK-SPECIFIC PLAN / CONTINUED"),
            ("p", "<b>Related work and gap.</b> Separate side-constraint extraction [1], controlled compaction comparisons [2], transparent memory [3] and unsupported summary policy [4] motivate a ledger with inspectable provenance. Role-aware memory [5] motivates distinct instruction and episodic stores. Cross-lingual compression controls [6] motivate matched content and token budgets. Compaction-friendly benchmarks [7] motivate explicit rule probes beyond task success; authorization laundering [8] motivates code-owned permissions. Multi-IF [9] supports multi-turn multilingual testing, LongMemEval [10] supports update/temporal probes, and position effects [11] require fixed placement. Alif [12] supplies a relevant Urdu-English alternative. These sources do not establish equivalence in Anchor's three language conditions; that is the proposed empirical question."),
            ("p", "<b>Design.</b> First compare both candidate models on five authored development scenarios, each in all three languages, with full history. The protocol uses an 85% per-language development gate (a project choice, not a standard). If neither passes, inspect comprehension/probe failures and consult students/supervisor before authoring remaining scenarios. Select the higher mean among models passing every language. No winner is claimed from a smoke test."),
            ("p", "Qwen uses its official chat template and native tools. The inspected Alif artifacts provide completion only and no chat template, so its candidate configuration uses explicit project-authored role labels, raw completion and JSON planning. The official tokenizer still counts tokens. This formatting difference is reported as a comparison limitation, not hidden as equivalent native chat support."),
            ("p", "The planned pilot uses 20 independent scenarios, six logical instruction items and nine action probes per language version. Corrected utterances can refer to the same logical item. M0 retains full history; M1 uses only summary; M2 shares the memory budget between summary and active ledger. Compaction point, recent four turns, memory position and total budget are matched. Tune the initial 1,024-token budget only on development data so M1 is not merely truncated; report caps and context overflow."),
            ("p", "Generate summaries with seeds 1, 2 and 3 at temperature 0.7, keeping extraction/probes at 0; run M0 once. Score primary answers with checked option keys, without an LLM judge. Average runs within scenario; resample whole scenarios 10,000 times for a 95% interval of the paired contrast. Exploratory seed-one McNemar tests are secondary and do not model within-scenario dependence. Report full-history coverage and a restricted analysis of probes M0 answers correctly."),
            ("p", "<b>Main-study planning.</b> Students choose the smallest worthwhile difference delta before final runs. From pilot scenario differences calculate SD and SDu = SD x sqrt((n-1)/chi-square(.20,n-1)); nmain = ceil(((1.96+0.84) x SDu / delta)<super>2</super>). eval/stats.py implements the supplied approximation for alpha .05 and power .80. No sample-size result can be calculated honestly before pilot variance and the prior delta exist. The main study uses new scenarios."),
            ("table", "Response to the teacher assistant's recommendations", ["Recommendation", "Plan / evidence rule"], [
                ["Single primary endpoint", "Correct-action rate and Roman Urdu-minus-English gain fixed before runs; all other measures secondary."],
                ["Pilot is not a language-difference proof", "Clustered paired interval; variance-based planning for new main-study scenarios."],
                ["Independent language checking", "Fluent independent check for Urdu/Roman Urdu; agreed spelling in pilot, variants later. No personal name is published."],
                ["Scoring and agreement", "Code scores checked keys; blind double labels and per-language kappa. No primary LLM judge."],
                ["Early two-model check", "Full-history development gate before remaining scenario construction; failures reported."],
                ["Feasible scope", "One research model and one compaction; smaller pilot requires an explicit documented decision."],
            ], [180, 325]),
            ("p", "<b>Ablations and limits.</b> Assignment 4 compares unfiltered plain-text ledger, ledger position, halved/doubled budget, second model, repeated compaction, spelling variants and code mixing. Authored chats may be unusually clean; translations, author-label overlap and short histories limit generalization. Independent checking, double labels and reporting failures reduce these risks but do not remove them. A future MRL workshop edition is a plausible venue [V1]; the inspected 2026 edition has already passed, and no future deadline or acceptance is claimed."),
        ],
        [
            ("kicker", "REFERENCES AND REPRODUCIBILITY"),
            ("p", "The research sources below were opened and checked at their primary pages. Claims in this proposal are deliberately limited to what was read; arXiv preprints are identified as such. proposal/references.json records the claim and reading scope for each. Implementation, benchmark and cost evidence remain separate."),
            ("references", references),
            ("p", "<b>Reproducibility.</b> scripts/build_proposal.py creates this PDF and the editable HTML from proposal/content.py, the bibliography and script-generated costs. Evaluation runners, model revisions, raw development smoke output, test reports and the honest readiness checklist accompany the source. No held-out accuracy, research interval, human signoff, funding award or individual contribution is asserted without evidence."),
        ],
    ]
    # Continue the evaluation/deployment discussion on the business page to keep body text legible.
    continuation = next(i for i, b in enumerate(result[2]) if b[0] == "p" and b[1].startswith("System measures"))
    tail = result[2][continuation:]
    result[2] = result[2][:continuation]
    result[3] = [("kicker", "8. EVALUATION PLAN / CONTINUED"), *tail, *result[3]]
    return result
