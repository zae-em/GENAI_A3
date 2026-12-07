# Explain Anchor in simple words

We are building a product **and** studying part of it. The product is an assistant
that keeps a visible list of confirmed instructions. The research asks whether
showing that list to the model changes its behavior. The original longer-memory
question is still unsupported because its held-out conversation data is missing.

**What does AI do?** It reads English, Urdu or Roman Urdu and proposes a rule or a
tool call. It can summarize old chat. It does not decide permissions, count scores
or calculate dates.

**What is the ledger?** A database list containing the original instruction, its
interpreted meaning, start/end time and state. A new rule stays pending until the
person confirms it. Revoked, replaced or expired rules stop being active.

**Why have a guard?** A model can propose something wrong. Before storing an
action, Python checks the actual active rules. For example, it can remove a
prohibited CC address. If it cannot safely interpret a condition, it asks for
clarification. This guard supports a limited set of actions; it does not prove
all possible behavior is safe.

**Did we train a model?** No. We run an existing approved local quantized model.
The tokenizer counts the actual model tokens. Quantization reduces weight size;
it does not make every answer correct. GPU training is not needed for this method.

**What is our dataset?** Fictional instructions and requests with expected
structured answers. AI drafted them; only actual accepted student checks enter
the limited evaluation. Some cases were flagged and remain excluded. Zaeem's
answers were never copied under Musa's or Abdullah's name.

**What do we compare?** Extraction compares a narrow keyword baseline with the
model extractor. Agent planning compares ledger text hidden versus shown to the
model. Both conditions keep the same Python guard. Otherwise we would mix the
effect of model context with the effect of removing enforcement.

**What do the scores mean?** F1 describes detecting instructions. Field accuracy
checks individual parts. Exact match requires every expected field. Agent exact
success requires the right tool, arguments, permission result and approval state.
Code computes all of them. Strict equality can reject a useful paraphrase, so
we also inspect the individual errors.

**Why splits and confidence intervals?** Different cases have different
difficulty. Translations of one scenario are kept together. The interval
resamples whole scenario groups. Split SD describes different cases, not three
independent training runs. We do not turn repeated wording into extra independent
evidence.

**What do the completed forms prove?** They establish accepted examples and
actual paired draft ratings. The independent judgments and agreement are saved.
Collection is closed, and no more checks are requested. An example used during
development cannot later be called an unseen test. The original held-out memory
study is absent; the additional registered compaction calibration was cancelled
before inference under the final reviewer restriction. It has no model results.

**What is the later memory module?** It is a separate development experiment,
not the cancelled calibration. It uses the existing accepted English/Urdu
versions of a previously inspected conversation. Full history is compared with
a short summary and with a summary plus the ledger. The saved full-history
answers are reused with their hashes; identical complete requests can reuse a
captured response, including a timeout. Different summary seeds do not create
new independent stories. Read `results/a4_modules/memory_bounded/scored.json`
for its completed or pending cells and error counts. It can reveal engineering
problems, but cannot establish the original language effect or an unseen-test
memory improvement.

**What does the model gate mean?** The accuracy target came from the project's
planning specification; it is not an official course pass mark. Check the saved
development report for the actual outcome. A failed gate prevents a clean claim
about the planned memory experiment, even when the software itself works.

**What is still unverified?** The original held-out conversation study, live
email/Calendar account verification deferred onsite, and availability throughout
the assessment period. Real CI successes and protected product workflow checks
are already recorded. A temporary working link does not prove future uptime.

**What did each person do?** Explain only work that the person actually performed
or reviewed. The commit history records AI assistance. No contribution
percentages, member-authored commits, signatures or supervisor emails are invented.
The registered group remains the original group; excluding a reviewer's records
does not silently change course registration.

For a live demonstration, show confirmation, active versus expired behavior,
guarded draft approval, a saved task and a reminder. Difficult cases include an
ambiguous clock time and a forwarded command or unresolved conditional rule.
The official brief requires these demonstrations, but no demo date or schedule
has been invented in this package.
