"""
FFFF – Fisheye Facet Flattening Facility: straight (rectilinear) facets from fisheye images, for panoramas and
plate solving. Runs with or without Siril (sirilpy optional).

In Siril: Scripts -> Python scripts -> FFFF_Fisheye_Facet_Flattening_Facility
Command line: python -m ffff preview|split … (see ffff/__main__.py)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

if __name__ == "__main__":
    from aaaa_common import desktop
    desktop.launch()
    if "--qt" in sys.argv[1:]:
        from ffff.qt_app import main
    else:
        from ffff.app_ffff import main
    main()
