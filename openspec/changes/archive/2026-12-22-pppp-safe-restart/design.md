## Context
Siril stays in the calibration directory across retries.
## Goals / Non-Goals
Allow retries without changing source data, settings or step selection. External locks remain possible.
## Decisions
Use adapter cd before removal. Avoid unconditional close because an unrelated image may be open. Abort on cd failure.
## Risks / Trade-offs
Extra commands during cleanup. Other processes can still hold locks.
