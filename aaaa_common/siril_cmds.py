"""
Siril commands as text (Siril >= 1.4) – pure functions, testable without Siril.
Each function returns a list of arguments for SirilInterface.cmd(*args).
"""

from __future__ import annotations

REJECTION = {
    "n": "keine", "p": "Perzentil", "s": "Sigma", "m": "Median", "w": "Winsorized Sigma",
    "l": "Linear Fit", "g": "Generalized ESD", "a": "MAD",
}
NORMS = ("addscale", "add", "mulscale", "mul", "none")
TRANSF = ("shift", "similarity", "affine", "homography")
INTERP = ("none", "nearest", "cubic", "lanczos4", "linear", "area")


def q(path):
    """Path for Siril: forward slashes, in quotation marks if there are spaces."""
    p = str(path).replace("\\", "/")
    return f'"{p}"' if (" " in p or "'" in p) else p


def _num(v):
    return f"{v:g}" if isinstance(v, float) else str(v)


def cd(path):
    return ["cd", q(path)]


def requires(version="1.4.0"):
    return ["requires", version]


def qopt(opt, path):
    """Option with a path value: Siril takes quotes inside `-out="..."` literally, so the whole
    token is quoted if needed (`"-out=C:/a b"`)."""
    p = str(path).replace("\\", "/")
    return f'"{opt}={p}"' if (" " in p or "'" in p) else f"{opt}={p}"


def convert(basename, out_dir, start=None, debayer=False):
    a = ["convert", basename, qopt("-out", out_dir)]
    if start:
        a.append(f"-start={int(start)}")
    if debayer:
        a.append("-debayer")
    return a


def calibrate(seq, bias=None, dark=None, flat=None, cfa=True, equalize_cfa=True,
              debayer=True, cc_dark=True, prefix="pp_", cc_sigmas=None):
    """cc_sigmas = (cold, hot) for the cosmetic correction via the master dark; 0 switches one side off."""
    a = ["calibrate", seq]
    if bias:
        a.append(f"-bias={q(bias)}")
    if dark:
        a.append(f"-dark={q(dark)}")
        if cc_dark:
            a.append("-cc=dark")
            if cc_sigmas:
                a += [_num(float(cc_sigmas[0])), _num(float(cc_sigmas[1]))]
    if flat:
        a.append(f"-flat={q(flat)}")
    if cfa and (dark or flat or bias):
        a.append("-cfa")
        if equalize_cfa and flat:
            a.append("-equalize_cfa")
    if debayer:
        a.append("-debayer")
    a.append(f"-prefix={prefix}")
    return a


def merge(seqs, out):
    return ["merge", *seqs, out]


def setfindstar(sigma=1.0, roundness=0.5, radius=10, relax=True):
    return ["setfindstar", f"-radius={int(radius)}", f"-sigma={_num(float(sigma))}",
            f"-roundness={_num(float(roundness))}", f"-relax={'on' if relax else 'off'}"]


def setref(seq, image_number):
    """image_number: 1-based as in the Siril interface."""
    return ["setref", seq, str(int(image_number))]


def register(seq, maxstars=2000, minpairs=10, transf="homography", interp="lanczos4",
             disto_file=None, layer=None, prefix="r_", two_pass=False, drizzle=None):
    """
    two_pass: Siril chooses the best reference image and only computes the transformations
              (images are then output with seqapplyreg).
    drizzle:  None or (scale, pixfrac) – Bayer drizzle on CFA data.
    """
    if transf not in TRANSF:
        raise ValueError(transf)
    if interp not in INTERP:
        raise ValueError(interp)
    maxstars = max(100, min(2000, int(maxstars)))
    a = ["register", seq, f"-prefix={prefix}", f"-transf={transf}",
         f"-minpairs={int(minpairs)}", f"-maxstars={maxstars}", f"-interp={interp}"]
    if layer is not None:
        a.append(f"-layer={int(layer)}")
    if disto_file:
        a += ["-disto=file", q(disto_file)]
    if two_pass:
        a.insert(2, "-2pass")
    elif drizzle:
        a += _drizzle(drizzle)
    return a


def _drizzle(drizzle):
    scale, pixfrac = drizzle
    return ["-drizzle", f"-scale={_num(float(scale))}", f"-pixfrac={_num(float(pixfrac))}"]


def seqapplyreg(seq, interp="lanczos4", prefix="r_", drizzle=None, framing="current"):
    a = ["seqapplyreg", seq, f"-prefix={prefix}", f"-interp={interp}", f"-framing={framing}"]
    if drizzle:
        a += _drizzle(drizzle)
    return a


WEIGHTS = ("noise", "wfwhm", "nbstars", "nbstack", "none")


def stack(seq, out, rej="w", sig_low=3.0, sig_high=3.0, norm="addscale", output_norm=True,
          rgb_equal=True, best_pct=100, weight="none"):
    if rej not in REJECTION:
        raise ValueError(rej)
    a = ["stack", seq, "rej", rej, _num(float(sig_low)), _num(float(sig_high))]
    a.append("-nonorm" if norm == "none" else f"-norm={norm}")
    if output_norm and norm != "none":
        a.append("-output_norm")
    if rgb_equal:
        a.append("-rgb_equal")
    if best_pct and best_pct < 100:
        a.append(f"-filter-wfwhm={int(best_pct)}%")
    if weight and weight != "none":
        if weight not in WEIGHTS:
            raise ValueError(weight)
        a.append(f"-weight={weight}")
    a.append("-32b")
    a.append(qopt("-out", out))
    return a


def stack_master(seq, out, norm=None):
    """Master for bias/dark (no normalisation) or flat (mul)."""
    a = ["stack", seq, "rej", "3", "3"]
    a.append("-nonorm" if norm is None else f"-norm={norm}")
    a.append(qopt("-out", out))
    return a


def platesolve_blind(order=3, nocrop=True, disto_out=None, force=True, focal_mm=None, pixel_um=None):
    """
    Solve with local Astrometry.net. If focal length and pixel size are known, it gets
    the image scale (much faster, no search over all scales);
    otherwise completely blind (position and scale).
    """
    a = ["platesolve"]
    if force:
        a.append("-force")
    if focal_mm and pixel_um:
        a += [f"-focal={float(focal_mm):.2f}", f"-pixelsize={float(pixel_um):.2f}", "-localasnet", "-blindpos"]
    else:
        a += ["-localasnet", "-blindpos", "-blindres"]
    a.append(f"-order={int(order)}")
    if nocrop:
        a.append("-nocrop")
    if disto_out:
        a.append(f"-disto={q(disto_out)}")
    return a


def subsky(method="poly", degree=1, samples=20, tolerance=1.0, smooth=0.5, dither=False, existing=False):
    """Background extraction on the loaded image (polynomial or RBF)."""
    a = ["subsky", "-rbf" if method == "rbf" else str(max(1, min(4, int(degree))))]
    if dither:
        a.append("-dither")
    a += [f"-samples={int(samples)}", f"-tolerance={_num(float(tolerance))}"]
    if method == "rbf":
        a.append(f"-smooth={_num(float(smooth))}")
    if existing:
        a.append("-existing")
    return a


def graxpert_bge(smoothing=0.5, correction="subtraction"):
    """GraXpert AI background via Siril's GraXpert Python script (Siril >= 1.4, GraXpert >= 3.0)."""
    return ["pyscript", "GraXpert-AI.py", "-bge", f"-smoothing={_num(float(smoothing))}",
            f"-correction={correction}"]


def spcc(sensor="", osc_filter="", lpf="", catalog="localgaia", whiteref=""):
    """
    Spectrophotometric colour calibration of the loaded, solved image. Names exactly as in Siril's
    SPCC lists; arguments containing spaces fully in quotation marks.
    """
    a = ["spcc"]
    for opt, val in (("-oscsensor", sensor), ("-oscfilter", osc_filter), ("-osclpf", lpf),
                     ("-whiteref", whiteref)):
        if val:
            a.append(f'"{opt}={val}"')
    if catalog:
        a.append(f"-catalog={catalog}")
    return a


def starnet(stretch=True, upscale=False):
    a = ["starnet"]
    if stretch:
        a.append("-stretch")
    if upscale:
        a.append("-upscale")
    return a


def load(path):
    return ["load", q(path)]


def save(path):
    return ["save", q(path)]


def savetif(path):
    return ["savetif", q(path)]


def autostretch_unlinked():
    return ["autostretch"]


def shared_mtf(midtones):
    return ["mtf", "0", f"{midtones:.10f}", "1"]


def findstar():
    return ["findstar"]


def close():
    return ["close"]


def to_text(args):
    return " ".join(args)
