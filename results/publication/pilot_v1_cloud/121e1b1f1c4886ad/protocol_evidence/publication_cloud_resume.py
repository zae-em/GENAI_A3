"""Resume the unchanged pilot in its existing approved Colab GPU runtime.

Orchestration only: never edits frozen study source, prompts, keys or observations.
The original bootstrap omitted config.json and re-extracts a running executable.
This helper restores only that already approved tokenizer metadata, verifies the
original registration, reuses the existing server, and makes progress inspectable.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback
from urllib.request import urlopen
import zipfile


def stamp():
    from datetime import datetime
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("Asia/Karachi")).isoformat()


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".writing")
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def status(out):
    progress = {}
    for stage in ("faithful", "history", "memory"):
        rows = []
        path = out / stage / "calls.jsonl"
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    pass  # A concurrent append is not a completed observation.
        progress[stage] = {"saved_calls": len(rows),
                           "errors": sum(bool(r.get("error")) for r in rows),
                           "last_call": rows[-1]["call_id"] if rows else None}
    state = out / "cloud_execution.json"
    return {"checked_at": stamp(), "execution": json.loads(state.read_text()) if state.exists() else None,
            "progress": progress}


def preflight(repo, out, approved):
    if os.name == "nt":
        raise RuntimeError("Colab/Linux GPU only; laptop inference is not authorized")
    import httpx
    sys.path.insert(0, str(repo))
    from research.pilot_v1.runtime import MODEL, MODEL_DIGEST, URL
    from research.pilot_v1.study import verify_registration

    gpu = subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], text=True)
    registration = json.loads((repo / "publication/pilot_v1/registration.json").read_text())
    original_assets = json.loads((repo / "publication/pilot_v1/cloud_assets.json").read_text())
    source = original_assets["qwen_approved_source"]
    relative = "models/qwen/tokenizer/config.json"
    target = repo / relative
    expected = registration["source_hashes"][relative]
    url = (f"https://huggingface.co/{source['tokenizer_repository']}/resolve/"
           f"{source['tokenizer_revision']}/config.json")
    if not target.exists():
        if not approved:
            raise PermissionError("The approved tokenizer metadata download must be explicitly enabled")
        with urlopen(url, timeout=60) as response:
            data = response.read(729)
        if len(data) != 728 or hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("Metadata differs from the original frozen tokenizer")
        target.write_bytes(data)
    if target.stat().st_size != 728 or hashlib.sha256(target.read_bytes()).hexdigest() != expected:
        raise ValueError("Existing tokenizer metadata differs from the original freeze")
    verify_registration()
    print("Original frozen inputs verified", flush=True)

    # Verify the originally approved assets, without extracting/replacing the server.
    verified = []
    setup = json.loads((repo / "runtime/cloud_setup.json").read_text())
    for record in setup["approved_asset_downloads"]:
        asset = repo / record["path"]
        with asset.open("rb") as handle:
            actual = hashlib.file_digest(handle, "sha256").hexdigest()
        if asset.stat().st_size != record["size_bytes"] or actual != record["sha256"]:
            raise ValueError("Existing approved cloud asset mismatch: " + record["path"])
        verified.append(record)
    with httpx.Client(timeout=240) as client:
        version = client.get(URL + "/api/version").raise_for_status().json()
        if version["version"] != original_assets["runtime_version"].removeprefix("v"):
            raise ValueError("Changed runtime version")
        tags = client.get(URL + "/api/tags").raise_for_status().json()
        if not any(m["name"] == MODEL and m["digest"] == MODEL_DIGEST for m in tags["models"]):
            raise ValueError("Changed model manifest; original gate remains required")
        print("Approved assets and model verified; checking GPU readiness", flush=True)
        warmup = client.post(URL + "/api/chat", json={"model": MODEL, "stream": False,
            "think": False, "messages": [{"role": "user", "content": "Return READY."}],
            "options": {"num_ctx": 8192, "num_predict": 8, "temperature": 0}, "keep_alive": "15m"})
        warmup.raise_for_status()
        loaded = client.get(URL + "/api/ps").raise_for_status().json()
    if not any(m.get("digest") == MODEL_DIGEST and m.get("size_vram", 0) > 0
               and m.get("context_length", 0) >= registration["context"] for m in loaded["models"]):
        raise RuntimeError("Approved model is not confirmed on GPU; refusing CPU fallback")
    evidence = out / "protocol_evidence"
    evidence.mkdir(exist_ok=True)
    report = {"checked_at": stamp(), "gpu": gpu.strip(), "runtime": version, "models": loaded,
              "verified_assets": verified, "restored_metadata": {"url": url, "bytes": 728, "sha256": expected},
              "warmup_not_research": warmup.json(), "frozen_source_changed": False}
    write_json(evidence / "cloud_resume_preflight.json", report)
    print("GPU readiness verified", flush=True)


def package(repo, out):
    import shutil
    evidence = out / "protocol_evidence"
    evidence.mkdir(exist_ok=True)
    for name in ("registration.json", "data_audit.json", "acquisition.json",
                 "supplemental_reference_code.json", "cloud_assets.json"):
        shutil.copy2(repo / "publication/pilot_v1" / name, evidence / name)
    for name in ("cloud_setup.json", "cloud_setup_diagnostic.txt"):
        path = repo / "runtime" / name
        if path.exists():
            shutil.copy2(path, evidence / name)
    shutil.copy2(Path(__file__), evidence / "publication_cloud_resume.py")
    archive = out.parent / "Anchor_Publication_Pilot_Results.zip"
    temporary = archive.with_suffix(".zip.writing")
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as handle:
        for path in sorted(out.rglob("*")):
            if path.is_file() and path.suffix in (".json", ".jsonl", ".html", ".txt", ".py", ".log"):
                handle.write(path, path.relative_to(out))
    temporary.replace(archive)
    return archive


def run(repo, out, approved):
    import fcntl
    with (out / "cloud_worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state = {"started_at": stamp(), "pid": os.getpid(), "status": "preflight",
                 "inference_location": "Colab GPU", "frozen_study_unchanged": True}
        write_json(out / "cloud_execution.json", state)
        failed = False
        try:
            preflight(repo, out, approved)
            for stage in ("faithful", "history", "memory"):
                state.update(status="running", stage=stage)
                write_json(out / "cloud_execution.json", state)
                print("START STAGE", stage, flush=True)
                subprocess.run([sys.executable, "-u", "-m", "research.pilot_v1.study", "--stage", stage,
                                "--results-dir", str(out)], cwd=repo, check=True)
            state.update(status="capture_completed")
        except Exception as error:
            failed = True
            state.update(status="failed", error_type=type(error).__name__, error=str(error))
            traceback.print_exc()
        finally:
            state["ended_at"] = stamp()
            write_json(out / "cloud_execution.json", state)
            analysis = subprocess.run([sys.executable, "-u", "-m", "research.pilot_v1.analyze",
                                       "--results-dir", str(out)], cwd=repo)
            state["analysis_exit_code"] = analysis.returncode
            write_json(out / "cloud_execution.json", state)
            archive = package(repo, out)
            print("RESULT ARCHIVE", archive, flush=True)
        return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--results-dir", type=Path, required=True)
    parser.add_argument("--mode", choices=("launch", "run", "status"), required=True)
    parser.add_argument("--approved-tokenizer-metadata", action="store_true")
    args = parser.parse_args()
    if args.mode != "status" and os.name == "nt":
        raise RuntimeError("Colab/Linux GPU only; laptop inference is not authorized")
    repo, out = args.repo.resolve(), args.results_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if args.mode == "status":
        print(json.dumps(status(out), indent=2))
    elif args.mode == "run":
        return run(repo, out, args.approved_tokenizer_metadata)
    else:
        state_path = out / "cloud_execution.json"
        if state_path.exists():
            state = json.loads(state_path.read_text())
            pid = state.get("pid")
            if state.get("status") in ("preflight", "running") and pid and Path(f"/proc/{pid}").exists():
                raise RuntimeError("A worker is already active; inspect status instead of launching again")
            raise RuntimeError("A prior worker exists; preserve and inspect its evidence before any explicit resume")
        command = [sys.executable, "-u", str(Path(__file__).resolve()), "--repo", str(repo),
                   "--results-dir", str(out), "--mode", "run"]
        if args.approved_tokenizer_metadata:
            command.append("--approved-tokenizer-metadata")
        with (out / "cloud_worker.log").open("ab") as log:
            process = subprocess.Popen(command, cwd=repo, stdout=log, stderr=log, start_new_session=True)
        print(json.dumps({"launched_pid": process.pid, "started_at": stamp(), "results": str(out)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
