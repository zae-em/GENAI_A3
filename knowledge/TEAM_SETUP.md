# Open the project on another laptop

## Get the shared work

Clone the GitHub repository and select the branch named in `STATE.json` or the
open Assignment 4 pull request. Do not assume `main` contains the latest work
before the pull request is merged.

```powershell
git clone https://github.com/zae-em/GENAI_A3.git
cd GENAI_A3
git checkout codex/a4-finalization
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
.\.venv\Scripts\python.exe -m scripts.verify
```

On macOS/Linux, use `python3 -m venv .venv` and `.venv/bin/python`. A clean
checkout contains software and fictional evidence, not the owner's credentials,
private databases or model weights.

## Use evidence without running a model

Once the final observation log has been pushed:

```powershell
.\.venv\Scripts\python.exe -m scripts.analyze_a4
```

This regenerates tables from the included observations and requires no paid API,
GPU training or model download. If the state says inference is still running,
wait for the completed log; do not call an incomplete snapshot a final result.

## Run your own local product

Read README and `docs/A4_DEPLOYMENT_RUNBOOK.md`. Prepare your own local `.env`
using `scripts/setup_local.py` after approving local credential creation. You
must separately approve any model/tokenizer download. The official assets,
revisions and checksums are documented in `results/model_downloads.json`.
No download starts merely by cloning or running the unit tests.

Install the official Ollama runtime, use the approved model assets, initialize
the database and start the application. With Docker Engine available, Compose
starts the app services in one command; the existing host inference service is
an explicit prerequisite. CPU inference can be slow. Do not invent performance
claims from another machine's measurements.

## Use Zaeem's published demo

The published product URL is recorded in `docs/TEAM_ACCESS.md` when available.
Ask Zaeem privately for its demo access code; the code is deliberately absent
from GitHub. The temporary link works only while his laptop, app and connector
are running. Its hostname can change after a tunnel restart. The cloud data
review forms are a separate service and are not changed by this deployment.

The shared demo uses fictional data visible to other code holders. Do not enter
personal messages or real addresses. Admin controls are hidden. A public demo
does not give a teammate access to the laptop filesystem or private model API.
