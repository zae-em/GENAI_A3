"""Read-only, repeatable environment and public model metadata audit. No model downloads."""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def command(args):
    result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return {"exit_code": result.returncode, "stdout": result.stdout.strip(), "stderr": result.stderr.strip()}

def fetch(url):
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            return {"url": url, "ok": True, "data": json.load(response)}
    except Exception as exc:
        return {"url": url, "ok": False, "error": str(exc)}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--public-model-metadata", action="store_true")
    args = parser.parse_args()
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "platform": platform.platform(),
              "python": platform.python_version(), "commands": {x: shutil.which(x) for x in
              ["ollama", "python", "git", "docker", "nvidia-smi"]}}
    if os.name == "nt":
        ps = """[ordered]@{
os=(Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,TotalVisibleMemorySize);
cpu=(Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors);
gpu=(Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM,DriverVersion);
drives=@(Get-PSDrive -PSProvider FileSystem | Select-Object Name,Free,Used)
} | ConvertTo-Json -Depth 5"""
        raw = command(["powershell", "-NoProfile", "-Command", ps])
        report["hardware"] = json.loads(raw["stdout"]) if raw["exit_code"] == 0 else raw
    report["ollama"] = fetch("http://127.0.0.1:11434/api/tags")
    if args.public_model_metadata:
        report["model_files"] = {}
        for model in ["Qwen/Qwen3-8B-GGUF", "large-traversaal/Alif-1.0-8B-Instruct"]:
            result = fetch(f"https://huggingface.co/api/models/{model}/tree/main")
            if result["ok"]:
                result["data"] = [{"path": x["path"], "size_bytes": x.get("size")} for x in result["data"]
                                  if "Q4_K_M" in x["path"] or "tokenizer" in x["path"]]
            report["model_files"][model] = result
    destination = ROOT / "results" / "environment.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
