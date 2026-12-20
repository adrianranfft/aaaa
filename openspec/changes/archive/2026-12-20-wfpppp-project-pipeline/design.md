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
- Early 0.2.0 projects (pre-rename) carry schema 2 like current projects and cannot be detected; they are not migrated. Rule instead: every future format change bumps `schema_version` and adds a migration step.

## Decisions (user, 2026-12-10)

- Migration must stay possible for every future format change: one schema step per change, chained, with backup first and rename only (as in v1 → v2). A test checks that every older schema has a step.

## Open Questions

None; the question of this change is decided.
