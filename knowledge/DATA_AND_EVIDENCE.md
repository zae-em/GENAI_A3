# Data and results: what a teammate must preserve

Repository language labels are `en` = English, `ur` = Urdu script and `ru` =
Roman Urdu. Here `ru` is a project shorthand, not a claim that the text is Russian.

`data/dev/` and `data/test/` contain the authored source material. Draft metadata
is retained. Actual decisions live in `data/reviews.jsonl` and
`data/blind_labels.jsonl`; do not edit them to make a result look better.

`data/available_eval/` is the separate accepted subset. It contains only
hash-matching accepted items checked by Zaeem or Musa, their review evidence,
the limited analysis configuration and a committed freeze. Abdullah's records,
flagged cases and unreviewed cases are excluded. The historical records are not
erased. The original full-study freeze has not been manufactured.

The owner previously restored Abdullah's genuine completed reviews, but the latest owner-supplied AGENTS.md excludes them from the final analysis.
`data/available_eval_v2/` contains the expanded cohort. Its observations and
analysis live in `results/a4_expanded/`. The runner reuses exact old predictions
with explicit provenance and runs only the newly accepted component items.
This historical expansion supplies additional checked development stories that are excluded from the final claims. It does not
create held-out memory conversations or independent AI-output ratings.

The model run appends observations to `results/a4/reviewed_rows.jsonl`. Resuming
skips completed item/condition pairs. Never delete failures or replace an output
with a better rerun. `scripts/analyze_a4.py` checks observation coverage and
regenerates the main CSV/LaTeX tables, error analysis and clustered comparisons.
An in-progress snapshot is not a final result. The final analysis refuses
missing observations unless `--allow-partial` is explicitly used for progress.

The scorer resolves reminder times from recorded phrases and the frozen clock.
This corrects an omitted derived timestamp in the capture runner's cached
success field; it never changes a gold answer or model proposal. Keep that
correction disclosed when explaining the scores.
The final scope metric also requires an instruction to have been detected,
preventing a missed rule from receiving accidental default-scope credit.

Translation versions of a scenario stay in the same evaluation split. The split
SD measures case composition, not different training or generation runs.
Confidence intervals resample whole scenario groups. Smaller accepted sets,
project-member checks and candidate-key exposure limit the conclusions.

The owner reopened final memory checks and independent ratings of the same
generated drafts. The original round stays frozen. `scripts/sync_final_reviews.py`
imports the new round separately, verifies hashes and reports which records are
still missing. Student reader checks and external reader checks are distinct.
The assigned final round is now complete. `results/a4_closeout/human_evaluation.json`
contains actual paired draft ratings and agreement; `data/final_closeout/`
contains the supplemental accepted development versions and the derived
confirmed plan. This completes those cards, not the absent held-out memory study.

All reported numbers come from scripts. Open original sources before citing
them. The new paper's narrow cited claims are audited in
`results/a4/references.json`; older Assignment 3 artifacts are historical.
