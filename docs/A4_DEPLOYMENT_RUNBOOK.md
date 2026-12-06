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
approval. A separate delivery confirmation requires an enabled local account
adapter. Live account setup has been deferred to the team onsite. File exports
are available from Approvals and Calendar. Choose the forwarded-text
message type for quoted material that must be stored only as data.

External generic reminder alerts are optional. Enabling them and sending any
setup message require the user's explicit consent in the app. The existing
setup-test receipt is historical evidence; reproduction must not send another
message silently. A browser popup remains a separate user permission.

## Operations and recovery

The Docker build defaults to `python:3.12-slim`. A local rebuild can use
`--build-arg ANCHOR_BASE_IMAGE=<existing-checked-image>` after comparing that
image's `/app/requirements.lock` hash with this checkout. The Dockerfile still
installs the checked requirements and current source. This avoids downloading
already installed dependencies on the original laptop. CI builds from the default.
Pass the same image to `python -m scripts.verify_a4_compose --base-image <image>`
while the isolated stack is running to record its identity and lock match.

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

The cloud review URL hosts review collection and is separate from the AI product.
The owner-approved product URL is in `docs/TEAM_ACCESS.md`: a temporary Cloudflare
gateway to the isolated app on port 8502. A private access code is required and
admin controls are hidden. The laptop and connector must stay on for inference
and public access. The hostname can change on restart and has no uptime guarantee.

For this prepared local setup, `scripts/restart_a4_demo.ps1 -PublicProfile` starts
the protected isolated profile using the already approved private access file.
`python -m scripts.publish_a4_demo` opens its temporary connector. Do not start
duplicate connector processes. The private code is never printed by these
commands or copied into GitHub; share it privately with the authorized team.

The owner authorized this private-code temporary publication and ongoing shared
project pushes. New account/token types, paid hosting, external messages and
portal submissions still need the required approval. The actual hosted pipeline
result is in `results/a4/github_status.json`; local checks alone do not establish
remote success. Instructor access to the private demo and future evaluation
availability must still be verified.
