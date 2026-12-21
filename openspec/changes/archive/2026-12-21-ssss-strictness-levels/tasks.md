## 1. Levels and ordered classification

- [x] 1.1 `fp_filters.LEVELS` and `params_for(level)` with "normal" = `FilterParams()` (D1); start values for "vorsichtig"/"streng" from the drifting-residue measurements, final values in task 4
- [x] 1.2 `meteors.classify_level(trails, shape, p, level, wcs, border)`: ordered passes from "vorsichtig" up to the level, a trail keeps the class of the first level that took it out (D2)
- [x] 1.3 `finish(..., level="normal")`; RAW batch and registered path pass the project's level
- [x] 1.4 Tests: "normal" equals the defaults; ordering holds on a synthetic case where plain thresholds would break it (static artefact as former satellite neighbour)

## 2. Review decisions

- [x] 2.1 `review_tabs`: `unmark` sets `extra["rejected"]`, `mark_meteor` removes it; "Abgelehnt" tab by flag or old rule (D3)
- [x] 2.2 `app_ssss`: `_set_cls` sets `extra["manual_cls"]` and the flag for a deselection; "Meteors only" / "Shower only" set/clear the flag for the trails they change
- [x] 2.3 `meteors.reclassify(trails, shape, p, level, wcs, border)`: migrate old rejections, classify by level, keep confirmed and manual classes, selection = confirmed or (meteor and not rejected); -> number of trails whose class changed
- [x] 2.4 `benchmark.user_decision` and `fp_eval.load_labels` read the flag first
- [x] 2.5 Tests: the spec scenarios (round trip, confirmed, manual class, new candidate, older project, benchmark reads the flag)

## 3. App and project

- [x] 3.1 `ssss/project.py`: key `strictness` stored and loaded, missing → "normal", version unchanged (D5); test with an old project
- [x] 3.2 Detection settings: selection "Strenge" (vorsichtig / normal / streng), default "normal"; change with a loaded project → `reclassify`, refresh tabs and counts, status line, project marked changed (D4)
- [x] 3.3 Tooltip with the measured numbers per level and the help paragraph (D7); German texts in `app_ssss.py`, English in `aaaa_common/i18n.py`

## 4. Benchmark and tuning

- [x] 4.1 `whatif --stufe <level>` and `--stufen` (all three side by side, nothing written); tests
- [x] 4.2 Tune "vorsichtig" and "streng" on 14.12. and 13.12. Z 7II (D6): "vorsichtig" 0 lost; "streng" clearly more removed, losses named
- [x] 4.3 Record the numbers in `design.md` ("Chosen values"), set `LEVELS`, put the numbers into the tooltip
- [x] 4.4 Control 15.12. Z 7II measured once with the final levels; numbers in `design.md`, no tuning on them

## 5. Wrap-up

- [x] 5.1 Run all tests in `tests/` (247 passed, 1 skipped)
- [x] 5.2 `openspec validate ssss-strictness-levels`; state that the levels are measured on two nights of one camera and the app behaviour is not verified by the user yet
