"""TIFF output of the meteor master (change ssss-workflow-steps, aaaa_common.imgops.write_tiff)."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from aaaa_common.imgops import write_tiff  # noqa: E402

tifffile = pytest.importorskip("tifffile")


def _rgb():
    d = np.zeros((3, 4, 5), np.float32)
    d[0, 0, 0] = 1.0          # FITS row 0 = bottom row of the picture
    d[1, 3, 4] = 0.5
    d[2] = 0.25
    return d


def test_16bit_rgb_top_row_first(tmp_path):
    p = str(tmp_path / "m.tif")
    write_tiff(p, _rgb(), 16)
    a = tifffile.imread(p)
    assert a.dtype == np.uint16 and a.shape == (4, 5, 3)
    assert a[3, 0, 0] == 65535                 # bottom row of the picture
    assert a[0, 4, 1] == round(0.5 * 65535)
    assert np.all(a[:, :, 2] == round(0.25 * 65535))


def test_16bit_clips_and_takes_adu_range(tmp_path):
    p = str(tmp_path / "m.tif")
    d = np.array([[[-0.2, 1.3]]], np.float32)  # 0–1 data with overshoot
    write_tiff(p, d, 16)
    assert list(tifffile.imread(p).ravel()) == [0, 65535]
    d = np.array([[[1000.0, 70000.0]]], np.float32)   # already 0–65535
    write_tiff(p, d, 16)
    assert list(tifffile.imread(p).ravel()) == [1000, 65535]


def test_32bit_float_and_grey(tmp_path):
    p = str(tmp_path / "m.tif")
    d = np.arange(12, dtype=np.float32).reshape(3, 4) / 7.0
    write_tiff(p, d, 32)
    a = tifffile.imread(p)
    assert a.dtype == np.float32 and a.shape == (3, 4)
    assert np.allclose(a, d[::-1])
