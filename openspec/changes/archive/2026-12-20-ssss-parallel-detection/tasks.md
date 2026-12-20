## 1. Pool infrastructure

- [x] 1.1 `ssss/parallel.py`: worker count (auto from cores and free RAM), pool start with spawn, explicit executable in Siril's venv, single-thread BLAS env in workers, fallback to sequential
- [x] 1.2 Shared arrays via `.npy` memmap in the batch folder (`ctx/`), opened per task so Windows can delete the folder

## 2. Parallel steps

- [x] 2.1 `detect_files` with a pool: one task per frame, results sorted by frame
- [x] 2.2 `median_reference` strip tasks (each worker returns its strip; equal to the sequential median)
- [x] 2.3 FWHM of the three sample frames in parallel
- [x] 2.4 `BatchRun`: pool per run, cancel shuts it down
- [x] 2.5 Optional conversion of batch n+1 during detection of batch n (off by default); state only "done" after detection and after the conversion ahead returned without cancel

## 3. UI

- [x] 3.1 Setting "Kerne" (0 = auto) and checkbox "Vorab konvertieren" with disk hint; texts DE/EN in `i18n.py`

## 4. Verification

- [x] 4.1 Tests: identical trails 1 vs. 2 workers; equal median; pool start failure → sequential; cancel leaves no workers; overlap cancel → both batches redone
- [x] 4.2 Run all tests in `tests/`
- [x] 4.3 Real-data timing on one block of the Z 7II night: time per frame with 1 worker vs. auto, split into conversion / median / detection; report measured values only → moved to `real-data-verification` 6.5
