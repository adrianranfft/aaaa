## Why

During the restructuring several decisions were deliberately left open, and more open questions are scattered over the design documents of different changes. Without one place that lists them, the owner of each, the options and the consequence of waiting, decisions get lost or are taken implicitly in code.

## What Changes

- Collect all open questions in one decision table (question, options, recommendation, owning change, what is blocked).
- Decide them one by one with the user and record each outcome in the owning change (design, spec, tasks) and, where it is a project guideline, in `.claude/rules/`.
- Remove each question from the `Open Questions` section of its change once it is decided.
- Interim solution already in place: the former `others/` files (two `.ssf` scripts, standalone `wcs2pto.py`) are in `archive/`; their final fate is part of this change.

## Capabilities

### New Capabilities
- `decision-tracking`: every open question has an owner, options, a recorded decision, and is closed in the owning change.

### Modified Capabilities

## Impact

- Documents only: `design.md`/`tasks.md` of `evaluate-osc-siril-scripts`, `review-wcs2pto-and-split`, `wfpppp-stage2-extensions`, `wfpppp-project-pipeline`, `rename-tools-pppp-ssss`; `.claude/rules/tool-naming.md`; `CLAUDE.md`; `README.md`.
- Code only indirectly, once a decision creates an implementation task in the owning change.
