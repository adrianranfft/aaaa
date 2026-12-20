## Context

SSSS (raw batch mode) converts 40–48 RAWs per batch with Siril, computes a median reference strip by strip, measures FWHM on three frames and detects trails per frame. Since `ssss-parallel-detection` these phases run in a `ProcessPoolExecutor`. The pool size is fixed once per run: `worker_count` = cores − 1, limited by `free // (56 B × 45 MP)`. Free memory is measured once, before Siril and the run itself use memory. Run 2026-12 Geminids failed in batch 043 with `MemoryError` for a 32 MiB array. The main cause was copy-on-write memory mapping (fixed already by `mode="denywrite"`). The sizing problem stays.

Siril runs next to SSSS and needs its own memory (conversion, optionally prefetch of the next batch).

## Goals / Non-Goals

**Goals:**
- A user-visible upper limit on the memory SSSS plans to use.
- Concurrency that adapts to the memory free at the time of each phase.
- Lower fixed memory in the main process and lower peak per detection task.
- Visible numbers in the log so real runs show whether it helps.

**Non-Goals:**
- A hard OS-level limit (job objects, rlimits). The budget is a planning limit.
- Changing detection results or the run fingerprint.
- Reducing Siril's memory use.

## Decisions

**Fixed pool, bounded submission instead of resizing the pool.** The pool is started once with the upper worker count. Each phase computes `slots = clamp(floor(budget × free / per_task), 1, pool size)` and submits at most `slots` tasks at a time (`parallel.bounded(pool, fn, jobs, slots)` yields futures in job order and submits the next job only after the oldest finished). An idle worker costs only its imports (about 100–150 MB). Alternative: shut down and restart the pool per phase. Rejected, because spawning on Windows takes seconds per worker and re-imports scipy/astropy.

**The budget also caps an explicit core count.** The entered number remains the pool size. The slots are still limited by the budget. This keeps "Kerne = 12" from causing a MemoryError. Users who want to ignore memory can set the share to 90 %.

**Per-task estimates per phase, using the real image size** (read from the first frame's header):
- detection: `H × W × (C + 10) × 4 B` (frame, luminance, difference, filtered, top-hat, masks)
- FWHM: `H × W × (C + 4) × 4 B`
- median: `n_frames × rows × W × 12 B` (stack float32, NaN copy in nanmedian, bool mask). The number of rows is chosen from the per-slot budget, between 16 and `strip_rows`.
The start-up pool size uses the same budget with the detection estimate and the default 45 MP size, because the image size is not known before the first conversion.

**Main process context memory-mapped.** `dump_context` already writes the context arrays as `.npy` for the workers. After the dump, the main process replaces `ctx.ref`, `ref_lum`, `stars` and `ref_valid` with `np.load(mmap_mode="r")`. Fallback detections in the main process read through the mapping. `_finish_batch` sets the arrays to `None` and runs `gc.collect()` before `rmtree`, because Windows cannot delete files that are still mapped.

**In-place detection.** `diff[~valid] = 0` instead of `np.where(...).astype(...)`; `diff -= background`, `sm -= opening`, `sm -= base`; `_components` gets the filtered image plus the divisor and divides only the pixels of a component (`sm[idx] / s` is bitwise equal to `(sm / s)[idx]`). `valid_mask` checks channel by channel instead of building `C × H × W` bool arrays.

**Memory report.** `parallel.MemWatch` samples free memory at phase boundaries and after each finished task and keeps the minimum. Process peak: Windows `GetProcessMemoryInfo.PeakPagefileUsage` (peak committed private memory, which is what runs out before a `MemoryError`), elsewhere `ru_maxrss`. Workers report their peak with each task result. These peaks are for the lifetime of the process, so the log says "Spitze bisher", not per batch.

## Risks / Trade-offs

- [Estimates too low or too high] → They are only used for planning. The log line after each batch shows real numbers, so they can be adjusted.
- [Free memory jumps while a phase runs (Siril prefetch)] → The slot count is fixed per phase. The minimum free memory in the report shows this. The share of 55 % leaves room.
- [Memory-mapped context is slower for main-process fallbacks] → These are rare (worker errors only), and the files are in the OS cache.
- [Fewer slots → slower runs] → This is intended. The log says when and why.

## Migration Plan

Old project files have no `mem_budget`. The default of 55 % is used. No data format changes otherwise.
