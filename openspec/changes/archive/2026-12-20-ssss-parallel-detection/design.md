## Context

`BatchRun._batch` converts a batch with Siril, computes `median_reference` strip-wise, measures the FWHM on three frames, builds a context with `M.prepare` and calls `M.detect_files` frame by frame. All Python steps are single-threaded except where numpy/scipy happen to use threads. SSSS runs either as a Siril script (sirilpy, Siril's venv) or headless; on Windows, worker processes are started with `spawn`.

## Goals / Non-Goals

**Goals:** use all cores for the Python steps; keep Siril busy; identical results; cancel and resume as today.

**Non-Goals:** no GPU; no change to detection algorithms or thresholds; no parallel Siril instances.

## Decisions

### D1 Process pool, not threads
`concurrent.futures.ProcessPoolExecutor` with `spawn`. Most of the per-frame work (scipy.ndimage filters, labelling, Python loops over components) holds the GIL or is not threaded, so threads would not scale. Workers import only `ssss.meteors`, `aaaa_common.imgops`/`stars` – never `sirilpy` or the UI – so they start in a plain interpreter of the same venv (`sys.executable`; in Siril's venv the Python executable is set explicitly with `multiprocessing.set_executable`).

### D2 Shared reference through a memory-mapped file
The batch reference (float32, H×W×C) and the reference luminance are written once to `work/batch_###/ref.npy`; workers open it with `np.load(mmap_mode="r")`. The context sent to a worker is the small rest (`Params`, limits, masks are recomputed or also mapped). This avoids pickling ~500 MB per frame.

### D3 Per-frame tasks, ordered results
One task per owned frame: read FITS, detect, write the trail crops, return the trails. Results are collected and sorted by frame index, so `state.json` and the trail list are identical to a sequential run. Crop file names already contain the frame, so workers do not collide.

### D4 Parallel median
`median_reference` splits the rows into strips; each strip is a task that reads its rows from all frames (memmap) and writes into the shared output `ref.npy`. Strip height is chosen so that frames × width × rows × 4 B × workers fits the RAM budget.

### D5 Worker count
Default `auto = max(1, min(cores − 1, floor(free_RAM / per_worker)))`, with per_worker ≈ 3 × frame size in float32 + 1 GB. Setting in the UI ("Kerne", 0 = auto, 1 = sequential). Logged at the start.

### D6 Siril/Python overlap (optional, off by default)
While the pool detects batch n, the main thread already lets Siril convert batch n+1 into its own folder. The disk peak doubles, so it is off by default and shown with that hint. State: a converted but not detected batch is not "done"; on resume it is converted again.

### D7 Cancel and errors
Cancel sets the existing event; pending tasks are cancelled, running workers finish their frame (seconds) and the pool is shut down. An exception in a worker fails that frame with a log line; the batch continues, as with a failed single frame today.

## Risks / Trade-offs

- [RAM exhaustion with many workers at 45 MP] → RAM-based auto limit; user can lower it.
- [Spawn overhead and imports on Windows] → pool created once per run, not per batch.
- [Siril's embedded Python may not allow subprocesses] → fall back to 1 worker with a log message if the pool fails to start.
- [numpy BLAS threads × workers oversubscribe] → workers set `OMP_NUM_THREADS=1` etc. before importing numpy.
