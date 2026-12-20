"""SSSS on several cores (ssss/parallel.py): same results as sequential, fallback, cancel, prefetch."""
import glob
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aaaa_common.imgops import write_fits  # noqa: E402
from aaaa_common.siril_adapter import Cancelled  # noqa: E402
from ssss import meteors as M  # noqa: E402
from ssss import parallel as P  # noqa: E402
from ssss import raw_batch as B  # noqa: E402
import test_meteor_batch as TB  # noqa: E402

quiet = lambda *_: None  # noqa: E731


def _series(tmp_path, n=8):
    rng = np.random.default_rng(4)
    H, W = 200, 300
    files = []
    for k in range(n):
        img = rng.normal(0.1, 0.002, (3, H, W)).astype(np.float32)
        if k in (2, 5):
            y0 = 40 + 20 * k
            for x in range(50, 250):
                y = y0 + int(0.25 * (x - 50))
                img[:, y - 1:y + 2, x] += 0.05
        f = str(tmp_path / f"f{k}.fit")
        write_fits(f, img)
        files.append(f)
    return files


def _key(trails):
    return [(t.frame, t.file, round(t.x0, 3), round(t.y0, 3), round(t.x1, 3), round(t.y1, 3), round(t.width, 4),
             t.cls, t.segments, os.path.basename(t.extra.get("preview", ""))) for t in trails]


def test_worker_count():
    assert P.worker_count(3) == 3
    assert P.worker_count(0, cores=8, free=10 ** 12) == 7
    assert P.worker_count(0, cores=8, free=1) == 1
    assert P.worker_count(0, pixels=1000, cores=1, free=10 ** 12) == 1


def test_parallel_detection_identical(tmp_path):
    files = _series(tmp_path)
    p = M.Params(width_factor=3.0, fwhm=2.0, strip_rows=32)
    t1, r1 = M.detect(files, p=p, log=quiet, workers=1, preview_dir=str(tmp_path / "p1"))
    t2, r2 = M.detect(files, p=p, log=quiet, workers=2, preview_dir=str(tmp_path / "p2"))
    assert np.array_equal(r1, r2)                                # median equal
    assert _key(t1) == _key(t2) and {t.frame for t in t1} >= {2, 5}
    assert sorted(os.listdir(tmp_path / "p1")) == sorted(os.listdir(tmp_path / "p2"))
    # false-positive measures (change ssss-false-positive-filters) on every trail, equal in both paths
    keys = ("contrast", "bg_level", "neg_ratio", "fill", "peaks")
    assert all(all(k in t.extra for k in keys) for t in t1 + t2)
    m = lambda ts: [tuple(round(float(t.extra[k] or 0), 4) for k in keys) for t in ts]  # noqa: E731
    assert m(t1) == m(t2)


def test_pool_start_failure_falls_back(monkeypatch):
    import concurrent.futures as cf

    def boom(*a, **k):
        raise OSError("no subprocesses here")
    monkeypatch.setattr(cf, "ProcessPoolExecutor", boom)
    msgs = []
    assert P.make_pool(4, msgs.append) is None
    assert msgs and "einem Kern" in msgs[0]


class FailPool:
    """Pool whose every task fails like a worker running out of memory."""
    _max_workers = 3

    def submit(self, *a, **k):
        from concurrent.futures import Future
        f = Future()
        f.set_exception(MemoryError("Unable to allocate"))
        return f


def test_worker_failure_recomputed_in_main_process(tmp_path):
    files = _series(tmp_path)
    p = M.Params(width_factor=3.0, fwhm=2.0, strip_rows=32)
    ref1 = M.median_reference(files, 32, quiet)
    msgs = []
    ref2 = M.median_reference(files, 32, msgs.append, pool=FailPool())
    assert np.array_equal(ref1, ref2) and any("nachgerechnet" in m for m in msgs)
    ctx = M.prepare(ref1, p, log=quiet)
    t1 = M.detect_files(files, ctx, log=quiet)
    msgs = []
    t2 = M.detect_files(files, ctx, log=msgs.append, pool=FailPool())
    assert _key(t1) == _key(t2) and any("wiederholt" in m for m in msgs)


def test_cancel_stops_workers(tmp_path):
    files = _series(tmp_path)
    p = M.Params(width_factor=3.0, fwhm=2.0, strip_rows=32)
    pool = P.make_pool(2, quiet)
    assert pool is not None
    ctx = M.prepare(M.median_reference(files, 32, quiet), p, log=quiet)
    trails = M.detect_files(files, ctx, log=quiet, pool=pool, cancel=lambda: True)
    assert trails == []
    P.shutdown(pool)
    assert not pool._processes                                   # no worker process left


def _batch(tmp_path, raw, runner, **kw):
    files = B.list_raw(raw)
    return B.BatchRun(runner, raw, str(tmp_path / "out"), M.Params(width_factor=3.0, strip_rows=64), size=8,
                      overlap=2, files=files, log=quiet, **kw)


def test_batch_parallel_prefetch_identical(tmp_path):
    raw = TB._raws(tmp_path, 22)
    seq, _s, _st = _batch(tmp_path / "a", raw, TB.FakeRunner(raw)).run()
    r = TB.FakeRunner(raw)
    par, _s, _st = _batch(tmp_path / "b", raw, r, workers=2, prefetch=True).run()
    assert _key(seq) == _key(par)
    assert sorted(t.frame for t in par if t.cls == "meteor") == [3, 17]
    assert r.max_batch_dirs <= 2


def test_cancel_during_prefetch_redoes_both(tmp_path):
    raw = TB._raws(tmp_path, 22)
    (tmp_path / "x").mkdir()
    r1 = TB.FakeRunner(raw, cancel_after=1)        # batch 1 converts, converting batch 2 ahead cancels
    br = _batch(tmp_path / "x", raw, r1, prefetch=True)
    try:
        br.run()
        raise AssertionError("expected Cancelled")
    except Cancelled:
        pass
    assert br.status()[:2] == ("resume", 0)        # batch 1 was being detected: not done either
    assert len(glob.glob(os.path.join(br.work, "batch_*"))) <= 1   # the batch converted ahead is removed
    r2 = TB.FakeRunner(raw)
    br2 = _batch(tmp_path / "x", raw, r2, prefetch=True)
    trails, _s, _st = br2.run()
    assert r2.batches == 3
    assert not glob.glob(os.path.join(br2.work, "batch_*"))
    assert sorted(t.frame for t in trails if t.cls == "meteor") == [3, 17]


# ----------------------------------------------------------------------------- memory budget (ssss-memory-budget)

class SizedPool:
    _max_workers = 8


def test_slots_follow_budget():
    gb = 1024 ** 3
    assert P.slots(SizedPool(), gb, 0.5, free=100 * gb) == (8, "")
    k, note = P.slots(SizedPool(), gb, 0.5, free=8 * gb)
    assert k == 4 and "4 von 8" in note
    k, note = P.slots(SizedPool(), gb, 0.5, free=gb)
    assert k == 1 and "wenig Arbeitsspeicher" in note
    assert P.slots(None, gb, 0.5, free=gb) == (1, "")


def test_worker_count_uses_budget():
    per = P.BYTES_PER_PIXEL * P.DEFAULT_PIXELS
    assert P.worker_count(0, cores=16, free=10 * per, budget=0.5) == 5
    assert P.worker_count(0, cores=16, free=10 * per, budget=0.9) == 9
    assert P.worker_count(6, free=1, budget=0.1) == 6               # an entered count is the pool size


def test_bounded_order_and_limit():
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor
    lock, running, peak = threading.Lock(), [0], [0]

    def job(i):
        with lock:
            running[0] += 1
            peak[0] = max(peak[0], running[0])
        time.sleep(0.02 * (5 - i % 5))
        with lock:
            running[0] -= 1
        return i

    with ThreadPoolExecutor(6) as ex:
        out = [fu.result() for fu in P.bounded(ex, job, [(i,) for i in range(12)], 2)]
    assert out == list(range(12)) and peak[0] <= 2


def test_bounded_close_cancels_pending():
    from concurrent.futures import ThreadPoolExecutor
    done = []
    with ThreadPoolExecutor(1) as ex:
        gen = P.bounded(ex, done.append, [(i,) for i in range(20)], 3)
        next(gen)
        gen.close()
    assert len(done) < 20


def test_median_tiny_budget_equal(tmp_path, monkeypatch):
    files = _series(tmp_path)
    ref1 = M.median_reference(files, 64, quiet)
    pool = P.make_pool(2, quiet)
    assert pool is not None
    monkeypatch.setattr(P, "free_memory", lambda: 1)        # budget fits not even one strip
    msgs = []
    try:
        ref2 = M.median_reference(files, 64, msgs.append, pool=pool, budget=0.5)
    finally:
        P.shutdown(pool)
    assert np.array_equal(ref1, ref2) and any("wenig Arbeitsspeicher" in m for m in msgs)


def test_detect_reports_memory_and_keeps_context(tmp_path):
    files = _series(tmp_path)
    p = M.Params(width_factor=3.0, fwhm=2.0, strip_rows=32)
    msgs = []
    trails, _ref = M.detect(files, p=p, log=msgs.append, workers=2, mem_budget=0.5)
    assert any(m.startswith("Speicher:") for m in msgs) and {t.frame for t in trails} >= {2, 5}
    ctx = M.prepare(M.median_reference(files, 32, quiet), p, log=quiet)
    pool = P.make_pool(2, quiet)
    try:
        M.detect_files(files, ctx, log=quiet, pool=pool)             # own temporary context folder
    finally:
        P.shutdown(pool)
    assert type(ctx.ref) is np.ndarray and type(ctx.ref_lum) is np.ndarray   # back in memory, not mapped


def test_batch_parallel_deletes_folders_and_logs_memory(tmp_path):
    raw = TB._raws(tmp_path, 22)
    msgs = []
    br = B.BatchRun(TB.FakeRunner(raw), raw, str(tmp_path / "out"), M.Params(width_factor=3.0, strip_rows=64),
                    size=8, overlap=2, files=B.list_raw(raw), log=msgs.append, workers=2, mem_budget=0.3)
    trails, _s, _st = br.run()
    assert sorted(t.frame for t in trails if t.cls == "meteor") == [3, 17]
    assert not glob.glob(os.path.join(br.work, "batch_*"))           # memory maps released before rmtree
    assert sum("Speicher:" in m for m in msgs) == 3


def test_frames_mapped_read_only(tmp_path):
    files = _series(tmp_path, n=1)
    hd, data, _bs, _bz = M._open_unscaled(files[0])
    try:
        assert hd._file.mode == "denywrite" and not data.flags.writeable
    finally:
        hd.close()
