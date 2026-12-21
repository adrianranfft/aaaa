## 1. Rule

- [x] 1.1 `FilterParams`: `drift_radius` = 60.0, `drift_window` = 30, `drift_min` = 2, `drift_max_len` = 60.0 (start values, D5)
- [x] 1.2 `drift_frames(trails, radius, window)` in `ssss/fp_filters.py` with grid lookup (D1) and tests: frames 100/104/109 → 2 each; frames 100/400 → 0; other trail in the same frame does not count
- [x] 1.3 `classify()`: store `extra["drift_frames"]`; new rule right after "same place" (D4) with note "Sternreste – wandert mit dem Himmel"; skip confirmed, skip trails longer than `drift_max_len`, off at `drift_min` = 0
- [x] 1.4 Tests in `tests/test_fp_classify.py`: the spec scenarios (Pleiades residue, much later, meteor alone, long trail, confirmed, switched off); existing classification tests still pass
- [x] 1.5 Help text for the class "Artefakt" mentions drifting star residues (`ssss/app_ssss.py` HELP_TEXT and German key + English text in `aaaa_common/i18n.py`)

## 2. What-if

- [x] 2.1 `benchmark.whatif(input_folder)`: load project, shape from `work/state.json`, parameters from the project, deep copy, `meteors.classify`, `figures` for stored and re-classified; moved-out counts for rejected / open / confirmed; nothing written (D6)
- [x] 2.2 CLI `python -m ssss.benchmark whatif <input>` with a German side-by-side output; message and exit code ≠ 0 when the shape is missing
- [x] 2.3 Tests in `tests/test_benchmark.py`: spec example (10 rejected, 5 confirmed, 4 moved out); project, reference and benchmark folder unchanged (file contents and modification times)

## 3. Tuning (tuning sets only)

- [x] 3.1 `whatif` on 2026-12-14 Z 7II (`130NZ7_2`) and 2026-12-13 Z 7II with the start values; record the figures in `design.md`
- [x] 3.2 Vary radius, window, minimum and max length; choose the values with 0 lost confirmed meteors and the most rejected candidates removed; look at the lost meteors (DSC_2531 #2014, DSC_4402 #4514) with the user if they cannot be kept
- [x] 3.3 Record the chosen values, the figures per tuning set and the remaining lost meteors in `design.md` ("Chosen values"); set them as defaults in `FilterParams` (added: `drift_min_peak` = 30, design D7; CLI `--min-peak`)

## 4. Control and wrap-up

- [x] 4.1 `whatif` on the control set 2026-12-15 Z 7II (`501LIGHT`) with the final values; report the figures, do not tune on them
- [x] 4.2 Run all tests in `tests/` (234 passed, 1 skipped)
- [x] 4.3 `openspec validate ssss-drifting-star-residues`; state clearly that the rule is measured on the review state of the tuning sets only, and that real-data behaviour in a new detection run is not verified
