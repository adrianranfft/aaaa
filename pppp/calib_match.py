"""
Suggest a matching calibration set for a lights folder and check assignments.

Matching via EXIF: camera (required), lens, capture date (closest);
check the darks for the same ISO and exposure time.
"""

from __future__ import annotations

import re
from datetime import datetime

from aaaa_common.exif import frames_info
from aaaa_common.i18n import _


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").strip().upper())


def _date(s):
    try:
        return datetime.strptime(s[:19], "%Y:%m:%d %H:%M:%S")
    except (ValueError, TypeError):
        return None


class CalibMatcher:
    """Reads the EXIF data of the calibration sets only once (cache per path)."""

    def __init__(self, project, store):
        self.project, self.store = project, store
        self._cache = {}

    def info(self, path):
        if not path:
            return {}
        if path not in self._cache:
            try:
                self._cache[path] = frames_info(path) or {}
            except Exception:
                self._cache[path] = {}
        return self._cache[path]

    def set_info(self, cs):
        """Date of the set: flats, otherwise darks, otherwise bias."""
        for key in ("flat", "dark", "darkflat", "bias"):
            cf = getattr(cs, key)
            if cf.kind != "none" and cf.path:
                inf = self.info(cf.path)
                if inf.get("date"):
                    return inf
        return {}

    # ------------------------------------------------------------ suggestion
    def suggest(self, folder):
        """-> (CalibSet | None, reason)"""
        li = self.info(folder)
        eq = self.store.equipment
        best, best_score, why = None, None, ""
        ld = _date(li.get("date", ""))
        for cs in self.project.calib_sets:
            cam = eq.camera(cs.camera) if cs.camera else None
            lens = eq.lens(cs.lens) if cs.lens else None
            score, reasons = 0.0, []
            if li.get("model") and cam and cam.exif_model:
                if _norm(cam.exif_model) != _norm(li["model"]):
                    continue                      # other camera: never suggest
                score += 100
                reasons.append(_("Kamera"))
            if li.get("lens") and lens and lens.exif_lens:
                if _norm(lens.exif_lens) == _norm(li["lens"]):
                    score += 40
                    reasons.append(_("Objektiv"))
                else:
                    score -= 40
            sd = _date(self.set_info(cs).get("date", ""))
            if ld and sd:
                days = abs((ld - sd).total_seconds()) / 86400.0
                score += max(0.0, 30.0 - days)
                reasons.append(_("{d} Tage Abstand", d=f"{days:.0f}") if days >= 1 else _("gleiche Nacht"))
            if best_score is None or score > best_score:
                best, best_score, why = cs, score, ", ".join(reasons)
        if best_score is None or best_score <= 0:
            return None, ""                     # no match, do not guess
        return best, why

    # ------------------------------------------------------------ check
    def check(self, folder, cs):
        """-> list of warnings for the combination lights folder + calibration set."""
        if cs is None:
            return []
        warn = []
        li = self.info(folder)
        eq = self.store.equipment
        cam = eq.camera(cs.camera) if cs.camera else None
        if li.get("model") and cam and cam.exif_model and _norm(cam.exif_model) != _norm(li["model"]):
            warn.append(("Kamera passt nicht ({a} ≠ {b})", dict(a=li["model"], b=cam.exif_model)))
        if cs.dark.kind != "none" and cs.dark.path:
            di = self.info(cs.dark.path)
            if li.get("iso") and di.get("iso") and li["iso"] != di["iso"]:
                warn.append(("Darks: ISO {a} ≠ Lights ISO {b}", dict(a=di["iso"], b=li["iso"])))
            le, de = li.get("exposure") or 0, di.get("exposure") or 0
            if le and de and abs(le - de) > 0.02 * max(le, de):
                warn.append(("Darks: Belichtung {a} s ≠ Lights {b} s", dict(a=f"{de:g}", b=f"{le:g}")))
        sd = _date(self.set_info(cs).get("date", ""))
        ld = _date(li.get("date", ""))
        if sd and ld and abs((ld - sd).total_seconds()) > 3 * 86400:
            warn.append(("Kalibrierbilder {d} Tage von den Lights entfernt",
                         dict(d=f"{abs((ld - sd).total_seconds()) / 86400:.0f}")))
        return warn
