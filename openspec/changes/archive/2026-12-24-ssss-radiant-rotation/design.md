## Context
Registered crops have a sky solution and share one warp for both outputs.
## Goals / Non-Goals
Improve presentation while preserving selection and measured data.
## Decisions
Use the projected great circle to the chosen radiant at the trail midpoint. Combine rotation with the warp to avoid repeated interpolation. Use the smaller axis angle and skip excessive corrections.
## Risks / Trade-offs
This is cosmetic. Keep it off by default and leave diagnostic measurements unchanged.
