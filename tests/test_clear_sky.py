import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ssss import clear_sky as CS  # noqa: E402

H, W = 690, 1036          # 4×4-binned size of a 4144×2760 frame (half of a Z7II frame, fast enough)


def _sky(seed=1, stars=4000):
    rng = np.random.default_rng(seed)
    img = 1000.0 + rng.normal(0, 10, (H, W))
    yy, xx = np.mgrid[-3:4, -3:4]
    psf = np.exp(-(xx ** 2 + yy ** 2) / (2 * 0.9 ** 2))
    ys, xs = rng.integers(5, H - 5, stars), rng.integers(5, W - 5, stars)
    amp = rng.uniform(80, 600, stars)
    for y, x, a in zip(ys, xs, amp):
        img[y - 3:y + 4, x - 3:x + 4] += a * psf
    return img.astype(np.float32)


def _clouds(img, keep=None, seed=2):
    """Bright, structured cloud layer that hides the stars except in `keep` (slice of a corner)."""
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(seed)
    tex = gaussian_filter(rng.normal(0, 1, (H, W)), 25)
    tex = (tex - tex.min()) / (tex.max() - tex.min())
    cloud = 3000.0 + 4000.0 * tex + rng.normal(0, 40, (H, W))
    out = cloud.astype(np.float32)
    if keep is not None:
        out[keep] = img[keep]
    return out


def test_clear_frame():
    r = CS.measure(_sky())
    assert r["clear"] > 0.9
    assert (r["nx"], r["ny"]) == (12, 8) and len(r["tiles"]) == 96


def test_clouded_frame_with_noise():
    sky = _sky()
    r = CS.measure(_clouds(sky, keep=(slice(0, H // 4), slice(0, W // 4))))
    assert r["clear"] < 0.2


def test_half_clouded():
    sky = _sky()
    img = sky.copy()
    img[:, W // 2:] = _clouds(sky)[:, W // 2:]
    assert 0.35 <= CS.measure(img)["clear"] <= 0.6


def test_image_circle_respected():
    yy, xx = np.mgrid[0:H, 0:W]
    valid = (xx - W / 2) ** 2 + (yy - H / 2) ** 2 < (0.45 * H) ** 2
    r = CS.measure(_sky(), valid=valid)
    assert "-" in r["tiles"] and r["clear"] > 0.9


def test_portrait_grid():
    assert CS.tile_grid((1036, 690)) == (8, 12)


def test_is_clouded():
    assert CS.is_clouded({"clear": 0.1})
    assert not CS.is_clouded({"clear": 0.5})
    assert not CS.is_clouded({"n": 100})          # older run: unknown, not clouded
    assert not CS.is_clouded(None)


def test_review_filter_and_column():
    from types import SimpleNamespace
    from ssss import review_tabs as RT
    a, b, old = (SimpleNamespace(extra={"clear": 0.8}), SimpleNamespace(extra={"clear": 0.1}),
                 SimpleNamespace(extra={}))
    assert [RT.clear_ok(t, 0.5) for t in (a, b, old)] == [True, False, True]
    assert all(RT.clear_ok(t, None) for t in (a, b, old))
    assert (RT.clear_text(a), RT.clear_text(old)) == ("80 %", "–")
