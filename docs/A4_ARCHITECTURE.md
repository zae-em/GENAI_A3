# Anchor architecture

The model reads a message and proposes an interpretation or action. Python decides
dates, active rules and whether a proposed action is permitted. The user confirms
new instructions and approves email drafts. These decisions are separate.

```mermaid
flowchart TD
    U[User on Streamlit web app] --> API[FastAPI: authenticated user, per-user lock]
    API --> X[AI: structured instruction extraction]
    X --> P[Pending interpretation]
    P --> C[Human confirms or cancels]
    C --> L[(SQLite instruction ledger)]
    API --> F[Code: exclude forwarded data from action history]
    F --> S[AI: budgeted summary when compaction is needed]
    L --> A[Code: select active instructions using clock]
    S --> M[AI: propose one typed tool call]
    A --> M
    M --> V[Code: validate schema and resolve time]
    V --> G[Code: guard with actual active rules]
    G --> D[Email draft awaiting approval]
    D --> R[Human approval and rule recheck]
    R --> E[Download approved draft]
    R --> XW[Separate delivery confirmation and current-rule check]
    API --> CE[Review calendar proposal]
    CE --> IC[Download calendar file]
    CE --> XW
    XW --> AC[Configured account adapter in local profile]
    G --> T[(Stored task)]
    G --> Q[(Queued reminder)]
    Q --> W[Dedicated scheduler]
    W --> H[Local chat reminder]
    W --> N[Consented generic ntfy alert]
    API --> O[(Model and tool observability logs)]
```

## Components

| Component | Responsibility | Uses AI? |
|---|---|---|
| `web/streamlit_app.py` | Chat, source-visible ledger, confirmation, draft approval, reminder consent, tasks and logs | No |
| `app/api/main.py` | HTTP boundary, per-user authentication and request serialization | No |
| `app/memory/extractor.py` | Parse a candidate instruction into the typed schema; reject invalid source copies | Model interpretation, code validation |
| `app/memory/scope.py` | Resolve original phrases, timezone, interval boundaries and instruction status | No |
| `app/memory/ledger.py` | Propose, confirm, replace, revoke, delete and render confirmed instructions | No |
| `app/memory/compactor.py` | Select old turns and budget tokens; request a summary | Model summary, code budget |
| `app/agent/loop.py` | Request one typed plan, then invoke the guarded tool boundary | Model planning |
| `app/agent/guard.py` | Apply recipient/CC and reminder-time rules; block unresolved conditions | No |
| `app/agent/tools.py` | Validate and store actions; recheck approval | No |
| `app/features/` | Task versions and edits, rule replacements, audit-chain verification, exports and confirmed external actions | No |
| `app/integrations/` | Deliver previously confirmed content when the local owner connects an account | No |
| `app/scheduler/jobs.py` | Claim a due reminder once; deliver locally and optionally notify externally | No |
| `app/llm/client.py` | Local tokenizer, context checks, runtime calls, version and latency logging | Inference adapter |
| `eval/` and `scripts/analyze_a4.py` | Experiments and reproducible scoring | Models only during inference; metrics are code |

## Persistent records

`Message` stores user/assistant turns and whether a source is forwarded.
`Instruction` links the source message to an interpretation, validity interval,
status, replacement and prompt version. `Summary` stores compacted text and its
token budget. `ToolCall` stores proposed arguments, code guard result, approval
and outcome. `Reminder` records local and external delivery separately.
`NotificationSubscription` contains an explicitly consented private routing
address; this table never enters the ZIP. `Task` stores the requested task.
`ModelCall` stores model/prompt/configuration, tokens, latency and errors.
`InstructionEditLink` connects an edit proposal to its original version.
`CalendarProposal` stores a reviewed event. `ExternalAction` records attempts
and provider receipts. `AuditEvent` records mutations and the preceding event hash.

Users can see only their own rows. The demo user is allow-listed; this is not an
open signup service. Separate API and admin keys live in the local environment.
The API runs with a single worker so its per-user locks are effective. Run only
one scheduler against its persistent job store.

## AI and authority

An instruction is inactive until the person confirms it. A valid model JSON
object can still have the wrong meaning. The displayed source, pending state and
cancel/new-proposal path address that risk without pretending to eliminate it.
The model cannot create tools, approve email, decide expiry, or calculate metrics.
An explicit Action request uses `/actions` to bypass standing-rule extraction;
it retains the same agent, schema checks, ledger guard and draft approval.
The ledger supports a restricted vocabulary; unknown constraints are not a
general policy engine. External-account actions require a separate confirmation,
an unchanged content hash and user ownership. A send with an uncertain outcome
is held for reconciliation. The shared demonstration disables these actions.

The external ntfy inbox is public to anyone knowing its random address. Only a
generic alert leaves the machine, after consent. Receipt from the service does
not prove a person saw a popup. Product deployment and review-form deployment
are different: the cloud review URL does not provide the AI product.
