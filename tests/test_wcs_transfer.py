"""WCS transfer from a solved reference frame into a stack (change wwww-widefield-stacking)."""
import numpy as np
import pytest
from astropy.io import fits

from aaaa_common.wcs_transfer import copy_wcs


def _write(path, w=40, h=30, solved=True, sip=True, roworder="BOTTOM-UP", extra=None):
    hdr = fits.Header()
    hdr["ROWORDER"] = roworder
    if solved:
        hdr["CTYPE1"] = "RA---TAN-SIP" if sip else "RA---TAN"
        hdr["CTYPE2"] = "DEC--TAN-SIP" if sip else "DEC--TAN"
        hdr["CRVAL1"], hdr["CRVAL2"] = 83.8, -5.4
        hdr["CRPIX1"], hdr["CRPIX2"] = w / 2, h / 2
        hdr["CD1_1"], hdr["CD1_2"], hdr["CD2_1"], hdr["CD2_2"] = -0.02, 0.0, 0.0, 0.02
        if sip:
            hdr["A_ORDER"], hdr["B_ORDER"] = 2, 2
            hdr["A_2_0"], hdr["B_0_2"] = 1e-6, -2e-6
    for k, v in (extra or {}).items():
        hdr[k] = v
    fits.writeto(path, np.zeros((h, w), np.float32), hdr, overwrite=True)
    return str(path)


def test_linear_copy_drops_sip(tmp_path):
    ref = _write(tmp_path / "ref.fit")
    dst = _write(tmp_path / "stack.fit", solved=False)
    res = copy_wcs(ref, dst, include_sip=False)
    h = fits.getheader(dst)
    assert res["sip"] is False
    assert h["CTYPE1"] == "RA---TAN" and h["CTYPE2"] == "DEC--TAN"
    assert "A_ORDER" not in h and "A_2_0" not in h
    assert h["CRVAL1"] == pytest.approx(83.8) and h["CD2_2"] == pytest.approx(0.02)
    assert any("WCS copied from ref.fit" in str(c) for c in h["HISTORY"])


def test_copy_with_sip(tmp_path):
    ref = _write(tmp_path / "ref.fit")
    dst = _write(tmp_path / "stack.fit", solved=False)
    res = copy_wcs(ref, dst, include_sip=True)
    h = fits.getheader(dst)
    assert res["sip"] is True
    assert h["CTYPE1"] == "RA---TAN-SIP" and h["A_2_0"] == pytest.approx(1e-6)


def test_old_wcs_in_target_is_replaced(tmp_path):
    ref = _write(tmp_path / "ref.fit", sip=False)
    dst = _write(tmp_path / "stack.fit", sip=True, extra={"PV1_1": 1.0})
    copy_wcs(ref, dst, include_sip=True)
    h = fits.getheader(dst)
    assert "A_ORDER" not in h and "PV1_1" not in h
    assert h["CTYPE1"] == "RA---TAN"


def test_size_mismatch(tmp_path):
    ref = _write(tmp_path / "ref.fit", w=40)
    dst = _write(tmp_path / "stack.fit", w=42, solved=False)
    with pytest.raises(ValueError, match="NAXIS1"):
        copy_wcs(ref, dst)
    assert "CTYPE1" not in fits.getheader(dst)


def test_roworder_mismatch(tmp_path):
    ref = _write(tmp_path / "ref.fit")
    dst = _write(tmp_path / "stack.fit", solved=False, roworder="TOP-DOWN")
    with pytest.raises(ValueError, match="ROWORDER"):
        copy_wcs(ref, dst)


def test_unsolved_reference(tmp_path):
    ref = _write(tmp_path / "ref.fit", solved=False)
    dst = _write(tmp_path / "stack.fit", solved=False)
    with pytest.raises(ValueError):
        copy_wcs(ref, dst)
