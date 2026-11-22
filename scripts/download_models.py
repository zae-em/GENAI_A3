"""Download only the model files explicitly approved by the students; verify official LFS SHA-256."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = {
    "qwen": ("Qwen/Qwen3-8B-GGUF", "Qwen3-8B-Q4_K_M.gguf", "Qwen/Qwen3-8B"),
    "alif": ("large-traversaal/Alif-1.0-8B-Instruct", "model-Q4_K_M.gguf", "large-traversaal/Alif-1.0-8B-Instruct"),
}
TOKENIZER_FILES = {"tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "chat_template.jinja"}

def metadata(repo):
    error = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(f"https://huggingface.co/api/models/{repo}?blobs=true", timeout=20) as response:
                return json.load(response)
        except OSError as exc:
            error = exc
            time.sleep(min(2**attempt, 5))
    raise RuntimeError(f"Official metadata unavailable for {repo}; cannot verify downloads") from error

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def download(repo, revision, entry, directory):
    name = entry["rfilename"]
    destination = directory / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    expected = entry.get("lfs", {}).get("sha256")
    size = entry.get("size", entry.get("lfs", {}).get("size"))
    if destination.exists() and (not size or destination.stat().st_size == size):
        if not expected or digest(destination) == expected:
            print(f"Already verified: {destination}", flush=True)
            return {"file": str(destination.relative_to(ROOT)), "bytes": destination.stat().st_size,
                    "sha256": digest(destination), "official_lfs_sha256": expected}
    partial = destination.with_suffix(destination.suffix + ".partial")
    url = f"https://huggingface.co/{repo}/resolve/{revision}/{name}?download=true"
    for attempt in range(20):
        start = partial.stat().st_size if partial.exists() else 0
        request = urllib.request.Request(url, headers={"Range": f"bytes={start}-"} if start else {})
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                append = start > 0 and response.status == 206
                with partial.open("ab" if append else "wb") as handle:
                    while block := response.read(4 * 1024 * 1024):
                        handle.write(block)
            if size and partial.stat().st_size != size:
                raise RuntimeError(f"Size mismatch: {partial.stat().st_size} != {size}")
            actual = digest(partial)
            if expected and actual != expected:
                partial.unlink()
                raise RuntimeError("Official LFS SHA-256 mismatch; removed corrupt partial")
            os.replace(partial, destination)
            print(f"Verified: {destination.name}", flush=True)
            return {"file": str(destination.relative_to(ROOT)), "bytes": destination.stat().st_size,
                    "sha256": actual, "official_lfs_sha256": expected, "source": url}
        except Exception as exc:
            print(f"Attempt {attempt + 1}: {name}: {exc}", flush=True)
            if attempt == 19:
                raise
            time.sleep(min(2 ** attempt, 15))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("models", nargs="+", choices=MODELS)
    parser.add_argument("--approved", action="store_true", help="Required: student authorized these downloads")
    args = parser.parse_args()
    if not args.approved:
        parser.error("Explicit student download approval is required")
    log_path = ROOT / "results" / "model_downloads.json"
    report = json.loads(log_path.read_text()) if log_path.exists() else {"models": {}}
    for key in args.models:
        repo, weight_name, tokenizer_repo = MODELS[key]
        info = metadata(repo)
        token_info = metadata(tokenizer_repo)
        weights = next(x for x in info["siblings"] if x["rfilename"] == weight_name)
        records = [download(repo, info["sha"], weights, ROOT / "models" / key)]
        for entry in token_info["siblings"]:
            if entry["rfilename"] in TOKENIZER_FILES:
                records.append(download(tokenizer_repo, token_info["sha"], entry,
                                        ROOT / "models" / key / "tokenizer"))
        report["models"][key] = {"repository": repo, "revision": info["sha"],
            "tokenizer_repository": tokenizer_repo, "tokenizer_revision": token_info["sha"],
            "checked_at": datetime.now(timezone.utc).isoformat(), "files": records}
        log_path.parent.mkdir(exist_ok=True)
        log_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

if __name__ == "__main__":
    main()
