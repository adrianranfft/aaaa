## Why

A real run (Geminids 2026, 45 MP, batch 043) stopped with `MemoryError` while computing the batch median: RAM and page file were exhausted. The direct cause (astropy maps read-only FITS copy-on-write, which on Windows commits the full file size per open file and process) is already fixed with `mode="denywrite"`. But SSSS still sizes its workers only once at start, from a rough estimate, and keeps several full-size arrays in the main process. Long runs next to Siril need a hard, user-visible memory limit.

## What Changes

- New setting **RAM share (%)** (default 55 %, 10–90 %): the share of the currently free memory SSSS may use. Stored in the SSSS project.
- The worker processes started at the beginning are an upper limit only. **Before each phase** (median, FWHM, detection) of each batch SSSS measures the free memory again and runs only as many tasks at once as fit into the budget (at least one). An explicit core count is capped the same way.
- Median strip height follows the budget instead of a fixed `strip_rows / workers`.
- The main process keeps the reference, its luminance, star mask and validity mask **memory-mapped** from the context files written for the workers, instead of in RAM, while frames are detected.
- Detection of a frame uses fewer full-size temporary arrays (in-place arithmetic, float32 throughout, per-channel validity check). Results stay identical.
- After each batch the log shows the lowest free memory seen during the batch and the peak memory so far of the main process and the workers.

## Capabilities

### New Capabilities
- `meteor-memory-budget`: memory limit for SSSS, budget-driven concurrency per phase, memory-mapped context in the main process, memory report per batch.

### Modified Capabilities
<!-- meteor-parallel lives in the not yet archived change ssss-parallel-detection; its requirements stay valid
     (worker count 0 = auto, 1 = sequential). This change adds the budget on top, as a new capability. -->

## Impact

- `ssss/parallel.py`: budget-aware worker/slot computation, bounded task submission, process peak memory, memory watch.
- `ssss/meteors.py`: `median_reference`, `_detect_files_pool`, `detect`, `detect_frame`, `detect_one`, `valid_mask`, `_components`.
- `ssss/raw_batch.py`: `BatchRun(mem_budget=…)`, per-phase slots, memory report, release of memory maps before the batch folder is deleted.
- `ssss/app_ssss.py`, `aaaa_common/i18n.py`: new field "RAM-Anteil (%)", project file key `mem_budget`.
- Tests: `tests/test_meteor_parallel.py` and new tests for budget and bounded submission. No new dependencies.
