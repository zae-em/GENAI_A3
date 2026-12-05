# Start and operate Anchor

## Local setup

Use Python and the pinned dependencies from the repository. Run
`python scripts/setup_local.py` to prepare an ignored local environment file,
then `python scripts/init_db.py`. The setup creates local API/admin credentials;
never put them in Git, a slide or an instructor ZIP. New credential creation
requires the owner's approval under this project's operating rules.

The model weights and official tokenizer are a separate approved prerequisite.
Start the installed Ollama runtime using its existing model storage, then verify
`anchor-qwen` is listed. The model download/registration instructions in README
record the permitted assets. No startup script silently downloads a model.

With Docker Engine running:

```powershell
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

Open `http://127.0.0.1:8501`; API documentation is
`http://127.0.0.1:8000/docs`. Compose runs database migrations, backend, web and
the dedicated reminder scheduler using the application image. The backend
healthcheck precedes web startup. Inference remains the host's existing Ollama
service at `host.docker.internal:11434`; no public raw Ollama endpoint is needed.
This is a documented external prerequisite, not a bundled hosted inference
service. All application ports bind to the loopback interface by default.

On Windows without Docker Engine, `scripts/start.ps1` launches the same local
application services. Check `runtime/services.json` and the local logs.
`scripts/restart.ps1` targets only those recorded services.

## User workflow

Choose a conversation language and send an instruction. Read its interpretation
and validity period before confirming. Cancel incorrect interpretations and send
the corrected instruction. The ledger page shows active, pending and expired
state. A new confirmed instruction can replace a matching old rule; the UI asks
which one when several match. Deletion disables a ledger row; it does not erase
the stored source chat.

Ask for a task with explicit text, a reminder with a clear duration or clock
time, or an email draft with recipients and content. Choose **Action request**
for a one-time operation; this avoids mistakenly proposing a lasting rule.
The action still passes through the actual ledger guard. View saved tasks and queued
reminders in their respective pages. Review an email draft's TO/CC/body before
approval. Approval stores the draft; it sends no email. Choose the forwarded-text
message type for quoted material that must be stored only as data.

External generic reminder alerts are optional. Enabling them and sending any
setup message require the user's explicit consent in the app. The existing
setup-test receipt is historical evidence; reproduction must not send another
message silently. A browser popup remains a separate user permission.

## Operations and recovery

Call log shows model/prompt versions, tokens, measured latency, errors and guard
outcomes. `/observability` summarizes only the authenticated user's calls.
Keep the model runtime private. Run a single backend worker and a single
scheduler. Back up the local runtime database privately before a migration.
Never include local conversations, private notification addresses or credentials
in a public backup or assignment ZIP.

If the model fails, the UI surfaces an error or asks for clarification. It does
not silently replace inference with the keyword benchmark. When an external
notification fails, local reminder delivery has its own status and an uncertain
remote send is not blindly retried. The demo clock is off unless explicitly
enabled in the local configuration. Restore real time after a controlled demo.

## Public evaluation availability

The existing cloud URL hosts review collection, not the AI product. A real public
product deployment still needs an authenticated web gateway and continuously
available inference during evaluation. The laptop must remain on if it supplies
that inference. Do not claim a local URL or a review form meets public deployment.

Cloud product publishing, new access tokens/accounts, paid hosting or a new
remote repository push require explicit owner approval. The code, container and
runbook can be reviewed before that final action. No paid resource is enabled by
this package. Instructor repository access and a live remote pipeline must also
be verified; local tests do not establish either.
