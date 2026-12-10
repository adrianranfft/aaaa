## Why

Wide-field panels must be calibrated, registered with lens distortion correction, stacked and plate-solved in a way comparable to PixInsight WBPP, with enough control (reference, star detection, drizzle, weighting, rejection) to tune each panel.

## What Changes

- Calibration with raw or master sets; cosmetic correction via master dark.
- Registration with `-disto` and a selectable reference (middle, best via `-2pass` + `seqapplyreg`, manual).
- Registration and star detection parameters, star detection test.
- Optional (Bayer) drizzle, weighting, rejection, normalization, best-X% selection.
- Blind local-astrometry.net solve of the undistorted stack with low SIP order; autocrop.
- Debayer-then-channel handling for narrowband; intermediate cleanup with size overview.

## Capabilities

### New Capabilities
- `calibration-stacking`: calibration, registration, stacking, solving, autocrop, cleanup.

### Modified Capabilities

## Impact

- Code: `siril_cmds`, `siril_adapter`, `stars`, `imgops`, `app_wfpppp`.
- External: Siril ≥ 1.4, Astrometry.net with index files for large fields.
- Source: `specs/WFPPPP-Anforderungen.md` sections 1, 3.5, 3.8 (cleanup).
