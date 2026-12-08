"""Create an inspectable GPU notebook pinned to a committed pilot source revision."""

import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        raise ValueError("Use a full source commit SHA")
    subprocess.run(["git", "cat-file", "-e", args.source_commit+":publication/pilot_v1/registration.json"],
                   cwd=ROOT, check=True, capture_output=True)
    assets = json.loads((ROOT / "publication/pilot_v1/cloud_assets.json").read_text())
    dependencies = [f"{name}=={value}" for name, value in assets["python_dependencies"].items()
                    if name not in ("numpy", "scipy")]
    cells = []

    def cell(kind, source):
        value = {"cell_type": kind, "metadata": {}, "source": source.splitlines(keepends=True)}
        if kind == "code":
            value.update(execution_count=None, outputs=[])
        cells.append(value)

    cell("markdown", f"""# Anchor: independent publication development pilot

This runs the separately registered development study. It is not a final held-out
study and does not establish novelty or publication acceptance.

Use a **free GPU runtime**. In Colab choose Runtime > Change runtime type > T4 GPU
(or another available free NVIDIA GPU). Keep the notebook private. If no free GPU
is available, stop; do not enable billing or start a subscription.

Running the setup downloads the same approved Qwen GGUF/tokenizer plus pinned
Ollama Linux software: **{assets['planned_asset_bytes']:,} asset bytes**, plus Python
dependencies and the pinned public source repository. No API key is needed, no
new model is trained, and no real messages or purchases are sent. Run only after
the owner approves these downloads in this cloud location.

Source revision: `{args.source_commit}`. Run the cells in order. Raw outputs are
append-only; rerunning a stage resumes matching requests instead of replacing
failures. Download the resulting ZIP and return it for analysis.
""")
    cell("code", f"""import json, os, pathlib, subprocess, sys
SOURCE_COMMIT = {args.source_commit!r}
BASE = pathlib.Path('/kaggle/working') if pathlib.Path('/kaggle/working').is_dir() else pathlib.Path('/content')
gpu = subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total', '--format=csv,noheader'], capture_output=True, text=True)
assert gpu.returncode == 0, 'Select a free NVIDIA GPU runtime first. Do not enable billing.'
print(gpu.stdout)
REPO = BASE / ('anchor-source-' + SOURCE_COMMIT[:12])
if not REPO.exists():
    REPO.mkdir()
    subprocess.run(['git', 'init', str(REPO)], check=True)
    subprocess.run(['git', '-C', str(REPO), 'remote', 'add', 'origin', 'https://github.com/zae-em/GENAI_A3.git'], check=True)
    subprocess.run(['git', '-C', str(REPO), 'fetch', '--depth', '1', 'origin', SOURCE_COMMIT], check=True)
    subprocess.run(['git', '-C', str(REPO), 'checkout', '--detach', 'FETCH_HEAD'], check=True)
assert subprocess.check_output(['git', '-C', str(REPO), 'rev-parse', 'HEAD'], text=True).strip() == SOURCE_COMMIT
OUT = BASE / 'anchor-pilot-v1-gpu-results'
OUT.mkdir(exist_ok=True)
subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', *{dependencies!r}], check=True)
print('Pinned source and Python dependencies ready.')
""")
    cell("code", """# This cell performs the disclosed, owner-approved cloud-location downloads.
subprocess.run([sys.executable, '-m', 'research.pilot_v1.cloud', '--approved-downloads'], cwd=REPO, check=True)
subprocess.run([sys.executable, '-c', 'from research.pilot_v1.study import verify_registration; verify_registration(); print("Frozen inputs verified")'], cwd=REPO, check=True)
""")
    cell("code", """# Independent comparisons run sequentially. No external tool action is executed.
import shutil, time, zipfile
execution = {'source_commit': SOURCE_COMMIT, 'gpu': gpu.stdout.strip(), 'started_unix': time.time(), 'status': 'running'}
(OUT / 'execution.json').write_text(json.dumps(execution, indent=2))
try:
    for stage in ('faithful', 'history', 'memory'):
        subprocess.run([sys.executable, '-m', 'research.pilot_v1.study', '--stage', stage, '--results-dir', str(OUT)], cwd=REPO, check=True)
    execution['status'] = 'capture_completed'
finally:
    execution['ended_unix'] = time.time()
    (OUT / 'execution.json').write_text(json.dumps(execution, indent=2))
    subprocess.run([sys.executable, '-m', 'research.pilot_v1.analyze', '--results-dir', str(OUT)], cwd=REPO, check=False)
    evidence = OUT / 'protocol_evidence'
    evidence.mkdir(exist_ok=True)
    for name in ('registration.json', 'data_audit.json', 'acquisition.json', 'supplemental_reference_code.json', 'cloud_assets.json'):
        shutil.copy2(REPO / 'publication/pilot_v1' / name, evidence / name)
    shutil.copy2(REPO / 'runtime/cloud_setup.json', evidence / 'cloud_setup.json')
    ARCHIVE = BASE / 'Anchor_Publication_Pilot_Results.zip'
    with zipfile.ZipFile(ARCHIVE, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(OUT.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(OUT))
    print('Results archive:', ARCHIVE)
""")
    cell("code", """# Display the machine-computed result. A partial capture is not a research verdict.
from IPython.display import HTML, display
display(HTML((OUT / 'REPORT.html').read_text()))
try:
    from google.colab import files
    files.download(str(ARCHIVE))
except ImportError:
    print('In Kaggle, download Anchor_Publication_Pilot_Results.zip from the Output panel.')
""")
    notebook = {"nbformat": 4, "nbformat_minor": 5, "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"}, "accelerator": "GPU"}, "cells": cells}
    target = ROOT / "notebooks/Anchor_Publication_Pilot_GPU.ipynb"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(notebook, indent=2)+"\n", encoding="utf-8", newline="\n")
    for item in cells:
        if item["cell_type"] == "code":
            compile("".join(item["source"]), str(target), "exec")
    print(json.dumps({"notebook": str(target), "code_cells_compile": True, "source_commit": args.source_commit,
                      "disclosed_asset_bytes": assets["planned_asset_bytes"], "executed": False}, indent=2))


if __name__ == "__main__":
    main()
