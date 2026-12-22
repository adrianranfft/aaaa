## Why

On 2026-12-13 Z7II, about 110 Siril solves of the first camera position (21:31–00:57) gave 1 solution, because the sky was almost fully clouded (`DSC_1600`, confirmed by the user). SSSS cannot see this. A frame counts as cloudy only below 15 detected stars, but the cloudy frames reported 2500–5000 "stars": noise and lit cloud structure are counted. So time is spent on solves that cannot succeed, and the review cannot tell clouded frames from clear ones.

## What Changes

- A **clear-sky share** per frame (0–100 %), measured on a tile grid: the share of tiles that hold real point-like stars at a plausible density over a smooth background. It is computed during detection from data already loaded, with no extra decoding.
- **Plate solving** skips frames below a clear-sky threshold. They are never handed to Siril, and they get their WCS derived from their setup like any unsolved frame. The solve order prefers clear frames.
- **Detection is unchanged.** Clouded frames are still searched, because meteors in cloud gaps must not be lost. The clear-sky share is only shown in the review (column and filter) and written to the trail CSV.
- The share per tile is stored, so that the later facet solve (change `ffff-fisheye-facets`, use B) tries facets only where the sky is clear.

## Capabilities

### New Capabilities
- `meteor-clear-sky`: clear-sky measurement per frame and tile, its use in the solve plan, and its display in the review.

### Modified Capabilities
- (none; the solve plan gains a skip rule, and the existing cloudy rule (< 15 stars) stays as it is)

## Impact

- `ssss/` detection batch (measurement, stored in `state.json` next to the star patterns), `solve_plan.py` (skip and order), `sky_master.py` (no Siril call for skipped frames), review tabs and CSV, i18n texts.
- Tests: synthetic clear, half-clouded and fully clouded frames; plan skip; no change in detection results.
- Real data: 2026-12-13 Z7II (clouded first position) and 2026-12-14 Z7II (clear) as the check.
