# copy_ref_wcs.py
# Siril >= 1.4 (sirilpy) oder eigenstaendig mit Python + astropy
#
# Kopiert die astrometrische Loesung (WCS inkl. SIP) eines gelösten
# Referenzbilds in einen Stack mit identischer Geometrie.
# Voraussetzung: registriert auf dieses Referenzbild, Framing = Referenz,
# kein Drizzle, kein Crop.
#
# Die eigentliche Logik steckt in aaaa_common/wcs_transfer.py (auch von WWWW
# genutzt). Dieses Skript liegt in scripts/ des AAAA-Projekts und findet
# aaaa_common im Ordner darueber.
#
# Aufruf in Siril (Arbeitsverzeichnis = process):
#   pyscript copy_ref_wcs.py                       -> pp_light_00001.fit -> result.fit
#   pyscript copy_ref_wcs.py <referenz> <ziel>
#   pyscript copy_ref_wcs.py <referenz> <ziel> -nosip   (nur lineare WCS, ohne SIP)
# Eigenstaendig:
#   python copy_ref_wcs.py <referenz> <ziel> [-nosip]

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

siril = None
try:
    import sirilpy as s
    s.ensure_installed("astropy")
    siril = s.SirilInterface()
    siril.connect()
except Exception:
    siril = None

from aaaa_common.wcs_transfer import copy_wcs  # noqa: E402


def log(msg):
    if siril is not None:
        try:
            siril.log(msg)
            return
        except Exception:
            pass
    print(msg)


def fits_name(name, base):
    p = name if os.path.isabs(name) else os.path.join(base, name)
    if not os.path.splitext(p)[1]:
        for ext in (".fit", ".fits", ".fts"):
            if os.path.exists(p + ext):
                return p + ext
        p += ".fit"
    return p


def main():
    base = os.getcwd()
    if siril is not None:
        try:
            base = siril.get_siril_wd()
        except Exception:
            pass
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    include_sip = "-nosip" not in sys.argv[1:]
    ref = fits_name(args[0] if len(args) > 0 else "pp_light_00001", base)
    dst = fits_name(args[1] if len(args) > 1 else "result", base)

    for p in (ref, dst):
        if not os.path.exists(p):
            raise SystemExit(f"copy_ref_wcs: Datei nicht gefunden: {p}")
    try:
        res = copy_wcs(ref, dst, include_sip=include_sip)
    except ValueError as e:
        raise SystemExit(f"copy_ref_wcs: {e}")

    log(f"copy_ref_wcs: {res['n']} WCS-Schlüssel von {os.path.basename(ref)} nach "
        f"{os.path.basename(dst)} kopiert (SIP: {'ja' if res['sip'] else 'nein'})")

    if siril is not None:
        try:
            siril.cmd("load", os.path.basename(dst))
        except Exception:
            log("copy_ref_wcs: Bitte das Zielbild neu laden.")


if __name__ == "__main__":
    main()
