## Why
Three real stacks failed full-frame solving. Independent automatic stretches made neighbouring panels difficult to compare.

## What Changes
- Retry a failed solve on progressively smaller centred and shifted crops, retaining all original pixels.
- Export RGB sky panoramas with one stretch derived from all selected panels.

## Capabilities
### New Capabilities
None.
### Modified Capabilities
- `calibration-stacking` adds a bounded stack solve fallback.
- `export-stars` shares a display curve across RGB panorama exports.

## Impact
PPPP pipeline, batch execution, command history and tests. No changes to the PTGui handoff.
