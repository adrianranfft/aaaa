## Context
DDDD supplies a persistent catalogue directory. The old CSV keys round field parameters.
## Goals / Non-Goals
Serve arbitrary cones offline after installation. Keep Siril and TTTT unchanged.
## Decisions
Fetch the three required columns from I/239/hip_main without a magnitude cut. Validate the published row count before atomic NPY replacement. Use spherical distance on J2000 positions and strict Vmag limits. Retain the old CSV as emergency fallback.
## Risks / Trade-offs
First use needs internet and writable storage. A damaged file triggers reinstallation. Missing measurements are excluded.
