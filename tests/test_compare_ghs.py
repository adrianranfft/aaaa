"""Regression tests for the standalone stretch comparison."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.compare_ghs import compare, curve, stretch


def test_normalized_curve():
    x = np.linspace(0, 1, 20000)
    for pivot in [0, .01, .5, .99]:
        y = curve(x, pivot, 80)
        assert np.all(np.diff(y) > 0)
        np.testing.assert_allclose(y[[0, -1]], [0, 1])


@pytest.mark.parametrize("preserve", [True, False])
def test_sky_fit_and_highlights(preserve):
    sky = np.ones((160, 120), bool)
    sky[120:] = False
    rgb = np.linspace(.001, .04, sky.size, dtype="f").reshape(sky.shape)
    rgb = np.stack([rgb, rgb*.7, rgb*1.3])
    expected, models = stretch(rgb, sky, preserve)
    rgb[:, 120:] = .99
    rgb[:, -1] = -.01
    result, other = stretch(rgb, sky, preserve)
    assert models == other and len(models[0]) == 3
    np.testing.assert_array_equal(result[:, sky], expected[:, sky])
    assert np.all(result[rgb > 0] > 0) and result.max() < 1
    assert np.all(result[:, -1] < 0)
    if preserve:
        np.testing.assert_allclose(result / result[0], rgb / rgb[0], rtol=1e-6)


def test_refuse_existing_output(tmp_path):
    with pytest.raises(FileExistsError):
        compare(None, None, None, tmp_path)
