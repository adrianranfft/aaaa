## Context
Stored difference crops lack enough stars. Reopen selected sources one at a time.
## Goals / Non-Goals
Match response across frames without equalizing individual meteors or modifying detection.
## Decisions
Use robust matched stellar aperture flux ratios, WCS when available, otherwise aligned coordinates. Use the sky reference or first selected frame for unregistered output. Scale positive trail contributions before maximum combination.
## Risks / Trade-offs
RAW conversion costs time. Reject sparse or inconsistent matches and log unchanged frames.
