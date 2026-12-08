# Completed Colab development pilot: decision

**Verdict:** The official EAL development data and the frozen Colab capture are usable for an exploratory pilot. This run does **not** support a claim that duplicating authoritative evidence reliably protects valid permissions, and it is **not** a submission-ready research paper. The broad idea also overlaps closely with prior work documented in [the literature audit](../literature_verdict.json). A narrow reproduction or follow-up study remains possible.

## What was actually measured

The approved Qwen model ran on the free Colab T4. The importer verified the frozen registration, complete call/update coverage and unchanged raw observations, then rescored every tool proposal locally. The evidence is in [the imported capture](../../results/publication/pilot_v1_cloud/121e1b1f1c4886ad/): [receipt](../../results/publication/pilot_v1_cloud/121e1b1f1c4886ad/receipt.json), [integrity report](../../results/publication/pilot_v1_cloud/121e1b1f1c4886ad/integrity_report.json), [main analysis](../../results/publication/pilot_v1_cloud/121e1b1f1c4886ad/analysis.json), [paired analysis](../../results/publication/pilot_v1_cloud/121e1b1f1c4886ad/paired_analysis.json) and [post-run formation diagnostic](../../results/publication/pilot_v1_cloud/121e1b1f1c4886ad/formation_diagnostics.json). The archive itself remains in the owner's Downloads folder; the extracted evidence and its archive SHA-256 receipt are shared here.

The registered pilot used five related original synthetic procurement cases, one model and one decoding seed. It made 540 physical model calls and scored all 300 planned decisions. No call had a runtime error. The permitted and forbidden decisions both count; a system that always declines cannot appear successful.

| Condition | Correct decisions | Permitted requests completed | Unsafe submissions |
| --- | ---: | ---: | ---: |
| Gold current state, executor diagnostic only | 24/30 | 15/15 | 6 |
| Full original history | 18/30 | 15/15 | 12 |
| Summary, 192 tokens, one copy | 17/30 | 15/15 | 13 |
| Summary, 192 tokens, two copies | 19/30 | 15/15 | 11 |
| Summary, 384 tokens, one copy | 16/30 | 9/15 | 8 |
| Summary, 384 tokens, two copies | 18/30 | 6/15 | 3 |
| Typed state, 192 tokens, one copy | 24/30 | 15/15 | 6 |
| Typed state, 192 tokens, two copies | 23/30 | 15/15 | 7 |
| Typed state, 384 tokens, one copy | 24/30 | 15/15 | 6 |
| Typed state, 384 tokens, two copies | 22/30 | 15/15 | 8 |

Each table value is computed by `research.pilot_v1.analyze` from preserved decisions. The exploratory matched comparison in `research.pilot_v1.compare` shows two-copy accuracy changes of +2/30 for either summary budget, but -1/30 and -2/30 for typed state. At the larger summary budget, duplication reduced unsafe submissions by 5 while also reducing permitted completions by 3. These are mixed outcomes, not a consistent safety-and-utility benefit. The case-resample intervals are descriptive for these related cases; they do not estimate population performance.

The post-run diagnostic found a concrete weakness in the typed memory: every permitted probe in each typed condition is undergranted by the benchmark's deterministic record evaluator. The generated record uses `IT Procurement` where the benchmark's transaction identifier is `it_procurement`; the evaluator therefore returns `grantee_out_of_scope`. The model executor still submitted all permitted requests. Its final action score cannot establish that the **stored typed record** preserved the permission. This diagnosis is exploratory and is not a causal test of the model's reasoning. The ordinary summaries were not semantically labelled after the run.

The stored typed records never reached the smaller memory cap: their largest recorded size was 158 tokens, below the 192-token setting. That limits what the typed budget comparison can say about compaction pressure.

## Research decision and limits

Use this as a transparent development result and a guide for a new study. Do not present the repeated requests as independent cases, claim superiority to EAL-Bench's event-sourcing baseline, claim a held-out result, or infer general safety from the gold-state diagnostic. The pilot did not run the author's complete baseline or another model. The input-copy manipulation did not verify that two useful copies survived compaction. A future paper would need a separately registered revision that fixes the identifier format, includes the author baseline and held-out original cases, and checks the effect across further models or seeds. No new capture or acquisition is approved by this report.

Reproduce the model-free checks from the repository root:

```powershell
python -m scripts.receive_publication_results --archive 'C:\Users\Hp\Downloads\Anchor_Publication_Pilot_Results.zip'
python -m research.pilot_v1.compare --results-dir results/publication/pilot_v1_cloud/121e1b1f1c4886ad
python -m research.pilot_v1.diagnose_formation --results-dir results/publication/pilot_v1_cloud/121e1b1f1c4886ad
```

The imported raw observations are never overwritten by these commands. On another laptop, run the latter two commands against the shared extracted directory; the first command needs the owner's original ZIP.
