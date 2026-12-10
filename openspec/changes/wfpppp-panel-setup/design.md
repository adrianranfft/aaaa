## Context

Panels, calibration sets and import are Stage 1/1b features of 0.2.0. Originals are never modified.

## Goals / Non-Goals

**Goals:** minimal manual setup, safe defaults, early detection of inconsistent input.

**Non-Goals:** neighbouring-panel image merging with overlap check (deferred, see `wfpppp-stage2-extensions`).

## Decisions

- **Group by EXIF + time gap** rather than by folder, since one night folder often holds several panels.
- **Quick solve for naming** instead of relying on EXIF GPS/orientation; unsolvable groups default to foreground.
- **Link folders** instead of copies to avoid duplicating large data.

## Risks / Trade-offs

- Time-gap thresholds may split or merge wrongly → editable preview.
- Merging nearby panels across nights has no overlap check → deferred.
- Lightroom TIFFs differ slightly in size from NEF → separate profile required.
