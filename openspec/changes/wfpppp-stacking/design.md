## Context

Siril is the compute engine; Python orchestrates. All Siril calls go through `siril_adapter`, command text through `siril_cmds`. Tracked panels use the same path as untracked ones (no special mode).

## Goals / Non-Goals

**Goals:** WBPP-like configurability, undistorted stacks, bounded disk use.

**Non-Goals:** Siril mosaic for wide-angle (Hugin does stitching), PSF weighting / local normalization (Stage 2).

## Decisions

- **Registration with `-disto`** instead of undistorting each frame in Python (kept as fallback only).
- **SIP order low for stack solve** because the stack is already undistorted.
- **Auto-delete intermediates** to keep disk use manageable.

## Risks / Trade-offs

- Compatibility of `-disto` with `-2pass`/`seqapplyreg` and with drizzle is unverified.
- Paths with spaces, `setref` counting, Astrometry.net index files for large fields.
- Drizzle brings little without dithering.
