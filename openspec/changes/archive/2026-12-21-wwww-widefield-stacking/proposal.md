## Why

Siril's standard OSC preprocessing scripts (`OSC_Preprocessing*.ssf`) register wide-field frames without a distortion model, so stars at the edges of short focal-length images smear in the stack, and the stack is not plate-solved. The hand-made `OSC_Preprocessing_WithoutDBF_RefWCS.ssf` solves this for the lights-only case: it solves one reference frame with SIP, registers the other frames with that distortion and copies the reference WCS into the stack. Today this exists only for one calibration variant, needs hand-edited focal length and pixel size, and relies on a separate `copy_ref_wcs.py`. The external launcher `Siril-Stacking.pyw` covers all calibration variants, but only by running the unchanged standard scripts outside Siril.

## What Changes

- New Python tool **WWWW** ("Widefield WCS Workflow Wizard"), started from Siril's script menu via the launcher `WWWW_Widefield_WCS_Workflow_Wizard.py`, with a tkinter UI in German/English.
- WWWW runs the four standard OSC calibration variants on a stack folder (`lights` plus optional `darks`, `biases`, `flats`), with the same masters and calibration options as Siril's scripts:
  - lights only (no darks, biases or flats)
  - darks, biases and flats
  - biases and flats, no darks
  - darks only, no flats
- Wide-field optimisation for every variant:
  - one reference frame of the stack is plate-solved with local Astrometry.net (scale from focal length and pixel size, SIP order 3, whole field) and its distortion is saved as `distortion.wcs`;
  - all frames are registered with this distortion (`register -disto=file`);
  - the stack uses the reference frame's geometry (no drizzle, no min/max/cog framing, no crop);
  - the reference WCS (including SIP) is copied into the stack, so the result is plate-solved.
- Distortion source is selectable: solve the reference frame (default) or use an existing DDDD lens profile `.wcs` (no solve needed for registration).
- Focal length and pixel size are determined automatically (DDDD profile, EXIF, FITS header of the calibrated reference, sensor width); the UI fields are optional overrides. Without a scale the reference is solved blind over all scales.
- The WCS copy logic of `copy_ref_wcs.py` moves into shared code; the root-level `copy_ref_wcs.py` and `OSC_Preprocessing_WithoutDBF_RefWCS.ssf` stay as standalone templates in `scripts/`.
- The tool naming table gets the new name WWWW.

## Capabilities

### New Capabilities
- `widefield-stacking`: WWWW's calibration variants, reference-frame solve, distortion-aware registration, stack geometry, WCS transfer, UI inputs and run outputs.

### Modified Capabilities
- `tool-layout`: the tool list and launcher list gain WWWW and its launcher file name.

## Impact

- New: `WWWW_Widefield_WCS_Workflow_Wizard.py` (root), `wwww/` package, shared WCS copy helper in `aaaa_common/`, tests in `tests/`.
- Changed: `aaaa_common/siril_cmds.py` (register/stack options if missing), `aaaa_common/i18n.py` (UI texts), `.claude/rules/tool-naming.md`, `CLAUDE.md`, `README.md`.
- Moved: `OSC_Preprocessing_WithoutDBF_RefWCS.ssf` and `copy_ref_wcs.py` into `scripts/`.
- `Siril-Stacking.pyw` (untracked, external `siril-cli` launcher) is superseded; it is not changed by this change.
- External: Siril ≥ 1.4, local Astrometry.net configured in Siril, astropy (already used).
- Related: `evaluate-osc-siril-scripts` (same scripts family), `real-data-verification` (real-data checks of the Siril options).
