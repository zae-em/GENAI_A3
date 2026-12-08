"""Prepare the explicitly approved Qwen assets on a free Linux GPU notebook.

No billing/account/key setup. Only public pinned assets are acquired, and every
download is checked against a previously recorded hash and byte length.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import time
from pathlib import Path
from urllib.request import Request, urlopen

from research.pilot_v1.runtime import MODEL, MODEL_DIGEST, ROOT, URL


def download(url, target, size, sha256):
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        temporary = target.with_name(target.name+".partial")
        digest = hashlib.sha256()
        received = 0
        with urlopen(Request(url, headers={"User-Agent": "Anchor-approved-GPU-pilot"}), timeout=90) as source:
            with temporary.open("wb") as sink:
                while chunk := source.read(1024*1024):
                    received += len(chunk)
                    if received > size:
                        raise ValueError("Download exceeds pinned size")
                    sink.write(chunk)
                    digest.update(chunk)
        if received != size or digest.hexdigest() != sha256:
            raise ValueError(f"Downloaded asset mismatch: {target.name}")
        temporary.replace(target)
    with target.open("rb") as handle:
        actual = hashlib.file_digest(handle, "sha256").hexdigest()
    if target.stat().st_size != size or actual != sha256:
        raise ValueError(f"Existing asset mismatch: {target.name}")
    return {"url": url, "path": target.relative_to(ROOT).as_posix(), "size_bytes": size, "sha256": actual}


def setup(approved):
    if not approved:
        raise PermissionError("New-location downloads require explicit owner approval")
    if os.name == "nt":
        raise RuntimeError("This bootstrap is only for a Linux cloud notebook")
    gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                         capture_output=True, text=True)
    if gpu.returncode:
        raise RuntimeError("No NVIDIA GPU allocated. Select a free GPU runtime; do not enable billing.")
    assets = json.loads((ROOT / "publication/pilot_v1/cloud_assets.json").read_text())
    runtime_asset = next(x for x in assets["runtime_assets"] if x["name"] == "ollama-linux-amd64.tar.zst")
    model_info = assets["qwen_approved_source"]
    required = runtime_asset["size"]+sum(x["bytes"] for x in model_info["files"])
    if shutil.disk_usage(ROOT).free < required*3:
        raise RuntimeError("Insufficient free space for verified downloads and runtime extraction")
    acquired = []
    archive = ROOT / "runtime/cloud_assets" / runtime_asset["name"]
    acquired.append(download(runtime_asset["browser_download_url"], archive, runtime_asset["size"],
                             runtime_asset["digest"].removeprefix("sha256:")))
    runtime = ROOT / "runtime/cloud_ollama"
    runtime.mkdir(parents=True, exist_ok=True)
    import zstandard
    with archive.open("rb") as source:
        with zstandard.ZstdDecompressor().stream_reader(source) as stream:
            with tarfile.open(fileobj=stream, mode="r|") as package:
                package.extractall(runtime, filter="data")
    binaries = list(runtime.rglob("ollama"))
    binary = next(path for path in binaries if path.is_file() and path.parent.name == "bin")
    binary.chmod(binary.stat().st_mode | 0o111)
    for record in model_info["files"]:
        relative = Path(record["file"].replace("\\", "/"))
        tokenizer = relative.name != "Qwen3-8B-Q4_K_M.gguf"
        repository = model_info["tokenizer_repository"] if tokenizer else model_info["repository"]
        revision = model_info["tokenizer_revision"] if tokenizer else model_info["revision"]
        url = f"https://huggingface.co/{repository}/resolve/{revision}/{relative.name}"
        acquired.append(download(url, ROOT / relative, record["bytes"], record["sha256"]))
    environment = os.environ.copy()
    environment.update(OLLAMA_HOST="127.0.0.1:11434", OLLAMA_MODELS=str(ROOT / "runtime/cloud_model_store"),
                       OLLAMA_NUM_PARALLEL="1", OLLAMA_MAX_LOADED_MODELS="1", OLLAMA_NO_CLOUD="1")
    log_path = ROOT / "runtime/cloud_ollama_server.log"
    with log_path.open("ab") as log:
        process = subprocess.Popen([str(binary), "serve"], stdout=log, stderr=log, env=environment)
    import httpx
    for _ in range(60):
        try:
            version = httpx.get(URL+"/api/version", timeout=2).raise_for_status().json()
            break
        except httpx.HTTPError:
            if process.poll() is not None:
                raise RuntimeError("GPU runtime exited; inspect the local server log") from None
            time.sleep(1)
    else:
        raise RuntimeError("GPU runtime did not become available")
    expected = assets["runtime_version"].removeprefix("v")
    if version.get("version") != expected:
        raise ValueError("Runtime version differs from the pinned setup")
    model_file = ROOT / "runtime/cloud_qwen.Modelfile"
    model_file.write_text(f'FROM "{(ROOT / "models/qwen/Qwen3-8B-Q4_K_M.gguf").as_posix()}"\n'
                          'PARAMETER num_ctx 8192\nPARAMETER temperature 0\n', encoding="utf-8")
    subprocess.run([str(binary), "create", MODEL, "-f", str(model_file)], env=environment, check=True)
    tags = httpx.get(URL+"/api/tags", timeout=10).raise_for_status().json()
    if not any(x["name"] == MODEL and x["digest"] == MODEL_DIGEST for x in tags["models"]):
        raise ValueError("Imported model manifest differs from local pilot; do not silently change the model gate")
    with httpx.Client(timeout=180) as client:
        warmup = client.post(URL+"/api/chat", json={"model": MODEL, "stream": False, "think": False,
                            "messages": [{"role": "user", "content": "Return READY."}],
                            "options": {"num_ctx": 8192, "num_predict": 8, "temperature": 0}})
        warmup.raise_for_status()
        processes = client.get(URL+"/api/ps").raise_for_status().json()
    if not any(x.get("digest") == MODEL_DIGEST and x.get("size_vram", 0) > 0
               for x in processes.get("models", [])):
        raise RuntimeError("Runtime did not load the approved model onto GPU; refusing an unnoticed CPU run")
    report = {"platform": "Linux GPU notebook", "gpu": gpu.stdout.strip(), "runtime": version,
              "approved_asset_downloads": acquired, "models": processes,
              "warmup_not_a_research_observation": warmup.json(), "new_model_family": False,
              "paid_api_used": False, "api_keys_created": False}
    target = ROOT / "runtime/cloud_setup.json"
    target.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"gpu": report["gpu"], "runtime": version,
                      "verified_asset_bytes": sum(x["size_bytes"] for x in acquired)}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approved-downloads", action="store_true")
    setup(parser.parse_args().approved_downloads)
