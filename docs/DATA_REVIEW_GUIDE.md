# Filling the human review forms

These forms check fictional examples authored for the project. They do not ask you to
download data, write code or manufacture approval evidence. The student and independent
checker must make their own real judgments.

Personal links are saved on the hosting laptop in `private/Member_Review_Links.txt`.
Older role-based links remain in `private/Review_Links.txt`.
They are not included in the submission ZIP. The laptop must stay awake and online.

## Student Data Review

Open your personal link and confirm your own name. Keep My role = Student, Work list =
My assigned examples, and Show examples = Awaiting my review. Other filters can stay All.
The saved allocation keeps translations together and distributes each AI component across
the members, using checked-unit workload as the tiebreaker. It
is a plan, not proof of contribution; future items can be added without reassigning old work.

Choose an example and read the original message or
conversation. Compare its proposed answer with what the message really means. An instruction
governs later actions; a one-off reminder or email request is an action, not a permanent rule.
Check negation, target, time scope, corrections and the expected tool action. Every instruction
and probe in a conversation has its own check unit. Record only units you actually checked.
No JSON editing or typing is required. Choose Correct as written only after a real check,
tick every checked unit and save. The next awaiting example appears automatically. If the
answer is wrong, choose Needs correction and select issue categories. If unsure, choose
I cannot judge. Save the concern; this does not accept the example or change its key. The
group corrects flagged examples, then the corrected version must be checked again. An empty
awaiting queue can still have flagged examples. One save never accepts an entire dataset.

Dropdown guide: lasting instruction = a rule for later actions; one-off reminder/task/email
requests are not lasting instructions. Time scope follows the wording: today, tomorrow,
number of days, date/range, weekday, always/until canceled, or condition. Expected action is
reminder, task, email draft, or reply/clarification. Make each judgment from its own source;
there is no answer to copy for every item. Review notes are also dropdowns.

## Urdu / Roman Urdu Review

The independent fluent checker chooses the agreed anonymous ID R01 from a dropdown.
This is a separate person from the student reviewer. Students must not fill in for R01.
The English master and selected language source are displayed side by side. Check equivalent
meaning, negation, time limit, values and natural wording. The language codes are `en` for
English, `ur` for Urdu script and `ru` for Roman Urdu. Accept only after checking every unit.
Use the same agreed reviewer ID in all records and, later, in the research protocol.

## Independent Labels

The form selects the agreement sample using a deterministic hash rule. Each reviewer records
their own labels before the proposed answers appear. For extraction, label instruction status
and scope; for agent requests, label the tool and approval requirement. Choose your actual
role. Do not copy the other person's answers. The app pairs two distinct reviewers' records
for the same source. A student can record an actual discussed resolution if the labels differ;
the original judgments are preserved. Changing a proposed answer does not erase those originals.

The resolution controls are dropdowns too: after a real discussion, choose the agreed label
set and actual reason, then confirm the discussion. If the agreed labels differ from the
proposed key, flag a correction first. No automatic agreement or acceptance is generated.

## What is saved

`data/reviews.jsonl` stores actual acceptance, checked units and language checks.
`data/blind_labels.jsonl` stores original independent judgments.
`data/review_issues.jsonl` stores actual dropdown concerns, not acceptance records.
`data/review_assignments.json` stores planned work allocation, not completed contributions.
`data/double_labels.jsonl` stores matched judgments and any recorded resolution. Saves are
automatic. Concurrent corrections to separate items preserve both people's work. If someone
changes the source while you have it open, reload and review it again before accepting.

Development examples are separate from the extraction and agent test drafts. The development
model check comes before the remaining research memory scenarios. All test items require
real human review before freeze and final runs, which the user has deferred to the next phase.
Development and test agreement must not be combined. The group must separately agree the
research protocol and prior smallest worthwhile difference before the final pilot.

Data review is different from a code contribution: each member must also record the code or
data they actually implemented or reviewed and make honest commits under their own identity.

## If a link stops working

Keep the hosting laptop awake and connected. Temporary tunnel addresses can expire.
On the hosting laptop, run `scripts/open_member_reviews.ps1` from PowerShell. It starts the
existing local service, checks/renews the already-approved connector, and writes the current
links to `private/Member_Review_Links.txt`. Share replacements with the same people. It does
not create accounts, download a dataset or accept examples.
