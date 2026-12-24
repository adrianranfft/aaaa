## Context
Joint exports already balance overlaps and share a curve.
## Goals / Non-Goals
Keep this behavior, linear data and non-sky or extracted exports intact.
## Decisions
Share the tested NumPy curve with the experiment. Fit pooled masked samples, apply to display copies and save via Siril. Translate at emission and restore verbatim text after rebuilding widgets.
## Risks / Trade-offs
Extra memory and time for sky detection. Use whole frame if no usable mask. Preserve native diagnostics.
