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
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")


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


def worker_count(requested=0, pixels=None, free=None, cores=None):
    """requested: 0 = auto (cores − 1, limited by free memory), 1 = sequential, n = n workers (not capped)."""
    if requested and requested > 0:
        return int(requested)
    cores = cores or os.cpu_count() or 1
    n = max(1, cores - 1)
    free = free_memory() if free is None else free
    if free:
        n = min(n, max(1, int(free // (BYTES_PER_PIXEL * (pixels or DEFAULT_PIXELS)))))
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
                     ("sky", sky)):
        if arr is None:
            paths[key] = None
            continue
        p = os.path.join(folder, f"{key}.npy")
        np.save(p, np.ascontiguousarray(arr))
        paths[key] = p
    return dict(paths=paths, p=ctx.p, lim=ctx.lim, stamp=os.path.getmtime(paths["ref"]))


def _load_context(desc):
    """Open the context memory-mapped. Not cached: on Windows an open mapping would keep the batch folder
    from being deleted after the batch; opening a memmap is cheap."""
    import numpy as np
    from ssss import meteors as M
    arr = {k: (np.load(p, mmap_mode="r") if p else None) for k, p in desc["paths"].items()}
    return M.Context(desc["p"], desc["lim"], arr["ref"], arr["ref_lum"], arr["stars"], arr["ref_valid"]), arr["sky"]


def detect_task(desc, path, frame, name, crop_dir, preview_dir):
    """Worker: detect one frame. -> (trails, log lines, stats)"""
    import gc
    from ssss import meteors as M
    ctx, sky = _load_context(desc)
    lines = []
    try:
        trails = M.detect_one(path, frame, name, ctx, sky, crop_dir, preview_dir, lines.append)
        return trails, lines, dict(ctx.stats)
    finally:
        del ctx, sky
        gc.collect()                      # release the mappings now (Windows file locks)


def median_task(files, y0, y1, min_cover):
    """Worker: median strip rows y0..y1 of all files. -> (C, y1 − y0, W)"""
    from ssss import meteors as M
    return M.median_strip(files, y0, y1, min_cover)


def fwhm_task(path):
    from aaaa_common.imgops import read_fits, luminance
    from ssss import meteors as M
    return M.measure_fwhm(luminance(read_fits(path)[0]))
