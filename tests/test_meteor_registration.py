import numpy as np
from pppp.meteor_registration import improve, matches, landmark, segments, sky_vectors


def test_repeated_trail():
    a = (2, 20, 35, 40, 0)
    b = (3, 10, 70, 40.3, .2)
    assert matches([a, b]) == [[2, 3, 20, 35, 10, 70]]
    assert matches([a]) == []
    assert matches([a, (4, 10, 70, 54, 0)]) == []


def test_missing_ridge_and_peak():
    strip = np.zeros((100, 13))
    assert landmark(strip) is None
    strip[:, 5:8] = 100 - abs(np.arange(100)[:, None]-50)
    assert np.allclose(landmark(strip), (50, 0), atol=1)
    assert segments(np.zeros((128, 128), "f")) == []


def test_validation_rejects_long_tail():
    old = np.ones(100)
    assert not improve(old, np.r_[np.zeros(90), np.full(10, 2)])
    assert improve(old, old*.9)
    assert not improve(old[:10], old[:10]*.8)


def test_pano_centre():
    np.testing.assert_allclose(sky_vectors(np.array([[100, 50]]), 200, 100, 180), [[1, 0, 0]])
    assert sky_vectors(np.array([[110, 50]]), 200, 100, 180)[0, 1] < 0
