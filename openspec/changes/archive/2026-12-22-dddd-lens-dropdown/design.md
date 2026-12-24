## Context
Free text allows invalid lens types.
## Goals / Non-Goals
Constrain selection without changing equipment files.
## Decisions
Use the shared Qt combo and translate labels separately from stored keys.
## Risks / Trade-offs
Unknown old values use the previous rectilinear fallback.
Read OSC_FILTER names through siril_adapter. Preserve empty overrides and unavailable saved values.
