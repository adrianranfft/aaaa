## Context

Hugin is the stitcher; Siril mosaic is unsuitable for wide-angle. Stage 2 adds PTGui export and an averaging blender.

## Goals / Non-Goals

**Goals:** minimal manual work in Hugin; geometrically correct `.pto`.

**Non-Goals:** PTGui export, averaging blender, panorama stacking (Stage 2).

## Decisions

- **Reference system:** mean viewing direction with north pole up, so sky panels land correctly and only the horizon needs manual rotation.
- **Built-in `wcs2pto`** for control points instead of Hugin's detectors, which fail on stars.
- **Shared geometry for stretched/linear/star layers** enabling file swap in Hugin.

## Risks / Trade-offs

- StarNet output file names unverified.
- Hugin geometry tested with `pano_trafo`, but not yet with real panoramas.
