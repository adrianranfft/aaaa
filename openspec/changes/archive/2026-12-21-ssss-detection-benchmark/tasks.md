## 1. Reference file

- [x] 1.1 `ssss/benchmark.py`: reference model (format version, picks, withdrawn picks, verdicts with file, end points, geometry, verdict, source, date), load/save in `<input>/meteors/ssss_reference.json`, refusal of newer versions
- [x] 1.2 `init`: import picks from a folder by file name (case-insensitive, without extension), list unknown files, never write into the picks folder; `withdraw` removes a pick and remembers it
- [x] 1.3 Tests: import, unknown pick, withdraw survives a repeated `init`, picks folder unchanged, newer version refused

## 2. Matching and scoring

- [x] 2.1 Geometry of a run (camera / `reg:<reference file>`) from the project; line matching (midpoint distance ≤ max(20 px, 3 × width), direction ≤ 5° undirected, several segments per verdict, conflicts)
- [x] 2.2 `score`: picks found / missed (with classes found instead), meteor-class trails confirmed / rejected / not reviewed, precision on reviewed and lower bound, lost meteors outside class meteor; text report and CSV row in `meteors/benchmark/`
- [x] 2.3 Doubt sheets for missed picks (preview with other-class trails outlined, or bare preview) and candidates without verdict, via `fp_eval.contact_sheets`; none when nothing is open
- [x] 2.4 Tests with synthetic projects: matching tolerance and direction, segments, other geometry, the scoring example of the spec (30 / 40, 30 / 120, 80 open), missed-but-detected pick, second round without sheets

## 3. Verdict exchange with the review

- [x] 3.1 `apply`: backup `ssss_project.json.bak`, matched "meteor" → confirmed + selected + class meteor, matched "kein" → deselected + unconfirmed, class kept; `extra["ref_verdict"]`
- [x] 3.2 `collect` (also first step of `score`): confirmed → "meteor", deselected unconfirmed class meteor → "kein"; a decision differing from `ref_verdict` replaces the stored verdict and is listed; reuse the rule of `fp_eval.load_labels`
- [x] 3.3 Tests: apply/collect round trip, user changes a verdict, backup written, other trails untouched

## 4. Review tabs

- [x] 4.1 `ssss/review_tabs.py`: "Kandidaten" = class meteor, selected, unconfirmed; new tab "Abgelehnt" after "Bestätigt" (class meteor, deselected, unconfirmed); German text with English translation in `aaaa_common/i18n.py`
- [x] 4.2 Update `tests/test_review_tabs.py`: U in "Kandidaten" moves to "Abgelehnt", M in "Abgelehnt" moves to "Bestätigt", counts

## 5. Batch timings

- [x] 5.1 `ssss/raw_batch.py`: per finished batch store seconds for conversion (+ registration), median, detection, total, frame count and workers in the batch state
- [x] 5.2 `score` reports runtime per frame from the timings, "unknown" for older states; test with an old state without timings

## 6. Summary and data sets

- [x] 6.1 `summary`: read the data-set list (input folder, label, quality, role), one row per set, sums per role, missing sets listed
- [x] 6.2 CLI `python -m ssss.benchmark init|withdraw|apply|score|summary` with German messages like `fp_eval`; test for the summary
- [x] 6.3 Write `f:\Fotos\AstroProjects\2026-12 Geminids\ssss_benchmark.json` with the four sets and roles of design D9 (outside the repository)

## 7. Wrap-up

- [x] 7.1 Run all tests in `tests/` (2026-12-21, Python 3.12 of Siril + pytest: 186 passed, 1 skipped; 1 failure in `test_layout` caused by the foreign root file `copy_ref_wcs.py`, not by this change)
- [x] 7.2 `openspec validate ssss-detection-benchmark`
- [x] 7.3 README: short section on the benchmark flow (init → run → apply → review → score)
- [x] 7.4 State clearly that the benchmark itself was tested only on synthetic data; the first real use is `real-data-verification` section 6 (only a read-only `summary` was run on the real projects of 2026-12-13/14/15: loads, nothing written)
