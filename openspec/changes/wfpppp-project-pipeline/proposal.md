## Why

WFPPPP processes many panels through a fixed sequence of expensive steps. It needs a versioned project file, stable step identifiers, and precise control over which steps run or restart, so projects survive tool upgrades and partial re-runs do not waste hours.

## What Changes

- `project.json` with schema version, tool versions and per-step markers; migration with backup.
- Stable step IDs and 100-spaced, three-digit step folders per panel.
- Step selection (from … to …), per-step status, "Only/From/To" restart, automatic prerequisite recomputation.
- Sky panels run before foreground panels. Step order is fixed (skip or repeat only).
- Migration v1 → v2 (German → English folder names).

## Capabilities

### New Capabilities
- `project-versioning`: project file, schema version, backup, migration, refusal of newer projects.
- `step-control`: step IDs/folders, status display, range selection, restart semantics, prerequisite recomputation.

### Modified Capabilities

## Impact

- Code: `project` (model, steps, migration), `app_wfpppp` (panel list, run bar).
- Data: `project.json`, `project.json.v<N>.bak`, `step_dirs` per panel.
- Source: `specs/WFPPPP-Anforderungen.md` sections 0, 1, 3.1, 3.3, 3.4.
