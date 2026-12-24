## Context
The Strasbourg endpoint returned 404 while Harvard served the same field.
## Goals / Non-Goals
Recover Hipparcos retrieval without changing solving or fitting.
## Decisions
Keep the configured primary and reuse identical query arguments on a separate client for the mirror. Preserve CSV caching and empty results.
## Risks / Trade-offs
A failed request adds one round trip. Propagate the second failure with context.
