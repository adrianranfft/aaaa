## Context
Early detection and master share SkySolver.
## Goals / Non-Goals
Bound temporary conversion space without changing candidate selection.
## Decisions
Process ten uncached inputs per block in frame order. Retain the solver cache, progress and reference across blocks. Ten measured Z7II FITS occupy about 2.75 GB.
## Risks / Trade-offs
Extra Siril commands per block. Stop if previous temporary data cannot be released.
