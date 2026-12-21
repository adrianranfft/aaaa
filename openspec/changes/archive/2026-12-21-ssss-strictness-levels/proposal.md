## Why

The classification rules decide which found trails are preselected as meteors. Every threshold trades lost meteors against review effort. So far the thresholds are fixed, and the user cannot choose a cautious or a strict setting. The benchmark (changes `ssss-detection-benchmark`, `ssss-drifting-star-residues`) can now measure this trade-off on reviewed nights. Each choice can therefore come with measured numbers instead of guesswork.

## What Changes

- New setting **"Strenge"** with three levels: **vorsichtig** (cautious), **normal**, **streng** (strict). Each level is a fixed, named set of `FilterParams` thresholds. "normal" is exactly today's default. A stricter level removes at least everything the milder one removes.
- The level only changes the **classification**, never the detection. Changing it re-classifies the trails of the loaded project in seconds, without a new detection run.
- **Review decisions survive re-classification.** A deselection by the user (key U) is now stored explicitly as `extra["rejected"]`, like `extra["confirmed"]` for key M. Re-classifying never selects a rejected trail and never changes a confirmed one. Older projects get the flag from today's rule (deselected, unconfirmed class meteor).
- The project stores the chosen level. A project without one means "normal".
- The level and its measured numbers (removed rejected candidates, lost confirmed meteors per tuning set) are shown in the tooltip and help text.
- `python -m ssss.benchmark whatif` gets `--stufe` and a comparison of all three levels.
- The benchmark and the review tabs read `extra["rejected"]` as a rejection.

## Capabilities

### New Capabilities
- `meteor-strictness`: three strictness levels for the classification, their measured thresholds, re-classification of a loaded project, and protection of the user's review decisions.

### Modified Capabilities
None at requirement level. The changes `ssss-detection-benchmark` and `ssss-drifting-star-residues` are not archived yet. Their extensions (whatif per level, rejection flag) are specified in `meteor-strictness` to avoid conflicting deltas. They are moved into the other specs when all three are archived.

## Impact

- `ssss/fp_filters.py`: `LEVELS` (name → `FilterParams`), `params_for(level)`
- `ssss/meteors.py`: `finish(..., fp=None)`; new `reclassify(trails, shape, p, fp)` that keeps review decisions
- `ssss/review_tabs.py`: `unmark` sets `extra["rejected"]`, `mark_meteor` clears it; "Abgelehnt" tab also by flag
- `ssss/app_ssss.py`: selection box "Strenge" in the detection settings, immediate re-classification, stored in the project; tooltip and help text; `aaaa_common/i18n.py`
- `ssss/raw_batch.py` and the registered path: pass the level's `FilterParams` to `finish`
- `ssss/project.py`: optional key `strictness`; no version bump, since a missing key means "normal" and older SSSS versions ignore it
- `ssss/benchmark.py`: `user_decision` reads the flag; `whatif --stufe`, level comparison
- `ssss/fp_eval.py` `load_labels`: reads the flag
- tests for all of the above
