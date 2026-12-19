## 1. Core (`ssss/sky_master.py`)

- [x] 1.1 `warp_crop(crop, wcs_f, wcs_ref, ref_shape)`: inverse mapping on a coarse grid, `map_coordinates` order 1, returns target box + data
- [x] 1.2 `build_sky_master(trails, crop_dir, wcs_of, ref_image, ref_wcs, out_path)`: max-combine over the background
- [x] 1.3 `pick_reference(frames, star_counts, times)`: most stars within the middle half
- [x] 1.4 Tests: 30° rotated synthetic WCS → trail within 1 px; trails on great circles through a radiant converge within 2 px; unregistered master unchanged

## 2. Solving

- [x] 2.1 `solve_frames(runner, sources, work, hints)`: link → convert -debayer → platesolve (focal length, pixel size, SIP 3) → WCS JSON cache keyed by size/mtime → delete FITS; cancel and progress (`SkySolver`)
- [x] 2.2 Fallback: time-shifted WCS of the nearest solved frame (sidereal rotation, see design D5); skip and log on failure
- [x] 2.3 Tests with `DryRunner` and injected solved FITS: cache reuse (only new frame solved), skip list, originals unchanged

## 3. Radiant

- [x] 3.1 `classify` with per-frame WCS (`wcs_of`); list shows radiant distance for batch trails with a solved frame (`assign_radiant(..., set_class=False)` after the registered master keeps the review)
- [x] 3.2 Test: synthetic trail with frame WCS gets the expected radiant distance

## 4. UI

- [x] 4.1 Mode choice "unregistriert / registriert" at "Meteor-Master erstellen" (default by input type), reference choice (auto / file), progress and skipped-frame report
- [x] 4.2 UI texts DE/EN in `i18n.py`

## 5. Verification

- [x] 5.1 Run all tests in `tests/`
- [ ] 5.2 Real-data check on the 2026-12-15 hit frames: solve success rate, time per frame, visual check that meteors converge on the Geminid radiant; report measured values only
