# Anchor project knowledge base

Start here on another laptop or with another coding agent.

**Current owner stop/handoff:** Musa should first read [MUSA_TO_DO.md](../MUSA_TO_DO.md).
The latest finalization is unfinished; inference and the review preview were stopped.

1. Read [the simple overview](PROJECT_OVERVIEW.md).
2. Read [data and evidence rules](DATA_AND_EVIDENCE.md).
3. Read [the handoff](HANDOFF.md) and the generated [current state](STATE.json).
4. Use [teammate setup](TEAM_SETUP.md), then the [reproduction guide](../docs/A4_REPRODUCIBILITY.md).
5. Try the [simple demo walkthrough](DEMO_QUICKSTART.md) and read the
   [original-scope audit](../docs/A4_SCOPE_AUDIT.md).

The printable [completed/remaining task handout](../docs/Anchor_Task_Status_Handout.pdf)
and [editable browser version](../docs/Anchor_Task_Status_Handout.html) summarize
the evidence and the remaining engineering, research and human work.

The full architecture is in `docs/A4_ARCHITECTURE.md`; the plain-language viva
guide is in `docs/A4_VIVA_GUIDE.md`. The AI card and requirement checklist are
under `docs/` and `submission/a4/`. These documents describe actual evidence and
its limits, not a claim that every rubric checkpoint has been met.

`AGENTS.md` gives a new agent the operating rules. `STATE.json` is generated from
real local files; an agent should check current files and Git status rather than
assume an old chat or status snapshot is still current. No private access code
or account credential belongs in this knowledge base.

The ancillary phone-review application's source is mirrored in `review_cloud/`.
It excludes provider credentials and private state. Read its notice before using
framework helpers; the live review service and collected records are unchanged.

To start a new chat on a teammate's laptop, copy
[`PASTE_TO_YOUR_AGENT.txt`](PASTE_TO_YOUR_AGENT.txt). It directs the agent to the
actual project files without requiring this conversation's history.
