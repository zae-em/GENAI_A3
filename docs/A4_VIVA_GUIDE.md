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

**What is still missing?** A held-out long-conversation compaction study, separate
two-person ratings of generated outputs, and verified public product/remote CI
availability. Different people checking different reference items does not give
agreement on the same generated outputs. These gaps must be stated honestly.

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
