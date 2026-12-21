## Why

In the RAW batch, dense groups of bright stars (Pleiades, Orion's belt) leave short line-shaped residues in many frames and end up as meteor candidates. The existing rules miss them: the star-residue test needs fixed star positions, which the median of unregistered frames does not provide (`star_share` is skipped), and the "same place" test looks for a fixed image position, while these residues move with the sky.

The user's review of the benchmark tuning sets shows a clear pattern. A trail counts as having nearby company when other frames within ±30 frames hold a trail whose centre lies less than 60 px away. Counted from 2 such frames on:

| Set | confirmed meteors with company | rejected with company |
|---|---|---|
| 2026-12-13 Z 7II | 1 of 65 | 73 of 197 |
| 2026-12-14 Z 7II (review in progress) | 1 of 125 | 147 of 326 |

A rule based on this would remove about 40 % of the rejected candidates automatically and lose about one meteor per night. The thresholds still have to be tuned on the tuning sets.

## What Changes

- New rule **drifting star residues** in the classification. A trail that is not confirmed becomes class `artefakt` with the note "Sternreste – wandert mit dem Himmel" when trails lie near its centre in at least N other frames of a short time window. Radius, window, minimum count and a maximum trail length are new values in `FilterParams`.
- The rule follows the "same place" rule and comes before all other rules. Confirmed meteors keep their class, as with every rule.
- New benchmark command **what-if** (`python -m ssss.benchmark whatif <input>`). It re-classifies a stored project in memory with the current rules and prints the benchmark figures next to those of the stored run. Nothing is written. This allows measuring a rule change without a new detection.
- The thresholds are tuned on the tuning sets (2026-12-14 and 2026-12-13 Z 7II) with the goal of losing no confirmed meteor. The control set (2026-12-15 Z 7II) is checked once at the end.

Not part of this change:
- the "same place" rule cutting long meteors (found in the first benchmark round)
- the missed bright trail in DSC_3163
- re-classifying a stored project in the app

## Capabilities

### New Capabilities
- `meteor-drifting-residues`: rule that classifies star residues moving with the sky as artefacts, with its thresholds.

### Modified Capabilities
- `meteor-benchmark` (from the change `ssss-detection-benchmark`, not archived yet): new what-if evaluation of a stored run with the current rules.

## Impact

- `ssss/fp_filters.py`: `FilterParams` (new thresholds), new function `drift_frames(trails, radius, window)`
- `ssss/meteors.py`: `classify()` new rule after the "same place" rule; `extra["drift_frames"]`
- `ssss/benchmark.py`: `whatif` command and function
- `ssss/app_ssss.py`, `aaaa_common/i18n.py`: help text for the class "Artefakt" mentions drifting star residues
- tests: `tests/test_fp_filters.py` (or the existing filter test file), `tests/test_benchmark.py`
- The new values are not part of `Params`, so the RAW batch fingerprint does not change and stored runs stay valid.
