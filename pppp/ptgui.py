"""Experimental PTGui legacy text export from step 900."""
import math
import os
from pathlib import Path
import tempfile

from aaaa_common.i18n import _
from pppp.pano import _safe, panorama_data


def destination(project):
    return Path(project.pano_dir()) / (_safe(project.name) + ".pts")


def _size(path):
    from tifffile import TiffFile
    with TiffFile(path) as tif:
        page = tif.pages[0]
        if page.tags.valueof("Orientation", 1) != 1:
            raise RuntimeError(f"{path}: TIFF Orientation ≠ 1")
        return page.imagewidth, page.imagelength


def _select(files):
    for path in sorted(files, key=lambda x: not str(x).lower().endswith("_stretch.tif")):
        if Path(path).suffix.lower() in (".tif", ".tiff"):
            try:
                _size(path)
                return str(path)
            except (OSError, ValueError, IndexError):
                continue
    return None


def _matches(images, settings, directory, log):
    from pppp import wcs2pto as w

    class Reporter:
        def __call__(self, msg):
            log(msg)

        def progress(self, *_args):
            pass

    params = dict(w.DEFAULTS, radius=settings.pano_radius, points=settings.pano_points,
                  min_sep=settings.pano_min_sep, preview=False)
    if not settings.pano_auto_stars:
        params["max_stars"] = settings.pano_stars
    points, _summary = w.match_images(images, str(directory), params, Reporter(), None,
                                      w.parse_sky_limits(params["sky_limits"]))
    return points


def _valid(images, index, x, y):
    return (0 <= index < len(images) and images[index]["fits"]
            and 0 <= x < images[index]["w"] and 0 <= y < images[index]["h"])


def _publish(target, text, overwrite, cancel):
    data = text.encode("utf-8")
    handle = tempfile.NamedTemporaryFile(dir=target.parent, delete=False)
    temp = Path(handle.name)
    try:
        with handle:
            handle.write(data)
        if temp.read_bytes() != data:
            raise OSError(str(temp))
        if cancel and cancel.is_set():
            raise InterruptedError(_("Abgebrochen"))
        if overwrite:
            os.replace(temp, target)
        elif os.name == "nt":
            os.rename(temp, target)  # Windows refuses to replace an existing destination.
        else:
            os.link(temp, target)
    finally:
        temp.unlink(missing_ok=True)


def build_pts(project, store=None, panels=None, log=print, *, overwrite=False, cancel=None):
    target = destination(project)
    if target.exists() and not overwrite:
        raise FileExistsError(str(target))
    settings = project.settings
    if settings.pano_projection not in ("equirect", "cylinder"):
        raise ValueError(f"PTGui Legacy: {settings.pano_projection}")
    entries, posed, canvas = panorama_data(project, store, panels, log, select_tiff=_select,
                                           image_size=_size)
    pw, ph, angle, projection = canvas
    if min(pw, ph, angle) <= 0 or not math.isfinite(angle):
        raise ValueError(str(canvas))
    lines = ["# ptGui project file", "#-fileversion 11",
             f'p w{pw} h{ph} f{projection} v{angle:.6f} u20 n"TIFF_m"', "m g1 i0"]
    images = []
    ids = set()
    for i, e in enumerate(entries):
        panel_id = e["panel"].id
        path = e["tif"]
        w, h = e["w"], e["h"]
        if panel_id in ids or _size(path) != (w, h) or any(c in path for c in '"\r\n'):
            raise ValueError(f"{panel_id}: {path}")
        ids.add(panel_id)
        try:
            name = os.path.relpath(path, target.parent)
        except ValueError:
            name = os.path.abspath(path)
        v, r, p, y = (e[k] for k in ("v", "roll", "pitch", "yaw"))
        a, b, c = e["abc"]
        dx, dy = e["de"]
        if not 0 < v < 180 or not all(map(math.isfinite, (r, p, y, a, b, c, dx, dy))):
            raise ValueError(f"{panel_id}: PTGui Legacy – HFOV / y,p,r / a,b,c,d,e")
        lines.extend([f'#-imgfile {w} {h} "{name}"',
                      f"o f0 v{v:.8f} r{r:.8f} p{p:.8f} y{y:.8f} "
                      f"a{a:.10f} b{b:.10f} c{c:.10f} d{dx:.6f} e{dy:.6f} g0 t0"])
        images.append(dict(idx=i, path=path, name=os.path.basename(path), w=w, h=h,
                           fits=e["fits"] if "pose" in e else None))
    anchor = next((im["idx"] for im in images if im["fits"]), 0)
    lines.extend(f"v y{i} p{i} r{i}" for i in range(len(images)) if i != anchor)
    lines.append("v")
    points = []
    if len(posed) >= 2:
        try:
            points = _matches(images, settings, target.parent, log)
        except Exception as exc:
            log(f"PTGui Legacy: {exc}")
    count = 0
    for i, j, x, y, u, v in points:
        if i != j and _valid(images, i, x, y) and _valid(images, j, u, v):
            lines.append(f"c n{i} N{j} x{x:.6f} y{y:.6f} X{u:.6f} Y{v:.6f} t0")
            count += 1
    if count != len(points):
        log(_("Verworfene Kontrollpunkte: {n}", n=len(points) - count))
    if not count:
        log(_("Nur Geometrie – zu wenige gelöste Bilder oder keine gültigen Treffer."))
    _publish(target, "\n".join(lines) + "\n", overwrite, cancel)
    log(_("PTGui Legacy 11 (experimentell): {n} Bilder, {c} Kontrollpunkte. Masken manuell prüfen.",
          n=len(images), c=count))
    return str(target)
