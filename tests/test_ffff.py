"""FFFF core: facet geometry, mapping, layout, preview and export (change ffff-fisheye-facets), no Siril."""
import json
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aaaa_common.lensmodel import LensModel  # noqa: E402
from ffff import export as E  # noqa: E402
from ffff import layout as L  # noqa: E402
from ffff import mapping as MP  # noqa: E402
from ffff.geometry import (Facet, LensProjector, WCSProjector, ZPNProjector, facet_tan_wcs,  # noqa: E402
                           fov_from_focal, projector_for)

SW, SH = 600, 400


def _zpn(c3=-0.04):
    return ZPNProjector(SW, SH, f=SH / 2.2, c3=c3, approximate=True)


def _five(width=2400, height=1600, hfov=70.0, step=60.0):
    """Cross of 5 facets (centre, left, right, up, down) as a hand-made test layout."""
    pos = [("c", 0, 0), ("l", -step, 0), ("r", step, 0), ("u", 0, step * 0.75), ("d", 0, -step * 0.75)]
    return L.new_layout([Facet(i, width, height, hfov, y, p) for i, y, p in pos],
                        defaults=dict(width=width, height=height, hfov=hfov))


def _angle(a, b):
    return np.arccos(np.clip(np.sum(a * b, axis=1), -1, 1))


# ----------------------------------------------------------------------------- geometry

def test_centre_facet_maps_to_centre_not_mirrored():
    p = _zpn()
    f = Facet("m", 201, 151, 60.0)
    x, y, ok = p.project(f.rays(np.array([f.cx, f.cx + 40, f.cx]), np.array([f.cy, f.cy, f.cy + 40])))
    assert ok.all()
    assert abs(x[0] - p.cx) < 1e-9 and abs(y[0] - p.cy) < 1e-9
    assert x[1] > x[0] and abs(y[1] - y[0]) < 1e-6          # facet right = source right
    assert y[2] > y[0] and abs(x[2] - x[0]) < 1e-6          # facet up (row +) = source up


def test_yaw_pitch_roll_signs():
    p = _zpn()

    def centre(**kw):
        f = Facet("a", 101, 101, 40.0, **kw)
        x, y, _ok = p.project(f.rays(np.array([f.cx]), np.array([f.cy])))
        return x[0], y[0]
    assert centre(yaw=30)[0] > p.cx + 10
    assert centre(pitch=30)[1] > p.cy + 10
    f = Facet("r", 101, 101, 40.0, roll=20)
    x, y, _ok = p.project(f.rays(np.array([f.cx, f.cx + 30]), np.array([f.cy, f.cy])))
    assert x[1] > x[0] and y[1] < y[0]                        # clockwise in the shown image (y up)


@pytest.mark.parametrize("proj", [
    _zpn(),
    ZPNProjector(SW, SH),
    LensProjector(LensModel(SW, SH, SH / 2.2, (SW - 1) / 2, (SH - 1) / 2, k1=-0.03, projection="fisheye")),
    LensProjector(LensModel(SW, SH, SH / 2.2, (SW - 1) / 2, (SH - 1) / 2, k1=-0.03, parity=-1,
                            projection="fisheye")),
])
def test_ray_round_trip(proj):
    rng = np.random.default_rng(1)
    psi = np.radians(rng.uniform(0, 85, 500))
    phi = rng.uniform(0, 2 * np.pi, 500)
    r = np.stack([np.sin(psi) * np.cos(phi), np.sin(psi) * np.sin(phi), np.cos(psi)], axis=1)
    x, y, ok = proj.project(r)
    back, ok2 = proj.unproject(x, y)
    assert ok.all() and ok2.all()
    assert np.max(_angle(r, back)) < 1e-5


def test_parity_profile_not_mirrored():
    m = LensModel(SW, SH, SH / 2.2, (SW - 1) / 2, (SH - 1) / 2, parity=-1, projection="fisheye")
    p = LensProjector(m)
    f = Facet("m", 101, 101, 40.0)
    x, y, _ok = p.project(f.rays(np.array([f.cx, f.cx]), np.array([f.cy, f.cy + 20])))
    assert y[1] > y[0]


def test_overlapping_facets_agree():
    a, b = Facet("a", 300, 200, 70.0, yaw=-15), Facet("b", 300, 200, 70.0, yaw=20, pitch=5, roll=3)
    r = Facet("c", 1, 1, 10.0, yaw=3, pitch=2).rays(np.array([0.0]), np.array([0.0]))
    ia, ja, oka = a.to_facet(r)
    ib, jb, okb = b.to_facet(r)
    assert oka[0] and okb[0]
    ra, rb = a.rays(ia, ja), b.rays(ib, jb)
    p = _zpn()
    xa, ya, _ = p.project(ra)
    xb, yb, _ = p.project(rb)
    assert _angle(ra, rb)[0] < 1e-5 and abs(xa[0] - xb[0]) < 1e-6 and abs(ya[0] - yb[0]) < 1e-6


# ----------------------------------------------------------------------------- mapping

def _great_circle_image(proj, normal, amp=1000.0, sigma=1.3):
    n = np.asarray(normal, float) / np.linalg.norm(normal)
    u = np.cross(n, [0, 0, 1.0])
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    t = np.radians(np.linspace(-70, 70, 4000))
    rays = np.outer(np.cos(t), u) + np.outer(np.sin(t), v)
    rays = rays[rays[:, 2] > 0.2]
    x, y, ok = proj.project(rays)
    img = np.zeros((SH, SW), np.float32)
    yy, xx = np.mgrid[0:SH, 0:SW]
    for px, py in zip(x[ok][::4], y[ok][::4]):
        x0, y0 = int(px) - 5, int(py) - 5
        if 0 <= x0 and 0 <= y0 and x0 + 11 < SW and y0 + 11 < SH:
            sl = (slice(y0, y0 + 11), slice(x0, x0 + 11))
            img[sl] = np.maximum(img[sl], amp * np.exp(-0.5 * ((xx[sl] - px) ** 2 + (yy[sl] - py) ** 2) / sigma ** 2))
    return img


def test_great_circle_straight_in_facet():
    p = _zpn(-0.06)
    img = _great_circle_image(p, [0.3, 1.0, 0.25])
    f = Facet("g", 240, 160, 80.0, yaw=10, pitch=-5)
    mx, my, valid = MP.facet_map(p, f, img.shape)
    out = MP.resample(img, mx, my, valid)
    cols, rows = [], []
    for i in range(10, f.width - 10):
        c = out[:, i]
        if c.max() > 300:
            j = int(np.argmax(c))
            if 2 <= j < f.height - 2:
                w = c[j - 2:j + 3]
                rows.append(j + float(np.sum(w * np.arange(-2, 3)) / np.sum(w)))
                cols.append(i)
    assert len(cols) > 60
    a, b = np.polyfit(cols, rows, 1)
    assert np.max(np.abs(np.array(rows) - (a * np.array(cols) + b))) < 1.0


def test_invalid_area_zero_and_no_nan():
    p = ZPNProjector(SW, SH)
    f = Facet("aussen", 200, 150, 80.0, yaw=95)
    src = np.full((3, SH, SW), 0.5, np.float32)
    src[0, 10, 10] = np.nan
    mx, my, valid = MP.facet_map(p, f, (SH, SW))
    out = MP.resample(src, mx, my, valid)
    assert (~valid).any() and valid.any()
    assert np.all(out[:, ~valid] == 0) and np.isfinite(out).all()


def test_data_type_kept():
    p = _zpn()
    f = Facet("m", 80, 60, 40.0)
    mx, my, valid = MP.facet_map(p, f, (SH, SW))
    u16 = (np.random.default_rng(2).uniform(0, 60000, (3, SH, SW))).astype(np.uint16)
    assert MP.resample(u16, mx, my, valid).dtype == np.uint16
    assert MP.resample(u16.astype(np.float32), mx, my, valid).dtype == np.float32
    m = MP.resample_mask(np.ones((SH, SW), bool), mx, my, valid)
    assert m.dtype == bool and np.array_equal(m, valid)


# ----------------------------------------------------------------------------- layout and preview

def test_layout_validation_messages():
    bad = L.new_layout([Facet("a", 10, 10, 50), Facet("a", 0, 10, 50), Facet("c", 10, 10, 180)])
    msgs = L.validate(bad)
    assert any("doppelt" in m for m in msgs) and any("größer als 0" in m for m in msgs)
    assert any("Bildwinkel" in m for m in msgs)
    with pytest.raises(L.LayoutError):
        L.check(bad)
    assert L.validate(L.new_layout([])) == ["Das Layout enthält keine Kacheln."]
    assert L.validate(_five()) == []


def test_layout_save_load_and_coverage(tmp_path):
    lay = _five(200, 140, 70.0, 55.0)
    p = str(tmp_path / "l.json")
    L.save(p, lay)
    assert L.load(p) == lay
    cnt, ok, sh = L.coverage(_zpn(), lay, step=8)
    assert abs(sh["zero"] + sh["one"] + sh["more"] - 1) < 1e-9 and sh["more"] > 0


def test_preview_border_matches_mask_edge(tmp_path):
    p = _zpn()
    f = Facet("b", 160, 110, 60.0, yaw=12, pitch=8, roll=5)
    mx, my, valid = MP.facet_map(p, f, (SH, SW))
    assert valid.all()
    bx, by = L.border(p, f, n=400)
    pts = np.stack([bx, by], axis=1)
    edge = np.concatenate([np.stack([mx[0], my[0]], 1), np.stack([mx[-1], my[-1]], 1),
                           np.stack([mx[:, 0], my[:, 0]], 1), np.stack([mx[:, -1], my[:, -1]], 1)])
    d = np.min(np.hypot(edge[:, None, 0] - pts[None, :, 0], edge[:, None, 1] - pts[None, :, 1]), axis=1)
    assert d.max() < 2.0
    img = np.random.default_rng(0).uniform(0, 1, (SH, SW)).astype(np.float32)
    out, sh = L.preview(img, p, L.new_layout([f]), str(tmp_path / "p.png"))
    assert os.path.isfile(out) and 0 < sh["one"] <= 1


def test_focal_presets_and_facet_size():
    h, v = fov_from_focal(24)
    assert abs(h - 73.74) < 0.01 and abs(v - 53.13) < 0.01
    w, hh = L.facet_size(h, v, 0.0337)
    assert abs(w - 2550) < 30 and abs(hh - 1700) < 20


def test_grid_layout_covers_field():
    p = _zpn()
    lay = L.grid_layout(p, focal_mm=24)
    assert len(lay["facets"]) >= 3 and L.validate(lay) == []
    _cnt, _ok, sh = L.coverage(p, lay, step=8)
    assert sh["zero"] < 0.15


def _cross_like_grid(p, focal=24):
    g = L.grid_layout(p, focal, fill=False)
    d = g["defaults"]
    fl = [dict(f, width=d["width"], height=d["height"], hfov=d["hfov"]) for f in _five()["facets"]]
    return L.new_layout(fl, defaults=d)


def test_fill_gaps_covers_fisheye_corners():
    p = ZPNProjector(SW, SH, f=SH / 2.6, approximate=True)          # wide fisheye: corners far off-axis
    lay = _cross_like_grid(p)
    before = L.coverage(p, lay, step=8)[2]["zero"]
    assert before > 0.05                                              # the 5-facet layout leaves corners open
    filled, extra = L.fill_gaps(p, lay)
    assert extra >= 1 and len(filled["facets"]) == len(lay["facets"]) + extra and L.validate(filled) == []
    after = L.coverage(p, filled, step=8)[2]["zero"]
    assert after < 0.02 and after < before / 3
    assert all(f["id"].startswith("g") for f in filled["facets"][len(lay["facets"]):])
    # corners of the source are covered now
    for x, y in ((40, 30), (SW - 40, 30), (40, SH - 30), (SW - 40, SH - 30)):
        rays, ok = p.unproject(np.array([float(x)]), np.array([float(y)]))
        if ok[0]:
            assert any(L._inside(f, rays)[0] for f in L.facets_of(filled))


def test_fill_gaps_nothing_to_do():
    p = _zpn()
    lay = L.grid_layout(p, focal_mm=24, fill=False)
    lay2 = L.new_layout(L.facets_of(lay) + [Facet("big", 600, 400, 170.0)], defaults=lay["defaults"])
    out, extra = L.fill_gaps(p, lay2)
    assert extra == 0 and out is lay2


def test_grid_layout_fills_its_gaps():
    p = ZPNProjector(SW, SH, f=SH / 2.6, approximate=True)
    plain = L.grid_layout(p, focal_mm=35, fill=False)
    full = L.grid_layout(p, focal_mm=35)
    z0 = L.coverage(p, plain, step=8)[2]["zero"]
    z1 = L.coverage(p, full, step=8)[2]["zero"]
    assert z1 <= z0 and z1 < 0.02


# ----------------------------------------------------------------------------- export

def _images(tmp_path, n=2):
    from astropy.io import fits
    d = tmp_path / "in"
    d.mkdir()
    out = []
    for k in range(n):
        h = fits.Header()
        h["DATE-OBS"] = f"2026-12-14T2{k}:00:00"
        a = np.random.default_rng(k).uniform(0, 1, (3, SH, SW)).astype(np.float32)
        p = str(d / f"img_{n - k}.fit")                       # names against the time order
        fits.PrimaryHDU(a, h).writeto(p)
        out.append(p)
    return out


def test_split_resume_and_layout_change(tmp_path):
    files = _images(tmp_path)
    p = _zpn()
    lay = L.new_layout([Facet("a", 64, 48, 50.0), Facet("b", 64, 48, 50.0, yaw=30)])
    out = str(tmp_path / "out")
    logs = []
    r = E.split(files, lay, p, out, log=logs.append)
    assert r["ok"] == 4 and r["failed"] == 0
    names = sorted(os.listdir(os.path.join(out, "a")))
    assert names[0].startswith("00001_img_2") and "mask.png" in names
    assert not any(n.endswith(".part") for n in names)
    assert os.path.isfile(os.path.join(out, E.RUN_FILE)) and os.path.isfile(os.path.join(out, L.LAYOUT_FILE))
    with open(os.path.join(out, E.MANIFEST), encoding="utf-8") as fh:
        recs = [json.loads(x) for x in fh]
    assert len(recs) == 4 and all(x["status"] == "complete" for x in recs)
    r2 = E.split(files, lay, p, out, resume=True, log=logs.append)
    assert r2["ok"] == 0 and r2["skipped"] == 4
    os.remove(os.path.join(out, "a", names[0]))                # an output lost: computed again
    r3 = E.split(files, lay, p, out, resume=True, log=logs.append)
    assert r3["ok"] == 1 and r3["skipped"] == 3
    lay2 = L.new_layout([Facet("a", 64, 48, 55.0), Facet("b", 64, 48, 50.0, yaw=30)])
    r4 = E.split(files, lay2, p, out, resume=True, log=logs.append)
    assert r4["ok"] == 4                                       # layout changed: nothing reused


def test_dry_run_writes_nothing(tmp_path):
    files = _images(tmp_path)
    out = str(tmp_path / "dry")
    logs = []
    r = E.split(files, _five(64, 48, 50.0), _zpn(), out, log=logs.append, dry_run=True)
    assert not os.path.exists(out) and r["plan"]["outputs"] == 10 and "Probelauf" in logs[0]


def test_split_cancel_leaves_no_partial(tmp_path):
    files = _images(tmp_path)
    out = str(tmp_path / "c")
    calls = {"n": 0}

    def cancel():
        calls["n"] += 1
        return calls["n"] > 2
    r = E.split(files, L.new_layout([Facet("a", 64, 48, 50.0), Facet("b", 64, 48, 50.0)]), _zpn(), out,
                log=lambda *_: None, cancel=cancel)
    assert r["cancelled"]
    for root, _d, fs in os.walk(out):
        assert not any(f.endswith(".part") for f in fs)


def test_cli_exit_codes(tmp_path):
    from ffff.__main__ import main
    files = _images(tmp_path)
    assert main(["split", str(tmp_path / "in"), "--out", str(tmp_path / "o"), "--dry-run"]) == 0
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(L.new_layout([Facet("a", 0, 10, 50)])), encoding="utf-8")
    assert main(["split", str(tmp_path / "in"), "--out", str(tmp_path / "o"), "--layout", str(bad)]) == 2
    assert main(["preview", files[0], "--out", str(tmp_path / "p.png"), "--focal", "24"]) == 0
    assert main(["split", str(tmp_path / "leer_gibt_es_nicht"), "--out", str(tmp_path / "o")]) == 2


# ----------------------------------------------------------------------------- derived facet WCS (use A)

def test_facet_tan_wcs_matches_master_wcs():
    from aaaa_common.crop_solve import frame_wcs
    sc = 0.2
    w = frame_wcs((105.0, 12.0), np.array([[-sc, 0.0], [0.0, sc]]), (SH, SW), c3=-0.05)
    p = WCSProjector(w, (SH, SW))
    f = Facet("w", 200, 140, 60.0, yaw=-10, pitch=12, roll=4)
    fw = facet_tan_wcs(p, f)
    mx, my, valid = MP.facet_map(p, f, (SH, SW))
    jj, ii = np.mgrid[0:f.height:10, 0:f.width:10]
    ok = valid[jj, ii]
    ra, dec = fw.all_pix2world(ii[ok], jj[ok], 0)
    u, v = w.all_world2pix(ra, dec, 0)
    assert np.max(np.hypot(u - mx[jj, ii][ok], v - my[jj, ii][ok])) < 0.5
    assert fw.wcs.ctype[0] == "RA---TAN"


def test_projector_choice():
    prof = dict(id="x", model=LensModel(SW, SH, 200.0, 299.5, 199.5, projection="fisheye").to_dict())
    assert projector_for(SW, SH, prof).kind == "profile"
    assert projector_for(SW + 2, SH, prof).approximate
    z = projector_for(SW, SH, None, c3=-0.05, scale_deg=0.2)
    assert z.kind == "zpn" and z.approximate and abs(z.centre_scale() - 0.2) < 0.01
