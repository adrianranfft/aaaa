"""Choose the UI before importing controllers. No Qt imports in scientific modules."""
import importlib.util
import sys

qt = False


def launch():
    global qt
    qt = "--tk" not in sys.argv[1:]
    if qt and importlib.util.find_spec("PySide6") is None:
        import sirilpy
        sirilpy.ensure_installed("PySide6-Essentials")


def image_module():
    if qt:
        from aaaa_common import qt_controls as module
    else:
        from PIL import ImageTk as module
    return module
