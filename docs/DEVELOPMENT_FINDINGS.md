# Actual development findings

These are engineering observations on authored development messages, not final test results.
No failure examples are invented to meet a quota. Ten distinct held-out failures are still
required for the assignment's error analysis.

## Missing structured fields

Evidence: `results/dev_smoke_qwen_initial.json` and `results/extraction_diagnostic.json`.
The model returned a prohibition and target but omitted the action and temporal scope.
The output grammar permitted omission because the Pydantic fields had defaults. Requiring
every wire-schema field, while permitting null where appropriate, corrected the development
smoke inputs. The retry now includes the actual validation error and preserves invalid raw
outputs. `tests/test_extractor.py` covers rejection, repair and diagnosability.

## One-off email arguments mistaken for a standing rule

Evidence: `results/workflow_check_initial.json`. A request to draft one email with a CC address
was interpreted as a permanent CC obligation. This is a language-interpretation failure, not
a date-calculation problem. The development-only few-shot prompt now contrasts one-off draft
arguments with standing instructions. The isolated real-model workflow is rerun and its actual
outcome appears in `results/workflow_check.json`. No held-out item was used for this change.

## Deployment constraints

## One-off reminder mistaken for an instruction

Evidence: `results/workflow_check_reminder_failure.json`. The real model misclassified a
one-off reminder as a standing rule and labelled a minute phrase as a day duration. A prompt
contrast was added on that development input. More importantly, the deterministic scope
resolver now rejects a day duration unless the copied phrase explicitly contains a day unit.
Regression tests include minute/hour phrases in day scopes. Misclassification must lead to
clarification, never an invented day-long interpretation.

## Deployment constraints (continued)

The inspected laptop has no CUDA GPU; local model calls can be slow. Timing comes from actual
script outputs. SQLAlchemy is constrained to the working 2.0 line because the newer compiled
extension was rejected by this laptop's Windows Application Control. No security policy was
disabled. The ntfy setup test proves HTTP acknowledgement and read-back, not a human-seen popup.
Docker configuration is supplied but a successful Docker run is not claimed.
