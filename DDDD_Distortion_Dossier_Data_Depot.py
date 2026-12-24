"""
DDDD – Distortion Dossier & Data Depot ("Objektivprofile"): measure and manage the distortion of
camera + lens + filter (Siril >= 1.4, sirilpy). Shares the profile folder with PPPP. (formerly LensProfiles)

In Siril: Scripts -> Python scripts -> DDDD_Distortion_Dossier_Data_Depot
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def main():
    from aaaa_common.ui_common import ensure_packages, connect_siril, load_config
    ensure_packages([("numpy", "numpy"), ("scipy", "scipy"), ("astropy", "astropy"), ("exifread", "exifread")])
    from aaaa_common import i18n
    from aaaa_common.ui_common import load_config as _cfg
    i18n.set_language(_cfg().get("language") or i18n.detect_language())
    i18n.install()
    from aaaa_common import desktop
    if desktop.qt:
        from aaaa_common import qt_controls as tk
    else:
        import tkinter as tk
    from dddd.app_dddd import ProfilesWindow
    from aaaa_common.profiles import ProfileStore, default_profile_root
    siril, msg = connect_siril()
    root = tk.Tk()
    store = ProfileStore(load_config().get("profile_root") or default_profile_root(HERE))
    win = ProfilesWindow(root, store, siril)
    win.logp.write(msg)
    root.mainloop()


if __name__ == "__main__":
    from aaaa_common import desktop
    desktop.launch()
    main()
