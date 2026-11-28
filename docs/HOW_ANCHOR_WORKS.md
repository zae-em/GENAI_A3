# Explaining Anchor

The model understands a sentence; the application decides whether it may act. These are
different jobs. For “do not CC the manager today”, AI proposes the action `cc`, target
`manager`, prohibition and original phrase `today`. Python turns that phrase into the local
day boundary. The user confirms the interpretation before it becomes an active rule.

`app/memory/extractor.py` uses a versioned prompt and a JSON schema. Every output field is
required at the model boundary, including nullable fields. Validation rejects missing rule
information and time phrases copied from somewhere other than the original message. One
repair is permitted; repeated invalid output asks for clarification. It never silently runs
the keyword baseline instead of the real model.

`app/memory/scope.py` handles dates, clock times and validity in Asia/Karachi. Ambiguous times
ask for clarification. `ledger.py` stores pending and confirmed rules, replacements and
revocations. A pending instruction cannot authorize an action.

When the conversation grows, `compactor.py` summarizes older messages once. It retains recent
turns verbatim. The active instruction ledger has its own structured source and is rendered
again when needed, so an expired rule does not remain active merely because it was in an old
summary. Token counts come from the official local tokenizer and chat template. Oversized
requests fail explicitly rather than being silently truncated.

`app/agent/loop.py` lets the model propose one typed tool. `guard.py` applies active CC,
recipient and reminder-time restrictions in Python. `tools.py` validates arguments and writes
the action to SQLite. The email tool only creates drafts. Approval stores an approved draft;
there is no email-sending capability in this assignment slice.

The reminder worker restores queued jobs from SQLite. It delivers the full reminder inside
the local app. With explicit opt-in, ntfy receives a fixed generic message. Anyone knowing
the random public topic can read it, which is why reminder content stays local. Disabling
notifications revokes old topics. The real setup test was acknowledged and read back; that
does not prove that a human saw a browser popup.

The research asks whether this memory design helps matched English, Urdu-script and Roman
Urdu equally. Full history is M0; a summary is M1; summary plus ledger is M2. Equal budgets
and paired scenarios prevent a simple extra-context explanation. Code scores accepted answer
keys and resamples whole scenarios for uncertainty. AI-authored keys are still drafts until
humans check them; engineering tests are not a replacement for this evaluation.

The proposal gives planned ownership. Each member must review or implement their actual
part and make an honest commit. Nobody can truthfully claim another person's contribution
or explain unreviewed generated code merely because their name is on the proposal.
