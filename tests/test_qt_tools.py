"""Check all default launchers in a fresh interpreter, without connecting to Siril."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.skipif(importlib.util.find_spec("PySide6") is None, reason="optional Qt test environment")
def test_qt_launchers(tmp_path):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", APPDATA=str(tmp_path), HOME=str(tmp_path),
               USERPROFILE=str(tmp_path), TMP=str(tmp_path), TEMP=str(tmp_path))
    result = subprocess.run(
        [sys.executable, "-c", "import runpy; runpy.run_path('tests/test_qt_tools.py', run_name='__main__')",
         str(tmp_path)],
        cwd=Path(__file__).resolve().parents[1], env=env, capture_output=True, timeout=90)
    assert result.returncode == 0, (result.stdout, result.stderr)


def exercise(folder):
    import runpy
    from unittest.mock import MagicMock
    from PIL import Image
    from aaaa_common import desktop

    desktop.launch()
    from aaaa_common import qt_controls as q, ui_common as ui, i18n

    errors = []
    def capture(kind, exc, tb):
        sys.__excepthook__(kind, exc, tb)
        errors.append(repr(exc))

    sys.excepthook = capture
    ui.load_config = lambda: {"profile_root": str(folder / "profiles"), "language": "de"}
    ui.save_config = lambda *_: None
    ui.connect_siril = lambda: (None, "test")
    siril = MagicMock()
    sys.modules["sirilpy"] = siril
    siril.SirilError = RuntimeError
    q.filedialog.askdirectory = lambda **kw: ""
    q.messagebox.showerror = lambda *a, **kw: errors.append(str(a))
    q.messagebox.showinfo = q.messagebox.showerror
    image = folder / "test.png"
    Image.linear_gradient("L").resize((384, 256)).save(image)
    q.filedialog.askopenfilename = lambda **kw: str(image)
    seen = []

    def events():
        for _ in range(6):
            q.app.processEvents()

    def check(root):
        root.q.show()
        events()
        name = root.q.windowTitle()[:4]
        seen.append(name)
        buttons = root.q.findChildren(q.W.QPushButton)
        assert buttons, name
        if name == "PPPP":
            assert any(b.text() == "PTGui-Projekt erzeugen" for b in buttons)
            next(b for b in buttons if b.text() == "+ Panel").click()
            events()
            assert any(t.topLevelItemCount() for t in root.q.findChildren(q.W.QTreeWidget))
            from unittest.mock import patch
            from pppp.app_pppp import PpppApp
            fake = MagicMock()
            fake.worker.busy.return_value = False
            fake.project.pano_dir.return_value = str(folder)
            fake.project.name = "existing"
            (folder / "existing.pts").write_bytes(b"edited")
            with patch.object(q.W.QMessageBox, "question", return_value=q.W.QMessageBox.No):
                PpppApp._make_pts(fake)
                fake.worker.start.assert_not_called()
            with patch.object(q.W.QMessageBox, "question", return_value=q.W.QMessageBox.Yes):
                PpppApp._make_pts(fake)
                fake.worker.start.assert_called_once()
                fake.worker.start.call_args.kwargs["on_done"](True, "existing.pts")
                assert "existing.pts" in fake.logp.write.call_args.args[0]
            from astropy.io import fits
            import numpy as np
            master = folder / "master.fit"
            fits.writeto(master, np.ones((8, 8)))
            with patch.object(q.W.QFileDialog, "getOpenFileName", return_value=(str(master), "")):
                next(b for b in buttons if b.text() == "+ FITS-Master").click()
                events()
            labels = [w.text() for w in q.app.allWidgets() if isinstance(w, q.W.QLabel)]
            assert any(master.name in text for text in labels), (errors, labels)
        if name == "SSSS":
            steps = root.q.findChildren(q.W.QTabWidget)[0]
            assert not steps.isTabEnabled(1)
            steps.setTabEnabled(3, True)  # Simulate the unlocked master step.
            rotate = next(b for b in steps.findChildren(q.W.QCheckBox)
                          if b.text() == "Spuren am Radianten ausrichten")
            assert not rotate.isChecked() and not rotate.isEnabled()
            registered = next(b for b in steps.findChildren(q.W.QRadioButton)
                              if b.text() == "registriert (Himmel)")
            registered.click()
            rotate.click()
            assert rotate.isChecked() and rotate.isEnabled()
            combo = ui.KeyCombo(root, [("Geminiden", "Geminiden")], "Geminiden")
            i18n.set_language("en")
            combo.set_items([("Geminiden", "Geminiden")], "Geminiden")
            assert combo.key() == "Geminiden" and combo.get() == "Geminids"
            i18n.set_language("de")
        if name == "DDDD":
            tabs = root.q.findChild(q.W.QTabWidget)
            tabs.setCurrentIndex(2)
            assert tabs.currentIndex() == 2
            keep = next(box for box in tabs.findChildren(q.W.QCheckBox)
                        if box.text() == "Temporäre Dateien behalten")
            assert not keep.isChecked()
            keep.click()
            assert keep.isChecked()
            add = [b for b in buttons if b.text() == "+ Neu"]
            assert len(add) == 3
            for button, default in zip(add[1:], ("rechtwinklig", "Siril-Voreinstellung")):
                button.click()
                events()
                dialog = next(w for w in q.app.topLevelWidgets() if w.windowTitle() == "Neu" and w.isVisible())
                choice = dialog.findChild(q.W.QComboBox)
                assert not choice.isEditable() and choice.currentText() == default
                if button is add[1]:
                    assert choice.itemText(1) == "Fisheye"
                dialog.close()
        if name == "FFFF":
            next(b for b in buttons if b.text().startswith("Datei")).click()
            events()
            assert root.q.findChild(q.W.QTreeWidget).topLevelItemCount()
        if name == "WWWW":
            assert root.q.findChildren(q.W.QComboBox)
        if name == "TTTT":
            slider = root.q.findChild(q.W.QSlider)
            slider.setValue(1500)
        for width in (1250, 1700):
            root.q.resize(width, 950)
            events()
            language, = [c for c in root.q.findChildren(q.W.QComboBox, "languageChoice") if c.isVisible()]
            pos = language.mapTo(root.q, q.C.QPoint())
            assert 0 <= root.q.width() - pos.x() - language.width() <= 20, (name, pos)
            assert 0 <= pos.y() <= 20, (name, pos)
            if width == 1250:
                if name == "PPPP":
                    history = next(t.toPlainText() for t in root.q.findChildren(q.W.QPlainTextEdit)
                                   if "test" in t.toPlainText())
                target = "de" if language.currentData() == "en" else "en"
                language.setCurrentIndex(language.findData(target))
                language.activated.emit(language.currentIndex())
            else:
                assert language.currentData() == target, name
                if name == "PPPP":
                    assert any(t.toPlainText().startswith(history) and t.isVisible()
                               for t in root.q.findChildren(q.W.QPlainTextEdit))
                    assert any(b.text() == "Create PTGui project" for b in root.q.findChildren(q.W.QPushButton))
        events()
        assert not errors, errors
        root.destroy()
        events()

    q.Tk.mainloop = check
    for tool in ("PPPP", "SSSS", "DDDD", "FFFF", "WWWW", "TTTT"):
        runpy.run_path(str(next(Path(".").glob(tool + "_*.py"))), run_name="__main__")
        assert seen[-1] == tool
    assert len(seen) == 6 and not errors, errors


if __name__ == "__main__":
    exercise(Path(sys.argv[1]))
