"""Synthetic registered trail alignment."""
import math
from types import SimpleNamespace

import numpy as np
import pytest
from astropy.wcs import WCS

from ssss.sky_master import radiant_rotation, warp_crop


@pytest.mark.parametrize("dy", [-3, 3])
def test_rotation_limit_and_warp(dy):
    w = WCS(naxis=2)
    w.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    w.wcs.crval = [0, 0]
    w.wcs.crpix = [51, 51]
    w.wcs.cdelt = [-0.01, 0.01]
    t = SimpleNamespace(x0=80, y0=50+dy, x1=20, y1=50-dy)
    angle = math.degrees(math.atan2(dy, 30))
    assert radiant_rotation(t, w, w, (30, 0), 5) is None
    rotation = radiant_rotation(t, w, w, (30, 0), abs(angle))
    assert rotation == pytest.approx((50, 50, -math.radians(angle)))
    crop = np.zeros((2, 11, 65))
    crop[:, 5+dy, 62] = 1
    data, x, y = warp_crop(crop, 18, 45, w, w, (101, 101), rotation=rotation)
    for layer in data:
        row, col = np.unravel_index(layer.argmax(), layer.shape)
        assert (col+x, row+y) == (80, 50)
    assert t.y0 == 50+dy
