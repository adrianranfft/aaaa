## 1. Solve helpers

- [x] 1.1 `siril_cmds.platesolve_blind`: scale hint via focal/pixel or blind scale (existing behaviour kept)
- [x] 1.2 `sky_master`: binned crop, crop box, crop→frame transform, centre solution
- [x] 1.3 Use the shared `aaaa_common/crop_solve.py`; ZPN frame WCS from centre solution and c3; `measure_c3`

## 2. Solver

- [x] 2.1 `SkySolver.solve`: centre-crop solve per frame with scale hint from the lens file; record measured scale
- [x] 2.2 Off-centre test crop once per folder (first version with TAN/ARC choice)
- [x] 2.3 Old failures retried
- [x] 2.4 `sky_ref.fit` = converted frame with the new WCS
- [x] 2.5 Geometry per folder: DDDD profile → measured c3 → user projection → TAN; "Kein DDDD-Profil" log
- [x] 2.6 Hint order with EXIF/header focal length; blind retry; blind scale reused
- [x] 2.7 Cache method 3 with crop solution and geometry key; rebuild without Siril

## 3. Time fill

- [x] 3.1 `fill_by_time` skips frames across pointing jumps (> 2°), logged in `sky_master`

## 4. Lens file and UI

- [x] 4.1 `lens_sidecar`: `lens` = DDDD lens id/name, `measured.zpn_c3`
- [x] 4.2 SSSS field "Objektiv (DDDD)", stored in the lens file; English texts

## 5. Tests

- [x] 5.1 Crop→frame WCS round trip
- [x] 5.2 Fake Siril runner for crop solves; jump check
- [x] 5.3 c3 measurement (equidistant, 0.13), fallback to user projection, rebuild after late measurement
- [x] 5.4 Profile geometry (fisheye profile, lens from lens file), profile added later rebuilds, hint order
- [x] 5.5 Run the whole test suite
- [ ] 5.6 Real Siril check on a scratch copy of sample frames (no originals touched)
