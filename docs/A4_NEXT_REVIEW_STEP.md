# Next student review step

**Historical instructions for the earlier queue.** The final-round cards are now
complete; do not reopen or resubmit them. Current evidence is in
`knowledge/REVIEW_STATUS.md` and `results/a4_closeout/human_evaluation.json`.
The model checks and missing held-out memory study are separate remaining work.
The following text preserves how the earlier reference checks were collected.

Open your existing personal cloud link and refresh. Choose cards marked **Needs review** or **Flagged**. Completed, unchanged cards retain their acceptance. Original answers and previous concerns remain in the history; a corrected draft does not inherit an old acceptance.

The updated selector distinguishes **Not submitted**, **Answer saved · review pending**, and **Submitted · Accepted/Flagged**. Returning to a submitted card shows the saved answer and verdict. Use **Change my saved review** only for an intentional revision, or **Continue to unfinished cards** to resume. Unsubmitted selections are kept on the same device; confirmed submissions remain in the cloud.

For instruction cards, a lasting instruction can be a rule, a preference or a value the user explicitly asks the assistant to remember. An ordinary fact, quotation or one-off request is different. Choose your own interpretation; proposed keys can be wrong.

For action cards, read the saved rules as well as the new request. An active prohibition may remove a CC address or block a recipient. The status and time boundaries shown by the app are calculated in code. Inspect the entire proposed action, including subject, body, text and approval status.

For memory stories, read the short original source facts shown with each timed question and tap an answer. The next question opens automatically; nothing is submitted until Save my answers. Proposed answers remain hidden until your own answers are saved. Compare the proposed answers and rules with the original evidence before accepting. Urdu and Roman Urdu cases also require comparison with the matching English version and a wording rating. Expand the full conversation whenever the excerpt is unclear or more context is needed.

The long conversation is now behind Full conversation, if you need more context. The quick view shows only verbatim source messages relevant to the current question, with easier date wording. Similar question wording at different times remains a separate check. No dataset case, original message or AI test input was deleted or shortened.

Use **Needs correction** or **I'm not sure** whenever appropriate. Do not select acceptance just to finish. You can stop and resume on another device. Saving is the confirmation of your own review; there are no repeated checkboxes and no writing fields.

After this queue is reviewed, the next steps are genuine overlapping checks and disagreement resolution, the development model comparison, remaining memory-test authoring and human review, protocol approval, test freezing and final experiments. Multiple human ratings of generated outputs are a later separate requirement.

Reproduce preparation and checks from the repository root:

```powershell
.venv\Scripts\python.exe -m scripts.prepare_a4_next_batch
.venv\Scripts\python.exe -m scripts.export_cloud_review_batch
.venv\Scripts\python.exe -m scripts.audit_a4_review_queue
```

The preparation command is idempotent after completion and refuses frozen data. It does not generate human records, signoffs or model results. scripts/sync_cloud_reviews.py retrieves actual cloud submissions when requested. The previous Assignment 3 ZIP is unchanged.
