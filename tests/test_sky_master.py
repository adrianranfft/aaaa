"""Registered meteor master (ssss/sky_master.py) with synthetic WCS, without Siril."""
import json
import math
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aaaa_common.imgops import write_fits, read_fits  # noqa: E402
from aaaa_common.siril_adapter import DryRunner  # noqa: E402
from ssss import meteors as M  # noqa: E402
from ssss import sky_master as S  # noqa: E402

H, W = 1200, 1600
quiet = lambda *_: None  # noqa: E731


def _wcs(ra=100.0, dec=80.0, scale=0.0125, rot=20.0):
    from astropy.wcs import WCS
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    w.wcs.crval = [ra, dec]
    w.wcs.crpix = [W / 2 + 1, H / 2 + 1]
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    w.wcs.cd = np.array([[-scale * c, scale * s], [scale * s, scale * c]])
    w.wcs.set()
    return w


def _draw(ref_pts, wcs_f, wcs_ref, amp=1.0, width=1.2):
    """Trail given by reference pixels -> image in frame pixels (C=3), frame end points."""
    ra, dec = wcs_ref.all_pix2world(ref_pts[:, 0], ref_pts[:, 1], 0)
    fx, fy = wcs_f.all_world2pix(ra, dec, 0)
    img = np.zeros((3, H, W), np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    x0, x1 = int(fx.min()) - 8, int(fx.max()) + 9
    y0, y1 = int(fy.min()) - 8, int(fy.max()) + 9
    sub = np.zeros((y1 - y0, x1 - x0), np.float32)
    sy, sx = yy[y0:y1, x0:x1], xx[y0:y1, x0:x1]
    for x, y in zip(fx, fy):
        sub = np.maximum(sub, amp * np.exp(-0.5 * ((sx - x) ** 2 + (sy - y) ** 2) / width ** 2))
    img[:, y0:y1, x0:x1] = sub
    return img, (fx[0], fy[0], fx[-1], fy[-1])


def _line_pts(p0, p1, n=200):
    return np.stack([np.linspace(p0[0], p1[0], n), np.linspace(p0[1], p1[1], n)], axis=1)


def _fit_line(img, thr=0.3):
    ys, xs = np.nonzero(img > thr)
    w = img[ys, xs]
    mx, my = np.average(xs, weights=w), np.average(ys, weights=w)
    cov = np.cov(np.vstack([xs - mx, ys - my]), aweights=w)
    ev, evec = np.linalg.eigh(cov)
    return np.array([mx, my]), evec[:, 1]


def test_shifted_wcs_is_sidereal_rotation():
    w = _wcs()
    w2 = S.shifted_wcs(w, 3600)
    ra1, dec1 = w.all_pix2world([300], [500], 0)
    ra2, dec2 = w2.all_pix2world([300], [500], 0)
    assert abs((ra2[0] - ra1[0]) % 360 - 15.041) < 0.01 and abs(dec2[0] - dec1[0]) < 1e-9


def test_warp_rotated_sky_lands_on_expected_pixels():
    ref = _wcs()
    fr = S.shifted_wcs(ref, -7200)                      # 30° of sky rotation earlier
    p0, p1 = np.array([700.0, 600.0]), np.array([820.0, 680.0])
    img, (fx0, fy0, fx1, fy1) = _draw(_line_pts(p0, p1), fr, ref)
    t = M.Trail(0, "f0", "", fx0, fy0, fx1, fy1, math.hypot(fx1 - fx0, fy1 - fy0) + 1, 3.0, 1, 1)
    x0, y0, x1, y1 = M._crop_box(t, H, W)
    assert math.hypot(fx0 - p0[0], fy0 - p0[1]) > 100          # the trail really sits elsewhere in the frame
    data, tx0, ty0 = S.warp_crop(img[:, y0:y1, x0:x1], x0, y0, fr, ref, (H, W))
    canvas = np.zeros((H, W), np.float32)
    hh, ww = data.shape[1:]
    canvas[ty0:ty0 + hh, tx0:tx0 + ww] = data[0][:H - ty0, :W - tx0]
    c, d = _fit_line(canvas)
    # the warped trail lies on the expected line within 1 px, and covers both end points
    n = np.array([-d[1], d[0]])
    for p in (p0, p1, (p0 + p1) / 2):
        assert abs((p - c) @ n) < 1.0
        assert canvas[int(round(p[1])), int(round(p[0]))] > 0.3


def test_meteors_converge_on_radiant():
    ref = _wcs()
    R = np.array([760.0, 560.0])                            # radiant in reference pixels
    lines = []
    for k, (dt, ang) in enumerate(((0, 10), (-3600, 75), (-7200, 140), (-1800, 230))):
        fr = S.shifted_wcs(ref, dt)
        u = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
        # gnomonic projection: great circles through the radiant are straight lines through R
        img, (fx0, fy0, fx1, fy1) = _draw(_line_pts(R + 120 * u, R + 260 * u), fr, ref)
        t = M.Trail(k, "", "", fx0, fy0, fx1, fy1, math.hypot(fx1 - fx0, fy1 - fy0) + 1, 3.0, 1, 1)
        x0, y0, x1, y1 = M._crop_box(t, H, W)
        data, tx0, ty0 = S.warp_crop(img[:, y0:y1, x0:x1], x0, y0, fr, ref, (H, W))
        canvas = np.zeros((H, W), np.float32)
        hh, ww = data.shape[1:]
        canvas[ty0:ty0 + hh, tx0:tx0 + ww] = data[0][:H - ty0, :W - tx0]
        lines.append(_fit_line(canvas))
    # least-squares intersection of all extended trails
    A = np.zeros((2, 2))
    b = np.zeros(2)
    for c, d in lines:
        P = np.eye(2) - np.outer(d, d)
        A += P
        b += P @ c
    X = np.linalg.solve(A, b)
    assert np.hypot(*(X - R)) < 2.0, X


def _trail_with_crop(tmp_path, k, ref_pts, fr, ref, time):
    img, (fx0, fy0, fx1, fy1) = _draw(ref_pts, fr, ref, amp=0.5)
    t = M.Trail(k, f"DSC_{k}.NEF", time, fx0, fy0, fx1, fy1, math.hypot(fx1 - fx0, fy1 - fy0) + 1, 3.0, 1, 1,
                cls="meteor", selected=True, id=k + 1)
    t.extra["crop"] = M.save_trail_crop(t, img, np.zeros_like(img), str(tmp_path / "crops"), f"c{k}.fit")
    return t


def test_build_sky_master_and_skip(tmp_path):
    ref = _wcs()
    bg = np.full((3, H, W), 0.1, np.float32)
    trs = [_trail_with_crop(tmp_path, 0, _line_pts([600, 500], [700, 560]), S.shifted_wcs(ref, -3600), ref, ""),
           _trail_with_crop(tmp_path, 1, _line_pts([900, 700], [980, 600]), ref, ref, "")]
    out = str(tmp_path / "m.fit")
    _p, skipped = S.build_sky_master(trs, {0: S.shifted_wcs(ref, -3600), 1: None}.get, bg, ref, out, log=quiet)
    m = read_fits(out)[0]
    assert m.shape == (3, H, W) and [t.id for t in skipped] == [2]
    assert m[0, 530, 650] > 0.4                                  # trail 1 at its reference position
    assert abs(m[0, 650, 940] - 0.1) < 1e-6                      # skipped trail not drawn, background kept


def test_pick_reference_and_fill_by_time():
    ref = _wcs()
    info = {f: dict(wcs=S.wcs_to_text(S.shifted_wcs(ref, 600 * (f - 4))), stars=s,
                    time=f"2026-12-15T{20 + f // 6:02d}:{(f % 6) * 10:02d}:00", solved=True)
            for f, s in ((0, 900), (2, 500), (4, 600), (6, 300), (8, 950))}
    assert S.pick_reference(info) == 4                           # 0 and 8 are outside the middle half
    info[5] = dict(wcs=None, time="2026-12-15T20:50:00", stars=0, solved=False)
    w = S.fill_by_time(info)
    true = S.shifted_wcs(ref, 600)
    a = np.array(w[5].all_pix2world([100, 1500], [100, 1100], 0))
    b = np.array(true.all_pix2world([100, 1500], [100, 1100], 0))
    assert np.allclose(a, b, atol=1e-6) and info[5]["derived_from"] == 4


class SolveRunner(DryRunner):
    """Fake Siril: convert writes FITS with DATE-OBS, platesolve + save writes the solved WCS of the frame."""

    def __init__(self, truth, unsolvable=()):
        super().__init__(log=quiet)
        self.truth, self.unsolvable = truth, set(unsolvable)
        self.solves = 0
        self.loaded = None

    def run(self, args, what=None):
        a0 = args[0]
        if a0 == "convert":
            out = next(x.strip('"').split("=", 1)[1] for x in args if x.strip('"').startswith("-out="))
            os.makedirs(out, exist_ok=True)
            names = sorted(os.listdir(self.cwd))
            with open(os.path.join(out, f"{args[1]}conversion.txt"), "w", encoding="utf-8") as fh:
                for i, n in enumerate(names, start=1):
                    fh.write(f"'{os.path.join(self.cwd, n)}' -> 'conv\\{args[1]}{i:05d}.fit'\n")
                    k = int(re.search(r"DSC_(\d+)", n).group(1))
                    from astropy.io import fits
                    h = fits.Header()
                    h["DATE-OBS"] = f"2026-12-15T21:{k:02d}:00"
                    write_fits(os.path.join(out, f"{args[1]}{i:05d}.fit"), np.full((3, 60, 80), 0.1, np.float32), h)
            return
        if a0 == "load":
            self.loaded = args[1].strip('"')
            return
        if a0 == "platesolve":
            self.solves += 1
            return
        if a0 == "save":
            from astropy.io import fits
            data, h = read_fits(self.loaded)
            k = int(h["DATE-OBS"][14:16])
            if k not in self.unsolvable:
                h.update(self.truth(k).to_header())
            write_fits(args[1].strip('"') + ".fit", data, h)
            return
        super().run(args, what)


def test_solver_cache_skip_and_originals(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    files = []
    for k in range(6):
        f = raw / f"DSC_{k:04d}.NEF"
        f.write_bytes(b"raw%d" % k)
        files.append(str(f))
    before = {f: (os.path.getsize(f), os.path.getmtime(f)) for f in files}
    ref = _wcs()
    truth = lambda k: S.shifted_wcs(ref, 60 * k)  # noqa: E731
    r = SolveRunner(truth, unsolvable={3})
    sv = S.SkySolver(r, str(tmp_path / "sky"), quiet)
    info = sv.solve({1: files[1], 3: files[3]})
    assert r.solves == 2 and info[1]["solved"] and not info[3]["solved"]
    sv = S.SkySolver(r, str(tmp_path / "sky"), quiet)                # new session: cache from disk
    info = sv.solve({1: files[1], 3: files[3], 5: files[5]})
    assert r.solves == 3                                          # only frame 5 solved
    w = S.fill_by_time(info)
    got = np.array(w[3].all_pix2world([10], [20], 0)).ravel()
    exp = np.array(truth(3).all_pix2world([10], [20], 0)).ravel()
    assert np.allclose(got, exp, atol=1e-6)                       # unsolvable frame aligned by time
    img, rw = sv.reference_image(5, files[5])
    assert img is not None and os.path.isfile(tmp_path / "sky" / "sky_ref.fit")
    assert np.allclose(rw.wcs.crval, truth(5).wcs.crval)
    assert not (tmp_path / "sky" / "work").exists()
    assert {f: (os.path.getsize(f), os.path.getmtime(f)) for f in files} == before
    json.loads((tmp_path / "sky" / "wcs.json").read_text())


def test_radiant_distance_from_frame_wcs():
    # Geminids radiant RA 112, Dec 33: put the reference centre there; a radial trail points back to it
    from astropy.wcs import WCS
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    w.wcs.crval = [112.0, 33.0]
    w.wcs.crpix = [W / 2 + 1, H / 2 + 1]
    w.wcs.cd = np.array([[-0.0125, 0], [0, 0.0125]])
    w.wcs.set()
    t = M.Trail(7, "", "", W / 2 + 200, H / 2 + 100, W / 2 + 400, H / 2 + 200, 224, 3.0, 1, 1)
    other = M.Trail(8, "", "", 100, 100, 300, 100, 200, 3.0, 1, 1)
    M.finish([t, other], (H, W), M.Params(width_factor=3.0, shower="Geminiden"), {7: w})
    assert 0 <= t.radiant_dist < 0.5 and t.shower == "Geminiden"
    assert other.radiant_dist < 0                                 # frame without WCS: no assignment
