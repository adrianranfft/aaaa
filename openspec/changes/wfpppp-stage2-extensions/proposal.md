## Why

After Stage 1 works with real data, WFPPPP should improve noise and star quality, support more complex projects (multiple focal lengths, narrowband layers, neighbour panels) and further automate the panorama.

## What Changes

- Multiple nights with different focal lengths and detail layers (e.g. 85 mm); combine layers (RGB + Hα/OIII).
- PSF weighting and local normalization.
- StarBeautifier and star glow with identical parameters for all panels and brightness normalization.
- PTGui export; Siril mosaic for tele panels; input of neighbour-panel folders with overlap check; averaging blender in Hugin.
- Panorama stacking of all single frames at the very end.
- Open items: GraXpert denoising (between 600 and 700), StarXTerminator, GraXpert path/model settings.

## Capabilities

### New Capabilities
- `star-processing`: StarBeautifier/star glow workflow, brightness normalization, replaceable separation.
- `panorama-extensions`: layers, PTGui, tele mosaic, neighbour panels, blender, PSF weighting, panorama stacking.

### Modified Capabilities

## Impact

- Code: `stars`, `imgops`, `pano`, `siril_cmds`, `app_*`; `StarBeautifier.py`.
- Depends on: `wfpppp-export-hugin`, `real-data-verification`.
- Source: `specs/WFPPPP-Anforderungen.md` sections 3.11, 4, 7.
