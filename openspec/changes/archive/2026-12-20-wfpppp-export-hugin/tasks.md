## 1. Export and stars (implemented in 0.2.0 per spec, unverified)

- [x] 1.1 Export step with FIT/TIFF variants
- [x] 1.2 StarNet linear separation (`-stretch`, optional upscale)

## 2. Hugin handoff

- [x] 2.1 `.pto` generation for sky panels (a=b=c=0, WCS start positions)
- [x] 2.2 Foreground panels (a/b/c, "Position wie")
- [x] 2.3 Control points via `wcs2pto`, `_mask.png`
- [x] 2.4 Geometry tests with `pano_trafo` (`tests/test_pano.py`)

## 3. Verification

- [x] 3.1 Confirm StarNet output file names in Siril → moved to `real-data-verification` 3.3
- [x] 3.2 Open a real generated `.pto` in Hugin and render a test panorama → moved to `real-data-verification` 3.9
