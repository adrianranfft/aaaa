## Why

Meteors appear in the sky frames of a panel series but are discarded by stacking. A separate tool should detect them, classify them, and build one meteor master per panel that can be composited as its own layer into the panorama.

## What Changes

- New tool **Meteors** ("Meteore", start script `Meteors.py`), separate from WFPPPP.
- Input: WFPPPP panel (registered images from step 300) or a folder of registered FITS plus optional solved image.
- Detection on differences against the panel stack (or median), masking stars and foreground, principal-axis streak detection, merging dashed streaks, tunable thresholds with preview.
- Classes: meteor, satellite, aircraft (dashed), uncertain; radiant assignment via WCS.
- Result list with editing and CSV export; meteor master per panel (maximum) with WCS, a stack-cropped variant, and TIFF.

## Capabilities

### New Capabilities
- `meteor-detection`: detection, classification, radiant assignment, list/export, master generation.

### Modified Capabilities

## Impact

- Code: `meteors` (UI-free core), `app_meteors`, `Meteors.py`.
- Data: `meteors/` folder per panel.
- Tests: `tests/test_meteors.py`.
- Source: `specs/WFPPPP-Anforderungen.md` section 5.
