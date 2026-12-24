"""Refine a combined equidistant cylindrical Hugin review project and check meteor features."""
import argparse
import csv
import json
import re
import subprocess
from pathlib import Path

import cv2
import numpy as np
from astropy.io import fits
from astropy.wcs import WCS

from aaaa_common.lensmodel import kabsch, radec_to_vec


def transform(path, samples):
    raw = "".join(f"{int(i)} {x} {y}\n" for i, x, y in samples)
    result = subprocess.run(["pano_trafo", path.name], cwd=path.parent, input=raw,
                            text=True, capture_output=True, check=True)
    return np.fromstring(result.stdout, sep=" ").reshape(len(samples), 2)


def measure(path, points):
    images = points[:, [0, 1, 2, 3, 4, 5]]
    coords = transform(path, images[:, [0, 2, 3, 1, 4, 5]].reshape(-1, 3)).reshape(-1, 2, 2)
    delta = coords[:, 1]-coords[:, 0]
    return np.column_stack((images[:, :2], coords[:, 0], delta, np.linalg.norm(delta, axis=1)))


def control(row):
    return "c n%d N%d x%.5f y%.5f X%.5f Y%.5f t0" % tuple(row)


def improve(old, new):
    return len(old) >= 20 and np.all(np.percentile(new, [50, 95]) < np.percentile(old, [50, 95]))


def refine(path, out, lines, points, first, count, manual):
    cross = (points[:, 0] < first) & (points[:, 1] >= first)
    raw = measure(path, points)
    # Reserve entire sky cells to avoid sharing duplicate tile observations.
    cells = np.floor(raw[:, 2:4]/150).astype(int)
    held = cross & ((cells[:, 0]+3*cells[:, 1]) % 5 == 0)
    train = ~held
    base = [s for s in lines if s.startswith(("p ", "i ", "m "))]
    base += [f"v y{i} p{i} r{i}" for i in range(first, count)] + ["v"]

    def solve(name, mask, extra):
        src = out / (name+"-input.pto")
        dst = out / (name+".pto")
        src.write_text("\n".join(base + list(map(control, points[mask])) + list(map(control, extra)))+"\n",
                       encoding="utf8")
        subprocess.run(["autooptimiser", "-n", "-o", dst.name, src.name], cwd=out,
                       capture_output=True, check=True)
        return dst, measure(dst, points)

    ref, old = solve("reference", train, [])
    keep = train & (~cross | (old[:, -1] <= 3))
    candidate, new = solve("candidate", keep, manual)
    accept = improve(old[held, -1], new[held, -1]) and improve(raw[held, -1], new[held, -1])
    final = candidate if accept else path
    report = dict(accepted=bool(accept), withheld=int(held.sum()), excluded=int(sum(train & ~keep)))
    for name, array in [("original", raw), ("reference", old), ("candidate", new)]:
        report[name] = np.percentile(array[held, -1], [50, 95]).tolist()
    for name, data in [("before", raw), ("after", new if accept else raw)]:
        values = data[cross]
        np.savetxt(out/(name+".csv"), values, delimiter=",", header="rgb,tile,x,y,dx,dy,error", fmt="%.5f")
        bad = values[values[:, -1] > 3]
        report[name+"_over3"] = len(bad)
        report[name+"_p50_p95"] = np.percentile(values[:, -1], [50, 95]).tolist()
        svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16000 8500">',
               '<rect width="100%" height="100%" fill="#102030"/>']
        for i, j, x, y, dx, dy, err in values:
            colour = "#ff6848" if err > 3 else "#76ccc0"
            svg.append(f'<path d="M{x} {y} l{dx*35} {dy*35}" stroke="{colour}" stroke-width="14">'
                       f'<title>{int(i)}/{int(j)} {err:.2f} px</title></path>')
        (out/(name+".svg")).write_text("\n".join(svg+["</svg>"]), encoding="utf8")
    return final, (new if accept else raw)[cross], report


def segments(green):
    high = green-cv2.GaussianBlur(green, (0, 0), 8)
    noise = max(float(np.median(abs(high[::8, ::8]))), 1e-8)
    scaled = cv2.GaussianBlur(high, (5, 5), 1)*(32/noise)
    lines = cv2.createLineSegmentDetector().detect(np.clip(scaled, 0, 255).astype("uint8"))[0]
    if lines is None:
        return []
    found = []
    for line in sorted(lines.reshape(-1, 2, 2), key=lambda l: -np.linalg.norm(l[0]-l[1])):
        a, b = line
        length = np.linalg.norm(b-a)
        if length < 100:
            break
        direction = (b-a)/length
        normal = np.array([-direction[1], direction[0]])
        if any(abs((line.mean(0)-mid) @ side) < 10 and abs(direction @ side) < .04 and
               np.linalg.norm(line.mean(0)-mid) < span*.6 for mid, side, span, _ in found):
            continue
        coords = a + np.arange(int(length))[:, None, None]*direction + np.arange(-12, 13)[:, None]*normal
        strip = cv2.remap(scaled, coords.astype("f"), None, cv2.INTER_LINEAR)
        profile = np.median(strip, axis=0)
        peak = int(profile.argmax())
        if not 5 <= peak <= 19 or profile[peak] < 55 or max(profile[0], profile[-1]) > profile[peak]*.5:
            continue
        ridge = coords[:, peak]
        found.append((line.mean(0), normal, length, ridge))
    return [item[-1] for item in found]


def landmark(strip):
    """Brightness centroid of the strongest sustained ridge, ignoring isolated star spikes."""
    signal = strip[:, 4:9].mean(1)-np.median(strip[:, [0, 1, -2, -1]], axis=1)
    smooth = np.convolve(np.maximum(0, np.minimum(signal, np.percentile(signal, 85))), np.ones(17)/17, "same")
    if np.median(signal) <= 0 or np.mean(signal > 0) < .8:
        return None
    centre = int(smooth.argmax())
    if centre < 9 or centre >= len(strip)-9:
        return None
    cut = strip[centre-8:centre+9]
    flux = np.maximum(0, cut-np.median(cut[:, [0, -1]]))
    if not flux.sum():
        return None
    return centre-8+np.average(np.arange(17), weights=flux.sum(1)), np.average(np.arange(13), weights=flux.sum(0))-6


def matches(observations):
    if len(observations) < 2:
        return []
    i, x, y, along, side = observations[0]
    return [[i, j, x, y, u, v] for j, u, v, s, t in observations[1:]
            if np.hypot(s-along, t-side) < 1.5]



def sky_vectors(xy, width, height, fov):
    # Astronomical RA increases to the left. Keep both spheres right-handed.
    return radec_to_vec((width/2-xy[:, 0])*fov/width, (height/2-xy[:, 1])*fov/width)


def inspect_tiles(final, files, first, master, trails, geometry):
    observations = [[] for _ in trails]
    sky, pano = [], []
    for index, file in enumerate(files, first):
        tile = fits.getdata(file)[1].astype("f")
        wcs = WCS(fits.getheader(file), naxis=2)
        h, w = tile.shape
        grid = np.mgrid[.15:.86:.175, .15:.86:.175].reshape(2, -1).T*[w, h]
        sky.extend(radec_to_vec(*wcs.all_pix2world(grid[:, 0], grid[:, 1], 0)))
        positions = transform(final, [[index, x, h-1-y] for x, y in grid])
        pano.extend(sky_vectors(positions, *geometry))
        for ridge, obs in zip(trails, observations):
            direction = ridge[1]-ridge[0]
            side = np.array([-direction[1], direction[0]])
            sample = ridge[:, None]+np.arange(-6, 7)[:, None]*side
            pixels = wcs.all_world2pix(master.all_pix2world(sample.reshape(-1, 2), 0), 0)
            if not ((pixels > 1) & (pixels < [w-2, h-2])).all():
                continue
            strip = cv2.remap(tile, pixels.reshape(*sample.shape).astype("f"), None, cv2.INTER_LINEAR)
            feature = landmark(strip)
            if feature is not None:
                s, t = feature
                x, y = wcs.all_world2pix(master.all_pix2world([ridge[0]+s*direction+t*side], 0), 0)[0]
                obs.append((index, x, h-1-y, s, t))
    rotation = kabsch(np.array(sky), np.array(pano))
    distances = np.linalg.norm(np.array(sky) @ rotation.T-pano, axis=1)
    if not np.percentile(distances, 95)*geometry[0]/np.radians(geometry[2]) < 5:
        raise ValueError("Global projection disagrees with tile orientations")
    return observations, rotation


def render_layer(data, master, rotation, geometry, trails, errors, observations, out):
    import tifffile
    width, height, fov = geometry
    mask = np.zeros(data.shape[1:], "uint8")
    rows = []
    for n, (ridge, obs) in enumerate(zip(trails, observations), 1):
        cv2.polylines(mask, [ridge.round().astype("i")], False, 255, 10)
        unit = radec_to_vec(*master.all_pix2world(ridge[:, 0], ridge[:, 1], 0)) @ rotation.T
        x = width/2-np.degrees(np.arctan2(unit[:, 1], unit[:, 0]))*width/fov
        y = height/2-np.degrees(np.arcsin(unit[:, 2]))*width/fov
        local = errors[np.hypot(errors[:, 2]-x.mean(), errors[:, 3]-y.mean()) < 400, -1]
        rows.append([n, *ridge[0], *ridge[-1], x.mean(), y.mean(), len(obs), len(matches(obs)), len(local),
                     np.percentile(local, 95) if len(local) >= 5 else ""])
    with (out/"trails.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow("id,x0,y0,x1,y1,pano_x,pano_y,tiles,controls,stars,p95".split(","))
        writer.writerows(rows)
    # Inverse map once from the panorama into the original master, bypassing facet resampling.
    mask = cv2.GaussianBlur(mask, (9, 9), 2)
    result = tifffile.memmap(out/"trail-review.tif", shape=(height, width, 4), dtype="uint16",
                             photometric="rgb", extrasamples="unassalpha")
    for start in range(0, height, 96):
        yy, xx = np.mgrid[start:min(start+96, height), :width]
        target = result[start:start+len(yy)]
        target[:] = 0
        # Only evaluate pixels in the projected neighbourhood of each candidate.
        selected = np.zeros(xx.shape, bool)
        for row in rows:
            length = np.hypot(row[1]-row[3], row[2]-row[4])
            cx, cy = row[5:7]
            radius = int(length*width/fov*.03+32)
            if start-radius <= cy <= start+96+radius:
                selected[:, max(0, int(cx)-radius):max(0, int(cx)+radius)] = True
        if not selected.any():
            continue
        rays = sky_vectors(np.c_[xx[selected], yy[selected]], *geometry) @ rotation
        ra = np.degrees(np.arctan2(rays[:, 1], rays[:, 0]))
        dec = np.degrees(np.arcsin(rays[:, 2]))
        mx, my = master.all_world2pix(ra, dec, 0)
        mapping = np.zeros((*xx.shape, 2), "f")
        mapping[selected] = np.c_[mx, my]
        alpha = cv2.remap(mask, mapping, None, cv2.INTER_LINEAR)
        alpha[~selected] = 0
        target[:, :, 3] = alpha.astype("uint16")*257
        if alpha.any():
            for channel, plane in enumerate(data):
                values = cv2.remap(plane, mapping, None, cv2.INTER_LINEAR)
                target[:, :, channel] = np.clip(values, 0, 65535)
    result.flush()


def check_rgb(files, master, trails, out):
    """Look for a continuous narrow ridge at the predicted position in each RGB stack."""
    rows = []
    for index, file in enumerate(files):
        sky = WCS(fits.getheader(file), naxis=2)
        plane = fits.getdata(file)[1].astype("f")
        h, w = plane.shape
        for n, ridge in enumerate(trails, 1):
            curve = sky.all_world2pix(master.all_pix2world(ridge, 0), 0, quiet=True)
            if not ((curve > 20) & (curve < [w-21, h-21])).all():
                continue
            tangent = np.gradient(curve, axis=0)
            side = tangent[:, ::-1]*[-1, 1]/np.linalg.norm(tangent, axis=1)[:, None]
            grid = curve[:, None]+side[:, None]*np.arange(-18, 19)[:, None]
            strip = cv2.remap(plane, grid.astype("f"), None, cv2.INTER_LINEAR)
            strip -= np.median(strip, axis=1, keepdims=True)
            noise = np.median(abs(strip)) * 1.4826
            if noise > 0:
                ratio = np.median(strip, axis=0)[10:27].max()/noise
                rows.append([n, index, ratio, int(ratio >= 3)])
    np.savetxt(out/"rgb-search.csv", np.array(rows).reshape(-1, 4), delimiter=",",
               header="trail,rgb,median_snr,review", fmt="%.5f")
    return len(rows), sum(row[-1] for row in rows)


def run(project, facets, source, out, confirmed=None, rgb=None):
    out.mkdir(exist_ok=False)
    lines = project.read_text(encoding="utf8").splitlines()
    images = [line for line in lines if line.startswith("i ")]
    files = sorted(facets.glob("*.fit"))
    first = len(images)-len(files)
    if first < 1 or not files or any(f.stem[-6:] not in line for f, line in zip(files, images[first:])):
        raise ValueError("Expected RGB followed by corresponding ordered FFFF tiles")
    header = next(line for line in lines if line.startswith("p "))
    match = re.search(r"p f2 w(\d+) h(\d+) v([\d.]+)", header)
    if not match:
        raise ValueError("Expected equirectangular project")
    geometry = int(match[1]), int(match[2]), float(match[3])
    points = np.array([[float(z[1:]) for z in l.split()[1:7]] for l in lines if l.startswith("c ")])
    lines = [re.sub(r'n"([^"]+)"', lambda m: 'n"'+(project.parent/m[1]).resolve().as_posix()+'"', l)
             if l.startswith("i ") else l for l in lines]
    manual = []
    if confirmed:
        for i, j, x, y, u, v in np.loadtxt(confirmed, delimiter=",", ndmin=2):
            if not (0 <= i < first <= j < len(images) and i.is_integer() and j.is_integer()):
                raise ValueError("Expected RGB and tile indices")
            for idx, a, b in [(i, x, y), (j, u, v)]:
                w, h = [int(s[1:]) for s in images[int(idx)].split()[1:3]]
                if not (0 <= a < w and 0 <= b < h):
                    raise ValueError("Invalid measured coordinates")
            manual.append([i, j, x, y, u, v])
        if np.any(measure(project, np.array(manual))[:, -1] > 3):
            raise ValueError("Confirmed landmarks disagree with star registration")
    final, errors, report = refine(project, out, lines, points, first, len(images), manual)
    chosen = lines if final == project else final.read_text(encoding="utf8").splitlines()
    (out/"registered.pto").write_text("\n".join(chosen)+"\n", encoding="utf8")
    master = WCS(json.loads((facets/"astrometry.json").read_text())["wcs"], naxis=2)
    data = fits.getdata(source).astype("f")
    trails = segments(data[1])
    if rgb:
        stacks = sorted(rgb.glob("P*_rgb*/700*/*_rgb_linear.fit"))
        if len(stacks) != first:
            raise ValueError("Expected one linear stack per RGB panel")
        report["rgb_checks"], report["rgb_candidates"] = check_rgb(stacks, master, trails, out)
    obs, rotation = inspect_tiles(final, files, first, master, trails, geometry)
    controls = [cp for group in obs for cp in matches(group)]
    if controls:
        residuals = measure(final, np.array(controls))
        np.savetxt(out/"landmarks.csv", np.c_[controls, residuals[:, -1]], delimiter=",",
                   header="i,j,x,y,u,v,error", fmt="%.5f")
        report["landmark_px"] = np.percentile(residuals[:, -1], [50, 95]).tolist()
    (out/"trail-check.pto").write_text("\n".join(chosen+list(map(control, controls)))+"\n", encoding="utf8")
    render_layer(data, master, rotation, geometry, trails, errors, obs, out)
    report.update(candidates=len(trails), same_source_controls=len(controls), confirmed=len(manual))
    (out/"report.json").write_text(json.dumps(report, indent=2))
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("project", "facets", "source", "out"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--confirmed", type=Path)
    parser.add_argument("--rgb", type=Path)
    run(**vars(parser.parse_args()))
