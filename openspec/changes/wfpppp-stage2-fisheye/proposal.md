## Why

Siril's `-disto` (SIP on TAN) cannot represent fisheye lenses (e.g. TTArtisan 11 mm, ~180°). Fisheye panels need their own model and reprojection before stacking.

## What Changes

- Fisheye lens model fitted from multi-image calibration.
- Own reprojection of frames before stacking (replaces `-disto` for these profiles).
- LensProfiles status "Stufe 2 (Fisheye)" becomes a supported type.

## Capabilities

### New Capabilities
- `fisheye-support`: fisheye profile model, calibration, reprojection before stacking.

### Modified Capabilities

## Impact

- Code: `lensmodel`, `profile_fit`, `imgops`, `siril_cmds`, `pano`.
- Depends on: `wfpppp-lensprofiles`, `real-data-verification` (fallback undistortion path).
- Source: `specs/WFPPPP-Anforderungen.md` section 7.
