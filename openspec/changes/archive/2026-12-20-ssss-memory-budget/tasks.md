## 1. Memory helpers (ssss/parallel.py)

- [x] 1.1 `DEFAULT_BUDGET = 0.55`; per-task estimates `task_bytes(phase, shape, n_frames=0, rows=0)` for detect, fwhm, median
- [x] 1.2 `worker_count(..., budget=DEFAULT_BUDGET)`: auto count limited by budget × free memory
- [x] 1.3 `slots(pool, per_task, budget, free=None)` -> (k, note) with k between 1 and the pool size
- [x] 1.4 `bounded(pool, fn, jobs, k)`: yields futures in job order, at most k in flight, cancels pending jobs when closed
- [x] 1.5 `process_peak()` (Windows PeakPagefileUsage, else ru_maxrss) and `MemWatch` (min free, worker peak, report line)
- [x] 1.6 Workers report their peak: `detect_task`, `median_task`, `fwhm_task` return it with the result

## 2. Median, FWHM and detection under the budget (ssss/meteors.py, ssss/raw_batch.py)

- [x] 2.1 `median_reference(..., budget, mem)`: strip height and slots from the budget, bounded submission
- [x] 2.2 `_detect_files_pool(..., budget, mem)`: slots from the budget, bounded submission, cancel stops submitting
- [x] 2.3 After `dump_context` the main-process context arrays are memory-mapped
- [x] 2.4 FWHM in `BatchRun` with slots from the budget
- [x] 2.5 `BatchRun(mem_budget=…)` and `detect(..., mem_budget=…)`: pass the budget on, log reduced slots
- [x] 2.6 `_finish_batch`: release the context maps before deleting the batch folder; log the "Speicher:" line

## 3. Fewer temporary arrays in detection (ssss/meteors.py)

- [x] 3.1 `valid_mask` channel by channel
- [x] 3.2 `detect_frame` in place (`diff[~valid] = 0`, `-=`); `_components` divides only component pixels

## 4. UI and project (ssss/app_ssss.py, aaaa_common/i18n.py)

- [x] 4.1 Field "RAM-Anteil (%)" (10–90, default 55) with help text next to "Kerne"
- [x] 4.2 Pass it to `BatchRun` and `M.detect`; save/load `mem_budget` in the project; keep it on language switch
- [x] 4.3 English translations in `i18n.py`

## 5. Tests

- [x] 5.1 Tests for `slots`, `worker_count` with budget, `bounded` (order, at most k in flight, cancel)
- [x] 5.2 Median with a tiny budget equals the sequential median; parallel detection still equals sequential
- [x] 5.3 Batch run with workers: batch folder deleted, "Speicher:" line logged
- [x] 5.4 Run the full test suite
