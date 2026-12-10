## Why

Stitching wide-angle panoramas is done in Hugin (later PTGui), not Siril. WFPPPP must therefore export panels in useful formats, separate stars from starless data, and generate a complete Hugin project including start positions and control points.

## What Changes

- Export step (700): channels, linear 32-bit FIT, linear 16-bit TIFF, auto-stretched TIFF (linked).
- Star separation (800) with StarNet, linear (`-stretch`, optional upscale), starless and star layers with identical geometry and color.
- Panorama step (900): fully generated `.pto` for Hugin with start positions from WCS or "Position wie", lens parameters a/b/c for foreground, control points from stars (`wcs2pto`) with sky masks.
- Recommended workflow: stretched TIFFs first, then swap to linear TIFFs.

## Capabilities

### New Capabilities
- `export-stars`: export formats and star/starless separation.
- `hugin-handoff`: `.pto` generation, control points, masks, workflow.

### Modified Capabilities

## Impact

- Code: `pano`, `wcs2pto`, `siril_cmds`, `imgops`, `app_wfpppp`.
- Data: `700_export`, `800_stars`, `900_panorama/` (`<Projekt>.pto`, `<Projekt>_kontrollpunkte.pto`, previews).
- Tests: `.pto` geometry checked with Hugin's `pano_trafo`.
- Source: `specs/WFPPPP-Anforderungen.md` sections 3.8, 4.
