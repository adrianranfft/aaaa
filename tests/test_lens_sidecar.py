"""Lens file per image folder (aaaa_common/lens_sidecar.py) and its use for the SSSS plate scale."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aaaa_common import lens_sidecar as LS  # noqa: E402
from aaaa_common.imgops import write_fits  # noqa: E402
from ssss import meteors as M  # noqa: E402


def test_missing_and_invalid_file(tmp_path):
    e = LS.effective(str(tmp_path))
    assert e["focal_mm"] == 0 and e["projection"] == "" and e["scale"] == 0
    (tmp_path / LS.FILE).write_text("{kaputt", encoding="utf-8")
    assert LS.read(str(tmp_path)) == {} and LS.scale_for(str(tmp_path), 4.34) == (0.0, "")


def test_user_values_win_and_survive_measurements(tmp_path):
    d = str(tmp_path)
    assert LS.set_user(d, focal_mm=11, projection="fisheye", lens="11mm Fisheye")
    assert not LS.set_user(d, focal_mm=11)                       # unchanged -> no write
    LS.record_measured(d, scale=62.8, projection="rectilinear", source="DSC_4338.NEF")
    raw = json.loads((tmp_path / LS.FILE).read_text(encoding="utf-8"))
    assert raw["focal_mm"] == 11 and raw["projection"] == "fisheye"
    assert raw["measured"]["scale_arcsec_px"] == 62.8 and raw["measured"]["projection"] == "rectilinear"
    e = LS.effective(d)
    assert e["projection"] == "fisheye" and e["projection_source"] == "user"


def test_scale_from_user_focal_else_measured(tmp_path):
    d = str(tmp_path)
    LS.record_measured(d, scale=70.0, projection="fisheye")
    assert LS.scale_for(d, 4.34)[0] == 70.0
    assert LS.effective(d)["projection"] == "fisheye"
    LS.set_user(d, focal_mm=14)
    s, src = LS.scale_for(d, 4.34)
    assert abs(s - 206.265 * 4.34 / 14) < 1e-9 and "14" in src
    assert LS.scale_for(d, 0)[0] == 70.0                         # no pixel size: measured value


def test_plate_scale_uses_lens_file(tmp_path):
    from astropy.io import fits
    h = fits.Header()
    h["FOCALLEN"], h["XPIXSZ"] = 20.0, 4.34
    f = tmp_path / "a.fit"
    write_fits(str(f), np.zeros((4, 4), np.float32), h)
    s, _src = M.plate_scale(fits_path=str(f))
    assert abs(s - 206.265 * 4.34 / 20) < 1e-6                  # header without lens file
    LS.set_user(str(tmp_path), focal_mm=14)
    s, src = M.plate_scale(fits_path=str(f))
    assert abs(s - 206.265 * 4.34 / 14) < 1e-6 and src.startswith("Objektivdatei")
