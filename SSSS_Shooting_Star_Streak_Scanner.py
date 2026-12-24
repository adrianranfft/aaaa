"""
SSSS – Shooting Star Streak Scanner: meteor detection and one meteor master per panel
(Siril >= 1.4, sirilpy). Companion tool of PPPP. (formerly Meteore)

In Siril: Scripts -> Python scripts -> SSSS_Shooting_Star_Streak_Scanner
Input: a PPPP project (panel) or a folder with registered FITS images.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def main():
    from aaaa_common.ui_common import ensure_packages, connect_siril
    ensure_packages([("numpy", "numpy"), ("scipy", "scipy"), ("astropy", "astropy"), ("PIL", "pillow"), ("tifffile", "tifffile")])
    from aaaa_common import i18n
    from aaaa_common.ui_common import load_config as _cfg
    i18n.set_language(_cfg().get("language") or i18n.detect_language())
    i18n.install()
    from aaaa_common import desktop
    if desktop.qt:
        from aaaa_common import qt_controls as tk
    else:
        import tkinter as tk
    from ssss.app_ssss import MeteorWindow
    siril, msg = connect_siril()
    root = tk.Tk()
    win = MeteorWindow(root, siril)
    win.logp.write(msg or "")
    root.mainloop()


if __name__ == "__main__":
    from aaaa_common import desktop
    desktop.launch()
    main()
