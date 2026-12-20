## Why

Each panel needs its own configuration (mode, light folders, calibration sets, lens profile, filter, channel, processing options). Setting this up by hand for dozens of panels per night is slow, so WFPPPP also needs automatic import and support for multi-night panels.

## What Changes

- Panel model: name, mode (sky/foreground), light folders with calibration sets, lens profile, filter, channel, processing options.
- Warnings for mixed camera/lens data, hint for close focus, narrowband auto-settings.
- Input rules for NEF/TIFF.
- Automatic night import (Stage 1b): grouping by EXIF and time gaps, quick solve, naming by object, preview, link folders.
- Multiple nights merged into one panel.

## Capabilities

### New Capabilities
- `panel-config`: panel settings, input rules, warnings, narrowband defaults, multi-night panels.
- `auto-import`: night folder import, grouping, quick solve, naming, editable preview.

### Modified Capabilities

## Impact

- Code: `project`, `calib_match`, `exif`, `autoimport`, `app_import`, `app_wfpppp`.
- Data: `000_calibration/<set>/`, `000_import/` link folders, `sky_mask.json`.
- Source: `specs/WFPPPP-Anforderungen.md` sections 3.2, 3.9, 3.10, 3.11.
