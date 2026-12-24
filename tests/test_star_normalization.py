"""Synthetic star photometry and master scaling, without Siril."""
from threading import Event

import numpy as np
import pytest

from aaaa_common.imgops import read_fits, write_fits
from ssss import meteors as M, star_normalization as N


def field():
    from scipy.ndimage import gaussian_filter
    stars = np.zeros((480, 640), np.float32)
    stars[30::50, 30::50] = np.random.default_rng(42).uniform(.3, 3, (9, 13))
    return gaussian_filter(stars, 1.4)


def test_matching(tmp_path):
    image = field()
    ref = N.catalog(image + .01)
    dim = N.catalog(np.roll(image, 20, axis=1) * .5 + .08)
    dim[:10, 2] *= 3
    scale, n = N.estimate(ref, dim, lambda x, y: (x - 20, y))
    assert scale == pytest.approx(2, rel=.01) and n > 50
    assert N.estimate(ref, dim)[0] == pytest.approx(2, rel=.01)
    assert N.estimate(ref, dim[:5]) is None
    assert N.estimate(ref, dim, lambda x, y: (x+1000, y)) is None
    paths = {}
    for i, data in enumerate((image+.01, image*.25+.03, np.zeros_like(image))):
        paths[i] = str(tmp_path / f"{i}.fit")
        write_fits(paths[i], data)
    log = []
    scales = N.factors([0, 1, 1, 2, 3], paths.get, lambda p: read_fits(p)[0], log.append, Event(), {})
    assert scales == pytest.approx({0: 1, 1: 4}, rel=.01)
    assert len(log) == 4


def test_unregistered_paths(tmp_path):
    src, out = (str(tmp_path / n) for n in ("in.fit", "out.fit"))
    ref = np.full((3, 100, 100), .1, np.float32)
    data = ref.copy()
    data[:, 50, 30:70] += np.array([.1, .2, .3])[:, None]
    write_fits(src, data)
    t = M.Trail(0, src, "", 30, 50, 70, 50, 40, 3, 1, 1)
    t.extra["crop"] = M.save_trail_crop(t, data, ref, str(tmp_path / "crops"), "t.fit")
    for scales, factor in [(None, 1), ({0: 2}, 2)]:
        M.build_master([src], [t], ref, out, scales=scales)
        expected = (data-ref)*factor
        np.testing.assert_allclose(read_fits(out)[0], expected)
        M.build_master_from_crops([t], out, scales=scales)
        np.testing.assert_allclose(read_fits(out)[0], expected)
