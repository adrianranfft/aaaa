## Context

Version 0.2.0 introduced 100-spaced English step folders and a schema version. Projects from 0.1 use German folder names. Disk use is large (a debayered 24 MP 32-bit FIT is ~290 MB; 200 frames across steps exceed 100 GB), so partial restarts matter.

## Goals / Non-Goals

**Goals:** safe migration, deterministic restart semantics, visible status.

**Non-Goals:** reordering steps, per-step custom pipelines.

## Decisions

- **Step ID ≠ folder name.** IDs are stable; folder names live in `step_dirs`, so numbering can change without breaking logic.
- **Backup before migrate, rename only.** No recomputation keeps migration cheap and reversible.
- **Restart always cascades.** A step invalidates everything after it; avoids stale downstream data. Alternative (selective invalidation) rejected as error-prone.

## Risks / Trade-offs

- Auto-deletion of intermediates forces recomputation on restart → preview + per-step switch.
- Early 0.2.0 projects (pre-rename) are not yet migrated → open task.

## Decisions (user, 2026-12-10)

- Projects created with an early 0.2.0 (before the folder rename) are detected and migrated after confirmation, with the same rules as v1 → v2 (backup first, rename only).

## Open Questions

None; the question of this change is decided.
