"""
FFFF command line:
  python -m ffff preview IMAGE --out preview.png [--layout L | --focal 24] [lens options]
  python -m ffff split INPUT --out DIR [--layout L | --focal 24] [--format tif|fits] [--dry-run] [--resume]
Without --layout the grid of --focal (default 24 mm) with gaps filled is used.
Lens options: --profile PROFILE.json (DDDD profile with "model"), or --c3 C3 --scale DEG_PER_PX; default: an
approximate equidistant model.
Exit codes: 0 complete, 1 partial failure, 2 configuration error, 130 cancelled.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from ffff import export as E  # noqa: E402
from ffff import layout as L  # noqa: E402
from ffff.geometry import projector_for  # noqa: E402


def _projector(args, shape):
    prof = None
    if args.profile:
        with open(args.profile, encoding="utf-8") as fh:
            prof = json.load(fh)
    h, w = shape
    p = projector_for(w, h, prof, args.c3, args.scale)
    if prof and p.kind != "profile":
        print("Hinweis: das Profil passt nicht zur Bildgröße – genähertes Modell", file=sys.stderr)
    return p


def _layout(args, proj):
    if args.layout:
        return L.load(args.layout)
    return L.grid_layout(proj, args.focal or 24.0)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ffff", description="FFFF – Fisheye Facet Flattening Facility")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("preview", "split"):
        s = sub.add_parser(name)
        s.add_argument("input")
        s.add_argument("--out", required=True)
        s.add_argument("--layout")
        s.add_argument("--focal", type=float, help="full-frame focal length of the grid in mm (default 24)")
        s.add_argument("--profile")
        s.add_argument("--c3", type=float)
        s.add_argument("--scale", type=float)
        if name == "split":
            s.add_argument("--format", choices=("tif", "fits"), default="tif")
            s.add_argument("--interp", choices=("bicubic", "bilinear"), default="bicubic")
            s.add_argument("--dry-run", action="store_true")
            s.add_argument("--resume", action="store_true")
    args = ap.parse_args(argv)
    try:
        files = E.list_inputs(args.input)
        if not files:
            print(f"Keine Bilder in {args.input}", file=sys.stderr)
            return 2
        data, _h = E.read_image(files[0])
        proj = _projector(args, data.shape[-2:])
        lay = _layout(args, proj)
        L.check(lay)
    except (OSError, ValueError, L.LayoutError) as e:
        print(str(e), file=sys.stderr)
        return 2
    if args.cmd == "preview":
        _p, sh = L.preview(data, proj, lay, args.out)
        print(f"Vorschau: {args.out} – Abdeckung 0: {sh['zero']:.0%}, 1: {sh['one']:.0%}, 2+: {sh['more']:.0%}"
              + (" (Objektivmodell genähert)" if proj.approximate else ""))
        return 0
    try:
        r = E.split(files, lay, proj, args.out, args.format, args.interp, args.resume, print, dry_run=args.dry_run)
    except KeyboardInterrupt:
        return 130
    if r["cancelled"]:
        return 130
    return 1 if r["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
