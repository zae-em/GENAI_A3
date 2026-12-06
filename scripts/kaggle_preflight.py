"""Prepare the exact approved assets on a GPU host; never capture scored answers."""
import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import tarfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import PurePosixPath

from app.core.config import ROOT

RUNTIME = {
    "version": "0.40.21",
    "url": "https://github.com/ollama/ollama/releases/download/v0.40.21/ollama-linux-amd64.tar.zst",
    "bytes": 1678084821,
    "sha256": "cd138f8e33433ad7d5c227859e7dc04f6333e69fb1ad1729da5d972602064d7b",
    "source": "https://api.github.com/repos/ollama/ollama/releases/tags/v0.40.21",
}


def asset_requests(manifest):
    result = []
    for model, info in manifest["models"].items():
        for asset in info["files"]:
            relative = PurePosixPath(asset["file"].replace("\\", "/"))
            if relative.is_absolute() or ".." in relative.parts or relative.parts[:2] != ("models", model):
                raise ValueError("Unexpected asset destination")
            weights = relative.suffix == ".gguf"
            repo = info["repository" if weights else "tokenizer_repository"]
            revision = info["revision" if weights else "tokenizer_revision"]
            result.append({"file": relative.as_posix(), "bytes": asset["bytes"], "sha256": asset["sha256"],
                           "url": f"https://huggingface.co/{repo}/resolve/{revision}/{relative.name}?download=true"})
    return result


def checked_file(path, spec):
    if not path.is_file() or path.stat().st_size != spec["bytes"]:
        return False
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest() == spec["sha256"]


def download(spec, path):
    if checked_file(path, spec):
        return
    if path.exists():
        raise ValueError(f"Existing file differs: {path.name}; do not silently replace it")
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix+".partial")
    with urllib.request.urlopen(spec["url"], timeout=120) as source, partial.open("wb") as target:
        shutil.copyfileobj(source, target, length=1024*1024)
    if not checked_file(partial, spec):
        raise ValueError(f"Download checksum/size failed: {path.name}")
    partial.replace(path)


def api(endpoint, data=None):
    payload = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request("http://127.0.0.1:11434"+endpoint, data=payload,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-approved-downloads", action="store_true")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "results/model_downloads.json").read_text(encoding="utf-8"))
    requests = asset_requests(manifest)
    plan = {"runtime": RUNTIME, "model_assets": requests,
            "download_bytes": sum(item["bytes"] for item in requests)+RUNTIME["bytes"],
            "scored_model_calls": 0}
    if not args.allow_approved_downloads:
        print(json.dumps(plan, indent=2))
        return
    if platform.system() != "Linux" or platform.machine() not in {"x86_64", "AMD64"}:
        raise SystemExit("This optional setup is only for a separately approved Linux x86 GPU host")
    gpu = subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv"], text=True)
    if not gpu.strip().splitlines()[1:]:
        raise SystemExit("No assigned GPU; no downloads started")
    runtime = ROOT / "runtime/kaggle"
    runtime.mkdir(parents=True, exist_ok=True)
    archive = runtime / "ollama-linux-amd64.tar.zst"
    download(RUNTIME, archive)
    # zstandard is a setup-only decompressor; the model/runtime bytes are pinned above.
    import zstandard
    with archive.open("rb") as source, zstandard.ZstdDecompressor().stream_reader(source) as stream:
        with tarfile.open(fileobj=stream, mode="r|") as bundle:
            bundle.extractall(runtime, filter="data")
    for spec in requests:
        download(spec, ROOT / spec["file"])
    executable = runtime / "bin/ollama"
    env = dict(os.environ, OLLAMA_HOST="127.0.0.1:11434", OLLAMA_MODELS=str(runtime / "models"),
               OLLAMA_CONTEXT_LENGTH="16384", OLLAMA_NUM_PARALLEL="1", OLLAMA_MAX_LOADED_MODELS="1")
    log = (runtime / "server.log").open("a")
    service = subprocess.Popen([str(executable), "serve"], env=env, stdout=log, stderr=log)
    for _ in range(60):
        try:
            version = api("/api/version")["version"]
            break
        except OSError:
            if service.poll() is not None:
                raise RuntimeError("Ollama failed; inspect runtime/kaggle/server.log") from None
            time.sleep(1)
    else:
        service.terminate()
        raise RuntimeError("Local Ollama did not become ready")
    if version != RUNTIME["version"]:
        raise ValueError("Runtime version differs; no scored calls permitted")
    for model in manifest["models"]:
        weight = next(spec for spec in requests if spec["file"].startswith("models/"+model+"/") and spec["file"].endswith(".gguf"))
        modelfile = runtime / (model+".Modelfile")
        modelfile.write_text(f'FROM "{(ROOT / weight["file"]).as_posix()}"\nPARAMETER num_ctx 8192\nPARAMETER temperature 0\n')
        subprocess.run([str(executable), "create", "anchor-"+model, "-f", str(modelfile)], env=env, check=True)
    digests = {row["name"].split(":")[0]: row["digest"] for row in api("/api/tags")["models"]}
    registered = json.loads((ROOT / "data/memory_development_v3/study.json").read_text(encoding="utf-8"))
    if any(digests.get("anchor-"+name) != digest for name, digest in registered["model_digests"].items()):
        raise ValueError("Model registration differs; stop before scoring")
    record = dict(plan, checked_at=datetime.now(timezone.utc).isoformat(), platform=platform.platform(),
                  gpu=gpu, ollama_version=version, model_digests=digests,
                  source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                  status="assets_verified_no_scored_calls", next_step="Register a distinct GPU capture before inference; preserve CPU observations")
    target = ROOT / "results/kaggle_preflight.json"
    target.write_text(json.dumps(record, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
