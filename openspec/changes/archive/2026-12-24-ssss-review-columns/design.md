## Context
Review actions rely on trail IDs and visible order.
## Goals / Non-Goals
Change only the view. Keep edits in place until the next refresh.
## Decisions
Order and filter displayed tuples before insertion. Keep state per table. Use header menus for filters.
## Risks / Trade-offs
Retain matching selections by ID and clear stale previews when no rows match.
