"""Recording data and PLTSOLVD in the registered meteor master (change ssss-workflow-steps)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ssss import sky_master as S  # noqa: E402


def _wcs():
    from astropy.wcs import WCS
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---ZPN", "DEC--ZPN"]
    w.wcs.crval = [105.19, 11.94]
    w.wcs.crpix = [41.5, 28.0]
    w.wcs.cd = np.array([[-0.034, 0.0], [0.0, 0.034]])
    w.wcs.set_pv([(2, 1, 1.0), (2, 3, -0.05)])
    w.wcs.set()
    return w


def _ref_header():
    from astropy.io import fits
    h = fits.Header()
    for k, v in (("BITPIX", 16), ("NAXIS", 3), ("NAXIS1", 82), ("NAXIS2", 55), ("NAXIS3", 3), ("BZERO", 32768),
                 ("BSCALE", 1), ("PROGRAM", "Siril 1.4.6"), ("FILENAME", "0001_DSC_4174.NEF"),
                 ("DATE", "2026-12-21T15:30:11"), ("DATE-OBS", "2026-12-15T00:03:53"), ("ROWORDER", "BOTTOM-UP"),
                 ("EXPTIME", 10.0), ("ISOSPEED", 2000.0), ("FOCALLEN", 20.0), ("XPIXSZ", 4.34), ("YPIXSZ", 4.34),
                 ("INSTRUME", "Nikon Z 7_2"), ("STACKCNT", 1), ("MIPS-HI", 60000), ("DATAMAX", 65535)):
        h[k] = v
    h.update(S.shifted_wcs(_wcs(), 600).to_header(relax=True))         # an older WCS in the frame's header
    h.add_history("Astrometrie / Plate Solving")
    return h


def test_master_header_keeps_recording_data():
    w = _wcs()
    h = S.master_header(_ref_header(), w, r"F:\\x\\DSC_4174.NEF", 154)
    for k, v in (("DATE-OBS", "2026-12-15T00:03:53"), ("EXPTIME", 10.0), ("FOCALLEN", 20.0),
                 ("INSTRUME", "Nikon Z 7_2"), ("ISOSPEED", 2000.0), ("XPIXSZ", 4.34), ("ROWORDER", "BOTTOM-UP")):
        assert h[k] == v
    for k in ("BZERO", "BSCALE", "NAXIS1", "BITPIX", "FILENAME", "STACKCNT", "MIPS-HI", "DATAMAX"):
        assert k not in h
    assert h["PLTSOLVD"] is True and h["PROGRAM"] == "SSSS" and h["REFFRAME"] == "DSC_4174.NEF"
    assert h["DATE"] != "2026-12-21T15:30:11"
    assert h["CTYPE1"] == "RA---ZPN" and abs(h["CRVAL1"] - 105.19) < 1e-9     # master WCS, not the old one
    hist = " ".join(str(x) for x in h["HISTORY"])
    assert "154 trails" in hist and "Astrometrie" not in hist


def test_master_header_without_reference_data():
    h = S.master_header(None, _wcs())
    assert h["PLTSOLVD"] is True and h["CTYPE2"] == "DEC--ZPN" and "DATE-OBS" not in h


def test_build_sky_master_writes_float_with_header(tmp_path):
    from astropy.io import fits
    w = _wcs()
    bg = np.full((3, 55, 82), 0.25, np.float32)
    out = str(tmp_path / "m.fit")
    S.build_sky_master([], {}.get, bg, w, out, log=lambda *_: None, ref_header=_ref_header(),
                       ref_name="DSC_4174.NEF")
    with fits.open(out) as hd:
        h, d = hd[0].header, hd[0].data
        assert h["BITPIX"] == -32 and "BZERO" not in h
        assert h["PLTSOLVD"] is True and h["DATE-OBS"] == "2026-12-15T00:03:53"
        assert np.allclose(d, 0.25)
