## Context
SSSS already caches per-frame solutions and supports manual review.
## Goals / Non-Goals
Reuse solutions without changing detection thresholds.
## Decisions
Use existing solver for unique candidate frames. Keep geometry independent of shower. Demote incompatible automatic meteors to uncertain only on request. Preserve review decisions.
## Risks / Trade-offs
Extra initial runtime. Missing astrometry leaves classification alone.
