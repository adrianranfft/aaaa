## Context
The adapter deletes intermediate files independently of the success-only cleanup in DDDD.
## Goals / Non-Goals
Own all temporary stages for each new run. Leave previous runs and user inputs alone.
## Decisions
Use a unique directory with finally cleanup and one native checkbox read before worker startup. Release the Siril working directory before removing it.
## Risks / Trade-offs
Locked files may survive. Log the path without masking processing errors. Retention uses more disk.
