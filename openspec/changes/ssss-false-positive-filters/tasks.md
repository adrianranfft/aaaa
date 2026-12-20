## 1. Measures (shared by detection and evaluation)

- [x] 1.1 `neg_ratio(diff, t)` in `ssss/fp_filters.py` (D8) with a synthetic test: edge dipole > 0.1, plain line ≈ 0
- [x] 1.2 `red_share(crop_rgb, t)` (D6) with a test on a red and a white synthetic line
- [x] 1.3 `strobe_peaks(profile)` -> number of regular peaks (D5) with tests: 4 peaks 50 px apart -> ≥ 3; spacings 20/120 -> not regular
- [x] 1.4 `fill_factor(profile, noise)` (D7) with tests: continuous line ≥ 0.5, star-residue pattern < 0.5
- [x] 1.5 `static_frames(trails, radius=30)` "same place, not moved on" with grid lookup (D3) and tests: horizon in frames 0/5/9/20 -> 3 each; residue in 7/8/9 -> 2 each; satellite series 10/11/12 -> 0
- [x] 1.6 `continues_along_line(a, b)` with tolerance max(25, 0.05·d) (D4) and the two spec scenarios as tests
- [x] 1.7 New thresholds in `FilterParams` (`ssss/fp_filters.py`, NOT in `Params`: they must stay out of the RAW-batch fingerprint) (static radius/frames, strobe CV, red offset, star_share, fill)

## 2. Offline validation on the 2026-12-13 crops

- [x] 2.1 `ssss/fp_eval.py` (`python -m ssss.fp_eval <work dir>`): read `state.json` + `crops/`, compute all measures, apply the new rules, write `<work>/../fp_eval/fp_eval.csv` and a summary
- [x] 2.2 Contact sheets per outcome (static, aircraft neighbour/strobes/red, unchanged, top `neg_ratio`), crops stretched with ID and values
- [x] 2.3 Run it on `F:\Fotos\AstroProjects\2026-12 Geminids\skyframes\2026-12-13\Z7II\meteors\work` and report counts per outcome to the user
- [x] 2.4 Review the sheets with the user; adjust thresholds in `FilterParams` until wrong decisions are gone; note the chosen values and the remaining errors in `design.md`

## 2b. Further rules (user request after the first scoring)

- [x] 2b.1 `FilterParams`: `static_min` = 3; strobes alone -> note only (D10)
- [x] 2b.2 `line_contrast(lum, t, noise)` -> (contrast, bg_sigma) (D11) with tests: sharp line ≈ 1, broad band < 0.3
- [x] 2b.3 `double_lines(trails, fp)` (D13) with tests: 8 px apart -> both; 300 px apart -> none
- [x] 2b.4 `ground_share(t, sky, scale)` and `sky_mask_small(lum)` (D14) with a synthetic test (starless lower half)
- [x] 2b.5 `fp_eval`: frame-level proxy, sharpness, double line, sky mask from previews; score against the user's verdicts; choose thresholds with 0 lost confirmed meteors; record them in `design.md` (D15: sky mask rejected, needs a decision)

## 3. Classification

- [x] 3.1 Add "artefakt" to `CLASSES`; `CLS_TXT`, result line ("… {a} Artefakte") and i18n strings
- [x] 3.2 `classify()` in the order of D9: static -> foreground (sky mask) -> unsharp -> star residue -> aircraft (segments, periodic, double line, red + neighbour/strobes); brightened frame turns meteor into unsicher; strobes alone -> note -> satellite -> meteor/uncertain; notes with reasons; red alone -> note "rot – Flugzeug?"
- [x] 3.3 Neighbour test in `classify()` uses `continues_along_line`; static artefacts do not count as neighbours
- [x] 3.4 Tests: artefact deselected and not overridden by the radiant; confirmed meteors (`extra["confirmed"]`, change ssss-review-class-tabs) keep class and selection; red trail with/without neighbour; existing classification tests still pass

## 4. Detection

- [x] 4.1 Brightness-scaled star mask in `star_mask_from` (D7) with the spec test (bright star masked wider than faint star); used as halo for `star_share` only, the detection keeps the fixed 3 px `star_core_mask` (test: core small, halo wider, both in the context and the parallel hand-over)
- [x] 4.2 `detect_one`: store `neg_ratio`, `red_share`, `fill`, `peaks` (done, via `trail_measures`), `star_share` (open) in `Trail.extra`; skip `star_share` when the reference has no stars
- [x] 4.3 Star-residue rule in `classify()` (star_share ≥ 0.5 and fill < 0.5) with a synthetic star-cluster test and a meteor-through-star-field test
- [x] 4.5 `detect_one`: `line_contrast` and `bg_level` (frame level = median per frame in `classify`, D12); sky mask NOT wired in (D15)
- [x] 4.4 Parallel path (`ssss/parallel.py`) delivers the same measures; parallel-identical test still passes

## 5. Review UI, CSV, state

- [x] 5.1 CSV export: columns for the new measures (empty when missing)
- [x] 5.2 Review: `neg_ratio`, contrast and static count in the cutout caption; class "Artefakt" gets its own tab (no extra colour: classes have no colours in the list)
- [x] 5.3 Loading a state from before this change works (test with a trail without the new `extra` keys)
- [x] 5.4 Help text: explain the class "Artefakt" and the notes (German + English)

## 6. Wrap-up

- [x] 6.1 Run all tests in `tests/` (168 passed, 1 skipped; `test_layout` fails only because of the foreign file `copy_ref_wcs.py` in the project root)
- [x] 6.2 `openspec validate ssss-false-positive-filters`; state clearly that real-data behaviour beyond the 2026-12-13 crops is not verified (star-residue rule and `star_share` not verified on real data at all)
