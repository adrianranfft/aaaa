## Why

SSSS meteor detection has to be tuned on real nights, but there is no repeatable way to measure how good a run is. The only score so far (`fp_eval`, 2026-12-13 Z 7II) shows that all 65 confirmed meteors are found but 185 of 993 rejected trails still end up in class "meteor"; for the other nights there is no number at all. The user's meteor folders (`Meteore/`, `meteor/`) are a manual selection that is neither complete nor certain, so they cannot simply be used as ground truth. Without a measurement every threshold change is tuned by feeling and on one night only.

## What Changes

- New **reference file per night and camera** (`ssss_reference.json` in the SSSS output folder `meteors/`): frames picked by the user (imported once from the meteor folder) and trail verdicts (meteor / not a meteor). The reference only grows; a verdict once given is never asked again.
- New **benchmark command** `python -m ssss.benchmark` with:
  - `init`: create the reference from a folder of picked frames (matched by file name, read-only).
  - `score`: compare an SSSS run (project file) with the reference: picked frames found / missed (and whether the miss was detected but misclassified), trails in class "meteor" confirmed / rejected / not reviewed, precision on the reviewed trails and as lower bound on all, runtime when the run records it. Writes a report and contact sheets of the open doubts only (missed picks, unreviewed meteor candidates).
  - Verdict exchange with the SSSS project: known verdicts are applied to the project so that the review shows only the unreviewed candidates; verdicts the user gives in the review (M / U) are taken back into the reference.
  - `withdraw`: remove a picked frame the user no longer considers a meteor.
  - `summary`: one table over several data sets (night, camera, quality, role "tuning" / "control").
- **Review tabs**: "Kandidaten" lists only selected, unconfirmed trails of class "meteor"; a new tab "Abgelehnt" right after "Bestätigt" lists the deselected, unconfirmed ones. Pressing U in "Kandidaten" moves the trail to "Abgelehnt", just as M moves it to "Bestätigt".
- Data sets for the Geminids 2026 (image quality: 2026-12-14 best, 2026-12-15 middle, 2026-12-13 worst): tuning on 2026-12-14 Z 7II and 2026-12-13 Z 7II, control on 2026-12-15 Z 7II and 2026-12-14 Z 5II; 2026-12-13 Z 5II is left out for now.

## Capabilities

### New Capabilities
- `meteor-benchmark`: reference per data set from uncertain manual picks and review verdicts, scoring of an SSSS run against it, verdict exchange with the review, multi-set summary.

### Modified Capabilities
- `meteor-review-tabs`: "Kandidaten" holds only selected candidates; new tab "Abgelehnt" for rejected candidates.
- `meteor-raw-batch`: each finished batch stores its timings (conversion, median, detection), so runtime per frame can be reported; today the state holds none.

## Impact

- Code: new `ssss/benchmark.py` (pure logic and CLI, no Tk, no Siril); `ssss/review_tabs.py` (tab predicates); `ssss/raw_batch.py` (batch timings in the state); `ssss/app_ssss.py` only through the tab list; contact sheets reuse `ssss.fp_eval.contact_sheets`; verdict rules reuse `fp_eval.load_labels`.
- Data: writes `ssss_reference.json`, a report and sheets in `<input folder>/meteors/`; changes the project file `ssss_project.json` only when verdicts are applied (backup first). The user's meteor folders and the RAW originals are read only.
- `real-data-verification` section 6 uses this command for its SSSS checks.
- Tests: new `tests/test_benchmark.py`, update `tests/test_review_tabs.py`.
