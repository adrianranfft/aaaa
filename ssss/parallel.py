"""
Worker processes for SSSS: per-frame detection, strip-wise median and FWHM measurement on several cores.

The workers import only numpy/scipy/astropy and ssss.meteors (never sirilpy or tkinter). Large arrays of
the batch context (reference, its luminance, star mask, validity) are handed over as .npy files that the
workers open memory-mapped, so a frame task only pickles small values.
"""

from __future__ import annotations

import os
import sys

# per-worker memory at 45 MP: frame (3 ch) + luminance + difference, filters, masks ≈ 14 × H × W × 4 B
BYTES_PER_PIXEL = 14 * 4
DEFAULT_PIXELS = 8256 * 5504
DEFAULT_SHAPE = (3, 5504, 8256)
DEFAULT_BUDGET = 0.55               # share of the free memory SSSS plans to use for parallel work
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")
GB = 1024 ** 3


def task_bytes(phase, shape=DEFAULT_SHAPE, n_frames=0, rows=0):
    """Estimated peak memory of one task. shape: (C, H, W) or (H, W) of a frame.
    detect: frame + luminance, difference, filtered, top-hat, masks · fwhm: frame + luminance and patches ·
    median: stack of n_frames × rows × W float32 plus NaN copy and bool mask (one channel at a time)."""
    C, H, W = (tuple(shape) if len(shape) == 3 else (1,) + tuple(shape))
    if phase == "detect":
        return H * W * (C + 10) * 4
    if phase == "fwhm":
        return H * W * (C + 4) * 4
    if phase == "median":
        return max(1, n_frames) * max(1, rows) * W * 12
    raise ValueError(phase)


def budget_bytes(budget=DEFAULT_BUDGET, free=None):
    """Bytes SSSS may plan to use now, or None if the free memory is unknown."""
    free = free_memory() if free is None else free
    return None if free is None else int(free * budget)


def slots(pool, per_task, budget=DEFAULT_BUDGET, free=None):
    """Tasks of one phase that may run at once: 1 .. pool size, limited by budget × free memory.
    -> (k, note) – note is a log text when the budget lowers k, else ''."""
    n = max(1, getattr(pool, "_max_workers", 1)) if pool is not None else 1
    avail = budget_bytes(budget, free)
    if avail is None or n <= 1:
        return n, ""
    fit = int(avail // max(1, per_task))
    if fit >= n:
        return n, ""
    if fit < 1:
        return 1, (f"wenig Arbeitsspeicher ({avail / GB:.1f} GB im Budget, "
                   f"eine Aufgabe braucht etwa {per_task / GB:.1f} GB) – eine Aufgabe nach der anderen")
    return fit, f"Speicherbudget {avail / GB:.1f} GB: {fit} von {n} Workern gleichzeitig"


def bounded(pool, fn, jobs, k):
    """Submit fn(*args) for each args in jobs with at most k tasks in flight; yield the futures in job order.
    The next job is submitted once the oldest has finished. Closing the generator cancels pending jobs."""
    from collections import deque
    from concurrent.futures import wait
    it = iter(jobs)
    q = deque()
    try:
        for args in it:
            q.append(pool.submit(fn, *args))
            if len(q) >= max(1, k):
                break
        while q:
            fu = q[0]
            wait([fu])
            q.popleft()
            for args in it:
                q.append(pool.submit(fn, *args))
                break
            yield fu
    finally:
        for o in q:
            o.cancel()


def process_peak():
    """Peak committed memory of this process in bytes (Windows: PeakPagefileUsage; else max RSS), or None."""
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            class PMC(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
            c = PMC()
            c.cb = ctypes.sizeof(PMC)
            k32 = ctypes.windll.kernel32
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            fn = ctypes.windll.psapi.GetProcessMemoryInfo
            fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
            if fn(k32.GetCurrentProcess(), ctypes.byref(c), c.cb):
                return int(c.PeakPagefileUsage)
            return None
        import resource
        r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(r if sys.platform == "darwin" else r * 1024)
    except Exception:  # noqa: BLE001 – unknown is fine
        return None


class MemWatch:
    """Lowest free memory seen and the highest worker peak; one report line per batch."""

    def __init__(self):
        self.min_free = None
        self.worker_peak = None

    def sample(self):
        f = free_memory()
        if f is not None and (self.min_free is None or f < self.min_free):
            self.min_free = f

    def worker(self, peak):
        if peak and (self.worker_peak is None or peak > self.worker_peak):
            self.worker_peak = peak

    def report(self):
        """'Speicher: …' line; resets the batch minimum (process peaks are for the process lifetime)."""
        self.sample()
        parts = []
        if self.min_free is not None:
            parts.append(f"frei min. {self.min_free / GB:.1f} GB")
        main = process_peak()
        if main:
            parts.append(f"Spitze bisher Hauptprozess {main / GB:.1f} GB")
        if self.worker_peak:
            parts.append(f"Worker {self.worker_peak / GB:.1f} GB")
        self.min_free = None
        return "Speicher: " + (", ".join(parts) if parts else "nicht messbar")


def free_memory():
    """Available physical memory in bytes, or None if unknown."""
    try:
        if sys.platform == "win32":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return int(m.ullAvailPhys)
            return None
        return int(os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
    except (OSError, ValueError, AttributeError):
        return None


def worker_count(requested=0, pixels=None, free=None, cores=None, budget=DEFAULT_BUDGET):
    """Worker processes to start (the upper limit; each phase runs only as many tasks as fit, see slots).
    requested: 0 = auto (cores − 1, limited by budget × free memory), 1 = sequential, n = n workers."""
    if requested and requested > 0:
        return int(requested)
    cores = cores or os.cpu_count() or 1
    n = max(1, cores - 1)
    avail = budget_bytes(budget, free)
    if avail is not None:
        n = min(n, max(1, int(avail // (BYTES_PER_PIXEL * (pixels or DEFAULT_PIXELS)))))
    return n


def _ping():
    return os.getpid()


def make_pool(n, log=print):
    """ProcessPoolExecutor with n spawned workers, or None for sequential work (n <= 1 or start failed)."""
    if n <= 1:
        return None
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    old = {k: os.environ.get(k) for k in THREAD_VARS}
    pool = None
    try:
        for k in THREAD_VARS:                    # one BLAS thread per worker (inherited by the children)
            os.environ[k] = "1"
        ctx = mp.get_context("spawn")
        exe = sys.executable or ""
        if exe and not os.path.basename(exe).lower().startswith("python"):
            # embedded interpreter (e.g. inside another program): use the python next to it if there is one
            cand = os.path.join(os.path.dirname(exe), "python.exe" if sys.platform == "win32" else "python3")
            if os.path.isfile(cand):
                ctx.set_executable(cand)
        pool = ProcessPoolExecutor(max_workers=n, mp_context=ctx)
        pool.submit(_ping).result(timeout=120)
        return pool
    except Exception as e:  # noqa: BLE001 – any start problem: continue sequentially
        log(f"Mehrere Kerne nicht nutzbar ({type(e).__name__}: {e}) – arbeite mit einem Kern")
        if pool is not None:
            try:
                pool.shutdown(wait=False, cancel_futures=True)
            except Exception:  # noqa: BLE001
                pass
        return None
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def shutdown(pool):
    if pool is not None:
        pool.shutdown(wait=True, cancel_futures=True)


# ----------------------------------------------------------------------------- context hand-over

def dump_context(ctx, sky, folder):
    """Write the large arrays of a meteors.Context (and the sky mask) as .npy into folder. -> descriptor"""
    import numpy as np
    os.makedirs(folder, exist_ok=True)
    paths = {}
    for key, arr in (("ref", ctx.ref), ("ref_lum", ctx.ref_lum), ("stars", ctx.stars), ("ref_valid", ctx.ref_valid),
                     ("star_halo", getattr(ctx, "star_halo", None)), ("sky", sky)):
        if arr is None:
            paths[key] = None
            continue
        p = os.path.join(folder, f"{key}.npy")
        np.save(p, np.ascontiguousarray(arr))
        paths[key] = p
    return dict(paths=paths, p=ctx.p, lim=ctx.lim, stamp=os.path.getmtime(paths["ref"]),
                has_stars=getattr(ctx, "has_stars", True))


def _load_context(desc):
    """Open the context memory-mapped. Not cached: on Windows an open mapping would keep the batch folder
    from being deleted after the batch; opening a memmap is cheap."""
    import numpy as np
    from ssss import meteors as M
    arr = {k: (np.load(p, mmap_mode="r") if p else None) for k, p in desc["paths"].items()}
    return (M.Context(desc["p"], desc["lim"], arr["ref"], arr["ref_lum"], arr["stars"], arr["ref_valid"],
                      has_stars=desc.get("has_stars", True), star_halo=arr.get("star_halo")), arr["sky"])


def detect_task(desc, path, frame, name, crop_dir, preview_dir, pattern=False):
    """Worker: detect one frame. -> (trails, log lines, stats, peak memory of this worker, star pattern or None)"""
    import gc
    from ssss import meteors as M
    ctx, sky = _load_context(desc)
    lines = []
    pats = {} if pattern else None
    try:
        trails = M.detect_one(path, frame, name, ctx, sky, crop_dir, preview_dir, lines.append, pats)
        return trails, lines, dict(ctx.stats), process_peak(), (pats or {}).get(frame)
    finally:
        del ctx, sky
        gc.collect()                      # release the mappings now (Windows file locks)


def median_task(files, y0, y1, min_cover):
    """Worker: median strip rows y0..y1 of all files. -> ((C, y1 − y0, W), peak memory of this worker)"""
    from ssss import meteors as M
    return M.median_strip(files, y0, y1, min_cover), process_peak()


def fwhm(path):
    from aaaa_common.imgops import read_fits, luminance
    from ssss import meteors as M
    return M.measure_fwhm(luminance(read_fits(path)[0]))


def fwhm_task(path):
    """Worker: FWHM of one frame. -> (fwhm, peak memory of this worker)"""
    return fwhm(path), process_peak()
