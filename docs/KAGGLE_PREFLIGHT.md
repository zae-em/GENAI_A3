# Optional free GPU setup

The laptop is still capturing the registered development checks. A GPU may
shorten later work, but availability and speed must be measured. This prepared
option is **not yet run** and must not be reported as GPU evidence.

1. After the owner approves remote downloads, sign in to the existing Kaggle
   account and import `notebooks/Anchor_Kaggle_Preflight.ipynb` into a private notebook.
2. Choose an available free GPU and enable Internet. Stop at any payment prompt.
   No API token or public inference endpoint is needed.
3. Run the setup cells. They use the public `main` source, the exact local model
   revisions/checksums and the same Ollama release. No research answers are captured.
4. Download the resulting `kaggle_preflight.json` to the owner laptop. The agent
   checks the actual runtime, model digests and allocated hardware before
   registering a separate capture. Do not silently merge GPU and CPU timing.
5. Keep existing CPU outputs. Completed failures cannot be replaced by new GPU
   answers. Held-out conversations still need actual acceptance before scoring.

The official [Kaggle notebook documentation](https://www.kaggle.com/docs/notebooks)
describes the notebook environment. The pinned runtime comes from the official
[Ollama release](https://github.com/ollama/ollama/releases/tag/v0.40.21).
`results/model_downloads.json` supplies exact model/tokenizer hashes and revisions.
Run `python -m scripts.kaggle_preflight` locally to display the download plan
without downloading or starting a service.
