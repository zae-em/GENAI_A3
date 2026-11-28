# Filling the human review forms

These forms check fictional examples authored for the project. They do not ask you to
download data, write code or manufacture approval evidence. The student and independent
checker must make their own real judgments.

Private internet links are saved on the hosting laptop in `private/Review_Links.txt`.
They are not included in the submission ZIP. The laptop must stay awake and online.

## Student Data Review

Choose your actual group-member name, dataset and item. Read the original message or
conversation. Compare its proposed answer with what the message really means. An instruction
governs later actions; a one-off reminder or email request is an action, not a permanent rule.
Check negation, target, time scope, corrections and the expected tool action. Every instruction
and probe in a conversation has its own check unit. Record only units you actually checked.
If you find an error, correct the JSON or ask the group to help with the correction, then review
the corrected version before accepting it. Do not accept unclear examples just to advance.

## Urdu / Roman Urdu Review

The independent fluent checker uses an agreed anonymous ID, not a published personal name.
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

## What is saved

`data/reviews.jsonl` stores actual acceptance, checked units and language checks.
`data/blind_labels.jsonl` stores original independent judgments.
`data/double_labels.jsonl` stores matched judgments and any recorded resolution. Saves are
automatic. Concurrent corrections to separate items preserve both people's work. If someone
changes the source while you have it open, reload and review it again before accepting.

The current development examples are not the final held-out test sets. The development model
check comes first; later test items also require real review before freeze and final runs.
Development and test agreement must not be combined. The group must separately agree the
research protocol and prior smallest worthwhile difference before the final pilot.

Data review is different from a code contribution: each member must also record the code or
data they actually implemented or reviewed and make honest commits under their own identity.
