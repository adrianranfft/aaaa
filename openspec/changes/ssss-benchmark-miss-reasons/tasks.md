## 1. Near misses in the detection core

- [ ] 1.1 Add `NEAR_MARGIN = 0.3` and `NEAR_MAX = 5` to `ssss/meteors.py` and a `near` dict (frame -> list) to `Context`
- [ ] 1.2 `_components`: optional `near` list; record components that fail exactly one shape rule within the margin (D1), without changing the returned components
- [ ] 1.3 `detect_frame` / `detect_one`: pass the list through, keep the `NEAR_MAX` highest-flux records per frame (D2) and store them in `ctx.near[frame]`
- [ ] 1.4 Tests in `tests/test_meteors.py`: slightly too short, too little elongation, too wide, two rules failed, shortfall above the margin, cap per frame, trails identical with and without recording

## 2. Transport and storage

- [ ] 2.1 `ssss/parallel.py` `detect_task` returns `ctx.near` with `ctx.stats`; `_detect_files_pool` merges it into the caller's context (D3)
- [ ] 2.2 Write/read helpers for `meteors/ssss_near_misses.json` with format version (D4); a new run replaces the file
- [ ] 2.3 `ssss/raw_batch.py`: store the near misses per batch in `work/state.json` and write the file at the end of the run, also after a resume
- [ ] 2.4 `ssss/app_ssss.py`: write the file after a run on registered FITS
- [ ] 2.5 Cutouts: when a readable reference with picks exists at run start, save an 8-bit PNG cutout per near miss of a picked frame to `meteors/near_misses/` (D5); without a reference none
- [ ] 2.6 Tests in `tests/test_meteor_parallel.py` (parallel = sequential records) and `tests/test_meteor_batch.py` (resumed run keeps all batches, cutouts only for picks)

## 3. Benchmark report

- [ ] 3.1 `ssss/benchmark.py` `figures`: load the near-miss file of the run and attach the reason to every missed pick without trails
- [ ] 3.2 `report_lines`: reason line per missed pick and count per reason (D6); note for runs without near-miss data
- [ ] 3.3 `doubt_sheets`: use near-miss cutouts with reason label for missed picks without preview (D7)
- [ ] 3.4 Tests in `tests/test_benchmark.py`: near miss as reason, nothing came close, older run without file, missed pick with other classes unchanged, figures unchanged

## 4. Wrap-up

- [ ] 4.1 README section SSSS-Benchmark: one sentence on the reasons for missed picks
- [ ] 4.2 Run the full test suite in `tests/`
- [ ] 4.3 `openspec validate ssss-benchmark-miss-reasons`
