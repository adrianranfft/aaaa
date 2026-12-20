## Why

The full-night batch run (1805 Z 7II NEFs, 45 MP) takes about 7.5 h, about 15 s per frame. Siril's conversion already uses several cores, but the Python part (batch median, FWHM measurement, per-frame detection) runs on one core. On an 8-core desktop most cores idle during detection, and while Python detects, Siril idles, and the other way round.

## What Changes

- **Per-frame detection in parallel** in worker processes (one frame per worker). The batch reference and the derived context are shared with the workers through a memory-mapped file, not copied per frame.
- **Parallel batch median:** strips are computed by the workers.
- **FWHM of the three sample frames** measured in parallel.
- **Overlap Siril and Python:** optionally, Siril converts batch n+1 while Python detects batch n. This doubles the disk peak (two batch folders), so it is a setting.
- **Number of workers** automatic (CPU cores − 1, limited by free RAM, about 3 GB per worker for 45 MP frames) and adjustable in the UI; 1 = today's behaviour.
- Results stay identical to the sequential run (same trails, same order in the state).

## Capabilities

### New Capabilities
- `meteor-parallel`: worker pool for median, FWHM and detection; optional Siril/Python overlap; worker count setting.

### Modified Capabilities
<!-- none in openspec/specs/; batch behaviour from the unarchived change ssss-raw-batch-detection is extended, not changed -->

## Impact

- Code: `ssss/meteors.py` (`detect_files`, `median_reference` accept a pool), `ssss/raw_batch.py` (pool lifetime, prefetch of the next batch), new helper `ssss/parallel.py`, `ssss/app_ssss.py` (worker setting), `aaaa_common/i18n.py`.
- RAM: up to workers × ~3 GB at 45 MP.
- Disk: with overlap on, two batch folders at once.
- Tests: identical results sequential vs. parallel on synthetic data; cancel stops workers.
