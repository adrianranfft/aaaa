"""WWWW: automatic focal length and pixel size (change wwww-widefield-stacking, task group 6)."""
from types import SimpleNamespace

import numpy as np
import pytest
from astropy.io import fits

import aaaa_common.exif as exif
from wwww.scale import resolve_scale

Z5_EXIF = dict(model="NIKON Z 5", lens="Viltrox AF 16/1.8 Z", focal_mm=16.0)


def _exif(monkeypatch, ex=Z5_EXIF, tags=None):
    monkeypatch.setattr(exif, "read_exif", lambda p: dict(ex))
    monkeypatch.setattr(exif, "_exif_tags", lambda p: dict(tags if tags is not None else {"Image Model": "NIKON Z 5"}))


def _ref(tmp_path, w=48, h=32, **keys):
    """Calibrated reference frame; NAXIS1 is overridden in the header to fake a full-size frame."""
    hdr = fits.Header()
    for k, v in keys.items():
        hdr[k] = v
    p = tmp_path / "pp_light_00014.fit"
    fits.writeto(p, np.zeros((h, w), np.float32), hdr, overwrite=True)
    return str(p)


class FakeStore:
    def __init__(self, wcs_path, found=True):
        self.wcs_path, self.found, self.calls = wcs_path, found, []
        self.equipment = SimpleNamespace(camera=lambda cid: SimpleNamespace(pixel_um=5.94),
                                         lens=lambda lid: SimpleNamespace(focal_mm=16.5))

    def find(self, **kw):
        self.calls.append(kw)
        return dict(id="z5__viltrox16__ohne", camera="z5", lens="viltrox16", _wcs=self.wcs_path) if self.found else None


def test_z5_without_profile_uses_sensor_width_of_calibrated_frame(monkeypatch, tmp_path):
    _exif(monkeypatch)
    ref = _ref(tmp_path, w=6048, h=4032)
    g = resolve_scale("DSC_8277.NEF", ref)
    assert g.focal_mm == 16.0 and g.focal_source == "EXIF"
    assert g.pixel_um == pytest.approx(5.94) and g.pixel_source == "Sensorbreite"


def test_preview_size_is_never_used(monkeypatch):
    """Without a calibrated frame the long side is unknown: no pixel size (the 160 px preview gave 224 µm)."""
    _exif(monkeypatch)
    g = resolve_scale("DSC_8277.NEF", None)
    assert g.focal_mm == 16.0 and g.pixel_um == 0.0 and not g.known


def test_dddd_profile_wins_and_gets_true_size(monkeypatch, tmp_path):
    _exif(monkeypatch)
    wcs = tmp_path / "lens.wcs"
    wcs.write_text("SIMPLE")
    store = FakeStore(str(wcs))
    g = resolve_scale("x.nef", _ref(tmp_path, w=6048, h=4032), store)
    assert (g.focal_mm, g.focal_source, g.pixel_um, g.pixel_source) == (16.5, "DDDD", 5.94, "DDDD")
    assert g.profile["id"] == "z5__viltrox16__ohne"
    assert store.calls[0]["width"] == 6048 and store.calls[0]["height"] == 4032


def test_fits_header_values(monkeypatch, tmp_path):
    _exif(monkeypatch, ex=dict(model="", lens="", focal_mm=0.0), tags={})
    g = resolve_scale("x.fit", _ref(tmp_path, FOCALLEN=24.0, XPIXSZ=3.76, XBINNING=1))
    assert (g.focal_mm, g.focal_source, g.pixel_um, g.pixel_source) == (24.0, "FITS", 3.76, "FITS")


def test_manual_override_of_one_value(monkeypatch, tmp_path):
    _exif(monkeypatch)
    g = resolve_scale("x.nef", _ref(tmp_path, w=6048, h=4032), focal_mm=16.5)
    assert (g.focal_mm, g.focal_source) == (16.5, "manuell")
    assert g.pixel_um == pytest.approx(5.94) and g.pixel_source == "Sensorbreite"


def test_implausible_values_are_dropped(monkeypatch, tmp_path):
    _exif(monkeypatch, ex=dict(model="UNKNOWN CAM", lens="", focal_mm=0.0), tags={})
    g = resolve_scale("x.nef", _ref(tmp_path, XPIXSZ=224.38, FOCALLEN=0.0), pixel_um=100.0)
    assert g.pixel_um == 0.0 and g.focal_mm == 0.0 and not g.known


def test_unknown_camera_without_metadata(monkeypatch, tmp_path):
    _exif(monkeypatch, ex={}, tags={})
    g = resolve_scale("x.nef", _ref(tmp_path))
    assert not g.known
