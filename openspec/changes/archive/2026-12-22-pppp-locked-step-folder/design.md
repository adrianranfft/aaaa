## Context
An independent process may hold a directory handle.
## Goals / Non-Goals
Keep cleanup strict for files and nested directories. Never release external handles.
## Decisions
Catch only sharing violations on the step root after verifying emptiness. Preserve existing master protection.
## Risks / Trade-offs
An empty folder can remain. Markers determine step state.
