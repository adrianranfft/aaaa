## Why

The benchmark reports a picked frame without any trail as "missed pick", but it cannot say why SSSS found nothing. Today the
detection drops every rejected component silently (`_components` in `ssss/meteors.py`); only rejections for width are counted
(`stats["width"]`). When tuning, the user has to guess whether a threshold (minimum length, elongation, maximum width) was a little
too strict or whether the meteor never rose above the noise threshold. These two causes need different fixes.

## What Changes

- The detection records **near misses**: components that fail exactly one shape rule (minimum length, minimum elongation, maximum
  width) by at most 30 % of the limit. Each record holds the frame, the end points, length, width, elongation, the failed rule, the
  measured value and the limit.
- At most 5 near misses are kept per frame (the brightest), so memory and file size stay small.
- Near misses are stored per run next to the project (`meteors/ssss_near_misses.json`), survive a resumed RAW batch run and are
  never shown as trails in the review.
- For frames picked in the benchmark reference, a small preview cutout is stored per near miss at detection time (the FITS of a
  RAW batch are deleted afterwards).
- `python -m ssss.benchmark score` lists for every missed pick **without** a trail the reason: the near misses with rule, value and
  limit, or "kein knapper Fall – unter der Schwelle oder maskiert" when there is none. A summary counts the missed picks per reason.
- The doubt sheet "verpasste_picks" shows the near-miss cutouts with their reason.
- No new review tab, no change to classification, thresholds or the detection result.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `meteor-detection`: the detection additionally records near misses per frame (new requirement; the detected trails are unchanged).
- `meteor-benchmark`: the report and the doubt sheets give a reason for missed picks without trails (new requirement).

## Impact

- `ssss/meteors.py`: `_components`, `detect_frame`, `detect_one` return near misses alongside the trails; `Context` holds the cap.
- `ssss/parallel.py`: the worker returns near misses with the trails.
- `ssss/raw_batch.py`: near misses are stored per batch in `work/state.json` and written at the end of the run.
- `ssss/app_ssss.py`: writes `meteors/ssss_near_misses.json` for runs on registered FITS.
- `ssss/benchmark.py`: reads the near misses in `figures`, `report_lines` and `doubt_sheets`.
- Tests: `tests/test_meteors*.py`, `tests/test_benchmark*.py`. No new dependencies.
