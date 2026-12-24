## Context
The data contain one meteor master and derived tiles.
## Goals / Non-Goals
Measure repeated features without inventing independent RGB observations. Generate review layers, not a finished composite.
## Decisions
Use measured shared landmarks, distinguish same-source checks, and compare pose refinements on withheld stars. Use WCS and optimized tile poses to project master samples directly. Report local support and errors.
## Risks / Trade-offs
Unconfirmed lines may be satellites or artifacts. Same-source correspondences cannot validate absolute astrometry.
