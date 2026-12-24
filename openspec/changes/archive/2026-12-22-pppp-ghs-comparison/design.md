## Context
Use the existing Siril export as baseline and a separate starless reference.
## Goals / Non-Goals
Assess tone, clipping and color. No changes to production commands.
## Decisions
Evaluate normalized b=1 GHS curves in NumPy on floating-point data. Refit on masked sky percentiles at each stage. Compare per-channel and common luminance gains, limiting gain by the brightest channel. Report sampled metrics and full-frame clipping.
## Risks / Trade-offs
Star removal and background differences prevent attributing all changes to stretch. Reference orientation must match display.
