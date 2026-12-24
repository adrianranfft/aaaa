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


def test_scale_registered_signals_only(tmp_path):
    ref = _wcs()
    bg = np.full((3, H, W), .1, np.float32)
    trail = _trail_with_crop(tmp_path, 0, _line_pts([600, 500], [700, 560]), ref, ref, "")
    out = str(tmp_path / "master.fit")

    def render(scales):
        S.build_sky_master([trail], lambda f: ref, bg, ref, out, content="both", scales=scales, log=quiet)
        return read_fits(out)[0] - bg, read_fits(S.meteor_layer_path(out))[0]

    base = render(None)
    for before, after in zip(base, render({0: 2})):
        assert before.max() > 0
        np.testing.assert_allclose(after, 2 * before, atol=1e-6)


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


def _crop_wcs(w, x0, y0, b, side=None):
    """
    WCS of a crop of the b×b-binned image as Siril returns it: a linear TAN fitted to the true mapping over
    the crop, tangent point at the crop centre (exact for a TAN truth around the frame centre).
    """
    from astropy.coordinates import SkyCoord
    from astropy.wcs.utils import fit_wcs_from_points
    side = side or 10
    g = np.linspace(0, side - 1, 9)
    gx, gy = np.meshgrid(g, g)
    gx, gy = gx.ravel(), gy.ravel()
    fx, fy = S.crop_to_frame(gx, gy, x0, y0, b)
    ra, dec = w.all_pix2world(fx, fy, 0)
    cx, cy = S.crop_to_frame((side - 1) / 2.0, (side - 1) / 2.0, x0, y0, b)
    pra, pdec = w.all_pix2world([float(cx)], [float(cy)], 0)
    return fit_wcs_from_points((gx, gy), SkyCoord(ra, dec, unit="deg"),
                               proj_point=SkyCoord(pra[0], pdec[0], unit="deg"), projection="TAN")


def _frame_truth(c3=None, shape=(H, W), ra=100.0, dec=60.0, scale=0.05, rot=20.0):
    """True frame WCS: TAN (c3 None) or ZPN R = ψ + c3·ψ³ around the frame centre."""
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    cd = np.array([[-scale * c, scale * s], [scale * s, scale * c]])
    return S.frame_wcs((ra, dec), cd, shape, c3)


def _px_err(w, truth, shape, frac=1.0):
    """Largest pixel distance between two WCS over a grid of the frame (or its central share) through the sky."""
    h, wd = shape
    mx, my = (wd - 1) * (1 - frac) / 2, (h - 1) * (1 - frac) / 2
    xs, ys = np.meshgrid(np.linspace(mx, wd - 1 - mx, 9), np.linspace(my, h - 1 - my, 7))
    ra, dec = w.all_pix2world(xs.ravel(), ys.ravel(), 0)
    u, v = truth.all_world2pix(ra, dec, 0)
    return float(np.max(np.hypot(u - xs.ravel(), v - ys.ravel())))


class SolveRunner(DryRunner):
    """
    Fake Siril: convert writes FITS with DATE-OBS (and extra header values), platesolve + save writes the
    solved crop WCS. A scale hint more than 18 % off the true crop scale fails, as in Siril.
    """

    def __init__(self, truth, unsolvable=(), fail_tests=0, header=None):
        super().__init__(log=quiet)
        self.truth, self.unsolvable, self.fail_tests = truth, set(unsolvable), fail_tests
        self.header = header or {}
        self.solves = 0             # centre crops
        self.tests = 0              # test crops
        self.hints = []             # binned scale hint (″/px) of every centre solve, 0 = blind
        self.loaded = None
        self.hint = 0.0
        self.shape = (60, 80)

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
                    for key, v in self.header.items():
                        h[key] = v
                    write_fits(os.path.join(out, f"{args[1]}{i:05d}.fit"),
                               np.full((3,) + self.shape, 0.1, np.float32), h)
            return
        if a0 == "load":
            self.loaded = args[1].strip('"')
            return
        if a0 == "platesolve":
            opts = dict(x.lstrip("-").split("=", 1) for x in args if "=" in x)
            self.hint = 206.265 * float(opts["pixelsize"]) / float(opts["focal"]) if "focal" in opts else 0.0
            if "_test" in os.path.basename(self.loaded):
                self.tests += 1
            else:
                self.solves += 1
                self.hints.append(self.hint)
            return
        if a0 == "save":
            data, h = read_fits(self.loaded)
            k = int(h["DATE-OBS"][14:16])
            test_fail = "_test" in os.path.basename(self.loaded) and self.fail_tests > 0
            if test_fail:
                self.fail_tests -= 1
            if k not in self.unsolvable and not test_fail:
                w = _crop_wcs(self.truth(k), h["AAAAX0"], h["AAAAY0"], h["AAAABIN"], data.shape[-1])
                true_scale = S.scale_of(w.pixel_scale_matrix)
                if not self.hint or abs(self.hint / true_scale - 1) <= 0.18:
                    h.update(w.to_header())
            write_fits(args[1].strip('"') + ".fit", data, h)
            return
        super().run(args, what)


def _raw_files(tmp_path, n, name="raw"):
    raw = tmp_path / name
    raw.mkdir()
    files = []
    for k in range(n):
        f = raw / f"DSC_{k:04d}.NEF"
        f.write_bytes(b"raw%d" % k)
        files.append(str(f))
    return raw, files


def test_solver_survives_undeletable_work_folder(tmp_path, monkeypatch):
    """Windows keeps work/in while Siril stands in it: rmtree removes the files but not the folders.
    Two solves in one session must not fail with WinError 183 (FileExistsError)."""
    import shutil
    from aaaa_common import lens_sidecar as LS
    real_rmtree = shutil.rmtree

    def windows_rmtree(path, ignore_errors=False, **kw):           # files go, folders stay
        for root, _dirs, names in os.walk(path):
            for n in names:
                os.remove(os.path.join(root, n))
        if not ignore_errors and os.path.isdir(path):
            raise PermissionError(path)
    raw, files = _raw_files(tmp_path, 3)
    ref = _frame_truth(None, (60, 80), ra=100.0, dec=80.0, scale=0.0125)
    r = SolveRunner(lambda k: S.shifted_wcs(ref, 60 * k), fail_tests=99)
    LS.set_user(str(raw), projection="rectilinear")
    monkeypatch.setattr(shutil, "rmtree", windows_rmtree)
    sv = S.SkySolver(r, str(tmp_path / "sky"), quiet)
    assert sv.solve({1: files[1]})[1]["solved"]
    assert (tmp_path / "sky" / "work" / "in").is_dir()              # left behind, as on Windows
    assert sv.solve({2: files[2]})[2]["solved"] and r.solves == 2
    monkeypatch.setattr(shutil, "rmtree", real_rmtree)


def test_fresh_dir_clears_leftovers(tmp_path):
    from ssss.meteors import fresh_dir
    d = tmp_path / "w"
    (d / "in").mkdir(parents=True)
    (d / "in" / "a.fit").write_bytes(b"x")
    (d / "b.txt").write_text("y")
    assert fresh_dir(str(d)) == str(d)
    assert d.is_dir() and list(d.iterdir()) == []
    assert fresh_dir(str(tmp_path / "new")) and (tmp_path / "new").is_dir()


def test_solver_cache_skip_and_originals(tmp_path):
    from aaaa_common import lens_sidecar as LS
    raw, files = _raw_files(tmp_path, 6)
    before = {f: (os.path.getsize(f), os.path.getmtime(f)) for f in files}
    ref = _frame_truth(None, (60, 80), ra=100.0, dec=80.0, scale=0.0125)   # tangent point = centre
    truth = lambda k: S.shifted_wcs(ref, 60 * k)  # noqa: E731
    r = SolveRunner(truth, unsolvable={3}, fail_tests=99)          # no c3 measurement: user projection
    LS.set_user(str(raw), projection="rectilinear")
    sv = S.SkySolver(r, str(tmp_path / "sky"), quiet)
    info = sv.solve({1: files[1], 3: files[3]})
    assert r.solves == 2 and info[1]["solved"] and not info[3]["solved"]
    assert info[1]["geometry"] == "user:rectilinear" and "RA---TAN" in info[1]["wcs"]
    sv = S.SkySolver(r, str(tmp_path / "sky"), quiet)                # new session: cache from disk
    info = sv.solve({1: files[1], 3: files[3], 5: files[5]})
    assert r.solves == 3                                          # only frame 5 solved
    w = S.fill_by_time(info)
    got = np.array(w[3].all_pix2world([10], [20], 0)).ravel()
    exp = np.array(truth(3).all_pix2world([10], [20], 0)).ravel()
    assert np.allclose(got, exp, atol=1e-6)                       # unsolvable frame aligned by time
    img, rw = sv.reference_image(5, files[5])
    assert img is not None and os.path.isfile(tmp_path / "sky" / "sky_ref.fit")
    assert _px_err(rw, truth(5), (60, 80)) < 1e-4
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


def test_crop_solution_maps_back_to_frame():
    shape = (1200, 1600)
    truth = _frame_truth(None, shape)
    lum_b = np.zeros((shape[0] // 2, shape[1] // 2))
    x0, y0, side = S.crop_box(lum_b.shape)
    assert side == 200 and (x0, y0) == (300, 200)
    crval, cd = S.centre_solution(_crop_wcs(truth, x0, y0, S.BIN, side), x0, y0, shape)
    w = S.frame_wcs(crval, cd, shape)
    xs, ys = [799.5, 959.5], [599.5, 719.5]                     # centre and 10 % off-centre
    got = np.array(w.all_pix2world(xs, ys, 0))
    exp = np.array(truth.all_pix2world(xs, ys, 0))
    assert np.allclose(got, exp, atol=1e-6)
    assert abs(S.scale_of(cd) - 180.0) < 1e-6


def test_measure_c3_from_test_crop():
    shape = (5520, 8288)                                         # Z7II full frame
    lum_b = np.zeros((shape[0] // 2, shape[1] // 2))
    box = S.crop_box(lum_b.shape)
    tbox = S.crop_box(lum_b.shape, offset=S.OFFSET_FRAC)
    for true_c3 in (0.0, -0.04, 0.13, 0.3):
        truth = _frame_truth(true_c3, shape, scale=63.0 / 3600)
        wc = _crop_wcs(truth, box[0], box[1], S.BIN, box[2])
        c3 = S.measure_c3(wc, box, shape, _crop_wcs(truth, tbox[0], tbox[1], S.BIN, tbox[2]), tbox)
        assert abs(c3 - true_c3) < 0.03, (true_c3, c3)
        assert S.c3_label(c3) == ("rectilinear" if true_c3 >= 0.1 else "fisheye")
        w = S.local_frame_wcs(wc, box, shape, c3)
        assert _px_err(w, truth, shape, 0.6) < 15, (true_c3, _px_err(w, truth, shape, 0.6))   # 60 % of the frame


def test_solver_measures_c3_and_records_lens_file(tmp_path):
    from aaaa_common import lens_sidecar as LS
    raw, files = _raw_files(tmp_path, 3)
    shape = (60, 80)
    truth = lambda k: S.shifted_wcs(_frame_truth(0.0, shape, scale=1.2), 60 * k)  # noqa: E731
    r = SolveRunner(truth)
    sv = S.SkySolver(r, str(tmp_path / "sky"), quiet)
    info = sv.solve({0: files[0], 2: files[2]})
    assert r.solves == 2 and r.tests == 1                         # one test crop per folder
    assert "RA---ZPN" in info[0]["wcs"] and info[0]["geometry"].startswith("zpn:")
    e = LS.effective(str(raw))
    assert abs(e["c3"]) < 0.03 and e["projection"] == "fisheye" and e["projection_source"] == "measured"
    assert abs(e["scale"] / (1.2 * 3600) - 1) < 0.03
    assert _px_err(S.wcs_from_header_text(info[2]["wcs"]), truth(2), shape) < 0.5


def test_user_projection_is_fallback(tmp_path):
    from aaaa_common import lens_sidecar as LS
    raw, files = _raw_files(tmp_path, 1)
    LS.set_user(str(raw), projection="fisheye")
    truth = lambda k: _frame_truth(0.0, (60, 80), scale=1.2)  # noqa: E731
    r = SolveRunner(truth, fail_tests=99)
    info = S.SkySolver(r, str(tmp_path / "sky"), quiet).solve({0: files[0]})
    assert r.tests == 1 and info[0]["geometry"] == "user:fisheye"
    w = S.wcs_from_header_text(info[0]["wcs"])
    assert "ZPN" in w.wcs.ctype[0] and abs(dict(((i, m), v) for i, m, v in w.wcs.get_pv()).get((2, 3), 0.0)) < 1e-12


def test_old_failures_are_retried(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    f = raw / "DSC_0001.NEF"
    f.write_bytes(b"x")
    sv = S.SkySolver(DryRunner(log=quiet), str(tmp_path / "sky"), quiet)
    key = os.path.abspath(str(f))
    sv.cache[key] = dict(stamp=S._stamp(str(f)), wcs=None, solved=False)
    assert sv._cached(str(f)) is None
    sv.cache[key] = dict(stamp=S._stamp(str(f)), wcs="x", solved=True)          # old full-frame solve
    assert sv._cached(str(f)) is None
    sv.cache[key] = dict(stamp=S._stamp(str(f)), wcs=None, solved=False, method=2)
    assert sv._cached(str(f)) is None
    sv.cache[key] = dict(stamp=S._stamp(str(f)), wcs=None, solved=False, method=S.METHOD)
    assert sv._cached(str(f)) is not None                                        # failed with this method


def test_no_time_fill_across_camera_jump():
    ref = _wcs(dec=20.0)
    moved = _wcs(dec=32.0)
    info = {0: dict(wcs=S.wcs_to_text(ref), time="2026-12-14T01:00:00", solved=True),
            1: dict(wcs=None, time="2026-12-14T01:10:00", solved=False),
            2: dict(wcs=S.wcs_to_text(S.shifted_wcs(moved, 1200)), time="2026-12-14T01:20:00", solved=True),
            3: dict(wcs=None, time="2026-12-14T01:30:00", solved=False)}
    w = S.fill_by_time(info)
    assert w[1] is None and info[1]["jump"] == (0, 2)
    assert w[3] is not None and info[3]["derived_from"] == 2   # after the jump, nearest frame on the same side
    info[2]["wcs"] = S.wcs_to_text(S.shifted_wcs(ref, 1200))   # same pointing: filled as before
    assert S.fill_by_time(info)[1] is not None


def test_c3_found_later_rebuilds_earlier_frames(tmp_path):
    raw, files = _raw_files(tmp_path, 3)
    shape = (60, 80)
    truth = lambda k: S.shifted_wcs(_frame_truth(0.0, shape, scale=1.2), 60 * k)  # noqa: E731
    r = SolveRunner(truth, fail_tests=1)                         # first test crop fails
    info = S.SkySolver(r, str(tmp_path / "sky"), quiet).solve({0: files[0], 2: files[2]})
    assert r.solves == 2 and r.tests == 2
    assert info[0]["geometry"].startswith("zpn:") and "RA---ZPN" in info[0]["wcs"]
    assert _px_err(S.wcs_from_header_text(info[0]["wcs"]), truth(0), shape) < 0.5


def test_hint_from_exif_first(tmp_path):
    raw, files = _raw_files(tmp_path, 2)
    truth = lambda k: _frame_truth(None, (60, 80), scale=63.0 / 3600)  # noqa: E731
    r = SolveRunner(truth, fail_tests=99, header={"FOCALLEN": 14.0, "XPIXSZ": 4.34})
    S.SkySolver(r, str(tmp_path / "sky"), quiet).solve({0: files[0], 1: files[1]})
    assert r.solves == 2 and all(h > 0 for h in r.hints)          # no blind solve
    assert abs(r.hints[0] / (2 * 206.265 * 4.34 / 14.0) - 1) < 0.01   # binned crop: twice the full scale


def test_wrong_exif_hint_retried_blind_then_reused(tmp_path):
    raw, files = _raw_files(tmp_path, 2)
    truth = lambda k: _frame_truth(None, (60, 80), scale=63.0 / 3600)  # noqa: E731
    r = SolveRunner(truth, fail_tests=99, header={"FOCALLEN": 20.0, "XPIXSZ": 4.34})   # EXIF 20 mm, true ~14
    info = S.SkySolver(r, str(tmp_path / "sky"), quiet).solve({0: files[0], 1: files[1]})
    assert info[0]["solved"] and info[1]["solved"]
    assert len(r.hints) == 3 and r.hints[1] == 0.0                # frame 0: EXIF hint fails, blind retry
    assert abs(r.hints[2] / (2 * 63.0) - 1) < 0.02               # frame 1: the measured scale


def _fisheye_store(tmp_path, f=30.0):
    from aaaa_common.lensmodel import LensModel
    from aaaa_common.profiles import ProfileStore, Camera, Lens
    st = ProfileStore(str(tmp_path / "profiles"))
    st.equipment.cameras.append(Camera("z7", "Z7II", 80, 60, 4.34, exif_model="NIKON Z 7_2"))
    st.equipment.lenses.append(Lens("tt11", "TTArtisan 11 mm", 11.0, "fisheye"))
    st.save_equipment()
    model = LensModel(width=80, height=60, f=f, cx=40.2, cy=29.1, k1=-0.04, projection="fisheye")
    st.save_profile("z7", "tt11", "ohne", model, None, {})
    return st, model


def test_fisheye_profile_used(tmp_path, monkeypatch):
    from aaaa_common import lens_sidecar as LS
    from aaaa_common.lensmodel import rotvec_to_matrix, zpn_wcs
    st, model = _fisheye_store(tmp_path)
    raw, files = _raw_files(tmp_path, 2)
    LS.set_user(str(raw), lens="tt11")
    monkeypatch.setattr(S, "_camera_lens", lambda src: ("NIKON Z 7_2", ""))
    R0 = rotvec_to_matrix([0.4, -0.9, 0.3])
    truth = lambda k: S.shifted_wcs(zpn_wcs(model, R0)[0], 60 * k)  # noqa: E731
    r = SolveRunner(truth)
    logs = []
    info = S.SkySolver(r, str(tmp_path / "sky"), logs.append, store_root=st.root).solve({0: files[0], 1: files[1]})
    assert r.tests == 0 and info[1]["geometry"].startswith("profile:z7__tt11__ohne")
    assert _px_err(S.wcs_from_header_text(info[1]["wcs"]), truth(1), (60, 80)) < 0.5
    assert any("z7__tt11__ohne" in m for m in logs)


def test_no_profile_without_lens(tmp_path, monkeypatch):
    st, _model = _fisheye_store(tmp_path)
    raw, files = _raw_files(tmp_path, 1)
    monkeypatch.setattr(S, "_camera_lens", lambda src: ("NIKON Z 7_2", ""))       # EXIF lens empty
    truth = lambda k: _frame_truth(0.0, (60, 80), scale=1.2)  # noqa: E731
    r = SolveRunner(truth)
    logs = []
    info = S.SkySolver(r, str(tmp_path / "sky"), logs.append, store_root=st.root).solve({0: files[0]})
    assert not info[0]["geometry"].startswith("profile:") and r.tests == 1
    assert any("Kein DDDD-Objektivprofil" in m for m in logs)


def test_profile_added_later_rebuilds_without_siril(tmp_path, monkeypatch):
    from aaaa_common import lens_sidecar as LS
    from aaaa_common.lensmodel import rotvec_to_matrix, zpn_wcs
    raw, files = _raw_files(tmp_path, 1)
    LS.set_user(str(raw), lens="tt11")
    monkeypatch.setattr(S, "_camera_lens", lambda src: ("NIKON Z 7_2", ""))
    empty = tmp_path / "empty"
    empty.mkdir()
    from aaaa_common.lensmodel import LensModel
    model = LensModel(width=80, height=60, f=30.0, cx=40.2, cy=29.1, k1=-0.04, projection="fisheye")
    truth = lambda k: zpn_wcs(model, rotvec_to_matrix([0.4, -0.9, 0.3]))[0]  # noqa: E731
    r = SolveRunner(truth)
    info = S.SkySolver(r, str(tmp_path / "sky"), quiet, store_root=str(empty)).solve({0: files[0]})
    assert info[0]["geometry"].startswith("zpn:")
    n = r.solves + r.tests
    st, _m = _fisheye_store(tmp_path)
    info = S.SkySolver(r, str(tmp_path / "sky"), quiet, store_root=st.root).solve({0: files[0]})
    assert r.solves + r.tests == n and info[0]["geometry"].startswith("profile:")
    assert _px_err(S.wcs_from_header_text(info[0]["wcs"]), truth(0), (60, 80)) < 0.5


def test_bounded_solver_resume_and_reference(tmp_path):
    import pytest
    from aaaa_common import lens_sidecar as LS
    from aaaa_common.siril_adapter import Cancelled

    raw, files = _raw_files(tmp_path, 23)
    LS.set_user(str(raw), projection="rectilinear")
    ref = _frame_truth(None, (60, 80), ra=100.0, dec=80.0, scale=0.0125)
    sizes, progress = [], []

    class RecordingRunner(SolveRunner):
        def run(self, args, what=None):
            if args[0] == "convert":
                sizes.append(len(os.listdir(self.cwd)))
                assert not list((tmp_path / "sky" / "work" / "conv").glob("*.fit"))
            super().run(args, what)

    runner = RecordingRunner(lambda k: S.shifted_wcs(ref, 60 * k))
    sky = tmp_path / "sky"
    solver = S.SkySolver(runner, str(sky), quiet, lambda msg, frac: progress.append(frac))
    sources = dict(enumerate(files))
    solver.solve(sources, keep=2)
    assert sizes == [10, 10, 3]
    assert progress == [i / 23 for i in range(23)]
    assert (sky / "sky_ref.fit").is_file()
    assert not (sky / "work").exists()
    assert all(rec["solved"] for rec in solver.solve(sources).values())
    assert sizes == [10, 10, 3]

    # Cancel between blocks, then finish the missing frames from a new session.
    other = str(tmp_path / "other")
    solver = S.SkySolver(runner, other, quiet)
    solve_block = solver._solve_block

    def stop_after_block(*args):
        solve_block(*args)
        runner.cancel.set()

    solver._solve_block = stop_after_block
    with pytest.raises(Cancelled):
        solver.solve(sources)
    assert sizes[-1] == 10
    runner.cancel.clear()
    result = S.SkySolver(runner, other, quiet).solve(sources)
    assert sizes == [10, 10, 3, 10, 10, 3]
    assert all(result[i]["time"][14:16] == f"{i:02d}" for i in sources)
