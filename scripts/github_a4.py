"""Owner-approved draft PR and read-only hosted CI evidence, using existing Git credentials."""
import argparse
import json
import os
import subprocess
from datetime import datetime, timezone

import httpx

from app.core.config import ROOT


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def existing_credential():
    env = os.environ.copy()
    env.update(GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    result = subprocess.run(["git", "credential", "fill"], cwd=ROOT,
                            input="protocol=https\nhost=github.com\n\n", text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    fields = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    return fields.get("password") if result.returncode == 0 else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft-pr", action="store_true")
    parser.add_argument("--out", default="results/a4/github_status.json", help="Evidence path relative to this repository")
    args = parser.parse_args()
    authorization = json.loads((ROOT / "docs/authorizations.json").read_text(encoding="utf-8"))
    if args.draft_pr and not authorization.get("teammate_knowledge_base_requested"):
        raise SystemExit("Latest shared-project publication authorization missing")
    credential = existing_credential()
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if credential:
        headers["Authorization"] = "Bearer "+credential
    branch, local_head = git("branch", "--show-current"), git("rev-parse", "HEAD")
    ref = git("ls-remote", "--heads", "origin", branch).split()
    remote_head = ref[0] if ref else None
    with httpx.Client(base_url="https://api.github.com", headers=headers, timeout=60) as client:
        repository = client.get("/repos/zae-em/GENAI_A3")
        repository.raise_for_status()
        repo = repository.json()
        response = client.get("/repos/zae-em/GENAI_A3/pulls", params={"head": "zae-em:"+branch, "state": "open"})
        response.raise_for_status()
        pulls = response.json()
        pull = pulls[0] if pulls else None
        if args.draft_pr:
            if not credential:
                raise SystemExit("Existing GitHub credential lacks API access; no token or account was created")
            payload = {"title": "Complete A4 product controls, shared setup and audited evaluation",
                       "body": (ROOT / "docs/A4_PR_DESCRIPTION.md").read_text(encoding="utf-8")}
            if pull:
                response = client.patch(f"/repos/zae-em/GENAI_A3/pulls/{pull['number']}", json=payload)
            else:
                response = client.post("/repos/zae-em/GENAI_A3/pulls", json=payload | {
                    "head": branch, "base": repo["default_branch"], "draft": True})
            response.raise_for_status()
            pull = response.json()
        response = client.get("/repos/zae-em/GENAI_A3/actions/runs", params={"branch": branch, "per_page": 10})
        response.raise_for_status()
        runs = [run for run in response.json().get("workflow_runs", []) if run["head_sha"] == remote_head]
        run = runs[0] if runs else None
    result = {"checked_at": datetime.now(timezone.utc).isoformat(), "repository": repo["html_url"],
              "visibility": repo.get("visibility"), "default_branch": repo["default_branch"], "branch": branch,
              "local_head": local_head, "remote_head": remote_head, "pushed": local_head == remote_head,
              "pull_request": pull["html_url"] if pull else None, "pull_request_draft": pull.get("draft") if pull else None,
              "ci_run_url": run["html_url"] if run else None, "ci_run_id": run["id"] if run else None,
              "ci_status": run["status"] if run else None, "ci_conclusion": run["conclusion"] if run else None,
              "ci_head_sha": run["head_sha"] if run else None, "existing_credential_used": bool(credential),
              "new_token_created": False, "new_account_created": False}
    destination = (ROOT / args.out).resolve()
    if not destination.is_relative_to(ROOT.resolve()):
        raise ValueError("GitHub evidence output must stay in this repository")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
