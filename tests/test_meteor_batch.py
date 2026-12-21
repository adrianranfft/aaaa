"""Batch pipeline of SSSS (ssss/raw_batch.py) without Siril: a fake runner writes synthetic 'registered' frames."""
import glob
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aaaa_common.imgops import write_fits, read_fits  # noqa: E402
from aaaa_common.siril_adapter import DryRunner, Cancelled  # noqa: E402
from ssss import meteors as M  # noqa: E402
from ssss import raw_batch as B  # noqa: E402

H, W = 160, 220


def _line(img, x0, y0, x1, y1, amp, width=1.2):
    yy, xx = np.mgrid[0:H, 0:W]
    dx, dy = x1 - x0, y1 - y0
    t = np.clip(((xx - x0) * dx + (yy - y0) * dy) / (dx * dx + dy * dy), 0, 1)
    d = np.hypot(xx - (x0 + t * dx), yy - (y0 + t * dy))
    img += (amp * np.exp(-0.5 * (d / width) ** 2))[None]


METEORS = {3: (30, 40, 120, 100), 17: (150, 20, 190, 130)}     # frame index -> trail


def _sky(rng):
    base = np.full((3, H, W), 0.1, np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    for x, y in zip(rng.uniform(8, W - 8, 30), rng.uniform(8, H - 8, 30)):
        base += (0.3 * np.exp(-0.5 * ((xx - x) ** 2 + (yy - y) ** 2) / 1.1 ** 2))[None]
    return base


class FakeRunner(DryRunner):
    """DryRunner that also writes conversion.txt and synthetic frames (frame index from the RAW name):
    on convert the converted frames, on register the registered ones (same content: the fake sky does not move)."""

    def __init__(self, raw_dir, cancel_after=None):
        super().__init__(log=lambda *_: None)
        self.raw_dir = raw_dir
        self.base = _sky(np.random.default_rng(0))
        self.registers = 0
        self.batches = 0            # batch conversions (not the reference candidates)
        self.cancel_after = cancel_after
        self.max_batch_dirs = 0

    cloudy = set()          # frame numbers without stars (for the reference choice)

    def _frame(self, name):
        k = int(re.search(r"DSC_(\d+)", name).group(1))
        rng = np.random.default_rng(100 + k)
        img = (np.full_like(self.base, 0.1) if k in self.cloudy else self.base.copy()) \
            + rng.normal(0, 0.003, self.base.shape).astype(np.float32)
        if k in METEORS:
            _line(img, *METEORS[k], 0.05)
        return img

    def run(self, args, what=None):
        if args[0] == "convert":
            src = self.cwd
            refpick = "refpick" in src
            if not refpick:
                if self.cancel_after is not None and self.batches >= self.cancel_after:
                    self.cancel.set()
                    raise Cancelled()
                self.batches += 1
            super().run(args, what)
            out = next(a.strip('"').split("=", 1)[1] for a in args if a.strip('"').startswith("-out="))
            names = sorted(os.listdir(src))
            with open(os.path.join(out, f"{args[1]}conversion.txt"), "w", encoding="utf-8") as fh:
                for i, n in enumerate(names, start=1):
                    fh.write(f"'{os.path.join(src, n)}' -> 'conv\\{args[1]}{i:05d}.fit'\n")
            if refpick:
                self.converted_candidates = getattr(self, "converted_candidates", 0) + len(names)
            for i, n in enumerate(names, start=1):
                write_fits(os.path.join(out, f"{args[1]}{i:05d}.fit"), self._frame(n))
            work = os.path.dirname(os.path.dirname(src))
            self.max_batch_dirs = max(self.max_batch_dirs, len(glob.glob(os.path.join(work, "batch_*"))))
            return
        if args[0] == "register":
            self.registers += 1
            conv = self.cwd
            for num, name in B.read_conversion(conv).items():
                write_fits(os.path.join(conv, f"r_{args[1]}{num:05d}.fit"), self._frame(name))
            return
        super().run(args, what)


def _raws(tmp_path, n):
    d = tmp_path / "raw"
    d.mkdir()
    for k in range(n):
        (d / f"DSC_{k:04d}.NEF").write_bytes(b"raw" + bytes([k % 256]))
    return str(d)


def test_plan_batches():
    p = B.plan_batches(427, 40, 4)
    assert len(p) == 11 and p[0]["own"] == (0, 40) and p[0]["load"] == (0, 44)
    assert p[-1]["own"] == (400, 427) and p[-1]["load"] == (396, 427)
    assert sum(b["own"][1] - b["own"][0] for b in p) == 427
    p = B.plan_batches(43, 40, 4)
    assert len(p) == 1 and p[0]["own"] == (0, 43)
    assert B.plan_batches(10, 40, 4) == [dict(index=0, own=(0, 10), load=(0, 10))]


def test_read_conversion(tmp_path):
    (tmp_path / "b_conversion.txt").write_text(
        "'C:\\x\\in\\0000_ref_DSC_1.NEF' -> 'conv\\b_00001.fit'\n'C:\\x\\in\\0001_DSC_2.NEF' -> 'conv\\b_00002.fit'\n",
        encoding="utf-8")
    assert B.read_conversion(str(tmp_path)) == {1: "0000_ref_DSC_1.NEF", 2: "0001_DSC_2.NEF"}


def _run(tmp_path, raw, runner, **kw):
    files = B.list_raw(raw)
    br = B.BatchRun(runner, raw, str(tmp_path / "out"), M.Params(width_factor=3.0, strip_rows=64), size=8, overlap=2,
                    files=files, log=lambda *_: None, **kw)
    return br


def test_batch_run_resume_and_originals(tmp_path):
    raw = _raws(tmp_path, 22)
    before = {f: (os.path.getsize(f), os.path.getmtime(f)) for f in B.list_raw(raw)}
    # cancel during the 2nd batch
    r1 = FakeRunner(raw, cancel_after=1)
    br = _run(tmp_path, raw, r1)
    try:
        br.run()
        raise AssertionError("expected Cancelled")
    except Cancelled:
        pass
    assert br.status()[:2] == ("resume", 1)
    # resume: batch 1 is not converted again
    r2 = FakeRunner(raw)
    br = _run(tmp_path, raw, r2)
    trails, shape, state = br.run()
    assert r2.batches == 2 and r2.registers == 0               # 22 frames / 8 -> 3 batches, 1 done; no registration
    assert shape == (H, W)
    met = sorted(t.frame for t in trails if t.cls == "meteor")
    assert met == [3, 17], [(t.frame, t.cls, t.width) for t in trails]
    assert len([t for t in trails if t.frame == 17]) == 1          # frame 17 is also overlap of batch 2
    assert r1.max_batch_dirs <= 1 and r2.max_batch_dirs <= 1   # only one batch folder at a time
    assert not glob.glob(os.path.join(br.work, "batch_*"))     # batch folders deleted
    assert all(t.file.startswith("DSC_") for t in trails)
    # originals untouched
    assert {f: (os.path.getsize(f), os.path.getmtime(f)) for f in B.list_raw(raw)} == before
    # master from crops without any frames
    out = str(tmp_path / "master.fit")
    M.build_master_from_crops(trails, out, log=lambda *_: None)
    m = read_fits(out)[0]
    assert m.shape == (3, H, W) and m[0, 70, 75] > 0.02


def test_batch_timings_stored(tmp_path):
    raw = _raws(tmp_path, 22)
    br = _run(tmp_path, raw, FakeRunner(raw))
    _trails, _shape, state = br.run()
    times = [b["times"] for b in state["batches"].values()]
    assert len(times) == 3
    for t in times:
        assert set(t) == {"convert", "median", "detect", "total", "frames", "workers"}
        assert all(t[k] is not None and t[k] >= 0 for k in ("convert", "median", "detect", "total"))
        assert t["frames"] >= 3 and t["workers"] >= 1
    with open(os.path.join(br.work, "state.json"), encoding="utf-8") as fh:   # survives a restart (stored)
        assert all("times" in b for b in json.load(fh)["batches"].values())


def test_overlap_frame_reported_once(tmp_path):
    raw = _raws(tmp_path, 24)
    # meteor in frame 17: owned by batch 3 (frames 16-23), loaded by batch 2 (frames 6-17) as overlap
    plan = B.plan_batches(24, 8, 2)
    assert plan[1]["load"] == (6, 18) and plan[2]["own"] == (16, 24)
    br = _run(tmp_path, raw, FakeRunner(raw))
    trails, _shape, _st = br.run()
    assert len([t for t in trails if t.frame == 17]) == 1


def test_state_mismatch(tmp_path):
    raw = _raws(tmp_path, 10)
    _run(tmp_path, raw, FakeRunner(raw)).run()
    files = B.list_raw(raw)
    br = B.BatchRun(FakeRunner(raw), raw, str(tmp_path / "out"), M.Params(width_factor=3.0, strip_rows=64, sigma=4.0), size=8,
                    overlap=2, files=files, log=lambda *_: None)
    assert br.status()[0] == "mismatch"
    try:
        br.run()
        raise AssertionError("expected StateMismatch")
    except B.StateMismatch:
        pass
    trails, _s, _st = br.run(restart=True)
    assert any(t.frame == 3 for t in trails)


def test_register_mode(tmp_path):
    raw = _raws(tmp_path, 20)
    r = FakeRunner(raw)
    br = _run(tmp_path, raw, r, register=True, ref_index=10)
    trails, _shape, _st = br.run()
    assert r.registers == r.batches == 2
    assert sorted(t.frame for t in trails if t.cls == "meteor") == [3, 17]


def test_reference_by_star_count_and_cache(tmp_path):
    raw = _raws(tmp_path, 20)
    r = FakeRunner(raw)
    r.cloudy = {10}                                        # the middle frame has no stars
    logs = []
    br = B.BatchRun(r, raw, str(tmp_path / "out"), M.Params(width_factor=3.0, strip_rows=64), size=8, overlap=2,
                    files=B.list_raw(raw), log=logs.append, register=True)
    br._inputs()
    assert br.ref_index != 10 and 5 <= br.ref_index <= 14, br.ref_index
    assert r.converted_candidates == 10
    assert any("Sterne:" in s for s in logs)
    assert not os.path.exists(os.path.join(br.work, "refpick"))
    # second run: taken from the cache, no conversion
    r2 = FakeRunner(raw)
    br2 = B.BatchRun(r2, raw, str(tmp_path / "out"), M.Params(width_factor=3.0, strip_rows=64), size=8, overlap=2,
                     files=B.list_raw(raw), log=lambda *_: None, register=True)
    br2._inputs()
    assert br2.ref_index == br.ref_index and getattr(r2, "converted_candidates", 0) == 0


def test_mixed_groups_stop(tmp_path):
    raw = _raws(tmp_path, 6)
    br = B.BatchRun(FakeRunner(raw), raw, str(tmp_path / "out"), files=B.list_raw(raw), log=lambda *_: None)
    br.groups = {("NIKON Z 7_2", 8288, 5520): 4, ("NIKON Z5_2", 6048, 4032): 2}
    try:
        br.run()
        raise AssertionError("expected RuntimeError")
    except RuntimeError as e:
        assert "NIKON Z 7_2" in str(e) and "NIKON Z5_2" in str(e)
    assert not os.path.exists(br.work)
