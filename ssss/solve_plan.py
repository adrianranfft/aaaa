"""
Solve plan for a whole night on a fixed tripod: every frame gets a WCS.

One solution per camera setup is enough – shifted by the sidereal rotation it fits every frame of that setup –
as long as every change of the setup (camera moved, bumped, turned) is found. Three modes:
  anchors  frames in windows of 15 min / 50 frames, the frame with most stars per window solved; consecutive
           anchors compared (pose after the sidereal shift); disagreement or a star-pattern candidate between
           them -> binary search for the first frame of the new setup
  all      every frame solved; unsolvable frames derived from a solved frame of their setup
  hits     not handled here (sky_master solves the hit frames only)
Star patterns (from the detection, meteors.star_pattern) give change candidates without plate solving:
a fixed camera moves the pattern only by the slow sidereal drift.
"""

from __future__ import annotations

import json
import math
import os
import re

import numpy as np

from ssss.clear_sky import CLEAR_SOLVE_MIN, is_clouded
from ssss.sky_master import parse_time, shifted_wcs, wcs_from_header_text, wcs_to_text

MIN_STARS = 15            # fewer stars: frame counts as cloudy (no statement)
VOTE_STARS = 40           # brightest stars used for the shift
MATCH_PX = 3.0            # inlier radius
MIN_INLIERS = 0.3         # share of the smaller star list
JUMP_PX = 8.0             # deviation from the expected drift: at least this …
JUMP_REL = 0.5            # … and this share of the expected shift
WINDOW_S = 900.0          # anchor window: 15 minutes …
WINDOW_N = 50             # … or 50 frames
TRIES = 3                 # frames tried per window / per split point
CENTRE_TOL = 0.05         # degrees: same pointing (after the sidereal shift)
ROLL_TOL = 0.25           # degrees: same rotation about the optical axis (single crop solves scatter ~0.1–0.2°)
MEAN_WINDOW_S = 1800.0    # mean pose: solved frames of the setup within ±30 min …
MEAN_MAX = 9              # … at most this many, nearest in time (slow creep of the mount stays local)
MODES = ("anchors", "all", "hits")
TOL_FACTOR_CENTRE = 6.0   # measured tolerance (change ssss-setup-tolerance): factor × median difference of
TOL_FACTOR_ROLL = 6.0     # consecutive solves, never below CENTRE_TOL / ROLL_TOL
TOL_MIN_PAIRS = 4         # fewer pairs: the fixed values
TOL_MOVE = (1.5, 3.0)     # pair differences above this (centre °, roll °) are camera moves, not scatter: not measured
TOL_MAX = (0.6, 1.0)      # ceiling of the measured tolerance; below the smallest real move seen (0.7° / 0.76°)


# ----------------------------------------------------------------------------- star patterns

def pattern_shift(a, b, n=VOTE_STARS, bin_px=2.0):
    """Translation of pattern b against a by voting over all star pairs. -> (dx, dy, inlier share) or None"""
    ax, ay = np.asarray(a["x"][:n], float), np.asarray(a["y"][:n], float)
    bx, by = np.asarray(b["x"][:n], float), np.asarray(b["y"][:n], float)
    if min(len(ax), len(bx)) < MIN_STARS:
        return None
    dx = (bx[None, :] - ax[:, None]).ravel()
    dy = (by[None, :] - ay[:, None]).ravel()
    keys = np.stack([np.round(dx / bin_px), np.round(dy / bin_px)], axis=1).astype(np.int64)
    uniq, counts = np.unique(keys, axis=0, return_counts=True)
    px, py = uniq[np.argmax(counts)]
    sel = (np.abs(dx - px * bin_px) <= MATCH_PX + bin_px) & (np.abs(dy - py * bin_px) <= MATCH_PX + bin_px)
    mx, my = float(np.median(dx[sel])), float(np.median(dy[sel]))
    d = np.hypot((bx[None, :] - mx) - ax[:, None], (by[None, :] - my) - ay[:, None])
    inl = int(np.sum(d.min(axis=1) <= MATCH_PX))
    return mx, my, inl / min(len(ax), len(bx))


def pattern_steps(patterns, order):
    """
    Compare the star patterns of consecutive frames (order: frames sorted by time).
    -> (candidates: list of (frame before, frame after), cloudy: set of frames)
    Frames without pattern are skipped; cloudy frames (< MIN_STARS) are bridged.
    """
    pats = {f: patterns[f] for f in order if f in patterns}
    cloudy = {f for f, p in pats.items() if p.get("n", 0) < MIN_STARS}
    seq = [f for f in order if f in pats and f not in cloudy]
    steps = []                                  # (a, b, dt, shift or None)
    for a, b in zip(seq, seq[1:]):
        ta, tb = parse_time(pats[a].get("time")), parse_time(pats[b].get("time"))
        dt = (tb - ta).total_seconds() if ta and tb else 0.0
        s = pattern_shift(pats[a], pats[b])
        steps.append((a, b, dt, s if s and s[2] >= MIN_INLIERS else None))
    rates = [(s[0] / dt, s[1] / dt) if s and dt > 0 else None for _a, _b, dt, s in steps]
    cands = []
    for i, (a, b, dt, s) in enumerate(steps):
        if s is None:
            cands.append((a, b))
            continue
        near = [rates[j] for j in range(max(0, i - 5), min(len(steps), i + 6)) if j != i and rates[j] is not None]
        if not near or dt <= 0:
            continue
        ex = np.median(np.array(near), axis=0) * dt
        dev = math.hypot(s[0] - ex[0], s[1] - ex[1])
        if dev > max(JUMP_PX, JUMP_REL * math.hypot(*ex)):
            cands.append((a, b))
    return cands, cloudy


# ----------------------------------------------------------------------------- pose comparison

def _vec(ra, dec):
    ra, dec = np.radians(ra), np.radians(dec)
    return np.array([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)])


def _pa(c, p):
    """Position angle (radians) of p seen from c, both (ra, dec) in degrees."""
    a1, d1, a2, d2 = map(math.radians, (c[0], c[1], p[0], p[1]))
    return math.atan2(math.sin(a2 - a1) * math.cos(d2),
                      math.cos(d1) * math.sin(d2) - math.sin(d1) * math.cos(d2) * math.cos(a2 - a1))


def pose_difference(wa, ta, wb, tb, shape):
    """Frame a's WCS shifted to the time of frame b against frame b's WCS. -> (centre ° , roll °)"""
    h, w = shape
    sa = shifted_wcs(wa, (tb - ta).total_seconds())
    xs, ys = [(w - 1) / 2.0, (w - 1) / 2.0 + 0.1 * w], [(h - 1) / 2.0, (h - 1) / 2.0]
    ra1, de1 = sa.all_pix2world(xs, ys, 0)
    ra2, de2 = wb.all_pix2world(xs, ys, 0)
    v1, v2 = _vec(ra1[0], de1[0]), _vec(ra2[0], de2[0])
    centre = math.degrees(math.acos(float(np.clip(v1 @ v2, -1, 1))))
    roll = _pa((ra1[0], de1[0]), (ra1[1], de1[1])) - _pa((ra2[0], de2[0]), (ra2[1], de2[1]))
    roll = abs(math.degrees((roll + math.pi) % (2 * math.pi) - math.pi))
    return centre, roll


def measure_tolerance(diffs):
    """Setup tolerance from the solve scatter of a run (design D1 of ssss-setup-tolerance).
    diffs: [(centre °, roll °)] of consecutive solved frames. -> (centre tol °, roll tol °)"""
    diffs = [d for d in diffs if d[0] <= TOL_MOVE[0] and d[1] <= TOL_MOVE[1]]
    if len(diffs) < TOL_MIN_PAIRS:
        return CENTRE_TOL, ROLL_TOL
    c = float(np.median([d[0] for d in diffs]))
    r = float(np.median([d[1] for d in diffs]))
    return (min(TOL_MAX[0], max(CENTRE_TOL, TOL_FACTOR_CENTRE * c)),
            min(TOL_MAX[1], max(ROLL_TOL, TOL_FACTOR_ROLL * r)))


def same_setup(wa, ta, wb, tb, shape, tol=None):
    c, r = pose_difference(wa, ta, wb, tb, shape)
    tc, tr = tol or (CENTRE_TOL, ROLL_TOL)
    return c <= tc and r <= tr


def _cd(w):
    return np.array(w.wcs.cd if w.wcs.has_cd() else w.wcs.get_pc() * np.asarray(w.wcs.cdelt)[:, None], float)


def mean_pose(members, t_ref, shape, tol=None):
    """
    Mean pose of one fixed setup: every member (wcs, time) shifted to t_ref, then the median of the pointing
    (unit vectors of CRVAL) and of the CD matrix. Only for solutions with the same geometry (CRPIX, projection,
    PV terms, no SIP); every member must stay within the setup tolerance of the mean.
    -> WCS valid at t_ref, or None (fewer than 2 members, different geometry, or a member too far off)
    """
    if len(members) < 2:
        return None
    sh = [shifted_wcs(w, (t_ref - t).total_seconds()) for w, t in members]
    w0 = sh[0]
    for w in sh:
        if (list(w.wcs.ctype) != list(w0.wcs.ctype) or w.sip is not None
                or not np.allclose(w.wcs.crpix, w0.wcs.crpix, atol=0.01)
                or sorted(w.wcs.get_pv()) != sorted(w0.wcs.get_pv())):
            return None
    v = np.median([_vec(*w.wcs.crval) for w in sh], axis=0)
    v /= np.linalg.norm(v)
    m = w0.deepcopy()
    m.wcs.crval = [math.degrees(math.atan2(v[1], v[0])) % 360.0, math.degrees(math.asin(float(np.clip(v[2], -1, 1))))]
    cd = np.median([_cd(w) for w in sh], axis=0)
    if m.wcs.has_cd():
        m.wcs.cd = cd
    else:
        m.wcs.pc = cd / np.asarray(m.wcs.cdelt)[:, None]
    m.wcs.set()
    for w, t in members:
        if not same_setup(m, t_ref, w, t, shape, tol):
            return None
    return m


# ----------------------------------------------------------------------------- frame times

def exif_time(path):
    """EXIF DateTimeOriginal of a RAW as ISO text ('' if unknown)."""
    try:
        from aaaa_common.exif import read_exif
        d = read_exif(path).get("date", "")
    except Exception:  # noqa: BLE001
        return ""
    m = re.match(r"(\d{4}):(\d{2}):(\d{2})[ T](\d{2}:\d{2}:\d{2})", d or "")
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}T{m.group(4)}" if m else ""


def frame_times(sources, patterns=None):
    """{frame: time text}: from the star pattern, else EXIF (RAW) or DATE-OBS (FITS)."""
    out = {}
    for f, src in sources.items():
        t = ((patterns or {}).get(f) or {}).get("time", "")
        if not t and src:
            if src.lower().endswith((".fit", ".fits", ".fts")):
                from ssss.meteors import frame_time
                t = frame_time(src)
            else:
                t = exif_time(src)
        out[f] = t
    return out


# ----------------------------------------------------------------------------- the plan

class Plan:
    """Runs one solve plan over all frames with a sky_master.SkySolver."""

    def __init__(self, solver, sources, times, patterns=None, log=print, progress=None):
        self.sv = solver
        self.src = dict(sources)
        self.log = log
        self.progress = progress or (lambda m, f: None)
        pats = patterns or {}
        self.t = {f: parse_time(times.get(f)) for f in self.src}
        self.order = sorted((f for f in self.src if self.t[f]), key=lambda f: (self.t[f], f))
        self.untimed = sorted(f for f in self.src if not self.t[f])
        self.pos = {f: i for i, f in enumerate(self.order)}
        self.stars = {f: (pats.get(f) or {}).get("n", -1) for f in self.src}
        self.cands, self.cloudy = pattern_steps(pats, self.order) if pats else ([], set())
        self.has_patterns = bool(pats)
        self.tried = set()
        self.solves = 0
        self.unknown = []                        # (pos a, pos b): frames strictly between get no WCS
        self.tol = (CENTRE_TOL, ROLL_TOL)
        self.tol_pairs = 0
        self.clouded = {f for f in self.src if is_clouded(pats.get(f))}   # change ssss-clear-sky
        self.skipped = set()                     # clouded frames not handed to the solver

    # -------------------------------------------------------------- single frames
    def _solve(self, frames):
        """Solve frames (cached in the solver); clouded frames are never handed over. -> {frame: rec}"""
        frames = [f for f in frames if f not in self.tried]
        cl = [f for f in frames if f in self.clouded]
        if cl:
            self.skipped.update(cl)
            self.tried.update(cl)
            frames = [f for f in frames if f not in self.clouded]
        if not frames:
            return {}
        self.tried.update(frames)
        self.solves += len(frames)
        return self.sv.solve({f: self.src[f] for f in frames})

    def _rec(self, f):
        return self.sv._cached(self.src[f]) if f in self.tried else None

    def _ok(self, f):
        r = self._rec(f)
        return bool(r and r.get("solved") and r.get("wcs"))

    def _wcs(self, f):
        return wcs_from_header_text(self._rec(f)["wcs"])

    def _same(self, a, b):
        r = self._rec(a)
        return same_setup(self._wcs(a), self.t[a], self._wcs(b), self.t[b], tuple(r["shape"]), self.tol)

    def measure(self, frames):
        """Measure the setup tolerance from consecutive solved frames (in time order) and log it."""
        solved = [f for f in sorted(frames, key=lambda f: self.pos.get(f, -1)) if f in self.pos and self._ok(f)]
        diffs = [pose_difference(self._wcs(a), self.t[a], self._wcs(b), self.t[b], tuple(self._rec(a)["shape"]))
                 for a, b in zip(solved, solved[1:])]
        self.tol = measure_tolerance(diffs)
        self.tol_pairs = sum(1 for d in diffs if d[0] <= TOL_MOVE[0] and d[1] <= TOL_MOVE[1])
        scale = self._scale(solved[0]) if solved else None
        px = f" (≈ {self.tol[0] / scale:.0f} px)" if scale else ""
        moves = len(diffs) - self.tol_pairs
        src = (f"aus {self.tol_pairs} Paaren" + (f", {moves} Kamerabewegung(en) nicht mitgezählt" if moves else "")
               if self.tol_pairs >= TOL_MIN_PAIRS else "feste Werte (zu wenige Lösungen)")
        self.log(f"Aufstellungs-Toleranz: Mitte {self.tol[0]:.2f}°{px}, Drehung {self.tol[1]:.2f}° – {src}")
        return self.tol

    def _scale(self, f):
        try:
            return float(np.sqrt(abs(np.linalg.det(_cd(self._wcs(f))))))
        except Exception:  # noqa: BLE001
            return None

    def _rank(self, frames, mid):
        """Order of tries: frames with known many stars first, cloudy last, then nearest to mid."""
        return sorted(frames, key=lambda f: (f in self.clouded, f in self.cloudy, -max(self.stars.get(f, -1), 0),
                                             abs(self.pos[f] - mid)))

    def _try(self, frames, mid):
        for f in [g for g in self._rank(frames, mid) if g not in self.clouded][:TRIES]:
            self._solve([f])
            if self._ok(f):
                return f
        return None

    # -------------------------------------------------------------- anchors
    def windows(self):
        out, cur = [], []
        for f in self.order:
            if cur and (len(cur) >= WINDOW_N or (self.t[f] - self.t[cur[0]]).total_seconds() > WINDOW_S):
                out.append(cur)
                cur = []
            cur.append(f)
        if cur:
            out.append(cur)
        return out

    def _split(self, a, b):
        """Make sure every setup change between the solved frames a and b (order positions) is located."""
        pa, pb = self.pos[a], self.pos[b]
        if pb - pa <= 1:
            return
        cands = [(p, q) for p, q in self.cands
                 if pa <= self.pos[p] and self.pos[q] <= pb and (p, q) != (a, b)]
        if not cands and self._same(a, b):
            return
        if cands:                                # candidate first: solve its two frames
            p, q = cands[0]
            self._solve([x for x in (p, q) if x not in (a, b)])
            pts = [a] + [x for x in (p, q) if x not in (a, b) and self._ok(x)] + [b]
            if len(pts) > 2:
                for x, y in zip(pts, pts[1:]):
                    self._split(x, y)
                return
            self.cands = [c for c in self.cands if c != (p, q)]
            if self._same(a, b) and not [c for c in self.cands if pa <= self.pos[c[0]] and self.pos[c[1]] <= pb]:
                self.unknown.append((pa, pb))    # candidate not checkable: do not trust the frames between
                return
        inner = self.order[pa + 1:pb]
        m = self._try(inner, (pa + pb) / 2.0)
        if m is None:
            self.unknown.append((pa, pb))
            self.log(f"  Bilder {a + 1}–{b + 1}: Aufstellung nicht prüfbar (keine Lösung dazwischen) – ohne WCS")
            return
        self._split(a, m)
        self._split(m, b)

    def run_anchors(self):
        wins = self.windows()
        self.log(f"Plate-Solve-Plan (Prüfbilder): {len(self.order)} Bilder, {len(wins)} Fenster "
                 f"(je höchstens {WINDOW_S / 60:.0f} min / {WINDOW_N} Bilder)"
                 + ("" if self.has_patterns else " – keine Sternmuster aus der Erkennung, nur Prüfbilder"))
        firsts = [self._rank(w, (self.pos[w[0]] + self.pos[w[-1]]) / 2.0)[0] for w in wins]
        self._solve(firsts)                       # one Siril conversion for the first try of every window
        anchors = []
        for k, w in enumerate(wins):
            self.progress(f"Prüfbilder {k + 1}/{len(wins)}", k / max(1, len(wins)))
            f = firsts[k] if self._ok(firsts[k]) else self._try([x for x in w if x != firsts[k]],
                                                                 (self.pos[w[0]] + self.pos[w[-1]]) / 2.0)
            if f is None:
                self.log(f"  Fenster {k + 1} (Bilder {w[0] + 1}–{w[-1] + 1}): kein Prüfbild lösbar")
            else:
                anchors.append(f)
        self.measure(anchors)
        for a, b in zip(anchors, anchors[1:]):
            self._split(a, b)

    def run_all(self):
        self.log(f"Plate-Solve-Plan (alle Bilder einzeln): {len(self.order) + len(self.untimed)} Bilder")
        allf = self.order + self.untimed
        for i in range(0, len(allf), 25):
            self.progress(f"Plate-Solve {i + 1}/{len(allf)}", i / max(1, len(allf)))
            self._solve(allf[i:i + 25])
        self.measure(self.order)

    # -------------------------------------------------------------- result
    def _in_unknown(self, p):
        return any(a < p < b for a, b in self.unknown)

    def result(self):
        """-> {frame: dict(time, solved, wcs, from, setup)}"""
        solved = [f for f in self.order if self._ok(f)]
        setup, n = {}, 0
        for i, f in enumerate(solved):
            if i and not self._same(solved[i - 1], f):
                n += 1
            setup[f] = n
        self._means, self._refused = {}, set()
        out = {}
        for f in self.untimed:
            ok = self._ok(f)
            out[f] = dict(time="", solved=ok, wcs=self._rec(f)["wcs"] if ok else None, setup=None)
        for f in self.order:
            p = self.pos[f]
            d = dict(time=self.t[f].isoformat(), solved=False, wcs=None, setup=None)
            out[f] = d
            if f in setup:
                d.update(solved=True, wcs=self._rec(f)["wcs"], setup=setup[f], pose="einzeln")
                lm = self._local_mean(f, solved, setup)
                if lm is not None:
                    d.update(wcs=wcs_to_text(shifted_wcs(lm[0], (self.t[f] - lm[1]).total_seconds())), pose="mittel")
                continue
            if self._in_unknown(p):
                continue
            prev = next((g for g in reversed(solved) if self.pos[g] < p), None)
            nxt = next((g for g in solved if self.pos[g] > p), None)
            src = self._side(f, prev, nxt, setup)
            if src is None:
                continue
            lm = self._local_mean(src, solved, setup)
            if lm is not None:
                w, pose = shifted_wcs(lm[0], (self.t[f] - lm[1]).total_seconds()), "mittel"
            else:
                w, pose = shifted_wcs(self._wcs(src), (self.t[f] - self.t[src]).total_seconds()), "einzeln"
            d.update(wcs=wcs_to_text(w), setup=setup[src], pose=pose, **{"from": src})
        if self._refused:
            self.log(f"  {len(self._refused)} gelöste(s) Bild(er): Lösungen der Umgebung nicht mittelbar (andere Geometrie "
                     "oder Abweichung) – dort gilt die Einzellösung")
        return out

    def _local_mean(self, g, solved, setup):
        """Mean pose around the solved frame g: up to MEAN_MAX solved frames of its setup within ±MEAN_WINDOW_S.
        -> (WCS valid at g's time, g's time) or None"""
        tg = self.t[g]
        near = [x for x in solved if setup[x] == setup[g] and abs((self.t[x] - tg).total_seconds()) <= MEAN_WINDOW_S]
        near = sorted(sorted(near, key=lambda x: abs((self.t[x] - tg).total_seconds()))[:MEAN_MAX],
                      key=lambda x: self.pos[x])
        if len(near) < 2:
            return None
        key = (g, tuple(near))
        if key not in self._means:
            mw = mean_pose([(self._wcs(x), self.t[x]) for x in near], tg, tuple(self._rec(g)["shape"]), self.tol)
            self._means[key] = None if mw is None else (mw, tg)
            if mw is None:
                self._refused.add(g)
        return self._means[key]

    def _side(self, f, prev, nxt, setup):
        """Solved frame of f's own setup to derive from, or None."""
        p = self.pos[f]
        between = [c for c in self.cands
                   if (prev is None or self.pos[c[0]] >= self.pos[prev]) and (nxt is None or self.pos[c[1]] <= self.pos[nxt])
                   and not (c[0] in setup and c[1] in setup)]      # both frames solved: their setups decide
        if prev is not None and nxt is not None and setup[prev] == setup[nxt] and not between:
            return min((prev, nxt), key=lambda g: abs((self.t[f] - self.t[g]).total_seconds()))
        if between:                               # a candidate tells the side; inside it: unknown
            c = between[0] if len(between) == 1 else None
            if c is None or self.pos[c[0]] < p < self.pos[c[1]]:
                return None
            return prev if p <= self.pos[c[0]] else nxt
        if prev is not None and nxt is not None:  # different setups, adjacent solved frames: no frame between
            return None
        return prev if prev is not None else nxt


def setup_boundaries(res):
    """Pairs (last frame, first frame) where the setup changes, in time order. -> list"""
    seq = sorted((d["time"], f) for f, d in res.items() if d.get("setup") is not None and d.get("time"))
    return [(a, b) for (_ta, a), (_tb, b) in zip(seq, seq[1:]) if res[a]["setup"] != res[b]["setup"]]


def run_plan(solver, sources, times, patterns=None, mode="anchors", out_path=None, log=print, progress=None, candidates=()):
    """Plan over all frames. -> {frame: dict(time, solved, wcs, from, setup)}; written to out_path (JSON)."""
    pl = Plan(solver, sources, times, patterns, log, progress)
    if mode == "all":
        pl.run_all()
    else:
        pl.run_anchors()
        # Include directly solved candidate frames between anchors without another solve.
        for f in set(candidates).intersection(sources) - pl.tried:
            record = solver._cached(sources[f])
            if record and record.get("solved") and record.get("wcs"):
                pl.tried.add(f)
    res = pl.result()
    ns = sum(1 for d in res.values() if d["solved"])
    nd = sum(1 for d in res.values() if not d["solved"] and d["wcs"])
    nn = sum(1 for d in res.values() if not d["wcs"])
    setups = len({d["setup"] for d in res.values() if d["setup"] is not None})
    log(f"Plate-Solve-Plan: {ns} gelöst, {nd} über die Zeit abgeleitet, {nn} ohne Lösung, "
        f"{setups} Aufstellung(en), {pl.solves} Lösungsversuche"
        + (f", {len(pl.cands)} Sternmuster-Sprünge" if pl.has_patterns else ""))
    if pl.clouded:
        log(f"  {len(pl.clouded)} Bilder bewölkt (unter {CLEAR_SOLVE_MIN:.0%} klarer Himmel) – nicht gelöst")
    for a, b in pl.cands:
        log(f"  Sternmuster springt zwischen Bild {a + 1} und {b + 1}")
    for a, b in setup_boundaries(res):
        log(f"  Aufstellung wechselt zwischen Bild {a + 1} ({res[a]['time'][11:19]}) und {b + 1} ({res[b]['time'][11:19]})")
    if out_path:
        tmp = out_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({str(f): d for f, d in res.items()}, fh)
        os.replace(tmp, out_path)
    return res


# ----------------------------------------------------------------------------- offline re-plan (ssss-setup-tolerance)

class CacheSolver:
    """Answers from a stored wcs.json only (read-only); every other frame counts as unsolvable (design D4)."""

    def __init__(self, cache_path):
        try:
            with open(cache_path, encoding="utf-8") as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            raw = {}
        self.cache = {os.path.normcase(os.path.abspath(k)): v for k, v in raw.items()}

    def _cached(self, src):
        d = self.cache.get(os.path.normcase(os.path.abspath(src)))
        return d if d else dict(solved=False, wcs=None)

    def solve(self, sources):
        return {f: self._cached(s) for f, s in sources.items()}


def replan(input_folder, mode=None, log=None):
    """
    Plan of a project recomputed from its stored solutions, without Siril; nothing is written.
    -> dict(result, tol, pairs, boundaries, solved, derived, without, confirmed_without, mode, lines)
    """
    from ssss import project as P
    pfile = P.find(input_folder)
    if pfile is None:
        raise RuntimeError(f"Kein SSSS-Projekt gefunden: {input_folder}")
    proj = P.load(pfile)
    out_dir = os.path.dirname(pfile)
    frames = list(proj.get("frames") or [])
    srcs = {i: f for i, f in enumerate(frames)}
    pats = {}
    try:
        with open(os.path.join(out_dir, "work", "state.json"), encoding="utf-8") as fh:
            for v in json.load(fh).get("batches", {}).values():
                for k, pat in (v.get("patterns") or {}).items():
                    pats[int(k)] = pat
    except (OSError, ValueError):
        pass
    mode = mode or (proj.get("master") or {}).get("plan") or "anchors"
    if mode not in ("anchors", "all"):
        mode = "anchors"
    lines = []
    sink = log or lines.append
    sv = CacheSolver(os.path.join(out_dir, "sky", "wcs.json"))
    times = frame_times(srcs, pats)
    pl = Plan(sv, srcs, times, pats, sink)
    pl.run_all() if mode == "all" else pl.run_anchors()
    res = pl.result()
    conf = sorted({t["frame"] for t in proj.get("trails", []) if (t.get("extra") or {}).get("confirmed")})
    return dict(result=res, tol=pl.tol, pairs=pl.tol_pairs, boundaries=setup_boundaries(res), mode=mode,
                solved=sum(1 for d in res.values() if d["solved"]),
                derived=sum(1 for d in res.values() if not d["solved"] and d["wcs"]),
                without=sum(1 for d in res.values() if not d["wcs"]),
                setups=len({d["setup"] for d in res.values() if d["setup"] is not None}),
                clouded=len(pl.clouded),
                confirmed_without=[(f, os.path.basename(srcs[f])) for f in conf if f in res and not res[f]["wcs"]],
                lines=lines)


def replan_lines(r):
    """German report of replan(). -> list[str]"""
    L = [f"Plan neu berechnet aus gespeicherten Lösungen (Modus {r['mode']}, ohne Siril, nichts gespeichert)"]
    L += [ln for ln in r["lines"] if ln.startswith("Aufstellungs-Toleranz")]
    L.append(f"{r['solved']} gelöst, {r['derived']} abgeleitet, {r['without']} ohne Lösung, {r['setups']} Aufstellung(en)")
    if r.get("clouded"):
        L.append(f"{r['clouded']} Bilder bewölkt (unter {CLEAR_SOLVE_MIN:.0%} klarer Himmel) – nicht gelöst")
    res = r["result"]
    for a, b in r["boundaries"][:20]:
        L.append(f"  Aufstellung wechselt zwischen Bild {a + 1} ({res[a]['time'][11:19]}) und {b + 1} ({res[b]['time'][11:19]})")
    if len(r["boundaries"]) > 20:
        L.append(f"  … und {len(r['boundaries']) - 20} weitere Wechsel")
    cw = r["confirmed_without"]
    L.append(f"Bestätigte Meteore ohne Lösung: {len(cw)}" + (": " + ", ".join(n for _f, n in cw) if cw else ""))
    return L


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="python -m ssss.solve_plan")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("replan", help="Plan aus gespeicherten Lösungen neu berechnen (ohne Siril, schreibt nichts)")
    a.add_argument("input")
    a.add_argument("--mode", choices=("anchors", "all"))
    args = ap.parse_args(argv)
    try:
        for ln in replan_lines(replan(args.input, args.mode)):
            print(ln)
    except RuntimeError as e:
        print(f"Fehler: {e}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
