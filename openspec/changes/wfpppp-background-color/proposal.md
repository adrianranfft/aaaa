## Why

Gradients and color casts must be removed in a way that avoids brightness jumps between panels, and colors must be calibrated consistently, including foreground panels that have no stars.

## What Changes

- Two-stage background removal: mild per panel (step 550) and final on the panorama.
- Methods: Siril polynomial (degree 1 for mild), RBF, GraXpert (no sky mask).
- "Hintergrund einstellen" dialog with before/after preview, panel navigation, parameter sets, apply to panel/marked/all.
- Sky mask from star density, correctable by click, stored in `sky_mask.json`.
- Mandatory SPCC (step 600) with factors stored and transferred to foreground panels; narrowband gets color only.

## Capabilities

### New Capabilities
- `background-removal`: two-stage removal, methods, dialog, sky mask.
- `color-calibration`: SPCC step, factor storage and transfer, narrowband color.

### Modified Capabilities

## Impact

- Code: `app_background`, `siril_cmds`, `siril_adapter`, `stars`, `imgops`.
- Data: `sky_mask.json`, parameter sets, color factors.
- Source: `specs/WFPPPP-Anforderungen.md` sections 3.6, 3.7.
