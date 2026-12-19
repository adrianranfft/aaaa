"""Review support: classification (gap series, blinking aircraft), previews, synchronised meteor frames folder."""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ssss import meteors as M  # noqa: E402


def _t(frame, x0, y0, x1, y1, **kw):
    return M.Trail(frame, "", "", x0, y0, x1, y1, math.hypot(x1 - x0, y1 - y0) + 1, 3.0, 1.0, 1.0, **kw)


def _classify(trails, shape=(2000, 3000)):
    return M.finish(trails, shape, M.Params(width_factor=3.0))


# ----------------------------------------------------------------------------- classification

def test_satellite_series_across_gap():
    # satellite moving 120 px per frame along y = 1000 + 0.2·x, 100 px long; frame 11 has no trail
    def sat(frame):
        x = 1000 + 120 * (frame - 10)
        return _t(frame, x, 1000 + 0.2 * x, x + 98, 1000 + 0.2 * (x + 98))
    meteor = _t(11, 1500, 400, 1700, 600)
    trails = _classify([sat(10), sat(12), meteor])
    by = {(t.frame, round(t.x0)): t for t in trails}
    assert by[(10, 1000)].cls == "satellit" and by[(12, 1240)].cls == "satellit"
    assert by[(11, 1500)].cls == "meteor"
    assert len(trails) == 3                                    # nothing removed
    assert [t.selected for t in sorted(trails, key=lambda t: t.frame)] == [False, True, False]


def test_gap_pair_needs_motion_along_the_line():
    a = _t(10, 1000, 1000, 1100, 1000)
    same_place = _t(12, 1005, 1000, 1105, 1000)                # a static residual, not a moving satellite
    assert not M._gap_series(a, same_place)
    assert M._gap_series(a, _t(12, 1240, 1000, 1340, 1000))


def test_periodic_profile_is_aircraft():
    x = np.arange(300)
    dashed = 1.0 + 0.9 * (np.sin(2 * np.pi * x / 40) > 0)       # blinking light, period 40 px
    rng = np.random.default_rng(3)
    assert M.is_periodic(dashed + rng.normal(0, 0.05, 300))
    smooth = 1.0 + np.sin(np.pi * x / 300) * 2                    # meteor: rise and fall
    assert not M.is_periodic(smooth + rng.normal(0, 0.05, 300))
    assert not M.is_periodic(1.0 + rng.normal(0, 0.05, 300))


def test_periodic_trail_detected_in_frame():
    rng = np.random.default_rng(5)
    H, W = 300, 500
    ref = rng.normal(0.1, 0.002, (H, W)).astype(np.float32)
    frame = ref + rng.normal(0, 0.002, (H, W)).astype(np.float32)
    for x in range(60, 420):                                    # 360 px trail, 18 px on / 18 px off
        if (x // 18) % 2 == 0:
            frame[148:151, x] += 0.05
    t = _t(0, 60, 149, 419, 149)
    prof = M.trail_profile(frame - ref, t)
    assert M.is_periodic(prof)
    tr = _classify([M.Trail(**{**t.__dict__, "extra": {"periodic": True}})], (H, W))
    assert tr[0].cls == "flugzeug" and not tr[0].selected


# ----------------------------------------------------------------------------- previews

def test_save_preview_scale_and_orientation(tmp_path):
    from PIL import Image
    img = np.zeros((300, 4100), np.float32)
    img[:20, :20] = 1.0                                         # bright corner at FITS row 0 (bottom)
    p = str(tmp_path / "p" / "prev.png")
    f = M.save_preview(img, p, width=2000)
    assert f == 3
    a = np.asarray(Image.open(p))
    assert a.shape == (100, 1366)
    assert a[-1, 0] > 200 and a[0, 0] < 50                      # flipped like the cutouts


def test_detect_files_previews_only_for_hit_frames(tmp_path):
    from aaaa_common.imgops import write_fits
    rng = np.random.default_rng(2)
    H, W = 200, 320
    files = []
    for k in range(6):
        img = rng.normal(0.1, 0.002, (H, W)).astype(np.float32)
        if k == 3:
            for x in range(60, 260):
                img[100 + int(0.3 * (x - 60)) - 1:100 + int(0.3 * (x - 60)) + 2, x] += 0.05
        f = str(tmp_path / f"f{k}.fit")
        write_fits(f, img)
        files.append(f)
    pdir = str(tmp_path / "previews")
    trails, _ref = M.detect(files, p=M.Params(width_factor=3.0, fwhm=2.0), log=lambda *_: None,
                            preview_dir=pdir)
    hit = {t.frame for t in trails}
    assert 3 in hit
    names = sorted(os.listdir(pdir))
    assert names == [f"prev_f{f:05d}.png" for f in sorted(hit)]
    t = next(t for t in trails if t.frame == 3)
    assert os.path.isfile(t.extra["preview"]) and t.extra["preview_scale"] == 1


# ----------------------------------------------------------------------------- meteor frames folder

def _sources(tmp_path, n=4):
    src = tmp_path / "raw"
    src.mkdir()
    files = []
    for k in range(n):
        f = src / f"DSC_{k}.NEF"
        f.write_bytes(b"raw%d" % k)
        files.append(str(f))
    return files


def _names(d):
    return sorted(n for n in os.listdir(d) if not n.startswith("."))


def test_sync_removes_deselected_keeps_foreign_and_originals(tmp_path):
    files = _sources(tmp_path)
    before = {f: (os.path.getsize(f), os.path.getmtime(f), open(f, "rb").read()) for f in files}
    trails = [_t(1, 0, 0, 50, 0, selected=True), _t(2, 0, 0, 50, 0, selected=True),
              _t(3, 0, 0, 50, 0, selected=True)]
    dst = str(tmp_path / "meteors" / "meteor_frames")
    quiet = lambda *_: None  # noqa: E731
    added, removed = M.sync_frames(trails, lambda f: files[f], dst, quiet)
    assert _names(dst) == ["DSC_1.NEF", "DSC_2.NEF", "DSC_3.NEF"] and not removed
    (tmp_path / "meteors" / "meteor_frames" / "own.txt").write_text("mine")
    trails[0].selected = False
    added, removed = M.sync_frames(trails, lambda f: files[f], dst, quiet)
    assert [os.path.basename(p) for p in removed] == ["DSC_1.NEF"] and not added
    assert _names(dst) == ["DSC_2.NEF", "DSC_3.NEF", "own.txt"]
    for f in files:                                             # originals untouched
        assert (os.path.getsize(f), os.path.getmtime(f), open(f, "rb").read()) == before[f]
    trails[0].selected = True                                   # re-selecting brings it back
    added, _r = M.sync_frames(trails, lambda f: files[f], dst, quiet)
    assert [os.path.basename(p) for p in added] == ["DSC_1.NEF"]


def test_sync_keeps_files_it_did_not_create_or_that_changed(tmp_path):
    files = _sources(tmp_path)
    dst = tmp_path / "meteor_frames"
    dst.mkdir()
    (dst / "DSC_0.NEF").write_bytes(b"user copy")               # placed by the user, same name as a frame
    trails = [_t(0, 0, 0, 50, 0, selected=True), _t(1, 0, 0, 50, 0, selected=True)]
    quiet = lambda *_: None  # noqa: E731
    M.sync_frames(trails, lambda f: files[f], str(dst), quiet)
    man = json.loads((dst / M.MANIFEST).read_text())
    assert list(man) == ["DSC_1.NEF"]                           # the user's file is not adopted
    for t in trails:
        t.selected = False
    # the link was replaced by a different file since it was placed (other size) -> keep it
    os.remove(dst / "DSC_1.NEF")
    (dst / "DSC_1.NEF").write_bytes(b"edited by the user, longer")
    _a, removed = M.sync_frames(trails, lambda f: files[f], str(dst), quiet)
    assert not removed
    assert _names(str(dst)) == ["DSC_0.NEF", "DSC_1.NEF"]
    assert (dst / "DSC_0.NEF").read_bytes() == b"user copy"


def test_sync_never_deletes_outside_or_the_source(tmp_path):
    files = _sources(tmp_path)
    dst = tmp_path / "meteor_frames"
    dst.mkdir()
    st = os.stat(files[2])
    # forged manifest entries: a path outside the folder and the source file itself
    (dst / M.MANIFEST).write_text(json.dumps({
        "../raw/DSC_2.NEF": dict(source=files[2], size=st.st_size, mtime=int(st.st_mtime)),
    }))
    M.sync_frames([], lambda f: files[f], str(dst), lambda *_: None)
    assert all(os.path.isfile(f) for f in files)
