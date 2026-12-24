"""Exercise the optional Qt workflow with synthetic data."""
import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtWidgets import QApplication
from PIL import Image
from ffff.qt_app import Window


def finish(app, window):
    deadline = time.monotonic() + 30
    while window.job and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert window.job is None


def test_preview_export(tmp_path, monkeypatch):
    from aaaa_common import i18n
    monkeypatch.setattr(i18n, "LANG", "de")
    monkeypatch.setattr("ffff.qt_app.save_language", i18n.set_language)
    app = QApplication.instance() or QApplication([])
    win = Window()
    win.show()
    path = tmp_path / "source.png"
    Image.linear_gradient("L").resize((384, 256)).save(path)
    win.source = str(path)
    win.generate()
    assert not win.panel.isEnabled()
    finish(app, win)
    assert win.save.isEnabled(), win.log.toPlainText()
    win.resize(1450, 840)
    app.processEvents()
    assert win.width() - win.cb_lang.geometry().right() <= 20
    assert win.cb_lang.y() <= 20
    win.cb_lang.setCurrentIndex(win.cb_lang.findData("en"))
    win.cb_lang.activated.emit(win.cb_lang.currentIndex())
    assert win.refresh.text() == "Compute preview" and win.save.isEnabled()
    assert not win.canvas.scene().items()[0].pixmap().isNull()
    scale = win.canvas.transform().m11()
    win.canvas.zoom(1.2)
    assert win.canvas.transform().m11() > scale
    win.canvas.fit()
    out = tmp_path / "output"
    win.write(str(out))
    finish(app, win)
    assert list(out.rglob("*.tif")), win.log.toPlainText()
    win.focal.setValue(28)
    assert win.preview is None and not win.save.isEnabled()
    win.close()
