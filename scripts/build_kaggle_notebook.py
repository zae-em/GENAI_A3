"""Write a reviewable optional GPU setup notebook; do not execute or download."""
import json

from app.core.config import ROOT


def main():
    cells = []

    def cell(kind, source):
        value = {"cell_type": kind, "metadata": {}, "source": source.splitlines(keepends=True)}
        if kind == "code":
            value.update(execution_count=None, outputs=[])
        cells.append(value)

    cell("markdown", """# Anchor — optional GPU preflight
Run only after the owner approves these model/runtime downloads on Kaggle.
Keep the notebook private. Select an available free GPU and Internet access;
if Kaggle asks for payment, stop. Account sign-in or verification is the owner's step.
This notebook downloads the already selected assets at pinned revisions and
checks their bytes. **It does not run research observations.** CPU observations
must remain intact; a distinct GPU study must be registered before scoring.
No personal messages, credentials, private databases or model weights are exported.
The public source already contains the group names and approved shared records.
""")
    cell("code", """import pathlib, subprocess, sys
workspace = pathlib.Path('/kaggle/working/Anchor')
if not workspace.exists():
    subprocess.run(['git', 'clone', '--branch', 'main',
                    'https://github.com/zae-em/GENAI_A3.git', str(workspace)], check=True)
print('Checked-out source:', subprocess.check_output(
    ['git', '-C', str(workspace), 'rev-parse', 'HEAD'], text=True).strip())
""")
    cell("code", """subprocess.run([sys.executable, '-m', 'pip', 'install', '-r',
                str(workspace / 'requirements.lock')], check=True)
subprocess.run([sys.executable, '-m', 'pip', 'install', 'zstandard'], check=True)
subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-deps', '-e',
                str(workspace)], check=True)
# Display exact download URLs, checksums and total bytes before doing so.
subprocess.run([sys.executable, '-m', 'scripts.kaggle_preflight'], cwd=workspace, check=True)
""")
    cell("markdown", """The next cell is the approved setup action. No account tokens are needed
for these public assets. Do not run it without the owner's explicit permission.
It stops if no GPU is allocated, an existing asset differs, or a model/runtime
checksum does not match. Allocated GPU speed and availability are not promised.
""")
    cell("code", """subprocess.run([sys.executable, '-m', 'scripts.kaggle_preflight',
                '--allow-approved-downloads'], cwd=workspace, check=True)
from IPython.display import FileLink, display
display(FileLink('Anchor/results/kaggle_preflight.json'))
""")
    cell("markdown", """Download only `kaggle_preflight.json` and return it to the local project.
Do not publish model weights or upload your private project folders. The next
research run needs its own registered hardware provenance and output location;
this preflight is not a completed evaluation or a replacement for human checks.
""")
    target = ROOT / "notebooks/Anchor_Kaggle_Preflight.ipynb"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"cells": cells, "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}, indent=2)+"\n", encoding="utf-8")
    print(target.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
