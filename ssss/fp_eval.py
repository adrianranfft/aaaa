"""
Offline evaluation of the false-positive rules on the stored difference crops of a RAW-batch run.

    python -m ssss.fp_eval <work dir> [--out <dir>] [--project <ssss_project.json>]

Reads <work dir>/state.json and <work dir>/crops/, computes the measures of ssss.fp_filters with the same
functions detection uses, applies the new rules and writes (default: <work dir>/../fp_eval, outside the
work folder so that a restarted run does not delete it):
  fp_eval.csv          one row per trail: measures, old class, new class and reason
  sheet_<group>_NN.png contact sheets per outcome (stretched colour crops with ID and values)
Read-only on the run: state, crops and originals are never modified. The reference image is not stored,
so the star-residue test (star_share) cannot be evaluated here.
"""

from __future__ import annotations

import argparse
import copy
import csv
import json
import math
import os
from dataclasses import fields

import numpy as np

from aaaa_common.imgops import luminance, mad
from ssss import fp_filters as F
from ssss import meteors as M


def load_run(work):
    with open(os.path.join(work, "state.json"), encoding="utf-8") as fh:
        st = json.load(fh)
    names = {f.name for f in fields(M.Trail)}
    trails = [M.Trail(**{k: v for k, v in d.items() if k in names})
              for b in st.get("batches", {}).values() for d in b.get("trails", [])]
    pnames = {f.name for f in fields(M.Params)}
    p = M.Params(**{k: v for k, v in st.get("fingerprint", {}).get("params", {}).items() if k in pnames})
    return trails, tuple(st["shape"]), p


def measure(t, crop_dir, fp: F.FilterParams):
    """Measures of one trail from its crop -> dict (empty if the crop is missing)."""
    try:
        cube, x0, y0, _s = M._load_crop(t, crop_dir)
    except (OSError, KeyError, ValueError):
        return {}
    ts = M._shifted(t, x0, y0)
    out = M.trail_measures(cube, ts, fp)
    out["periodic"] = bool(M.is_periodic(M.trail_profile(luminance(cube), ts)))
    return out

def sky_masks(trails, work, block=40, log=print):
    """Offline sky masks (D14) from the stored full-frame previews: one per block of `block` frames (like a
    RAW batch), from the first frame of the block that has a preview. -> {block index: mask or None}"""
    from PIL import Image
    first = {}
    for t in sorted(trails, key=lambda t: t.frame):
        pv = t.extra.get("preview")
        if pv:
            first.setdefault(t.frame // block, (pv, t.extra.get("preview_scale") or 1))
    out = {}
    for b, (pv, scale) in sorted(first.items()):
        path = pv if os.path.isabs(pv) else os.path.join(work, "previews", os.path.basename(pv))
        try:
            img = np.flipud(np.asarray(Image.open(path).convert("L"), np.float32) / 255.0)
        except OSError:
            out[b] = None
            continue
        m = F.sky_mask(img, factor=1, min_sky=0.0)
        if m is not None:
            m["scale"] = scale
        out[b] = m
    ok = [m for m in out.values() if m]
    log(f"Himmelsmasken: {len(ok)} von {len(out)} Blöcken, Himmel im Mittel "
        f"{np.mean([m['sky'] for m in ok]) if ok else 0:.0%}")
    return out


def decide(trails, shape, p: M.Params, fp: F.FilterParams):
    """New rules (order of design D9, without star residue and radiant). Sets t.cls / t.note in place."""
    H, W = shape
    border = M.limits(p).erode
    mx, my = max(p.edge_margin * W, border + 5), max(p.edge_margin * H, border + 5)

    def at_edge(x, y):
        return x < mx or y < my or x > W - 1 - mx or y > H - 1 - my

    idx = {id(t): i for i, t in enumerate(trails)}
    static = F.static_frames(trails, fp.static_radius)
    double = F.double_lines(trails, fp)
    lv = {}
    for t in trails:
        if t.extra.get("bg_level") is not None:
            lv.setdefault(t.frame, []).append(t.extra["bg_level"])
    flevel = {f: float(np.median(v)) for f, v in lv.items()}
    by_frame = {}
    for t, s in zip(trails, static):
        t.extra["static_frames"] = s
        if s < fp.static_min:
            by_frame.setdefault(t.frame, []).append(t)
    red_med = F.run_red_median(trails)
    for t, s in zip(trails, static):
        x = t.extra
        red = red_med is not None and x.get("red_share") is not None and x["red_share"] >= red_med + fp.red_offset
        strobe = x.get("peaks", 0) >= fp.strobe_min and (x.get("peak_cv") or math.inf) < fp.strobe_cv
        nb = [o for f in (t.frame - 1, t.frame + 1) for o in by_frame.get(f, []) if F.continues_along_line(t, o, fp)]
        gap = [o for f in (t.frame - 2, t.frame + 2) for o in by_frame.get(f, []) if M._gap_series(t, o)]
        e0, e1 = at_edge(t.x0, t.y0), at_edge(t.x1, t.y1)
        x["neighbour"] = bool(nb)
        x["red"] = bool(red)
        x["frame_level"] = flevel.get(t.frame)
        gs = x.get("ground_share")
        ground = gs is not None and gs >= fp.ground_max
        unsharp = x.get("contrast") is not None and x["contrast"] < fp.contrast_min
        bright = x["frame_level"] is not None and x["frame_level"] >= fp.frame_level_max
        dbl = idx[id(t)] in double
        x["rules"] = [name for name, hit in (
            ("static", s >= fp.static_min), ("ground", ground), ("unsharp", unsharp), ("bright_frame", bright),
            ("periodic", t.segments >= 3 or bool(x.get("periodic"))), ("double", dbl),
            ("strobe", strobe), ("red+neighbour/strobe", red and (nb or strobe)), ("neighbour", bool(nb)),
            ("gap", bool(gap)), ("red", red)) if hit]
        if s >= fp.static_min:
            t.cls, t.note, x["group"] = "artefakt", f"gleiche Stelle in {s} Bildern", "artefakt"
        elif ground:
            t.cls, t.note, x["group"] = "artefakt", "Vordergrund", "artefakt_vordergrund"
        elif unsharp:
            t.cls, t.note, x["group"] = "artefakt", "unscharf (Wolke/Dunst)", "artefakt_unscharf"
        elif t.segments >= 3 or x.get("periodic"):
            t.cls, t.note, x["group"] = "flugzeug", "gestrichelt/periodisch", "flugzeug_periodisch"
        elif dbl:
            t.cls, t.note, x["group"] = "flugzeug", "Doppellinie", "flugzeug_doppel"
        elif red and (nb or strobe):
            t.cls, t.note, x["group"] = "flugzeug", "rot + Nachbarbild/Blinklicht", "flugzeug_rot"
        elif nb or gap or (e0 and e1 and t.length > 0.3 * math.hypot(W, H)):
            t.cls, t.note, x["group"] = "satellit", "Nachbarbild" if (nb or gap) else "quer durchs Bild", "satellit"
        elif not (e0 and e1) and not bright:
            t.cls, t.note, x["group"] = "meteor", "", "meteor"
        elif not (e0 and e1):
            t.cls, t.note, x["group"] = "unsicher", "Bild aufgehellt", "unsicher_hell"
        else:
            t.cls, t.note, x["group"] = "unsicher", "", "unsicher"
        if strobe and t.cls not in ("flugzeug", "artefakt"):
            t.note = (t.note + "; " if t.note else "") + "Blinklicht?"
        if red and t.cls not in ("flugzeug", "artefakt"):
            t.note = (t.note + "; " if t.note else "") + "rot – Flugzeug?"
            x["group"] = x["group"] + "_rot"
    return trails


def old_classes(trails, shape, p):
    old = [copy.deepcopy(t) for t in trails]
    for t in old:
        t.extra = {}
    M.classify(old, shape, p, None, border=M.limits(p).erode)
    return [t.cls for t in old]


def _fmt(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return "" if math.isinf(v) else f"{v:.3f}"
    return v


CSV_KEYS = ["neg_ratio", "red_share", "peaks", "peak_cv", "fill", "periodic", "static_frames", "neighbour", "red",
            "contrast", "side_sigma", "bg_level", "frame_level", "ground_share"]


def write_csv(path, trails, old):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["crop", "frame", "file", "x0", "y0", "x1", "y1", "length", "width", "peak", "segments",
                    "old_cls", "new_cls", "group", "note"] + CSV_KEYS)
        for t, oc in zip(trails, old):
            w.writerow([os.path.basename(t.extra.get("crop", "")), t.frame, t.file] +
                       [f"{v:.1f}" for v in (t.x0, t.y0, t.x1, t.y1, t.length, t.width, t.peak)] +
                       [t.segments, oc, t.cls, t.extra.get("group", ""), t.note] +
                       [_fmt(t.extra.get(k)) for k in CSV_KEYS])


def _thumb(t, crop_dir, size):
    from PIL import Image
    cube, _x0, _y0, _s = M._load_crop(t, crop_dir)
    s = mad(luminance(cube)) or 1e-6
    img = np.clip(cube / (8 * s), 0, 1) ** 0.6
    img = np.flipud(np.moveaxis(img if img.shape[0] == 3 else np.repeat(img[:1], 3, 0), 0, -1))
    im = Image.fromarray((img * 255).astype(np.uint8))
    im.thumbnail((size, size))
    return im


def contact_sheets(trails, crop_dir, out_dir, group, cols=8, rows=6, size=200, label=None):
    """Write sheet_<group>_NN.png with up to cols×rows tiles each. -> list of paths"""
    from PIL import Image, ImageDraw
    paths = []
    per = cols * rows
    lab_h = 30
    for k in range(0, len(trails), per):
        page = trails[k:k + per]
        sheet = Image.new("RGB", (cols * size, rows * (size + lab_h)), (20, 20, 20))
        dr = ImageDraw.Draw(sheet)
        for j, t in enumerate(page):
            x, y = (j % cols) * size, (j // cols) * (size + lab_h)
            try:
                th = _thumb(t, crop_dir, size - 4)
                sheet.paste(th, (x + (size - th.width) // 2, y + (size - th.height) // 2))
            except (OSError, KeyError, ValueError):
                dr.text((x + 4, y + 4), "kein Crop", fill=(255, 80, 80))
            name = os.path.basename(t.extra.get("crop", "")).replace("crop_", "").replace(".fit", "")
            dr.text((x + 3, y + size), name, fill=(230, 230, 230))
            dr.text((x + 3, y + size + 13), (label or _label)(t), fill=(170, 200, 255))
        path = os.path.join(out_dir, f"sheet_{group}_{k // per + 1:02d}.png")
        sheet.save(path)
        paths.append(path)
    return paths


def _label(t):
    x = t.extra
    nr = x.get("neg_ratio")
    rs = x.get("red_share")
    return (f"st{x.get('static_frames', 0)} n{'' if nr is None else f'{nr:.2f}'} "
            f"r{'' if rs is None else f'{rs:.2f}'} p{x.get('peaks', 0)} L{t.length:.0f}")


MET, NOT = "meteor", "kein"


def load_labels(project_file):
    """User verdicts from an SSSS project -> {crop file name: MET | NOT}.

    Confirmed (key M) = meteor. A deselected, unconfirmed trail of class "meteor" was rejected in the
    meteor tab (key U) = not a meteor, as is any trail with extra["rejected"] (change ssss-strictness-levels).
    Everything else carries no verdict (other tabs start deselected)."""
    with open(project_file, encoding="utf-8") as fh:
        d = json.load(fh)
    out = {}
    for t in d.get("trails", []):
        ex = t.get("extra") or {}
        name = os.path.basename(ex.get("crop") or "")
        if not name:
            continue
        if ex.get("confirmed"):
            out[name] = MET
        elif ex.get("rejected") or (t.get("cls") == "meteor" and not t.get("selected")):
            out[name] = NOT
    return out


def score(trails, labels):
    """Per rule and per new class: how many confirmed meteors / rejected trails it hits. -> (rows, lines)"""
    lab = [(t, labels.get(os.path.basename(t.extra.get("crop", "")))) for t in trails]
    lab = [(t, v) for t, v in lab if v]
    n_met = sum(v == MET for _t, v in lab)
    n_not = len(lab) - n_met
    lines = [f"Referenz: {n_met} bestätigte Meteore, {n_not} abgewählte Spuren (Reiter Kandidaten)", "",
             "Regel (einzeln)        Meteore verloren   Fehltreffer gefangen"]
    names = ["static", "ground", "unsharp", "bright_frame", "periodic", "double", "strobe", "red+neighbour/strobe",
             "neighbour", "gap", "red"]
    for r in names:
        m = sum(v == MET and r in t.extra.get("rules", ()) for t, v in lab)
        f = sum(v == NOT and r in t.extra.get("rules", ()) for t, v in lab)
        lines.append(f"{r:<22} {m:>4} / {n_met:<10} {f:>5} / {n_not}")
    lines += ["", "Neue Klasse            bestätigte Meteore   abgewählte Spuren"]
    groups = sorted({t.extra.get("group", "?") for t, _v in lab})
    for g in groups:
        m = sum(v == MET and t.extra.get("group") == g for t, v in lab)
        f = sum(v == NOT and t.extra.get("group") == g for t, v in lab)
        lines.append(f"{g:<22} {m:>6}               {f:>5}")
    kept_m = sum(v == MET and t.cls == "meteor" for t, v in lab)
    kept_f = sum(v == NOT and t.cls == "meteor" for t, v in lab)
    lines += ["", f"Bleibt in Klasse meteor: {kept_m} von {n_met} Meteoren, {kept_f} von {n_not} Fehltreffern"]
    return lab, lines


def evaluate(work, out_dir=None, fp: F.FilterParams | None = None, log=print, sheets=True, project=None, sky=False):
    fp = fp or F.FilterParams()
    out_dir = out_dir or os.path.join(os.path.dirname(os.path.abspath(work)), "fp_eval")
    os.makedirs(out_dir, exist_ok=True)
    crop_dir = os.path.join(work, "crops")
    trails, shape, p = load_run(work)
    log(f"{len(trails)} Spuren, Bild {shape[1]}×{shape[0]}")
    old = old_classes(trails, shape, p)
    for i, t in enumerate(trails):
        t.extra.update(measure(t, crop_dir, fp))
        if (i + 1) % 200 == 0:
            log(f"  gemessen {i + 1}/{len(trails)}")
    if sky:              # star-density sky mask from the previews (D14): lost 22–25 of 65 meteors, off by default
        masks = sky_masks(trails, work, log=log)
        for t in trails:
            t.extra["ground_share"] = F.ground_share(t, masks.get(t.frame // 40))
    decide(trails, shape, p, fp)
    write_csv(os.path.join(out_dir, "fp_eval.csv"), trails, old)
    groups = {}
    for t in trails:
        groups.setdefault(t.extra.get("group", "?"), []).append(t)
    log("Alt:  " + ", ".join(f"{c} {old.count(c)}" for c in sorted(set(old))))
    log("Neu:  " + ", ".join(f"{g} {len(v)}" for g, v in sorted(groups.items())))
    if project:
        lab, lines = score(trails, load_labels(project))
        with open(os.path.join(out_dir, "fp_score.txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        for ln in lines:
            log(ln)
        if sheets:
            lost = sorted([t for t, v in lab if v == MET and t.cls != "meteor"], key=lambda t: (t.frame, t.x0))
            kept = sorted([t for t, v in lab if v == NOT and t.cls == "meteor"], key=lambda t: (t.frame, t.x0))
            lbl = lambda t: f"{t.extra.get('group', '')} {_label(t)}"
            contact_sheets(lost, crop_dir, out_dir, "ref_meteor_verloren", label=lbl)
            contact_sheets(kept, crop_dir, out_dir, "ref_fehltreffer_bleibt", label=lbl)
    if sheets:
        for g, v in groups.items():
            v.sort(key=lambda t: (t.frame, t.x0))
            contact_sheets(v, crop_dir, out_dir, g)
        top = sorted([t for t in trails if t.extra.get("neg_ratio") is not None and t.cls != "artefakt"],
                     key=lambda t: -t.extra["neg_ratio"])[:48]
        contact_sheets(top, crop_dir, out_dir, "top_neg_ratio")
    log(f"Ergebnis: {out_dir}")
    return trails, old


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("work", help="work folder of a RAW-batch run (contains state.json and crops/)")
    ap.add_argument("--out", help="output folder (default: <work>/../fp_eval)")
    ap.add_argument("--no-sheets", action="store_true", help="CSV and summary only")
    ap.add_argument("--sky", action="store_true", help="also test the star-density sky mask from the previews")
    ap.add_argument("--project", help="ssss_project.json with the user's verdicts (M / U) to score the rules")
    a = ap.parse_args(argv)
    evaluate(a.work, a.out, sheets=not a.no_sheets, project=a.project, sky=a.sky)


if __name__ == "__main__":
    main()
