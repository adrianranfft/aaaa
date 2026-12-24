"""Fit multiplicative sky corrections in log intensity for display copies."""
import numpy as np


def _sample(path, ra, dec):
    from astropy.io import fits
    from astropy.wcs import WCS
    with fits.open(path, memmap=False) as hdus:
        data = hdus[0].data
        if data.ndim != 3 or data.shape[0] != 3:
            return {}
        _, h, w = data.shape
        sky = WCS(hdus[0].header, naxis=2).celestial
        if not sky.has_celestial:
            return {}
        x, y = sky.all_world2pix(ra, dec, 0, quiet=True)
        idx = np.flatnonzero((x >= 14) & (x < w-15) & (y >= 14) & (y < h-15))
        if not len(idx):
            return {}
        x, y = np.rint(x[idx]).astype(int), np.rint(y[idx]).astype(int)
        delta = np.arange(-12, 13, 3)
        patches = data[:, y[:, None, None]+delta[:, None], x[:, None, None]+delta]
        rgb = np.median(patches, axis=(-2, -1)).T.astype(float)
        valid = np.isfinite(rgb).all(1) & (rgb > 0).all(1)
        if not valid.any():
            return {}
        median = np.median(rgb[valid], axis=0)
        valid &= ((rgb > .25*median) & (rgb < 3*median)).all(1)
        radius = ((2*x-w+1)**2 + (2*y-h+1)**2) / (w*w+h*h)
        return {key: (np.log(value), [1., r, r*r])
                for key, value, r in zip(idx[valid], rgb[valid], radius[valid])}


def balance(paths):
    """Return one validated correction per supported panel, indexed by input order."""
    n = 40000
    grid = np.arange(n)
    ra = (grid * 137.50776405) % 360
    dec = np.degrees(np.arcsin(2*(grid+.5)/n-1))
    samples = []
    for path in paths:
        try:
            samples.append(_sample(path, ra, dec))
        except (ValueError, RuntimeError, TypeError, OSError):
            samples.append({})
    rows, differences, holdout = [], [], []
    for i, left in enumerate(samples):
        for j in range(i):
            right = samples[j]
            common = sorted(left.keys() & right.keys())
            if len(common) < 60:
                continue
            for key in common:
                row = np.zeros((len(samples), 3))
                row[i], row[j] = left[key][1], right[key][1]
                row[j] *= -1
                rows.append(row.ravel())
                differences.append(right[key][0]-left[key][0])
                holdout.append(key % 5 == 0)
    if not rows:
        return {}
    A, b, test = np.array(rows), np.array(differences), np.array(holdout)
    X, Y = A[~test], b[~test]
    weights = np.ones(len(X))
    ridge = np.diag(np.tile([.01, .5, 1.], len(samples)))
    for _ in range(7):
        weighted = X.T * weights
        coeff = np.linalg.solve(weighted @ X + ridge, weighted @ Y)
        residual = np.max(np.abs(X @ coeff-Y), axis=1)
        weights = np.minimum(1., .04 / np.maximum(residual, 1e-8))
    # Limit extrapolation and preserve the common brightness at typical radii.
    coeff = coeff.reshape(-1, 3, 3)
    active = np.any(X[:, ::3], axis=0)
    if not active.any():
        return {}
    coeff[active, 0] -= (np.array([1., .33, .16]) @ coeff[active]).mean(0)
    # Bound gain over the entire image, including unsampled corners.
    for terms in coeff:
        limits = np.vander(np.linspace(0, 1, 101), 3, increasing=True) @ terms
        terms /= max(1., abs(limits).max()/np.log(3))
    result = {}
    predicted = A[test] @ coeff.reshape(-1, 3)
    for i in np.flatnonzero(active):
        use = A[test, 3*i] != 0
        if use.sum() < 12:
            continue
        before = np.percentile(abs(b[test][use]), [50, 95])
        after = np.percentile(abs(b[test][use]-predicted[use]), [50, 95])
        if np.all(after < before):
            result[int(i)] = dict(log_gain=coeff[i].tolist(), count=int(use.sum()),
                                  before=before.tolist(), after=after.tolist())
    # Check the actual combination including any unchanged neighbours.
    for i in range(len(samples)):
        if i not in result:
            coeff[i] = 0
    actual = b[test] - A[test] @ coeff.reshape(-1, 3)
    for i, info in result.items():
        use = A[test, 3*i] != 0
        after = np.percentile(abs(actual[use]), [50, 95])
        if not np.all(after < info["before"]):
            return {}
        info["after"] = after.tolist()
    return result


def display_copy(src, dst, correction):
    from aaaa_common.imgops import read_fits, write_fits
    data, header = read_fits(src)
    _, h, w = data.shape
    x = (2*np.arange(w, dtype=np.float32)-w+1)**2
    y = (2*np.arange(h, dtype=np.float32)-h+1)**2
    radius = (y[:, None]+x) / float(w*w+h*h)
    for channel, (a, b, c) in zip(data, np.asarray(correction["log_gain"]).T):
        channel *= np.exp(a+radius*(b+c*radius))
    write_fits(dst, data, header)
