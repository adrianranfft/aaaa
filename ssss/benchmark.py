"""
Benchmark of SSSS meteor detection against a growing reference per data set (one night, one camera).

    python -m ssss.benchmark init     <input folder> <picks folder>
    python -m ssss.benchmark withdraw <input folder> <file> [<file> ...]
    python -m ssss.benchmark apply    <input folder>
    python -m ssss.benchmark score    <input folder> [--no-sheets]
    python -m ssss.benchmark summary  <data-set list .json>

The reference `<input folder>/meteors/ssss_reference.json` holds
  picks     frames the user picked by hand ("a meteor is expected here" – uncertain, maybe incomplete),
  withdrawn picks the user removed on purpose (a later `init` does not bring them back),
  verdicts  trail verdicts "meteor" / "kein" with file, end points and geometry.
It only grows or changes by an explicit user decision. Not-reviewed trails never count as false positives.

Flow: init (picks) -> SSSS run -> apply (known verdicts into the project, backup first) -> review in SSSS
(M / U, only the open candidates remain in "Kandidaten") -> score (takes the review back, report and sheets).
No tkinter and no Siril here; the picks folder, the RAW originals and the run's work folder are only read.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import shutil
from collections import Counter
from datetime import date, datetime

from ssss import project as SP

REF_FILE = "ssss_reference.json"
BENCH_DIR = "benchmark"
VERSION = 1
MET, NOT = "meteor", "kein"
TOL_PX, TOL_WIDTHS, TOL_DEG = 20.0, 3.0, 5.0
ROLES = ("tuning", "control")


class BenchmarkError(Exception):
    """Reference or project cannot be used."""


def _today():
    return date.today().isoformat()


def _stem(name):
    return os.path.splitext(os.path.basename(name))[0].lower()


def _base(name):
    return os.path.basename(name or "").lower()


# ============================================================================= reference file
def ref_path(input_folder):
    return os.path.join(input_folder, SP.OUT_DIR, REF_FILE)


def new_ref():
    return dict(version=VERSION, picks={}, withdrawn={}, verdicts=[])


def load_ref(path):
    """Reference from file; a new empty one if the file does not exist. Raises BenchmarkError on a newer version."""
    if not os.path.isfile(path):
        return new_ref()
    try:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError) as e:
        raise BenchmarkError(f"Referenz nicht lesbar: {e}") from e
    v = d.get("version", 0)
    if not isinstance(v, int) or v > VERSION:
        raise BenchmarkError(f"Referenz-Version {v} ist neuer als diese SSSS-Version ({VERSION}).")
    for k, empty in (("picks", {}), ("withdrawn", {}), ("verdicts", [])):
        d.setdefault(k, empty)
    return d


def save_ref(path, ref):
    ref["version"] = VERSION
    ref["saved"] = datetime.now().isoformat(timespec="seconds")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(ref, fh, indent=1, ensure_ascii=False)
    os.replace(tmp, path)
    return path


# ============================================================================= picks
def init(ref, input_folder, picks_folder, today=None):
    """Add the picked frames of `picks_folder` (matched by file name without extension, case-insensitive).
    -> (added, unknown, skipped as withdrawn). Never writes into either folder."""
    today = today or _today()
    files = {}
    for f in sorted(os.listdir(input_folder)):
        if os.path.isfile(os.path.join(input_folder, f)):
            files.setdefault(_stem(f), f)
    withdrawn = {_base(k) for k in ref["withdrawn"]}
    known = {_base(k) for k in ref["picks"]}
    added, unknown, skipped, seen = [], [], [], set()
    for f in sorted(os.listdir(picks_folder)):
        if not os.path.isfile(os.path.join(picks_folder, f)) or _stem(f) in seen:
            continue
        seen.add(_stem(f))                                  # NEF and DNG of the same frame count once
        name = files.get(_stem(f))
        if name is None:
            unknown.append(f)
        elif _base(name) in withdrawn:
            skipped.append(name)
        elif _base(name) not in known:
            ref["picks"][name] = dict(source=os.path.abspath(picks_folder), added=today)
            known.add(_base(name))
            added.append(name)
    return added, unknown, skipped


def withdraw(ref, name, today=None):
    """Remove a pick on purpose and remember it. -> True if it was a pick"""
    key = next((k for k in ref["picks"] if _base(k) == _base(name) or _stem(k) == _stem(name)), None)
    ref["withdrawn"][key or os.path.basename(name)] = today or _today()
    if key is None:
        return False
    del ref["picks"][key]
    return True


# ============================================================================= project, geometry
def load_project(input_or_file):
    """-> (project file, project dict with absolute paths, trails as meteors.Trail)."""
    from ssss import meteors as M
    p = SP.find(input_or_file)
    if p is None:
        raise BenchmarkError(f"Kein SSSS-Projekt gefunden: {input_or_file}")
    try:
        d = SP.load(p)
    except SP.ProjectError as e:
        raise BenchmarkError(str(e)) from e
    return p, d, [SP.from_fields(M.Trail, t) for t in d.get("trails", [])]


def geometry(proj):
    """Geometry the trail coordinates refer to: "camera" (RAW, not registered) or "reg:<reference>"."""
    inp = proj.get("input") or {}
    kind = inp.get("kind", "")
    if kind == "raw":
        if not (proj.get("batch") or {}).get("register"):
            return "camera"
        ref = proj.get("ref_image") or (proj.get("master") or {}).get("ref") or "?"
        return "reg:" + os.path.basename(ref)
    return f"reg:{kind}:{os.path.basename(os.path.normpath(inp.get('folder') or ''))}"


# ============================================================================= matching
def _seg_dist(px, py, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    u = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / L2))
    return math.hypot(px - (x0 + u * dx), py - (y0 + u * dy))


def _angle(x0, y0, x1, y1):
    return math.degrees(math.atan2(y1 - y0, x1 - x0)) % 180.0


def _xy(o):
    if isinstance(o, dict):
        return o["x0"], o["y0"], o["x1"], o["y1"]
    return o.x0, o.y0, o.x1, o.y1


def same_line(a, b, width=0.0):
    """Midpoint of one line within max(20 px, 3 × width) of the other segment (either way round) and
    directions within 5° (direction of travel ignored)."""
    ax0, ay0, ax1, ay1 = _xy(a)
    bx0, by0, bx1, by1 = _xy(b)
    da = abs(_angle(ax0, ay0, ax1, ay1) - _angle(bx0, by0, bx1, by1))
    if min(da, 180.0 - da) > TOL_DEG:
        return False
    tol = max(TOL_PX, TOL_WIDTHS * float(width or 0.0))
    return (_seg_dist((ax0 + ax1) / 2, (ay0 + ay1) / 2, bx0, by0, bx1, by1) <= tol
            or _seg_dist((bx0 + bx1) / 2, (by0 + by1) / 2, ax0, ay0, ax1, ay1) <= tol)


def matching(t, verdicts, geom):
    """Stored verdicts that match trail t. -> list of verdict dicts"""
    f = _base(t.file)
    return [v for v in verdicts if v.get("geometry") == geom and _base(v.get("file")) == f
            and same_line(t, v, t.width)]


def verdict_of(t, verdicts, geom):
    """-> (MET | NOT | "conflict" | None, matched verdicts)"""
    m = matching(t, verdicts, geom)
    kinds = {v["verdict"] for v in m}
    if not kinds:
        return None, m
    return (kinds.pop() if len(kinds) == 1 else "conflict"), m


def _new_verdict(t, verdict, geom, source, today):
    return dict(file=os.path.basename(t.file), x0=round(t.x0, 1), y0=round(t.y0, 1), x1=round(t.x1, 1),
                y1=round(t.y1, 1), width=round(float(t.width), 2), geometry=geom, verdict=verdict,
                source=source, date=today)


# ============================================================================= exchange with the review
def user_decision(t):
    """The user's review decision for a trail (same rule as fp_eval.load_labels): confirmed = meteor,
    deselected unconfirmed class meteor or extra["rejected"] = not a meteor, anything else none."""
    if t.extra.get("confirmed"):
        return MET
    if t.extra.get("rejected") or (t.cls == "meteor" and not t.selected):
        return NOT
    return None


def collect(ref, trails, geom, today=None):
    """Take the review decisions of a project into the reference. A decision that differs from the verdict
    applied by `apply` (extra["ref_verdict"]) replaces the stored one: the newer user decision wins.
    -> dict(new=[...], changed=[...], conflicts=[...]) with the trails concerned"""
    today = today or _today()
    out = dict(new=[], changed=[], conflicts=[])
    for t in trails:
        dec = user_decision(t)
        if dec is None:
            continue
        cur, m = verdict_of(t, ref["verdicts"], geom)
        if cur == dec:
            continue
        applied = t.extra.get("ref_verdict")
        if cur is None:
            ref["verdicts"].append(_new_verdict(t, dec, geom, "review", today))
            out["new"].append(t)
        elif applied is not None and dec != applied:
            ids = {id(v) for v in m}
            ref["verdicts"] = [v for v in ref["verdicts"] if id(v) not in ids]
            ref["verdicts"].append(_new_verdict(t, dec, geom, "review", today))
            t.extra["ref_verdict"] = dec
            out["changed"].append(t)
        else:                       # stored verdict differs and was never applied to this project, or conflict
            out["conflicts"].append(t)
    return out


def apply(ref, trails, geom):
    """Write the known verdicts into the trails (in place). -> Counter of MET / NOT / open"""
    from ssss import review_tabs as RT
    n = Counter()
    for t in trails:
        v, _m = verdict_of(t, ref["verdicts"], geom)
        if v == MET:
            RT.mark_meteor(t, {})
            t.extra["ref_verdict"] = MET
        elif v == NOT:
            RT.unmark(t)
            t.extra["ref_verdict"] = NOT
        else:
            t.extra.pop("ref_verdict", None)
            v = "conflict" if v == "conflict" else "offen"
        n[v] += 1
    return n


def save_project(path, proj, trails):
    """Backup `<project>.bak`, then write the project with the changed trails. -> backup path"""
    bak = path + ".bak"
    shutil.copy2(path, bak)
    proj["trails"] = SP.trails_to_list(trails)
    SP.save(path, proj)
    return bak


# ============================================================================= scoring
def run_times(work_dir, n_frames):
    """Runtime per frame from the batch timings of a RAW-batch run. -> dict or None (unknown)"""
    st = os.path.join(work_dir, "state.json")
    if not os.path.isfile(st) or not n_frames:
        return None
    try:
        with open(st, encoding="utf-8") as fh:
            batches = [b for b in json.load(fh).get("batches", {}).values() if b.get("status") == "done"]
    except (OSError, ValueError):
        return None
    if not batches or any(not b.get("times") or b["times"].get("total") is None for b in batches):
        return None
    out = {}
    for k in ("convert", "median", "detect", "total"):
        vals = [b["times"].get(k) for b in batches]
        out[k] = None if any(v is None for v in vals) else sum(vals) / n_frames
    out["workers"] = max(int(b["times"].get("workers") or 1) for b in batches)
    return out


def figures(ref, proj, trails, geom, work_dir=None):
    """All numbers of one data set (read-only). -> dict"""
    run_files = {_base(f) for f in proj.get("frames", [])} or {_base(t.file) for t in trails}
    by_file = {}
    for t in trails:
        by_file.setdefault(_base(t.file), []).append(t)
    picks = [k for k in ref["picks"] if _base(k) in run_files]
    found, missed = [], []
    for k in sorted(picks):
        ts = by_file.get(_base(k), [])
        if any(t.cls == "meteor" for t in ts):
            found.append(k)
        else:
            missed.append((k, Counter(t.cls for t in ts)))
    met = [t for t in trails if t.cls == "meteor"]
    conf, rej, open_, confl = [], [], [], []
    for t in met:
        v, _m = verdict_of(t, ref["verdicts"], geom)
        {MET: conf, NOT: rej, None: open_}.get(v, confl).append(t)
    lost = [t for t in trails if t.cls != "meteor" and verdict_of(t, ref["verdicts"], geom)[0] == MET]
    n_frames = len(proj.get("frames", [])) or len(run_files)
    reviewed = len(conf) + len(rej)
    return dict(
        frames=n_frames, trails=len(trails), picks_total=len(ref["picks"]), picks_in_run=len(picks),
        found=found, missed=missed, hit_rate=(len(found) / len(picks)) if picks else None,
        meteor=len(met), confirmed=conf, rejected=rej, open=open_, conflicts=confl, lost=lost,
        precision=(len(conf) / reviewed) if reviewed else None,
        precision_low=(len(conf) / len(met)) if met else None,
        times=run_times(work_dir, n_frames) if work_dir else None)


def _pct(v):
    return "–" if v is None else f"{100 * v:.1f} %"


def report_lines(fig, label=""):
    f = fig
    L = [f"Datensatz: {label}" if label else "Datensatz",
         f"Bilder im Lauf: {f['frames']}, Spuren: {f['trails']}, davon Klasse Meteor: {f['meteor']}", "",
         f"Ausgewählte Bilder (Picks): {f['picks_in_run']} im Lauf"
         + (f" (von {f['picks_total']}; die übrigen liegen außerhalb des Laufs)" if f['picks_total'] != f['picks_in_run'] else ""),
         f"  gefunden: {len(f['found'])}, verpasst: {len(f['missed'])}, Trefferquote: {_pct(f['hit_rate'])}"]
    for k, cls in f["missed"]:
        what = ", ".join(f"{c} {n}" for c, n in sorted(cls.items())) or "keine Spur"
        L.append(f"    verpasst: {k} – gefunden stattdessen: {what}")
    L += ["", "Spuren der Klasse Meteor:",
          f"  bestätigt: {len(f['confirmed'])}, abgelehnt: {len(f['rejected'])}, ungeprüft: {len(f['open'])}"
          + (f", widersprüchlich: {len(f['conflicts'])}" if f["conflicts"] else ""),
          f"  Genauigkeit (geprüfte): {len(f['confirmed'])} / {len(f['confirmed']) + len(f['rejected'])} = {_pct(f['precision'])}",
          f"  Untergrenze (alle):     {len(f['confirmed'])} / {f['meteor']} = {_pct(f['precision_low'])}"
          f"  – {len(f['open'])} ungeprüft, nicht als Fehltreffer gezählt",
          f"  bestätigte Meteore außerhalb der Klasse Meteor (verloren): {len(f['lost'])}"]
    tm = f["times"]
    if tm:
        parts = ", ".join(f"{n} {tm[k]:.1f} s" for k, n in (("convert", "Konvertieren"), ("median", "Median"),
                                                              ("detect", "Erkennung")) if tm.get(k) is not None)
        L.append(f"Laufzeit pro Bild: {tm['total']:.1f} s ({parts}; {tm['workers']} Worker)")
    else:
        L.append("Laufzeit pro Bild: unbekannt (Lauf ohne gespeicherte Zeiten)")
    return L


CSV_FIELDS = ["zeit", "datensatz", "bilder", "spuren", "meteor", "picks", "gefunden", "verpasst", "trefferquote",
              "bestaetigt", "abgelehnt", "ungeprueft", "widerspruch", "verloren", "genauigkeit", "untergrenze",
              "s_pro_bild"]


def csv_row(fig, label=""):
    f = fig
    r = lambda v: "" if v is None else f"{v:.4f}"         # noqa: E731
    return dict(zeit=datetime.now().isoformat(timespec="seconds"), datensatz=label, bilder=f["frames"],
                spuren=f["trails"], meteor=f["meteor"], picks=f["picks_in_run"], gefunden=len(f["found"]),
                verpasst=len(f["missed"]), trefferquote=r(f["hit_rate"]), bestaetigt=len(f["confirmed"]),
                abgelehnt=len(f["rejected"]), ungeprueft=len(f["open"]), widerspruch=len(f["conflicts"]),
                verloren=len(f["lost"]), genauigkeit=r(f["precision"]), untergrenze=r(f["precision_low"]),
                s_pro_bild=r((f["times"] or {}).get("total")))


def _trail_box(x0, y0, x1, y1, margin):
    """Corners of a rectangle around the segment, `margin` away from it on every side."""
    dx, dy = x1 - x0, y1 - y0
    n = math.hypot(dx, dy) or 1.0
    ux, uy = dx / n * margin, dy / n * margin                # along the trail
    px, py = -uy, ux                                         # across the trail
    return [(x0 - ux + px, y0 - uy + py), (x1 + ux + px, y1 + uy + py),
            (x1 + ux - px, y1 + uy - py), (x0 - ux - px, y0 - uy - py)]


def _preview_sheet(items, out_dir, group, cols=4, size=480):
    """Sheets of frame previews for missed picks: items = [(file, preview path or None, scale, trails)].
    Each found trail gets a frame around it, so the trail itself stays visible."""
    from PIL import Image, ImageDraw
    paths, per, lab_h = [], cols * 3, 32
    for k in range(0, len(items), per):
        page = items[k:k + per]
        rows = (len(page) + cols - 1) // cols
        ims = [Image.open(p).convert("RGB") if p and os.path.isfile(p) else None for _, p, _, _ in page]
        aspect = next((im.height / im.width for im in ims if im is not None), 2 / 3)
        img_h = int(size * aspect)
        cell_h = img_h + lab_h
        sheet = Image.new("RGB", (cols * size, rows * cell_h), (20, 20, 20))
        dr = ImageDraw.Draw(sheet)
        for j, ((name, _prev, scale, ts), im) in enumerate(zip(page, ims)):
            x, y = (j % cols) * size, (j // cols) * cell_h
            if im is not None:
                ph = im.height
                f = min((size - 4) / im.width, (img_h - 4) / im.height)
                im = im.resize((max(1, int(im.width * f)), max(1, int(im.height * f))))
                d2 = ImageDraw.Draw(im)
                for t in ts:                                 # preview rows are flipped like the cutouts
                    box = _trail_box(t.x0 / scale * f, (ph - t.y0 / scale) * f,
                                     t.x1 / scale * f, (ph - t.y1 / scale) * f, 7)
                    d2.polygon(box, outline=(255, 160, 0), width=2)
                sheet.paste(im, (x + (size - im.width) // 2, y + (img_h - im.height) // 2))
            else:
                dr.rectangle([x + 2, y + 2, x + size - 3, y + img_h - 3], outline=(90, 40, 40))
                dr.text((x + size // 2, y + img_h // 2), "keine Vorschau (keine Spur im Bild)",
                        fill=(255, 80, 80), anchor="mm")
            dr.text((x + 3, y + img_h + 2), name, fill=(230, 230, 230))
            dr.text((x + 3, y + img_h + 16), ", ".join(sorted({t.cls for t in ts})) or "-", fill=(170, 200, 255))
        path = os.path.join(out_dir, f"sheet_{group}_{k // per + 1:02d}.png")
        sheet.save(path)
        paths.append(path)
    return paths


def doubt_sheets(fig, trails, out_dir):
    """Contact sheets of the open doubts only: missed picks and meteor candidates without verdict. -> paths"""
    from ssss.fp_eval import contact_sheets
    for f in os.listdir(out_dir):
        if f.startswith("sheet_") and f.endswith(".png"):
            os.remove(os.path.join(out_dir, f))
    paths = []
    if fig["missed"]:
        by_file = {}
        for t in trails:
            by_file.setdefault(_base(t.file), []).append(t)
        items = []
        for k, _cls in fig["missed"]:
            ts = by_file.get(_base(k), [])
            prev = next((t.extra.get("preview") for t in ts if t.extra.get("preview")), None)
            scale = next((int(t.extra.get("preview_scale") or 1) for t in ts if t.extra.get("preview")), 1)
            items.append((k, prev, scale, ts))
        paths += _preview_sheet(items, out_dir, "verpasste_picks")
    if fig["open"]:
        lbl = lambda t: f"#{t.id} L{t.length:.0f} w{t.width:.1f}"   # noqa: E731
        op = sorted(fig["open"], key=lambda t: (t.frame, t.x0))
        paths += contact_sheets(op, None, out_dir, "offene_kandidaten",
                                label=lambda t: f"{os.path.basename(t.file)} {lbl(t)}")
    return paths


def score(input_folder, sheets=True, log=print, today=None):
    """collect -> figures -> report, CSV history and doubt sheets in <input>/meteors/benchmark/. -> figures"""
    rp = ref_path(input_folder)
    ref = load_ref(rp)
    pfile, proj, trails = load_project(input_folder)
    geom = geometry(proj)
    ch = collect(ref, trails, geom, today)
    if ch["new"] or ch["changed"]:
        save_ref(rp, ref)
    out_dir = os.path.join(os.path.dirname(pfile), BENCH_DIR)
    os.makedirs(out_dir, exist_ok=True)
    fig = figures(ref, proj, trails, geom, work_dir=os.path.join(os.path.dirname(pfile), "work"))
    label = os.path.basename(os.path.normpath(input_folder))
    lines = [f"Aus dem Review übernommen: {len(ch['new'])} neu, {len(ch['changed'])} geändert"
             + (f", {len(ch['conflicts'])} im Widerspruch zur Referenz (nicht übernommen)" if ch["conflicts"] else "")]
    for t in ch["changed"]:
        lines.append(f"  geändert: {os.path.basename(t.file)} #{t.id} -> {user_decision(t)}")
    for t in ch["conflicts"]:
        lines.append(f"  Widerspruch: {os.path.basename(t.file)} #{t.id} (Review: {user_decision(t)})")
    lines += [""] + report_lines(fig, label)
    if sheets:
        sp = doubt_sheets(fig, trails, out_dir)
        lines.append("")
        lines.append(f"Zweifelsfälle: {len(sp)} Kontaktbogen" if sp else "Nichts offen – keine Zweifelsfälle.")
    with open(os.path.join(out_dir, "report.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    hist = os.path.join(out_dir, "history.csv")
    new = not os.path.isfile(hist)
    with open(hist, "a", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_FIELDS, delimiter=";")
        if new:
            w.writeheader()
        w.writerow(csv_row(fig, label))
    for ln in lines:
        log(ln)
    log(f"Ergebnis: {out_dir}")
    return fig


# ============================================================================= summary over data sets
def load_sets(path):
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    base = os.path.dirname(os.path.abspath(path))
    sets = d.get("sets", d) if isinstance(d, dict) else d
    out = []
    for s in sets:
        s = dict(s)
        s["folder"] = SP.to_abs(s["folder"], base)
        if s.get("role") not in ROLES:
            raise BenchmarkError(f"Rolle muss {' oder '.join(ROLES)} sein: {s.get('label') or s['folder']}")
        out.append(s)
    return out


def summary(sets):
    """One row per data set (read-only) and sums per role. -> (rows, lines)"""
    rows, missing = [], []
    for s in sets:
        label = s.get("label") or os.path.basename(s["folder"])
        try:
            ref = load_ref(ref_path(s["folder"]))
            pfile, proj, trails = load_project(s["folder"])
        except (BenchmarkError, OSError) as e:
            missing.append((label, str(e)))
            continue
        fig = figures(ref, proj, trails, geometry(proj), work_dir=os.path.join(os.path.dirname(pfile), "work"))
        rows.append((s, label, fig))
    head = f"{'Datensatz':<24}{'Rolle':<9}{'Qualität':<10}{'Picks':>6}{'gef.':>6}{'Treffer':>9}" \
           f"{'Met.':>6}{'best.':>6}{'abgel.':>7}{'offen':>6}{'Genauigk.':>11}{'s/Bild':>8}"
    L = [head, "-" * len(head)]

    def line(name, role, qual, picks, found, met, conf, rej, op, sec):
        hr = _pct(found / picks if picks else None)
        pr = _pct(conf / (conf + rej) if conf + rej else None)
        return (f"{name:<24}{role:<9}{qual:<10}{picks:>6}{found:>6}{hr:>9}{met:>6}{conf:>6}{rej:>7}{op:>6}"
                f"{pr:>11}{('–' if sec is None else f'{sec:.1f}'):>8}")

    for s, label, f in rows:
        L.append(line(label, s["role"], str(s.get("quality", "")), f["picks_in_run"], len(f["found"]), f["meteor"],
                      len(f["confirmed"]), len(f["rejected"]), len(f["open"]), (f["times"] or {}).get("total")))
    for role in ROLES:
        rr = [f for s, _l, f in rows if s["role"] == role]
        if rr:
            L.append(line(f"Summe {role}", "", "", sum(f["picks_in_run"] for f in rr),
                          sum(len(f["found"]) for f in rr), sum(f["meteor"] for f in rr),
                          sum(len(f["confirmed"]) for f in rr), sum(len(f["rejected"]) for f in rr),
                          sum(len(f["open"]) for f in rr), None))
    for label, why in missing:
        L.append(f"fehlt: {label} – {why}")
    return rows, L


# ============================================================================= command line
def _run_shape(work_dir):
    try:
        with open(os.path.join(work_dir, "state.json"), encoding="utf-8") as fh:
            shape = json.load(fh).get("shape")
    except (OSError, ValueError):
        return None
    return tuple(shape) if shape else None


def _whatif_setup(input_folder):
    """Stored run for a what-if: (project, trails, shape, params, geometry, reference copy with the latest
    review taken in). Nothing is written."""
    import copy
    from dataclasses import fields
    from ssss import meteors as M
    pfile, proj, trails = load_project(input_folder)
    work_dir = os.path.join(os.path.dirname(pfile), "work")
    shape = _run_shape(work_dir)
    if not shape:
        raise BenchmarkError(f"Bildgröße des Laufs unbekannt (keine {os.path.join(work_dir, 'state.json')})")
    names = {f.name for f in fields(M.Params)}
    p = M.Params(**{k: v for k, v in (proj.get("params") or {}).items() if k in names})
    geom = geometry(proj)
    ref = copy.deepcopy(load_ref(ref_path(input_folder)))
    collect(ref, trails, geom)                                    # in memory only, never saved here
    return proj, trails, shape, p, geom, ref


def _unconfirmed_copy(trails):
    """Copy as in a new run: the confirmation would protect the class; the verdicts stay in the reference."""
    import copy
    tr = copy.deepcopy(trails)
    for t in tr:
        for k in ("confirmed", "rejected", "picked", "manual_cls"):
            t.extra.pop(k, None)
    return tr


def whatif_levels(input_folder, levels=None):
    """
    Figures of the stored run and of every strictness level (change ssss-strictness-levels), re-classified in
    memory like a new run. Nothing is written.
    -> dict(stored=figures, levels={level: dict(fig=figures, removed={confirmed, rejected, open})})
    """
    from ssss import fp_filters as F
    from ssss import meteors as M
    proj, trails, shape, p, geom, ref = _whatif_setup(input_folder)
    out = dict(stored=figures(ref, proj, trails, geom), levels={})
    for level in levels or F.LEVEL_NAMES:
        tr = _unconfirmed_copy(trails)
        M.classify_level(tr, shape, p, level)
        rem = dict(confirmed=0, rejected=0, open=0)
        for t, n in zip(trails, tr):
            if t.cls == "meteor" and n.cls != "meteor":
                key = {MET: "confirmed", NOT: "rejected", None: "open"}.get(verdict_of(t, ref["verdicts"], geom)[0])
                if key:
                    rem[key] += 1
        out["levels"][level] = dict(fig=figures(ref, proj, tr, geom), removed=rem)
    return out


def levels_lines(w, label=""):
    """German side-by-side table of whatif_levels(). -> list[str]"""
    cols = [("gespeichert", w["stored"], None)] + [(k, v["fig"], v["removed"]) for k, v in w["levels"].items()]
    rows = (("Klasse Meteor", lambda f, r: f["meteor"]),
            ("  bestätigt", lambda f, r: len(f["confirmed"])),
            ("  abgelehnt", lambda f, r: len(f["rejected"])),
            ("  ungeprüft", lambda f, r: len(f["open"])),
            ("aussortiert: abgelehnte", lambda f, r: "–" if r is None else r["rejected"]),
            ("aussortiert: ungeprüfte", lambda f, r: "–" if r is None else r["open"]),
            ("aussortiert: bestätigte (verloren)", lambda f, r: "–" if r is None else r["confirmed"]),
            ("Picks gefunden", lambda f, r: f"{len(f['found'])}/{f['picks_in_run']}"),
            ("Genauigkeit (geprüfte)", lambda f, r: _pct(f["precision"])))
    L = [f"Strenge-Stufen: {label}" if label else "Strenge-Stufen", ""]
    L.append(f"{'':36}" + "".join(f"{c:>14}" for c, _f, _r in cols))
    for name, fn in rows:
        L.append(f"{name:36}" + "".join(f"{str(fn(f, r)):>14}" for _c, f, r in cols))
    L += ["", "Neu eingeordnet wie bei einer neuen Erkennung (Bestätigungen geschützt nur im Review). Nichts gespeichert."]
    return L


def whatif(input_folder, fp=None):
    """
    Re-classify a stored run in memory with the current rules (change ssss-drifting-star-residues) and compare.
    The review stored in the project is applied to an in-memory copy of the reference first, so the figures
    reflect the latest review. Nothing is written. fp: ssss.fp_filters.FilterParams (default values).
    -> dict(stored=figures, off=figures with the drifting rule off, new=figures, moved={confirmed, rejected, open})
    """
    from dataclasses import replace
    from ssss import fp_filters as F
    from ssss import meteors as M
    fp = fp or F.FilterParams()
    proj, trails, shape, p, geom, ref = _whatif_setup(input_folder)

    def reclassified(fpx):
        tr = _unconfirmed_copy(trails)
        M.classify(tr, shape, p, None, border=M.limits(p).erode, fp=fpx)
        return tr
    new = reclassified(fp)
    off = reclassified(replace(fp, drift_min=0))
    out = dict(stored=figures(ref, proj, trails, geom), off=figures(ref, proj, off, geom),
               new=figures(ref, proj, new, geom), moved=dict(confirmed=0, rejected=0, open=0))
    for t, o, n in zip(trails, off, new):
        if t.cls != "meteor" or o.cls != "meteor" or n.cls == "meteor":
            continue                                              # only what the drifting rule moved out
        v, _m = verdict_of(t, ref["verdicts"], geom)
        key = {MET: "confirmed", NOT: "rejected", None: "open"}.get(v)
        if key:
            out["moved"][key] += 1
    return out


def whatif_lines(w, label=""):
    """German side-by-side table of whatif(). -> list[str]"""
    cols = (("gespeichert", w["stored"]), ("neu, ohne Regel", w["off"]), ("neu, mit Regel", w["new"]))
    rows = (("Klasse Meteor", lambda f: f["meteor"]),
            ("  bestätigt", lambda f: len(f["confirmed"])),
            ("  abgelehnt", lambda f: len(f["rejected"])),
            ("  ungeprüft", lambda f: len(f["open"])),
            ("verloren (bestätigt, nicht Meteor)", lambda f: len(f["lost"])),
            ("Picks gefunden", lambda f: f"{len(f['found'])}/{f['picks_in_run']}"),
            ("Genauigkeit (geprüfte)", lambda f: _pct(f["precision"])))
    L = [f"Was-wäre-wenn: {label}" if label else "Was-wäre-wenn", ""]
    L.append(f"{'':36}" + "".join(f"{c:>18}" for c, _ in cols))
    for name, fn in rows:
        L.append(f"{name:36}" + "".join(f"{str(fn(f)):>18}" for _, f in cols))
    m = w["moved"]
    L += ["", "Von der Regel „Sternreste – wandert mit dem Himmel“ aus der Klasse Meteor genommen:",
          f"  abgelehnte: {m['rejected']}, ungeprüfte: {m['open']}, bestätigte: {m['confirmed']}",
          "", "Nichts gespeichert."]
    return L


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m ssss.benchmark", description=__doc__.strip().splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("init", help="Picks aus einem Ordner ausgewählter Bilder übernehmen")
    a.add_argument("input")
    a.add_argument("picks")
    a = sub.add_parser("withdraw", help="Picks bewusst entfernen")
    a.add_argument("input")
    a.add_argument("files", nargs="+")
    a = sub.add_parser("apply", help="bekannte Urteile ins SSSS-Projekt schreiben (SSSS vorher schließen)")
    a.add_argument("input")
    a = sub.add_parser("score", help="Review übernehmen, Lauf bewerten, Zweifelsfälle ausgeben")
    a.add_argument("input")
    a.add_argument("--no-sheets", action="store_true")
    a = sub.add_parser("whatif", help="gespeicherten Lauf mit den aktuellen Regeln neu einstufen (schreibt nichts)")
    a.add_argument("input")
    a.add_argument("--radius", type=float, help="Sternreste: Abstand der Mittelpunkte in px")
    a.add_argument("--window", type=int, help="Sternreste: ± Bilder")
    a.add_argument("--min", type=int, dest="min_frames", help="Sternreste: andere Bilder mindestens (0 = aus)")
    a.add_argument("--max-len", type=float, help="Sternreste: höchstens so lang in px")
    a.add_argument("--min-peak", type=float, help="Sternreste: mindestens so hell (Spitzenwert)")
    a.add_argument("--stufe", choices=("vorsichtig", "normal", "streng"), help="nur diese Strenge-Stufe")
    a.add_argument("--stufen", action="store_true", help="alle drei Strenge-Stufen nebeneinander")
    a = sub.add_parser("summary", help="Übersicht über mehrere Datensätze")
    a.add_argument("sets")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "summary":
            for ln in summary(load_sets(args.sets))[1]:
                print(ln)
            return 0
        if args.cmd == "whatif" and (args.stufe or args.stufen):
            label = os.path.basename(os.path.normpath(args.input))
            for ln in levels_lines(whatif_levels(args.input, [args.stufe] if args.stufe else None), label):
                print(ln)
            return 0
        if args.cmd == "whatif":
            from dataclasses import replace
            from ssss import fp_filters as F
            fp = F.FilterParams()
            for k, v in (("drift_radius", args.radius), ("drift_window", args.window),
                         ("drift_min", args.min_frames), ("drift_max_len", args.max_len),
                         ("drift_min_peak", args.min_peak)):
                if v is not None:
                    fp = replace(fp, **{k: v})
            print(f"Sternreste: Radius {fp.drift_radius:g} px, ±{fp.drift_window} Bilder, "
                  f"mindestens {fp.drift_min} andere Bilder, höchstens {fp.drift_max_len:g} px lang, "
                  f"Spitzenwert mindestens {fp.drift_min_peak:g}")
            for ln in whatif_lines(whatif(args.input, fp), os.path.basename(os.path.normpath(args.input))):
                print(ln)
            return 0
        rp = ref_path(args.input)
        if args.cmd == "score":
            score(args.input, sheets=not args.no_sheets)
            return 0
        ref = load_ref(rp)
        if args.cmd == "init":
            added, unknown, skipped = init(ref, args.input, args.picks)
            save_ref(rp, ref)
            print(f"{len(added)} Picks übernommen, {len(ref['picks'])} insgesamt")
            for f in unknown:
                print(f"  unbekannt (nicht im Eingangsordner): {f}")
            for f in skipped:
                print(f"  übersprungen (zurückgezogen): {f}")
        elif args.cmd == "withdraw":
            for f in args.files:
                print(("zurückgezogen: " if withdraw(ref, f) else "war kein Pick, gemerkt: ") + f)
            save_ref(rp, ref)
        elif args.cmd == "apply":
            pfile, proj, trails = load_project(args.input)
            n = apply(ref, trails, geometry(proj))
            bak = save_project(pfile, proj, trails)
            print(f"Urteile übertragen: {n[MET]} Meteor, {n[NOT]} kein Meteor, {n['offen']} offen"
                  + (f", {n['conflict']} widersprüchlich" if n["conflict"] else ""))
            print(f"Sicherung: {bak}")
            print("Projekt in SSSS neu öffnen; im Reiter „Kandidaten“ stehen nur noch die offenen Spuren.")
    except BenchmarkError as e:
        print(f"Fehler: {e}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
