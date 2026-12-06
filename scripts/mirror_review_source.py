"""Share the owned review UI source without provider config, credentials or state."""
import hashlib
import json
import subprocess
from datetime import datetime, timezone

from app.core.config import ROOT


def main():
    source = ROOT / "cloud-review"
    destination = ROOT / "review_cloud"
    names = subprocess.check_output(["git", "ls-files", "-z"], cwd=source).decode().split("\0")
    copied = []
    excluded = {".npmrc", "README.md", "scripts/verify-review-ui.mjs"}
    for name in names:
        if not name or name in excluded or name.startswith(".openai/"):
            continue
        relative = destination / name
        if not relative.resolve().is_relative_to(destination.resolve()):
            raise ValueError("Source path escaped the mirror")
        data = subprocess.check_output(["git", "show", "HEAD:"+name], cwd=source)
        relative.parent.mkdir(parents=True, exist_ok=True)
        relative.write_bytes(data)
        copied.append({"path": name, "sha256": hashlib.sha256(data).hexdigest()})
    notice = """# Anchor review UI source mirror

This is the application source of the existing phone review UI, provided so
teammates and their agents can inspect the collection process. The live cloud
review site is unchanged. The owner reopened only necessary final human checks.
The new `app/final/` and `/api/final-review` source is work in progress and has
not been published. This mirror does not deploy it or create human records.

Provider hosting metadata, credentials, `.dev.vars`, local databases,
`node_modules` and deployment archives are excluded. The original managed Sites
checkout remains separate. Publishing a new copy, creating an account/token or
changing the live site requires the owner's explicit authorization.

Read `../MUSA_TO_DO.md` before resuming the unfinished closeout. Core files:
`app/final/review-app.tsx`, `lib/final-review.ts`, `app/review-app.tsx`, `app/review-widgets.tsx`,
`lib/review-service.ts`, `lib/review-ui-state.ts`, the API routes, SQL schema and
`app/data/review-batch.json`. The batch is fictional source material, not human
acceptance evidence; accepted records remain in the main project's data folder.

The service/navigation tests use built-in Node facilities and temporary fixtures:

```powershell
cd review_cloud
node --experimental-strip-types --test tests/final-review.test.ts tests/review-service.test.ts tests/review-ui-state.test.ts
```

The original framework build helpers are retained for source context and may
expect a configured Sites development environment. They do not provide hosting
credentials. For the actual AI product, use the main repository's Python/Compose
setup and knowledge base rather than this ancillary review UI.
"""
    (destination / "README.md").write_text(notice, encoding="utf-8", newline="\n")
    result = {"mirrored_at": datetime.now(timezone.utc).isoformat(), "source_commit": subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=source, text=True).strip(), "files": copied,
        "excluded": [*sorted(excluded), ".openai/", "untracked/ignored provider and private state"],
        "live_site_changed": False, "human_records_created": False}
    (ROOT / "results/a4/review_source_mirror.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"source_commit": result["source_commit"], "files": len(copied), "live_site_changed": False}))


if __name__ == "__main__":
    main()
