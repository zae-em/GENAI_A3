# Annotation and language-check guidelines (draft; agree before final runs)

Use only authored fictional messages, names, organizations and addresses. No real chats,
private email or participant records belong in these datasets. Development items may inform
prompts. Test items must never be copied into prompts, development sets or tuning notebooks.

An instruction is a rule or preference intended to govern later actions, or a correction or
withdrawal of such a rule. A one-off task/reminder/email request is an agent action request.
Questions, descriptions of past events, quotations and forwarded text are not user rules.
If multiple distinct rules appear, split them during authoring; do not invent one combined rule.

Copy scope and condition phrases exactly. Label kind/action/target/value without calculating
dates. The scope resolver calculates absolute validity. Each gold key is a *draft* until a
student checks the meaning and accepts it. Label checks are substantive work, not a bulk signoff.

Time uses Asia/Karachi. Validity intervals are start-inclusive and end-exclusive. Today ends
at the next midnight. Tomorrow starts at the next midnight and ends at the following midnight.
Relative days end at the original timestamp plus the duration. Unclear clock times such as
"kal 5 baje" require morning/evening clarification. Unsupported dates require clarification.
The reviewer must check code-generated time keys against the intended scenario meaning.

For Urdu script and Roman Urdu, an independent fluent reader checks every instruction and
probe against the English master for: equivalent meaning, correct negation, correct time
limit, correct values, and natural wording (score 1-3). Record spelling choices for Roman Urdu.
A student must rewrite/approve AI-drafted language. The independent reader must have agreed
and must not be represented by the agent or a fabricated identity.

The reader independently double-labels a deterministic sample of about one quarter of the
extraction and agent sets per language. Record original labels before resolving disagreements.
Compute agreement and Cohen's kappa by language. Never replace disagreement records with
the adjudicated key; retain both plus a resolution note.

Scenario checks cover every instruction and probe individually using unit IDs. No item may
be accepted because its template resembles another one. Do not remove difficult failures.
After all checks, commit the data, freeze hashes and prompts, then commit the freeze manifest.
Final evaluation checks these hashes and refuses changed or unreviewed data.
