"""
WWWW – Widefield WCS Workflow Wizard: standard OSC stacking (with or without darks, biases, flats) for
wide-field images. One reference frame is plate-solved, its distortion drives the registration and its
WCS goes into the stack (Siril >= 1.4, sirilpy).

In Siril: Scripts -> Python scripts -> WWWW_Widefield_WCS_Workflow_Wizard
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def main():
    from aaaa_common.ui_common import ensure_packages
    ensure_packages([("numpy", "numpy"), ("astropy", "astropy"), ("exifread", "exifread")])
    from wwww.app_wwww import main as run
    run()


if __name__ == "__main__":
    from aaaa_common import desktop
    desktop.launch()
    main()
