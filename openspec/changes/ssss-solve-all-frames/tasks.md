## 1. Star patterns

- [x] 1.1 `meteors.star_pattern` and pattern collection in `detect_one`/`detect_files` (sequential and pool)
- [x] 1.2 `parallel.detect_task` returns the pattern
- [x] 1.3 `raw_batch`: patterns in the batch state, `BatchRun.patterns()`

## 2. Plan

- [x] 2.1 `solve_plan.pattern_steps`: shift voting, expected drift, candidates, cloudy frames
- [x] 2.2 `solve_plan.same_setup`: full pose comparison
- [x] 2.3 Anchor windows (15 min / 50 frames, star count order, 3 tries)
- [x] 2.4 Segmentation with binary search, candidates first, unknown ranges
- [x] 2.5 All-frames mode and derivation within setups
- [x] 2.6 `frames.json`; frame times from pattern, EXIF, FITS

## 3. Integration

- [x] 3.1 `sky_master(plan=…)` and `frame_wcs_map` with `frames.json`
- [x] 3.2 SSSS option "Plate-Solve", stored in the project; English texts

## 4. Tests

- [x] 4.1 Pattern steps: drift, bump, bump and return, cloudy
- [x] 4.2 Plan with a fake solver: no change, binary search, candidate first, cloudy anchor, all frames, unknown range
- [x] 4.3 Run the whole test suite (162 passed, 1 failed, 1 skipped; `test_meteors::test_detect_classify_master` fails because of the open star-mask task 4.1 of `ssss-false-positive-filters`, not this change)
- [x] 4.4 Real-data check on a scratch copy (no originals touched): Z5II DNG 2026-12-13, every 4th frame (100), anchors without patterns: 4 of 5 anchors solved (window 5 cloudy), 829 s; 3 derived frames solved independently: centre 0.01–0.03°, roll 0.02–0.17°
- [x] 4.5 Roll tolerance raised to 0.25° (independent solves scatter up to 0.17° in roll)
- [x] 4.6 `mean_pose` per setup (median of pointing and CD, same geometry only, members within tolerance) used for all frames of the setup; tests: noisy solves stay one setup with a smaller error, other geometry and outlier refused
- [x] 4.7 Second real-data check (Z5II NEF 2026-12-14, every 13th frame, 102): 24 solved in 235 s, 3 real re-pointings found by binary search plus 2 small shifts (0.08–0.09°), last 2 windows unsolvable; mean-pose check frame 0.009° centre / 0.007° roll, single-pose checks 0.011° / 0.06–0.11°; setup 1 (2¼ h) not averaged: centre creeps ~0.12° over the night
- [x] 4.8 Local mean pose (±30 min, at most 9 solved frames of the setup) instead of one mean per setup; creep test; NEF night 2026-12-14 recomputed from the cache: 101 of 102 frames with local mean (before 42), single solves scatter 0.04–0.05° rms in roll around it
