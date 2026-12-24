"""Exercise the actual SSSS tables without a Siril connection."""
import importlib.util
import os
import subprocess
import sys

import pytest


@pytest.mark.skipif(importlib.util.find_spec("PySide6") is None, reason="requires Qt")
def test_ssss_columns(tmp_path):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", APPDATA=str(tmp_path), HOME=str(tmp_path))
    subprocess.run([sys.executable, "-c",
                    "import runpy; runpy.run_path('tests/test_ssss_columns.py', run_name='__main__')"],
                   env=env, check=True, timeout=40)


if __name__ == "__main__":
    from aaaa_common import desktop

    desktop.launch()
    from aaaa_common import qt_controls as q, ui_common
    from ssss.app_ssss import MeteorWindow, M

    ui_common.load_config = lambda: {}
    ui_common.save_config = lambda *_: None
    root = q.Tk()
    window = MeteorWindow(root)
    window.trails = [M.Trail(n, name, "", 0, 0, 5, 5, 7, 1, 1, 1, cls="meteor", id=n,
                             radiant_dist=dist, extra={"clear": clear})
                     for n, name, dist, clear in [(10, "A.fit", 11, .85), (1, "a.fit", 2, .09),
                                                   (3, "B.fit", -1, None)]]
    window._fill(focus_first=True)
    tree = window.tv
    click = tree.q.header().sectionClicked.emit
    click(1)
    assert tree.get_children() == ("1", "3", "10")
    assert tree.selection() == ("10",)
    click(7)
    assert tree.get_children() == ("1", "10", "3")
    click(7)
    assert tree.get_children() == ("10", "1", "3")
    click(8)
    assert tree.get_children() == ("1", "10", "3")
    from PySide6.QtTest import QTest

    def choose(column, action, text=None):
        def enter():
            dialog = q.app.activeModalWidget()
            dialog.setTextValue(text)
            dialog.accept()

        def select():
            menu = q.app.activePopupWidget()
            menu.setActiveAction(menu.actions()[action])
            if text is not None:
                q.C.QTimer.singleShot(0, enter)
            QTest.keyClick(menu, q.Qt.Key_Return)

        header = tree.q.header()
        q.C.QTimer.singleShot(0, select)
        header.customContextMenuRequested.emit(q.C.QPoint(header.sectionViewportPosition(column) + 2, 4))

    choose(2, 0, "A.")
    choose(1, 0, "11")
    assert tree.get_children() == ("10",)
    choose(2, 0, "absent")
    assert not tree.get_children() and not window._active()
    choose(2, 1)
    assert tree.get_children() == ("1", "10", "3")
    choose(2, 2)
    assert tree.get_children() == ("10", "1", "3")
    window._check_rows = [("1", ("a", "", "11.0", "")), ("3", ("b", "", "2.0", ""))]
    window.chk_tv.q.header().sectionClicked.emit(2)
    assert window.chk_tv.get_children() == ("3", "1")
    root.destroy()
