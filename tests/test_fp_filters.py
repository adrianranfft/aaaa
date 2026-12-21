"""False-positive measures and position tests (ssss.fp_filters)."""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ssss import meteors as M  # noqa: E402
from ssss import fp_filters as F  # noqa: E402


def _t(frame, x0, y0, x1, y1, width=3.0):
    return M.Trail(frame, "", "", x0, y0, x1, y1, math.hypot(x1 - x0, y1 - y0) + 1, width, 1.0, 1.0)


def _noise(rng, shape, s=0.01):
    return rng.normal(0, s, shape).astype(np.float32)


# ----------------------------------------------------------------------------- edge measure

def test_neg_ratio_edge_vs_line():
    rng = np.random.default_rng(1)
    t = _t(0, 20, 100, 180, 100)
    line = _noise(rng, (200, 200))
    line[99:102, 20:181] += 0.2
    assert F.neg_ratio(line, t) < 0.05
    edge = _noise(rng, (200, 200))                  # edge shifted by 3 px: bright band above a dark band
    edge[100:103, 20:181] += 0.2
    edge[97:100, 20:181] -= 0.2
    assert F.neg_ratio(edge, t) > 0.5


# ----------------------------------------------------------------------------- colour

def test_red_share_red_vs_white():
    rng = np.random.default_rng(2)
    t = _t(0, 20, 50, 180, 50)
    cube = np.stack([_noise(rng, (100, 200)) for _ in range(3)])
    red, white = cube.copy(), cube.copy()
    red[0, 49:52, 20:181] += 0.3
    red[1:, 49:52, 20:181] += 0.05
    white[:, 49:52, 20:181] += 0.2
    assert F.red_share(red, t) > 0.6
    assert abs(F.red_share(white, t) - 1 / 3) < 0.05
    assert F.red_share(cube[0], t) is None          # mono


# ----------------------------------------------------------------------------- strobes, fill

def test_strobe_peaks_regular_vs_irregular():
    rng = np.random.default_rng(3)
    p = 1.0 + rng.normal(0, 0.02, 260)
    for c in (30, 80, 130, 180, 230):                # steady light with strobes 50 px apart
        p[c - 1:c + 2] += 1.0
    n, cv = F.strobe_peaks(p, 0.02)
    assert n >= 3 and cv < 0.3
    assert F.is_strobe(p, 0.02, F.FilterParams())
    q = 1.0 + rng.normal(0, 0.02, 260)
    for c in (30, 50, 170):                          # meteor flares: spacings 20 / 120
        q[c - 1:c + 2] += 1.0
    assert not F.is_strobe(q, 0.02, F.FilterParams())
    assert not F.is_strobe(1.0 + rng.normal(0, 0.02, 260), 0.02, F.FilterParams())


def test_fill_factor():
    rng = np.random.default_rng(4)
    assert F.fill_factor(0.2 + rng.normal(0, 0.01, 200), 0.01) > 0.9
    patchy = rng.normal(0, 0.01, 200)
    patchy[[10, 11, 40, 41, 90, 150, 151]] += 0.2   # star residues along the axis
    assert F.fill_factor(patchy, 0.01) < 0.5


# ----------------------------------------------------------------------------- position tests

def test_static_horizon_in_many_frames():
    trails = [_t(f, 1000 + dx, 500, 1080 + dx, 540) for f, dx in ((0, 0), (5, 4), (9, -6), (20, 10))]
    assert F.static_frames(trails) == [3, 3, 3, 3]


def test_static_residue_in_adjacent_frames():
    trails = [_t(f, 2000, 2000, 2030, 2040) for f in (7, 8, 9)]
    assert F.static_frames(trails) == [2, 2, 2]


def test_satellite_series_is_not_static():
    def sat(frame):                                  # moves one trail length (100 px) per frame
        x = 1000 + 100 * (frame - 10)
        return _t(frame, x, 1000, x + 99, 1000)
    assert F.static_frames([sat(10), sat(11), sat(12)]) == [0, 0, 0]


def test_single_meteor_not_static():
    trails = [_t(3, 500, 500, 700, 600), _t(4, 3000, 2000, 3100, 2100), _t(9, 100, 3000, 300, 3000)]
    assert F.static_frames(trails) == [0, 0, 0]


def test_continues_along_extended_line():
    a = _t(0, 1000, 1000, 1200, 1000)
    far = _t(1, 3100, 1090 - 20 * math.tan(math.radians(1)), 3300, 1090 + 180 * math.tan(math.radians(1)))
    assert F.continues_along_line(a, far)            # 2000 px along, 90 px off, 1° -> continuation
    parallel = _t(1, 1500, 1300, 1700, 1300)         # 500 px along, 300 px off
    assert not F.continues_along_line(a, parallel)
    tilted = _t(1, 1300, 1000, 1500, 1000 + 200 * math.tan(math.radians(10)))
    assert not F.continues_along_line(a, tilted)


# ----------------------------------------------------------------------------- sharpness, frame level

def test_line_contrast_sharp_vs_band():
    rng = np.random.default_rng(5)
    t = _t(0, 20, 100, 180, 100, width=3.0)
    sharp = _noise(rng, (200, 200))
    sharp[99:102, 20:181] += 0.2
    c, bg = F.line_contrast(sharp, t)
    assert c > 0.8 and abs(bg) < 2
    band = _noise(rng, (200, 200))                  # broad cloud band, 80 px wide, brightest on the axis
    yy = np.arange(200)[:, None]
    band += (0.2 * np.exp(-((yy - 100) / 40.0) ** 2)).astype(np.float32)
    c2, bg2 = F.line_contrast(band, t)
    assert c2 < 0.3 and bg2 > 1


def test_background_and_frame_level():
    rng = np.random.default_rng(6)
    t = _t(0, 20, 100, 180, 100)
    dark = _noise(rng, (200, 200))
    lit = dark + 0.1
    assert abs(F.background_level(dark, t)) < 1
    assert F.background_level(lit, t) > 5
    assert abs(F.frame_level(dark)) < 1 and F.frame_level(lit) > 5


# ----------------------------------------------------------------------------- double line

def test_double_line_side_by_side():
    tr = [_t(0, 100, 100, 400, 200), _t(0, 102, 92, 402, 192), _t(1, 100, 100, 400, 200)]
    assert F.double_lines(tr) == {0, 1}


def test_parallel_trails_far_apart_are_no_double_line():
    tr = [_t(0, 100, 100, 400, 100), _t(0, 100, 400, 400, 400), _t(0, 500, 100, 800, 100)]
    assert F.double_lines(tr) == set()


# ----------------------------------------------------------------------------- sky mask

def test_sky_mask_ground_share():
    rng = np.random.default_rng(7)
    H, W = 800, 1200
    img = _noise(rng, (H, W), 0.005) + 0.1
    yy, xx = np.mgrid[0:7, 0:7]
    psf = np.exp(-((yy - 3) ** 2 + (xx - 3) ** 2) / 2.0).astype(np.float32)
    for _ in range(1500):                            # stars only in the upper half (sky)
        y, x = rng.integers(5, H // 2 - 8), rng.integers(5, W - 8)
        img[y:y + 7, x:x + 7] += rng.uniform(0.1, 1.0) * psf
    m = F.sky_mask(img, factor=2)
    assert m is not None and 0.3 < m["sky"] < 0.7
    assert F.ground_share(_t(0, 100, 100, 600, 150), m) < 0.2          # in the sky
    assert F.ground_share(_t(0, 100, 650, 600, 700), m) > 0.8          # in the starless foreground
    assert F.ground_share(_t(0, 100, 650, 600, 700), None) is None
    assert F.sky_mask(_noise(rng, (H, W), 0.005) + 0.1, factor=2) is None   # no stars: mask ignored


# ----------------------------------------------------------------------------- star mask and star residues

def _star(img, x, y, peak, sigma=1.5):
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
    img += (peak * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * sigma ** 2))).astype(np.float32)


def test_star_mask_bright_star_masked_wider():
    rng = np.random.default_rng(7)
    img = _noise(rng, (200, 200))
    s = M.mad(img[::4, ::4])
    level = 8.0
    _star(img, 50, 50, 100 * level * s)             # 100 times above the mask level
    _star(img, 150, 150, 1.3 * level * s)           # just above it
    m = M.star_mask_from(img, level)
    bright, faint = int(m[50].sum()), int(m[150].sum())
    assert faint > 0 and bright > faint + 10
    assert M.star_radius(100) == M.STAR_R_MAX and M.star_radius(1.0) == M.STAR_R_MIN


def test_detection_mask_stays_small_halo_grows():
    """The detection uses the fixed core mask; only the star_share halo grows with brightness."""
    rng = np.random.default_rng(9)
    img = _noise(rng, (200, 200))
    s = M.mad(img[::4, ::4])
    level = 8.0
    _star(img, 50, 50, 100 * level * s)
    _star(img, 150, 150, 1.3 * level * s)
    core, halo = M.star_core_mask(img, level), M.star_mask_from(img, level)
    assert core[150].sum() > 0
    assert core[50].sum() < halo[50].sum() - 10        # bright star: halo much wider than the detection mask
    assert not (core & ~halo).any()                   # halo covers the core
    ctx = M.prepare(np.stack([img] * 3), M.Params(fwhm=2.0), log=lambda *_: None)
    assert (ctx.stars == core).all() and (ctx.star_halo == halo).all()


def test_star_mask_without_stars_is_empty():
    rng = np.random.default_rng(8)
    assert not M.star_mask_from(_noise(rng, (120, 120)), 8.0).any()


def _cluster_scene(rng, continuous):
    """Stars every 30 px along a line; residues only at the stars, or a continuous meteor over them."""
    lum = _noise(rng, (200, 300))
    stars = np.zeros(lum.shape, bool)
    t = _t(0, 20, 100, 280, 100, width=2.0)
    for x in range(35, 280, 30):
        stars[98:103, x - 2:x + 3] = True
        if not continuous:
            lum[99:102, x - 4:x + 5] += 0.3         # residue just beside the masked core
    if continuous:
        lum[99:102, 20:281] += 0.3
    return lum, stars, t


def test_star_share_cluster_residues():
    rng = np.random.default_rng(9)
    lum, stars, t = _cluster_scene(rng, continuous=False)
    noise = M.mad(lum)
    share = F.star_share(lum, t, stars, grow=3, noise=noise)
    fill = F.fill_factor(M.trail_profile(lum, t), noise)
    assert share >= 0.5 and fill < 0.5


def test_star_share_meteor_through_star_field():
    rng = np.random.default_rng(10)
    lum, stars, t = _cluster_scene(rng, continuous=True)
    noise = M.mad(lum)
    fill = F.fill_factor(M.trail_profile(lum, t), noise)
    assert fill >= 0.5                               # the rule needs both conditions: the meteor survives


def test_star_share_none_without_trail_pixels():
    rng = np.random.default_rng(11)
    lum = _noise(rng, (100, 100))
    assert F.star_share(lum, _t(0, 10, 50, 90, 50), np.ones(lum.shape, bool), grow=2) is None


def test_drift_frames_window_and_same_frame():
    tr = [_t(100, 1000, 1000, 1020, 1005), _t(104, 1020, 1010, 1040, 1015), _t(109, 1040, 1020, 1060, 1025),
          _t(400, 1000, 1000, 1020, 1005),                     # same spot, much later
          _t(100, 1030, 1000, 1050, 1005)]                     # same frame: does not count
    assert F.drift_frames(tr, 60, 30) == [2, 2, 2, 0, 2]
    assert F.drift_frames([], 60, 30) == []
