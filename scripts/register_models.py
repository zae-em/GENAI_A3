"""Import previously downloaded, hash-verified local GGUF files into Ollama. No pull/download."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ollama", default=str(ROOT / "runtime" / "ollama" / "ollama.exe"))
    parser.add_argument("models", nargs="*", choices=["qwen", "alif"], default=["qwen", "alif"])
    args = parser.parse_args()
    manifest = json.loads((ROOT / "results" / "model_downloads.json").read_text())
    for key in args.models:
        if key not in manifest["models"]:
            raise SystemExit(f"{key} assets are not completely verified; finish the approved downloader first")
        info = manifest["models"][key]
        entry = next(x for x in info["files"] if x["file"].endswith(".gguf"))
        weight = ROOT / entry["file"]
        with weight.open("rb") as handle:
            actual = hashlib.file_digest(handle, "sha256").hexdigest()
        if actual != entry["sha256"]:
            raise SystemExit(f"Checksum changed: {weight.name}")
        modelfile = ROOT / "runtime" / f"{key}.Modelfile"
        modelfile.write_text(f'FROM "{weight.as_posix()}"\nPARAMETER num_ctx 8192\nPARAMETER temperature 0\n', encoding="utf-8")
        with (ROOT / "runtime" / f"register_{key}.log").open("w", encoding="utf-8") as log:
            subprocess.run([args.ollama, "create", f"anchor-{key}", "-f", str(modelfile)],
                           stdout=log, stderr=log, check=True)
        print(f"Registered anchor-{key} from verified local weights", flush=True)

if __name__ == "__main__":
    main()
