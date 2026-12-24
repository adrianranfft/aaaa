"""Facet split of the registered master (change ffff-fisheye-facets, use A, with the sky mask of ssss-sky-fill)."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ssss import facet_master as FM  # noqa: E402
from ssss import project as SP  # noqa: E402
from ssss.sky_fill import write_mask_png  # noqa: E402

H, W = 400, 600


def _master(tmp_path, name="m_registriert.fit"):
    from astropy.io import fits
    from aaaa_common.crop_solve import frame_wcs
    w = frame_wcs((105.0, 12.0), np.array([[-0.2, 0.0], [0.0, 0.2]]), (H, W), c3=-0.05)
    h = fits.Header()
    h["DATE-OBS"] = "2026-12-15T00:03:53"
    h["EXPTIME"] = 10.0
    h.update(w.to_header(relax=True))
    h["PLTSOLVD"] = True
    data = np.random.default_rng(0).uniform(0.1, 0.2, (3, H, W)).astype(np.float32)
    p = str(tmp_path / name)
    fits.PrimaryHDU(data, h).writeto(p)
    return p, w


def test_split_writes_facets_with_derived_wcs(tmp_path):
    from astropy.io import fits
    from astropy.wcs import WCS
    p, _w = _master(tmp_path)
    logs = []
    r = FM.split_master(p, str(tmp_path / "facets"), 50, log=logs.append)
    assert r["facets"] and not r["skipped"]
    fid = r["facets"][0]
    hdr = fits.getheader(str(tmp_path / "facets" / f"m_registriert_{fid}.fit"))
    assert WCS(hdr, naxis=2).wcs.ctype[0] == "RA---TAN" and hdr["PLTSOLVD"] is True
    assert hdr["DATE-OBS"] == "2026-12-15T00:03:53" and hdr["FACETID"] == fid
    assert os.path.isfile(tmp_path / "facets" / "ffff_layout.json")
    assert any("50 mm ≙ 39,6° × 27,0°" in x for x in logs)
    assert any("Abdeckung" in x for x in logs)


def test_sky_mask_alpha_and_foreground_facets_skipped(tmp_path):
    tifffile = pytest.importorskip("tifffile")
    p, _w = _master(tmp_path, "f.fit")
    sky = np.zeros((H, W), bool)
    sky[180:] = True                                       # lower part (FITS rows < 180) is foreground
    mp = str(tmp_path / "f_himmelsmaske.png")
    write_mask_png(mp, sky)
    logs = []
    out = str(tmp_path / "facets")
    lay = {"version": 1, "model": {}, "defaults": {}, "facets": [
        dict(id="oben", width=120, height=80, hfov=30.0, yaw=0, pitch=20, roll=0),
        dict(id="unten", width=120, height=80, hfov=20.0, yaw=0, pitch=-30, roll=0)]}
    import json
    lp = str(tmp_path / "lay.json")
    with open(lp, "w", encoding="utf-8") as fh:
        json.dump(lay, fh)
    r = FM.split_master(p, out, layout_path=lp, mask_png=mp, log=logs.append)
    assert r["facets"] == ["oben"] and r["skipped"] == ["unten"]
    a = tifffile.imread(os.path.join(out, "f_oben.tif"))
    assert a.shape[2] == 4 and a[:, :, 3].max() == 65535
    assert any("nur Vordergrund" in x for x in logs)


def test_crossing_trail_logged(tmp_path):
    p, w = _master(tmp_path, "c.fit")
    import json
    lay = {"version": 1, "model": {}, "defaults": {}, "facets": [
        dict(id="a", width=100, height=80, hfov=20.0, yaw=-12, pitch=0, roll=0),
        dict(id="b", width=100, height=80, hfov=20.0, yaw=12, pitch=0, roll=0)]}
    lp = str(tmp_path / "lay.json")
    with open(lp, "w", encoding="utf-8") as fh:
        json.dump(lay, fh)
    logs = []
    cx, cy = (W - 1) / 2, (H - 1) / 2
    trails = [("DSC_1.NEF #1", (cx - 60, cy), (cx + 60, cy)),     # across both facets
              ("DSC_2.NEF #2", (cx - 70, cy), (cx - 55, cy))]     # inside facet a
    r = FM.split_master(p, str(tmp_path / "facets"), layout_path=lp, trails=trails, log=logs.append)
    assert r["crossing"] == ["DSC_1.NEF #1"]
    assert any("DSC_1.NEF #1" in x and "a" in x and "b" in x for x in logs)


def test_facet_settings_defaults_off():
    fs = SP.facet_settings({})
    assert fs == dict(master=False, focal_mm=24.0, layout=None, solve=False)
    fs = SP.facet_settings({"facets": dict(master=True, focal_mm=35, layout="x.json", solve=True)})
    assert fs == dict(master=True, focal_mm=35.0, layout="x.json", solve=True)
    assert SP.facet_settings({"facets": dict(focal_mm="vierundzwanzig")})["focal_mm"] == 24.0
