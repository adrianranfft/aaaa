"""
WWWW pipeline: standard OSC preprocessing (as Siril's OSC_Preprocessing*.ssf) with a wide-field
reference solve.

masters -> calibrate lights -> setref -> solve reference (distortion.wcs) -> register -disto=file
-> stack (reference framing) -> copy reference WCS into the stack -> result_<livetime>s.fit

All Siril commands go through a SirilRunner; with DryRunner the sequence runs without Siril.
"""

from __future__ import annotations

import glob
import os
import shutil
import time
from dataclasses import dataclass

from aaaa_common import siril_cmds as C
from aaaa_common.i18n import _
from aaaa_common.imgops import is_dummy
from aaaa_common.project import list_images
from aaaa_common.siril_adapter import Cancelled, SirilRunner, find_output, seq_files

PROCESS = "process"
MASTERS = "masters"
DISTO_FILE = "distortion.wcs"
REF_SOLVED = "reference_solved"
STACK_OUT = "result"
# sequences WWWW writes into process/ (removed before a new run)
OWN_SEQS = ("bias_", "dark_", "flat_", "pp_flat_", "light_", "pp_light_", "r_pp_light_")


@dataclass(frozen=True)
class Variant:
    key: str
    label: str          # German UI text (translated through i18n)
    folders: tuple      # required subfolders of the stack folder


VARIANTS = (
    Variant("lights", "Ohne DBF · nur Lights", ("lights",)),
    Variant("dbf", "Mit DBF · Darks, Bias und Flats", ("lights", "darks", "biases", "flats")),
    Variant("no_dark", "Mit Flats und Bias · ohne Darks", ("lights", "biases", "flats")),
    Variant("no_flat", "Ohne Flats · nur Darks", ("lights", "darks")),
)
VARIANT_BY_KEY = {v.key: v for v in VARIANTS}


@dataclass
class Settings:
    variant: str = "lights"
    disto_source: str = "solve"     # solve | profile
    profile_wcs: str = ""           # DDDD profile .wcs for disto_source == "profile"
    focal_mm: float = 0.0           # manual override, 0 = automatic
    pixel_um: float = 0.0           # manual override, 0 = automatic
    ref_mode: str = "middle"        # middle | first | number
    ref_number: int = 1
    sip_order: int = 3
    include_sip: bool = False       # copy SIP terms into the stack (design D5, unverified)


# =============================================================================
# folders
# =============================================================================

def _images(folder):
    return list_images(folder) if os.path.isdir(folder) else []


def detect_variant(stack_dir):
    """Variant matching the subfolders with images (the one needing the most folders wins)."""
    have = {f for f in ("lights", "darks", "biases", "flats") if _images(os.path.join(stack_dir, f))}
    fitting = [v for v in VARIANTS if set(v.folders) <= have]
    return max(fitting, key=lambda v: len(v.folders)).key if fitting else "lights"


def check_folders(stack_dir, variant_key):
    """-> {folder: [files]} of the variant's folders. Raises ValueError naming the first missing folder."""
    variant = VARIANT_BY_KEY[variant_key]
    out = {}
    for folder in variant.folders:
        d = os.path.join(stack_dir, folder)
        if not os.path.isdir(d):
            raise ValueError(_("Der benötigte Ordner fehlt: {d}", d=d))
        files = _images(d)
        need = 2 if folder == "lights" else 1
        if len(files) < need:
            raise ValueError(_("{d} braucht mindestens {n} Bilddatei(en).", d=d, n=need))
        out[folder] = files
    return out


def reference_index(n, mode="middle", number=1):
    """1-based reference frame of a sequence with n frames."""
    if n < 1:
        raise ValueError("empty sequence")
    if mode == "first":
        return 1
    if mode == "number":
        return max(1, min(n, int(number)))
    return (n + 1) // 2


def result_name(livetime):
    return f"result_{int(round(livetime))}s.fit" if livetime and livetime > 0 else "result.fit"


def free_name(path):
    """path, or path with _2, _3 … if it exists (an earlier result is never overwritten)."""
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    i = 2
    while os.path.exists(f"{base}_{i}{ext}"):
        i += 1
    return f"{base}_{i}{ext}"


def clean_process(process_dir):
    """Remove the sequences and files of an earlier WWWW run from process/ (nothing else)."""
    if not os.path.isdir(process_dir):
        return
    for seq in OWN_SEQS:
        for f in seq_files(process_dir, seq) + glob.glob(os.path.join(process_dir, f"{seq}.seq")) + \
                glob.glob(os.path.join(process_dir, f"{seq}_conversion.txt")):
            os.remove(f)
    for name in (DISTO_FILE, REF_SOLVED + ".fit", STACK_OUT + ".fit"):
        p = os.path.join(process_dir, name)
        if os.path.exists(p):
            os.remove(p)


def read_livetime(path):
    from astropy.io import fits
    try:
        h = fits.getheader(path)
    except (OSError, ValueError):
        return 0.0
    for k in ("LIVETIME", "EXPTIME"):
        try:
            v = float(h.get(k, 0) or 0)
        except (TypeError, ValueError):
            v = 0.0
        if v > 0:
            return v
    return 0.0


# =============================================================================
# pipeline
# =============================================================================

class WidefieldPipeline:
    """One run on one stack folder."""

    def __init__(self, runner: SirilRunner, stack_dir, settings: Settings, log=None, store=None):
        self.store = store              # DDDD profile store for the automatic image scale
        self.r = runner
        self.dir = os.path.abspath(stack_dir)
        self.s = settings
        self.log = log or runner.log
        self.process = os.path.join(self.dir, PROCESS)
        self.masters = os.path.join(self.dir, MASTERS)

    def progress(self, msg, frac):
        self.r.progress(msg, frac)

    def _dry(self):
        from aaaa_common.siril_adapter import DryRunner
        return isinstance(self.r, DryRunner)

    # ------------------------------------------------------------ checks
    def check(self):
        sources = check_folders(self.dir, self.s.variant)
        if self.s.disto_source == "profile":
            if not self.s.profile_wcs or not os.path.isfile(self.s.profile_wcs):
                raise ValueError(_("Kein DDDD-Objektivprofil mit Verzeichnung (.wcs) gewählt."))
        return sources

    # ------------------------------------------------------------ steps
    # Siril commands use paths relative to the stack folder (as the standard scripts do): Siril takes
    # quotes inside options like -out="…" literally, and stack folders often contain spaces.
    def _master(self, folder, base, name, norm=None):
        self.r.run(C.cd(os.path.join(self.dir, folder)))
        self.r.run(C.convert(base, f"../{PROCESS}"))
        self.r.run(C.cd(self.process))
        self.r.run(C.stack_master(base, f"../{MASTERS}/{name}", norm), f"Master {folder}")
        return self._found_master(name)

    def _found_master(self, name):
        if not find_output(os.path.join(self.masters, name)):
            raise RuntimeError(_("Master nicht erstellt: {f}", f=name))
        return f"../{MASTERS}/{name}"

    def build_masters(self):
        folders = VARIANT_BY_KEY[self.s.variant].folders
        os.makedirs(self.masters, exist_ok=True)
        m = {}
        if "biases" in folders:
            m["bias"] = self._master("biases", "bias_", "bias_stacked")
        if "flats" in folders:
            out = f"../{MASTERS}/pp_flat_stacked"
            self.r.run(C.cd(os.path.join(self.dir, "flats")))
            self.r.run(C.convert("flat_", f"../{PROCESS}"))
            self.r.run(C.cd(self.process))
            if m.get("bias"):
                self.r.run(C.calibrate("flat_", bias=m["bias"], cfa=False, debayer=False, prefix="pp_"))
                self.r.run(C.stack_master("pp_flat_", out, norm="mul"), "Master flats")
            else:
                self.r.run(C.stack_master("flat_", out, norm="mul"), "Master flats")
            m["flat"] = self._found_master("pp_flat_stacked")
        if "darks" in folders:
            m["dark"] = self._master("darks", "dark_", "dark_stacked")
        return m

    def calibrate_lights(self, masters):
        self.r.run(C.cd(os.path.join(self.dir, "lights")))
        self.r.run(C.convert("light_", f"../{PROCESS}"), "Lights konvertiert")
        self.r.run(C.cd(self.process))
        dark = masters.get("dark")
        self.r.run(C.calibrate("light_", bias=None if dark else masters.get("bias"), dark=dark,
                               flat=masters.get("flat"), prefix="pp_"), "Lights kalibriert")
        frames = seq_files(self.process, "pp_light_")
        if len(frames) < 2:
            raise RuntimeError(_("Zu wenige kalibrierte Lights ({n}).", n=len(frames)))
        return frames

    def resolve_scale(self, light_file, ref_file):
        from wwww.scale import describe, resolve_scale
        g = resolve_scale(light_file, ref_file, self.store, self.s.focal_mm, self.s.pixel_um)
        self.log(_("Maßstab: {d}", d=describe(g)))
        return g

    def _solve(self, ref_file, focal_mm, pixel_um, own_disto):
        self.r.run(C.cd(self.process))
        self.r.run(C.load(ref_file))
        self.r.run(C.platesolve_blind(order=self.s.sip_order, nocrop=True,
                                      disto_out=DISTO_FILE if own_disto else None,
                                      focal_mm=focal_mm, pixel_um=pixel_um), "Referenzbild gelöst")
        self.r.run(C.save(REF_SOLVED))
        self.r.run(C.close())

    def solve_reference(self, ref_file, scale=None):
        """
        Solve with the determined scale; if it is unknown or the solve fails, solve blind over all scales
        (-blindres, slower). -> (solved reference path or None, distortion file or None)
        """
        own_disto = self.s.disto_source == "solve"
        disto = os.path.join(self.process, DISTO_FILE) if own_disto else None
        out = os.path.join(self.process, REF_SOLVED)
        attempts = []
        if scale is not None and scale.known:
            attempts.append((scale.focal_mm, scale.pixel_um))
        else:
            self.log(_("Maßstab unbekannt – Referenzbild wird blind über alle Maßstäbe gelöst (langsamer)."))
        attempts.append((None, None))
        for i, (f_mm, px) in enumerate(attempts):
            try:
                self._solve(ref_file, f_mm, px, own_disto)
                break
            except Cancelled:
                raise
            except Exception as e:  # noqa: BLE001 – Siril reports a failed solve as an error
                self.log(_("Lösen des Referenzbilds fehlgeschlagen: {e}", e=e))
                try:
                    self.r.run(C.close())
                except Cancelled:
                    raise
                except Exception:  # noqa: BLE001
                    pass
                if i + 1 < len(attempts):
                    self.log(_("Neuer Versuch blind über alle Maßstäbe (langsamer) …"))
                else:
                    return None, None
        solved = find_output(out)
        if not self._dry():
            if not solved:
                self.log(_("Lösen des Referenzbilds fehlgeschlagen: keine gelöste Datei."))
                return None, None
            if own_disto and not os.path.isfile(disto):
                self.log(_("Lösen des Referenzbilds fehlgeschlagen: {f} fehlt.", f=DISTO_FILE))
                return None, None
        return solved, disto

    def transfer_wcs(self, solved, stack):
        from aaaa_common.wcs_transfer import copy_wcs
        if not solved:
            self.log(_("WARNUNG: Stack ohne WCS gespeichert (Referenzbild nicht gelöst)."))
            return False
        if is_dummy(stack) or is_dummy(solved):
            self.log(_("Trockenlauf: WCS-Übertragung übersprungen."))
            return False
        try:
            res = copy_wcs(solved, stack, include_sip=self.s.include_sip)
        except ValueError as e:
            self.log(_("WARNUNG: WCS nicht übertragen – {e}", e=e))
            return False
        self.log(_("WCS des Referenzbilds übertragen: {n} Schlüssel, SIP: {s}", n=res["n"],
                   s=_("ja") if res["sip"] else _("nein")))
        return True

    # ------------------------------------------------------------ run
    def run(self):
        """Complete run. -> path of the result in the stack folder"""
        t0 = time.time()
        sources = self.check()
        os.makedirs(self.process, exist_ok=True)
        clean_process(self.process)
        variant = VARIANT_BY_KEY[self.s.variant]
        self.log(_("WWWW: {d} · {v}", d=self.dir, v=_(variant.label)))

        self.progress(_("Master erstellen …"), 0.05)
        masters = self.build_masters()

        self.progress(_("Lights kalibrieren …"), 0.25)
        frames = self.calibrate_lights(masters)
        ref = reference_index(len(frames), self.s.ref_mode, self.s.ref_number)
        self.r.run(C.setref("pp_light_", ref))
        self.log(_("Referenzbild: {i} von {n} ({f})", i=ref, n=len(frames), f=os.path.basename(frames[ref - 1])))

        self.progress(_("Referenzbild lösen …"), 0.45)
        scale = self.resolve_scale(sources["lights"][0], frames[ref - 1])
        solved, _disto = self.solve_reference(frames[ref - 1], scale)
        if self.s.disto_source == "solve":
            if not solved:
                raise RuntimeError(_("Referenzbild nicht gelöst – Registrierung nicht gestartet. Anderes "
                                     "Referenzbild wählen oder ein DDDD-Objektivprofil verwenden."))
            disto = DISTO_FILE                  # relative to process/
        else:
            disto = self.s.profile_wcs
            if not solved:
                self.log(_("WARNUNG: Referenzbild nicht gelöst – Registrierung mit dem Objektivprofil, Stack "
                           "ohne WCS."))

        self.progress(_("Registrieren …"), 0.55)
        self.r.run(C.cd(self.process))
        self.r.run(C.register("pp_light_", disto_file=disto, prefix="r_"), "registriert")

        self.progress(_("Stacken …"), 0.75)
        out = os.path.join(self.process, STACK_OUT)
        self.r.run(C.stack("r_pp_light_", STACK_OUT, rej="w", sig_low=3.0, sig_high=3.0, norm="addscale",
                           output_norm=True, rgb_equal=True), "gestackt")
        stack = find_output(out)
        if not stack:
            raise RuntimeError(_("Stack nicht erstellt."))

        self.progress(_("WCS übertragen …"), 0.9)
        self.transfer_wcs(solved, stack)

        final = free_name(os.path.join(self.dir, result_name(0 if is_dummy(stack) else read_livetime(stack))))
        shutil.copy2(stack, final)
        self.r.run(C.load(final))
        self.progress(_("Fertig"), 1.0)
        self.log(_("Ergebnis: {f} ({t:.0f} s)", f=final, t=time.time() - t0))
        return final


def open_log(stack_dir):
    """Log file next to the result: wwww_<date-time>.log -> open file object."""
    path = os.path.join(stack_dir, time.strftime("wwww_%Y%m%d-%H%M%S.log"))
    return open(path, "w", encoding="utf-8", buffering=1)
