## Why

In the first long RAW-batch run (Geminids 2026-12-13, Z7II, 1386 candidates after 18 batches) most candidates are not meteors. 558 of 1386 lie in only ten 200 × 200 px cells: foreground edges (horizon, trees), residues of the Pleiades and other fixed spots. Aircraft with a red position light and faint strobes are not recognised because the periodicity test needs a deep modulation and the neighbour-frame test only allows 25 px off the line. The review list is flooded and real meteors are hard to find.

## What Changes

- New class **"artefakt"** for candidates that are not light from a moving object. Like all classes it only sets the class and the default selection (deselected); no trail is removed (recall-first stays).
- **Static-position test** after all frames/batches: a trail whose position recurs in several non-adjacent frames of the same run is classified "artefakt" (horizon, star cluster, hot spots).
- **Star residues**: the reference star mask grows with star brightness; trails that lie mostly near reference stars and fill their line only patchily are classified "artefakt".
- **Aircraft detection**:
  - neighbour-frame test along the *extended* line, with a perpendicular tolerance that grows with the distance from the trail;
  - regularly spaced brightness peaks (strobes) count as aircraft even when the modulation is shallow;
  - a clearly red trail (compared to the other trails of the run) is a hint: together with a neighbour or strobe finding it gives "flugzeug", alone it keeps the class and gets a note.
- **Edge measure (validation only)**: per trail the ratio of negative to positive flux next to the trail is measured, stored, written to the CSV and shown in the review. It does **not** change the class yet; a later change decides on a threshold after checking it on real data.
- **Line sharpness**: broad, unsharp candidates (thin clouds, haze) are classified "artefakt".
- **Brightened frame**: candidates of frames that are brighter as a whole (torch, car lights) are not preselected ("unsicher").
- **Double line**: two parallel trails side by side in one frame (aircraft navigation lights) → "flugzeug".
- Sky mask in RAW-batch mode: evaluated and rejected (a star-density mask lost 22–25 of 65 confirmed meteors, design D15); not part of this change.
- Thresholds after scoring against the user's review: static test from 3 other frames; strobes alone only add a note.

## Capabilities

### New Capabilities
- `meteor-false-positive-filters`: static-position test, star-residue test, extended aircraft tests, the "artefakt" class and the stored edge measure.

### Modified Capabilities
<!-- The SSSS classification requirements live in unarchived changes (ssss-review-overlay, ssss-raw-batch-detection); openspec/specs/ has only tool-layout. The new behaviour is therefore specified as ADDED requirements. -->

## Impact

- `ssss/meteors.py`: `Trail.extra` gets new measures (`neg_ratio`, `red_share`, `fill`, `star_share`, `peaks`); `star_mask_from`, `detect_one`, `classify`, `finish`; `CLASSES` gets "artefakt".
- `ssss/app_ssss.py`: class text, result line, edge-measure column/tooltip, help text.
- `ssss/raw_batch.py`: no logic change; the static test runs in `finish()` over all batches (state of older runs without the new measures must still load).
- `aaaa_common/i18n.py`: new UI strings.
- CSV export: new columns.
- Tests in `tests/test_meteors.py`, `tests/test_meteor_review.py`.
- Thresholds come from one run and a handful of crops; they are **not validated on real data**.
