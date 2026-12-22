## Why

Fisheye frames (TTArtisan 11 mm on the Z7II, ~0.034°/px ZPN) are hard to use downstream in two places:

1. **Panorama integration.** Hugin/PTGui find control points poorly on a 180° fisheye full of stars, and they have to optimise an unknown fisheye lens against rectilinear panorama panels. The registered meteor master is itself a fisheye-geometry image.
2. **Plate solving.** SSSS solves a binned 25 % centre crop of every frame (`aaaa_common/crop_solve.py`). On 2026-12-14 Z7II about 9 % of the frames stay unsolved although they hold as many stars as solved ones (median 4406 vs 4556), so the cause is the solve and not clouds. In one gap of 100 unsolved frames (`DSC_4816`–`DSC_4898`), 12 confirmed meteors therefore have no WCS. The measured setup tolerance (change `ssss-setup-tolerance`) cannot bridge that gap, because the camera moved by 0.7° inside it.

Reprojecting a fisheye into several overlapping rectilinear views ("facets") addresses both. The concept is in the user's handoff "Fisheye Panel Splitter" (21.12.2026).

## What Changes

- New Python tool **FFFF – Fisheye Facet Flattening Facility**:
  - launcher `FFFF_Fisheye_Facet_Flattening_Facility.py`, package `ffff/`, tkinter UI in German and English;
  - inverse mapping from facet pixel to ray to fisheye pixel, computed once per profile, geometry and layout and reused for all images;
  - lens model from a DDDD profile if one exists, otherwise an approximate equidistant or ZPN model, clearly marked as approximate;
  - a layout of freely placed facets (yaw/pitch/roll, size, field of view), with a preview whose real facet borders are drawn on a fisheye image, plus coverage and overlap;
  - output: 16-bit TIFF or FITS per facet, a validity mask, a manifest and run config; originals are never modified.
- **Optional in SSSS (never automatic), use A – master split:** the registered meteor master of each night and camera can be split into facets for Hugin/PTGui. Each facet gets a WCS derived from the master's WCS and the facet geometry, so it needs no new solve.
- **Optional in SSSS (never automatic), use B – facet solve:**
  - for frames whose centre-crop solve failed, SSSS can solve rectilinear facets instead and fold the facet solution back into a full-frame WCS (profile or ZPN);
  - the solve plan then treats these frames as solved;
  - it is enabled per project, off by default.
- The tool-naming table gains FFFF.

## Capabilities

### New Capabilities
- `fisheye-facets`: the FFFF core and tool. It covers:
  - lens model and facet geometry;
  - the inverse mapping with validity masks;
  - layout, preview and coverage;
  - single and batch export with manifest and resume;
  - the CLI.
- `meteor-facet-master`: optional split of the registered meteor master into facets with derived WCS, for Hugin/PTGui (use A).
- `meteor-facet-solve`: optional facet plate solving for frames whose centre-crop solve failed (use B).

### Modified Capabilities
- (none; SSSS gains options without changing existing requirements. Default behaviour stays identical.)

## Impact

- **New code:**
  - `ffff/` with geometry, mapping, layout/preview, export and the app;
  - launcher in the project root;
  - shared pieces in `aaaa_common/` where SSSS needs them;
  - tests in `tests/`.
- **SSSS:**
  - `sky_master.py` gets the option for the master split;
  - the `SkySolver` gets a fallback for the facet solve;
  - project settings and UI checkboxes;
  - i18n texts.
- **Dependencies:** numpy and astropy (already present). OpenCV `remap` is used only if Siril's Python ships it; otherwise there is a numpy/scipy bilinear or bicubic resampler. This is checked during implementation; no new mandatory package.
- **Disk:** facets of the master are small (one master per night and camera). The facet solve writes only temporary crops to `work/`.
- **Not in scope:**
  - lens calibration with stars (stays in DDDD);
  - direct reprojection into the panorama (handoff M5);
  - splitting every single frame for export.
