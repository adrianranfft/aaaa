## Why

`wcs2pto` (control points for Hugin from WCS solutions) exists twice: the standalone `archive/wcs2pto.py` and the copy built into PPPP (`pppp/wcs2pto.py`, used by `pano.py`). A comparison shows both have the same 939 lines and functions; the package copy only has an English docstring and a changed Siril guard. Some of its code also duplicates `stars.py` (`background`, `mad_sigma`, `detect_stars`). We should confirm PPPP has the complete, current state and decide whether single tasks should be split out of the module or kept as a standalone tool.

## What Changes

- Verify the built-in copy is complete and current versus the standalone original; record differences.
- Decide whether the standalone tool (Siril dialog and CLI) stays, and where.
- Split `wcs2pto` into focused units where it makes sense (candidates: pto parse/write, star detection, pair matching and control-point selection, sky mask handling, previews, GUI/CLI).
- Remove duplicated helpers shared with `stars.py` (or `aaaa_common/`).

## Capabilities

### New Capabilities
- `wcs2pto-review`: completeness check, standalone vs built-in decision, module split, no duplicated helpers.

### Modified Capabilities

## Impact

- Code: `pppp/wcs2pto.py`, `aaaa_common/stars.py`, `pppp/pano.py`, `archive/wcs2pto.py`.
- Related: `rename-tools-pppp-ssss` (final location), `wfpppp-export-hugin` (control points).
