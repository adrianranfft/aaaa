"""
PPPP – Pano Panel Pre-Processor: multi-panel stacking with lens profiles (Siril >= 1.4, sirilpy)
(formerly WFPPPP)

In Siril: Scripts -> Python scripts -> PPPP_Pano_Panel_Pre_Processor
Without Siril the GUI starts in dry-run mode (commands are only logged).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def main():
    from aaaa_common.ui_common import ensure_packages, connect_siril
    ensure_packages([("numpy", "numpy"), ("scipy", "scipy"), ("astropy", "astropy"), ("exifread", "exifread"),
                     ("PIL", "pillow"), ("tifffile", "tifffile")])
    from aaaa_common import i18n
    from aaaa_common.ui_common import load_config as _cfg
    i18n.set_language(_cfg().get("language") or i18n.detect_language())
    i18n.install()
    from aaaa_common import desktop
    if desktop.qt:
        from aaaa_common import qt_controls as tk
    else:
        import tkinter as tk
    from pppp.app_pppp import PpppApp
    siril, msg = connect_siril()
    root = tk.Tk()
    PpppApp(root, HERE, siril, msg)
    root.mainloop()


if __name__ == "__main__":
    from aaaa_common import desktop
    desktop.launch()
    main()
