# Next student review step

Open your existing personal cloud link and refresh. Choose cards marked **Needs review** or **Flagged**. Completed, unchanged cards retain their acceptance. Original answers and previous concerns remain in the history; a corrected draft does not inherit an old acceptance.

For instruction cards, a lasting instruction can be a rule, a preference or a value the user explicitly asks the assistant to remember. An ordinary fact, quotation or one-off request is different. Choose your own interpretation; proposed keys can be wrong.

For action cards, read the saved rules as well as the new request. An active prohibition may remove a CC address or block a recipient. The status and time boundaries shown by the app are calculated in code. Inspect the entire proposed action, including subject, body, text and approval status.

For memory stories, read the full fictional conversation, then choose an answer for every timed question. Save your own answers before opening the proposed rule and question keys. Check all source turns, keys and questions before accepting the story. Urdu and Roman Urdu cases also require comparison with the matching English version and a wording rating.

Use **Needs correction** or **I'm not sure** whenever appropriate. Do not select acceptance just to finish. You can stop and resume on another device. Saving is the confirmation of your own review; there are no repeated checkboxes and no writing fields.

After this queue is reviewed, the next steps are genuine overlapping checks and disagreement resolution, the development model comparison, remaining memory-test authoring and human review, protocol approval, test freezing and final experiments. Multiple human ratings of generated outputs are a later separate requirement.

Reproduce preparation and checks from the repository root:

```powershell
.venv\Scripts\python.exe -m scripts.prepare_a4_next_batch
.venv\Scripts\python.exe -m scripts.export_cloud_review_batch
.venv\Scripts\python.exe -m scripts.audit_a4_review_queue
```

The preparation command is idempotent after completion and refuses frozen data. It does not generate human records, signoffs or model results. scripts/sync_cloud_reviews.py retrieves actual cloud submissions when requested. The previous Assignment 3 ZIP is unchanged.
