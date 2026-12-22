"""Radiant check view (ssss/radiant_check.py), synthetic WCS, without Siril and Tk."""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aaaa_common.imgops import write_fits  # noqa: E402
from ssss import meteors as M  # noqa: E402
from ssss import radiant_check as RC  # noqa: E402

H, W = 600, 800
RAD = M.SHOWERS["Geminiden"]


def _wcs(ra=RAD[0], dec=RAD[1], scale=0.05):
    from astropy.wcs import WCS
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    w.wcs.crval = [ra, dec]
    w.wcs.crpix = [W / 2 + 1, H / 2 + 1]
    w.wcs.cd = np.array([[-scale, 0.0], [0.0, scale]])
    w.wcs.set()
    return w


def _trail(tid, p0, p1, frame=0):
    return M.Trail(id=tid, frame=frame, file=f"DSC_{1000 + tid}.NEF", time="2026-12-14T22:00:00", x0=p0[0], y0=p0[1], x1=p1[0], y1=p1[1],
                   length=math.dist(p0, p1), width=2.0, flux=1.0, peak=1.0, cls="meteor", selected=True)


def test_geometry_member_and_off():
    w = _wcs(scale=0.05)
    cx, cy = (float(v[0]) for v in w.all_world2pix([RAD[0]], [RAD[1]], 0))
    on = _trail(1, (cx + 60, cy + 30), (cx + 160, cy + 80))
    off_w = _wcs(dec=RAD[1] - 30.0, scale=0.05)               # frame looking 30° south of the radiant
    off = _trail(2, (300, 300), (500, 300), frame=1)          # east-west along Dec ≈ +3°, far from the radiant
    wmap = {0: w, 1: off_w}
    geo = RC.geometry([on, off], wmap.get, w, "Geminiden", 8.0, (H, W), 1.0, {0: "gelöst", 1: "abgeleitet"})
    by = {i["id"]: i for i in geo["items"]}
    assert by[1]["member"] and by[1]["dist"] < 0.5
    assert not by[2]["member"] and by[2]["dist"] > 20.0
    assert geo["radiant"] is not None and abs(geo["radiant"][0] - cx) < 1e-6
    assert len(by[1]["ext"]) > 5
    s = geo["summary"]
    assert s["n"] == 2 and s["members"] == 1 and s["off"] == 1 and s["n_solved"] == 1 and s["n_derived"] == 0


def test_radiant_outside_image():
    w = _wcs(dec=RAD[1] - 40.0, scale=0.02)                   # field of 16° x 12°, radiant 40° away
    t = _trail(1, (100, 100), (200, 150))
    geo = RC.geometry([t], {0: w}.get, w, "Geminiden", 8.0, (H, W))
    assert geo["radiant"] is None and geo["summary"]["radiant_inside"] is False


def test_scale_divides_pixels():
    w = _wcs(scale=0.05)
    t = _trail(1, (500, 400), (600, 450))
    g1 = RC.geometry([t], {0: w}.get, w, "Geminiden", 8.0, (H, W), 1.0)
    g4 = RC.geometry([t], {0: w}.get, w, "Geminiden", 8.0, (H, W), 4.0)
    assert np.allclose(np.array(g1["items"][0]["seg"]) / 4.0, g4["items"][0]["seg"])
    assert g4["size"] == (W // 4, H // 4)


def test_render_and_meta(tmp_path):
    w = _wcs(scale=0.05)
    master = str(tmp_path / "x_meteor_master_registriert.fit")
    data = np.random.default_rng(1).random((3, H, W)).astype(np.float32)
    write_fits(master, data, w.to_header())
    cx, cy = (float(v[0]) for v in w.all_world2pix([RAD[0]], [RAD[1]], 0))
    t = _trail(1, (cx + 60, cy + 30), (cx + 160, cy + 80))
    jpg, meta = RC.paths(master)
    geo = RC.render(master, lambda sc, sh: RC.geometry([t], {0: w}.get, w, "Geminiden", 8.0, sh, sc), jpg,
                    max_width=300)
    from PIL import Image
    with Image.open(jpg) as im:
        assert im.size[0] == math.ceil(W / math.ceil(W / 300))
    RC.save_meta(master, geo, [1])
    m = RC.load_meta(master)
    assert m["used"] == [1] and m["shower"] == "Geminiden" and m["items"][0]["member"]
    assert os.path.basename(jpg) == "x_meteor_master_registriert_radiantkontrolle.jpg"
    assert json.load(open(meta, encoding="utf-8"))["master"] == os.path.basename(master)


def test_wcs_kinds_from_plan(tmp_path):
    os.makedirs(tmp_path / "sky")
    (tmp_path / "sky" / "frames.json").write_text(json.dumps({
        "0": dict(wcs="W", solved=True), "1": dict(wcs="W", solved=False), "2": dict(wcs=None, solved=False)}))
    assert RC.wcs_kinds(str(tmp_path), [0, 1, 2]) == {0: "gelöst", 1: "abgeleitet"}
