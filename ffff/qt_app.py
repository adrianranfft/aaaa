"""Optional Qt front end for automatic FFFF grids."""
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6 import QtWidgets as W
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QPixmap, QPainter

from aaaa_common import i18n
from aaaa_common.qt_language import LanguageChoice, save_language
from aaaa_common.i18n import _
from ffff import export, layout, model


@dataclass
class Preview:
    files: list
    grid: dict
    projector: object
    png: bytes
    description: str
    coverage: dict

    @property
    def summary(self):
        text = _("{n} Kacheln  ·  Rot {z:.0%} frei  ·  Blau {m:.0%} mehrfach",
                 n=len(self.grid["facets"]), z=self.coverage["zero"], m=self.coverage["more"])
        return f"{text}  ·  {_(self.description)}"


def render(source, mode, focal):
    files = export.list_inputs(source)
    if not files:
        raise ValueError(_("Keine Bilder in {p}", p=source))
    image, _header = export.read_image(files[0])
    proj, desc = model.resolve(files[0], image.shape[-2:], mode)
    grid = layout.grid_layout(proj, focal)
    layout.check(grid)
    with TemporaryDirectory() as folder:
        path = Path(folder) / "preview.png"
        _path, shares = layout.preview(image, proj, grid, str(path))
        png = path.read_bytes()
    return Preview(files, grid, proj, png, desc, shares)


class Job(QThread):
    message = Signal(str)
    progress = Signal(str, float)

    def __init__(self, work):
        super().__init__()
        self.work = work
        self.error = None
        self.result = None

    def run(self):
        try:
            self.result = self.work(self)
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"


class Canvas(W.QGraphicsView):
    def __init__(self):
        super().__init__()
        self.setScene(W.QGraphicsScene(self))
        self.setDragMode(self.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(self.ViewportAnchor.AnchorUnderMouse)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.auto_fit = True

    def fit(self):
        self.auto_fit = True
        if self.scene().items():
            self.fitInView(self.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.auto_fit:
            self.fit()

    def zoom(self, factor):
        if self.scene().items() and 0.02 < self.transform().m11() * factor < 64:
            self.auto_fit = False
            self.scale(factor, factor)

    def wheelEvent(self, event):
        self.zoom(1.2 ** (event.angleDelta().y() / 120))
        event.accept()


class Window(W.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("FFFF  /  Fisheye Facet Flattening Facility  ·  Qt")
        self.resize(1140, 740)
        self.job = self.preview = None
        self.source = ""
        root = W.QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        top = W.QHBoxLayout()
        root.addLayout(top)
        top.addWidget(W.QLabel("<b>FFFF</b>   /   Fisheye Facet Flattening Facility"))
        top.addStretch()
        self.captions = []

        def caption(kind, source, **kw):
            widget = kind(_(source), **kw)
            self.captions.append((widget, source))
            return widget

        self.canvas = Canvas()
        for title, action in [("−", lambda: self.canvas.zoom(1 / 1.2)),
                              ("+", lambda: self.canvas.zoom(1.2)), ("Einpassen", self.canvas.fit)]:
            top.addWidget(caption(W.QPushButton, title, clicked=action))
        self.cb_lang = LanguageChoice(i18n.LANG, self.switch_language)
        top.addWidget(self.cb_lang)
        middle = W.QHBoxLayout()
        root.addLayout(middle, 1)
        middle.addWidget(self.canvas, 1)
        self.panel = W.QWidget()
        self.panel.setFixedWidth(290)
        middle.addWidget(self.panel)
        side = W.QVBoxLayout(self.panel)
        side.addWidget(caption(W.QLabel, "01   QUELLE"))
        row = W.QHBoxLayout()
        side.addLayout(row)
        row.addWidget(caption(W.QPushButton, "Bild öffnen", clicked=lambda: self.pick(False)))
        row.addWidget(caption(W.QPushButton, "Ordner", clicked=lambda: self.pick(True)))
        self.name = caption(W.QLabel, "Bitte ein Bild oder einen Ordner wählen.")
        self.name.setWordWrap(True)
        side.addWidget(self.name)
        side.addSpacing(14)
        side.addWidget(caption(W.QLabel, "02   KACHELRASTER"))
        self.mode = W.QComboBox()
        self.mode_labels = ("automatisch (DDDD-Profil, sonst gemessen)", "äquidistant (genähert)")
        self.mode.addItem(_(self.mode_labels[0]), "auto")
        self.mode.addItem(_(self.mode_labels[1]), "equidistant")
        side.addWidget(self.mode)
        self.focal = W.QDoubleSpinBox()
        self.focal.setRange(4, 400)
        self.focal.setValue(24)
        self.focal.setSuffix(" mm")
        side.addWidget(caption(W.QLabel, "Kleinbild-Brennweite"))
        side.addWidget(self.focal)
        self.mode.currentIndexChanged.connect(self.invalidate)
        self.focal.valueChanged.connect(self.invalidate)
        self.refresh = caption(W.QPushButton, "Vorschau berechnen", clicked=self.generate)
        self.refresh.setEnabled(False)
        side.addWidget(self.refresh)
        side.addSpacing(14)
        side.addWidget(caption(W.QLabel, "03   EXPORT"))
        self.fmt = W.QComboBox()
        self.fmt.addItems(["TIFF 16 Bit", "FITS"])
        self.interp = W.QComboBox()
        self.interp_labels = ("bikubisch", "bilinear")
        self.interp.addItems([_(label) for label in self.interp_labels])
        side.addWidget(self.fmt)
        side.addWidget(self.interp)
        self.resume = caption(W.QCheckBox, "Fortsetzen")
        self.resume.setChecked(True)
        side.addWidget(self.resume)
        self.save = caption(W.QPushButton, "Exportieren …", clicked=self.choose_output)
        self.save.setObjectName("primary")
        self.save.setEnabled(False)
        side.addWidget(self.save)
        side.addStretch()
        self.info = caption(W.QLabel, "Mausrad zum Zoomen · Ziehen zum Verschieben")
        self.info.setWordWrap(True)
        root.addWidget(self.info)
        footer = W.QHBoxLayout()
        root.addLayout(footer)
        self.bar = W.QProgressBar()
        self.bar.setValue(0)
        footer.addWidget(self.bar, 1)
        self.stop = caption(W.QPushButton, "Abbrechen", clicked=self.cancel)
        self.stop.setEnabled(False)
        footer.addWidget(self.stop)
        self.log = W.QPlainTextEdit(readOnly=True)
        self.log.setMaximumBlockCount(1000)
        self.log.setMaximumHeight(130)
        self.toggle = caption(W.QPushButton, "Protokoll", checkable=True)
        self.toggle.toggled.connect(self.log.setVisible)
        footer.addWidget(self.toggle)
        root.addWidget(self.log)
        self.log.hide()

    def switch_language(self):
        showing_preview = self.preview and self.info.text() == self.preview.summary
        save_language(self.cb_lang.key())
        if showing_preview:
            self.info.setText(self.preview.summary)
        for widget, source in self.captions:
            if widget is self.name and self.source:
                continue
            if widget is self.info and self.info.text() and self.source:
                continue
            widget.setText(_(source))
        for combo, labels in ((self.mode, self.mode_labels), (self.interp, self.interp_labels)):
            for index, label in enumerate(labels):
                combo.setItemText(index, _(label))

    def pick(self, folder):
        path = (W.QFileDialog.getExistingDirectory(self) if folder else
                W.QFileDialog.getOpenFileName(self, filter="FFFF (*.fit *.fits *.fts *.tif *.tiff *.png *.jpg *.jpeg)")[0])
        if path:
            self.source = path
            self.name.setText(Path(path).name)
            self.name.setToolTip(path)
            self.refresh.setEnabled(True)
            self.generate()

    def invalidate(self):
        self.preview = None
        self.save.setEnabled(False)
        self.canvas.scene().clear()
        self.info.clear()
        self.bar.setValue(0)

    def generate(self):
        self.invalidate()
        args = self.source, self.mode.currentData(), self.focal.value()
        self.start(lambda job: render(*args), False)

    def choose_output(self):
        out = W.QFileDialog.getExistingDirectory(self, _("Ausgabeordner"))
        if out and Path(out).resolve() == Path(self.preview.files[0]).resolve().parent:
            W.QMessageBox.warning(self, "FFFF", _("Bitte einen separaten Ausgabeordner wählen."))
            return
        if out:
            self.write(out)

    def write(self, out):
        p = self.preview
        fmt = ("tif", "fits")[self.fmt.currentIndex()]
        method = ("bicubic", "bilinear")[self.interp.currentIndex()]
        resume = self.resume.isChecked()
        self.start(lambda job: export.split(p.files, p.grid, p.projector, out, fmt, method, resume,
                                            job.message.emit, job.progress.emit, cancel=job.isInterruptionRequested), True)

    def start(self, work, exporting):
        self.cb_lang.setEnabled(False)
        self.panel.setEnabled(False)
        self.stop.setEnabled(exporting)
        self.bar.setRange(0, 0)
        self.info.setText(_("Export läuft …") if exporting else _("Vorschau läuft …"))
        self.job = Job(work)
        self.job.message.connect(self.log.appendPlainText)
        self.job.progress.connect(self.progress)
        self.job.finished.connect(self.done)
        self.job.start()

    def progress(self, text, fraction):
        self.bar.setRange(0, 100)
        self.bar.setValue(round(fraction * 100))
        self.info.setText(text)

    def cancel(self):
        self.job.requestInterruption()
        self.stop.setEnabled(False)

    def done(self):
        job, self.job = self.job, None
        job.deleteLater()
        self.cb_lang.setEnabled(True)
        self.panel.setEnabled(True)
        self.stop.setEnabled(False)
        self.bar.setRange(0, 100)
        result = job.result
        if job.error:
            text = job.error
            self.bar.setValue(0)
            self.toggle.setChecked(True)
        elif isinstance(result, Preview):
            self.preview = result
            pix = QPixmap()
            pix.loadFromData(result.png)
            self.canvas.scene().addPixmap(pix)
            self.canvas.setSceneRect(self.canvas.scene().itemsBoundingRect())
            self.canvas.fit()
            self.save.setEnabled(True)
            self.bar.setValue(100)
            text = result.summary
        else:
            text = _("Fertig: {o} geschrieben, {s} übersprungen, {f} fehlgeschlagen",
                     o=result["ok"], s=result["skipped"], f=result["failed"])
            if result["cancelled"]:
                text += _(" – abgebrochen")
            else:
                self.bar.setValue(100)
        self.info.setText(text)
        self.log.appendPlainText(text)

    def closeEvent(self, event):
        if self.job:
            event.ignore()
            self.info.setText(_("Bitte auf das Ende der Verarbeitung warten."))
        else:
            super().closeEvent(event)


STYLE = """
QWidget { background: #151c26; color: #e2eaf4; font: 10pt "Segoe UI"; }
QGraphicsView, QPlainTextEdit { background: #090f17; border: 1px solid #334154; border-radius: 8px; }
QPushButton, QComboBox, QDoubleSpinBox { background: #233144; border: 1px solid #394d64;
    padding: 7px; border-radius: 5px; }
QPushButton:hover, QPushButton:checked { background: #354d68; }
QPushButton#primary:enabled, QProgressBar::chunk { background: #61ddcc; color: #0c2027; }
QPushButton:disabled { color: #8591a2; }
QProgressBar { background: #29374a; border: none; text-align: center; }
"""


def main():
    app = W.QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    from aaaa_common.ui_common import load_config
    i18n.set_language(load_config().get("language") or i18n.detect_language())
    window = Window()
    window.show()
    return app.exec()
