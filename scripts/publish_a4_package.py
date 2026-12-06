"""Publish the owner-authorized shared ZIP as a clearly limited GitHub prerelease."""
import argparse
import hashlib
import json
from datetime import datetime, timezone

import httpx

from app.core.config import ROOT
from scripts.github_a4 import existing_credential


def incomplete_upload(asset):
    """Only an empty GitHub upload placeholder is safe to remove automatically."""
    return asset.get("state") == "starter" and asset.get("size") == 0


def upload_chunks(raw, size=64 * 1024):
    # Bound each socket write instead of sending a multi-megabyte event at once.
    for offset in range(0, len(raw), size):
        yield raw[offset:offset + size]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approved-shared-publication", action="store_true", required=True)
    args = parser.parse_args()
    authorization = json.loads((ROOT / "docs/authorizations.json").read_text(encoding="utf-8"))
    if not args.approved_shared_publication or not authorization.get("remote_push"):
        raise SystemExit("Shared GitHub publication approval is required")
    receipt = json.loads((ROOT / "dist/assignment4_package_verification.json").read_text(encoding="utf-8"))
    archive = ROOT / "dist/Anchor_Assignment4_Package.zip"
    raw = archive.read_bytes()
    if hashlib.sha256(raw).hexdigest() != receipt["sha256"] or not receipt["packaged_commit_published"]:
        raise SystemExit("Publish a verified package of an already pushed commit")
    credential = existing_credential()
    if not credential:
        raise SystemExit("Existing GitHub credential unavailable; no new token created")
    headers = {"Accept": "application/vnd.github+json", "Authorization": "Bearer " + credential,
               "X-GitHub-Api-Version": "2022-11-28"}
    base = "/repos/zae-em/GENAI_A3"
    tag = "a4-evidence-" + receipt["git_head"][:12]
    body = ("Owner-requested shared Assignment 4 material: source and genuine Git history, "
            "completed limited component observations and rescoring, IEEE paper, editable investor pitch/Canvas, "
            "AI card/declaration, deployment and teammate/agent knowledge base.\n\n"
            "This is a limited-evidence prerelease, not certification of full rubric readiness. "
            "The original held-out memory study, two-person generated-output ratings, some planned product "
            "integrations and genuine individual/live-evaluation evidence remain incomplete. "
            "Open START_HERE.html and EVIDENCE_CHECKLIST.md. No credentials, private access code, databases "
            "or model weights are included. The temporary demo needs the host laptop awake.\n\n"
            "ZIP SHA256: `" + receipt["sha256"] + "`")
    with httpx.Client(base_url="https://api.github.com", headers=headers, timeout=120) as client:
        response = client.get(base + "/releases/tags/" + tag)
        if response.status_code == 404:
            response = client.post(base + "/releases", json={"tag_name": tag,
                                   "target_commitish": receipt["git_head"],
                                   "name": "Assignment 4 - available product and limited evidence",
                                   "body": body, "draft": False, "prerelease": True})
        response.raise_for_status()
        release = response.json()
        asset = next((item for item in release.get("assets", []) if item["name"] == archive.name), None)
        if asset and incomplete_upload(asset):
            if release["tag_name"] != tag:
                raise ValueError("Refusing to change another release's upload")
            response = client.delete(f"{base}/releases/assets/{asset['id']}")
            response.raise_for_status()
            asset = None
        if not asset:
            response = client.post(f"https://uploads.github.com{base}/releases/{release['id']}/assets",
                                   params={"name": archive.name}, content=upload_chunks(raw),
                                   headers={"Content-Type": "application/zip", "Content-Length": str(len(raw))})
            response.raise_for_status()
            asset = response.json()
    # Read the public download without credentials and independently check all bytes.
    public_hash = hashlib.sha256()
    with httpx.stream("GET", asset["browser_download_url"], follow_redirects=True, timeout=120) as response:
        response.raise_for_status()
        for chunk in response.iter_bytes():
            public_hash.update(chunk)
    if public_hash.hexdigest() != receipt["sha256"]:
        raise ValueError("Public release asset differs from the verified local ZIP")
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "release_url": release["html_url"],
              "download_url": asset["browser_download_url"], "tag": tag, "prerelease": release["prerelease"],
              "source_commit": receipt["git_head"], "sha256": receipt["sha256"],
              "public_download_hash_verified": True, "new_account_or_token_created": False,
              "course_submission_performed": False}
    (ROOT / "dist/assignment4_public_release.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
