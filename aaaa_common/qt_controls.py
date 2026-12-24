"""PySide6 controls for the existing AAAA controller declarations."""
from functools import partial
from types import SimpleNamespace
import re
import sys

from PySide6 import QtWidgets as W, QtCore as C, QtGui as G
from PySide6.QtCore import Qt
from aaaa_common.i18n import tr

LEFT, RIGHT, BOTH, Y = "left", "right", "both", "y"
TclError = RuntimeError
app = None
windows = []

STYLE = """
QWidget { background: #161e29; color: #e0e9f4; font: 9pt "Segoe UI"; }
QCheckBox::indicator:unchecked { background: #0c131d; border: 1px solid #adbed2; border-radius: 2px; }
QCheckBox::indicator:unchecked:disabled { border-color: #748396; }
QToolTip { color: #edf4fa; background: #24374a; padding: 5px; }
QGroupBox { border: 1px solid #364659; border-radius: 6px; margin-top: 12px; padding-top: 9px; }
QGroupBox::title { subcontrol-origin: margin; left: 8px; color: #74dfd1; }
QLineEdit, QComboBox, QPlainTextEdit, QTreeWidget, QGraphicsView {
 background: #0c131d; border: 1px solid #35485c; border-radius: 4px; selection-background-color: #23596a; }
QLineEdit, QComboBox { padding: 3px; }
QPushButton, QTabBar::tab, QHeaderView::section { background: #253448; padding: 5px 8px;
 border: 1px solid #364a60; border-radius: 4px; }
QTabBar::tab:selected, QPushButton:hover { background: #204954; border-color: #54cec1; }
QWidget:disabled { color: #748396; }
QProgressBar { max-height: 7px; background: #263648; border: none; }
QProgressBar::chunk { background: #5ddacc; }
QSplitter::handle { background: #35485c; }
"""


class StringVar:
    default = ""

    def __init__(self, master=None, value=None, **kw):
        self.value = self.default if value is None else value
        self.callbacks = []

    def get(self):
        return self.value

    def set(self, value):
        self.value = value
        for callback in list(self.callbacks):
            callback("", "", "write")

    def trace_add(self, mode, callback):
        self.callbacks.append(callback)


class BooleanVar(StringVar):
    default = False


class DoubleVar(StringVar):
    default = 0.0


def PhotoImage(image):
    rgb = image.convert("RGBA")
    return G.QPixmap.fromImage(G.QImage(rgb.tobytes(), *rgb.size, G.QImage.Format.Format_RGBA8888).copy())


class Control(C.QObject):
    widget = W.QWidget

    def __init__(self, master=None, **kw):
        super().__init__()
        self.master = master
        self.children = []
        self.bindings = {}
        self.options = {}
        self.dead = False
        self.q = self.widget()
        if master:
            master.children.append(self)
        self.q.installEventFilter(self)
        self.variable = kw.get("textvariable", kw.get("variable"))
        self.command = kw.get("command")
        self.pad = kw.get("padding", 2)
        self.rows = {}
        self.cols = {}
        self.setup(kw)
        self.configure(**kw)
        if self.variable:
            self.variable.trace_add("write", self.sync)
            self.sync()

    def setup(self, kw):
        pass

    def sync(self, *args):
        if not self.dead:
            with C.QSignalBlocker(self.q):
                self.set(self.variable.get())

    def changed(self, value):
        if self.variable and value != self.variable.get():
            self.variable.set(value)

    def invoke(self, *args):
        if self.command:
            self.command()

    def configure(self, **kw):
        self.options.update(kw)
        q = self.q
        if "text" in kw:
            setter = q.setTitle if isinstance(q, W.QGroupBox) else q.setText
            setter(tr(str(kw["text"])))
        if "state" in kw:
            state = kw["state"]
            if isinstance(q, W.QPlainTextEdit):
                q.setReadOnly(state == "disabled")
            else:
                q.setEnabled(state != "disabled")
            if isinstance(q, W.QComboBox) and state != "disabled":
                q.setEditable(state != "readonly")
        if "values" in kw and isinstance(q, W.QComboBox):
            value = self.get()
            with C.QSignalBlocker(q):
                q.clear()
                q.addItems([tr(str(x)) for x in kw["values"]])
                self.set(value)
        if "command" in kw:
            self.command = kw["command"]
        if "image" in kw and isinstance(q, W.QLabel):
            q.setPixmap(kw["image"])
        if kw.get("foreground"):
            q.setStyleSheet("color:" + kw["foreground"])

    config = configure

    def __getitem__(self, key):
        return self.options.get(key, "")

    def cget(self, key):
        return self[key]

    def __setitem__(self, key, value):
        self.configure(**{key: value})

    def state(self, flags):
        self.q.setEnabled("disabled" not in flags)

    def layout(self, kind):
        layout = self.q.layout()
        if layout is None:
            layout = kind(self.q)
            pad = self.pad if isinstance(self.pad, int) else 4
            layout.setContentsMargins(pad, pad, pad, pad)
            layout.setSpacing(4)
            if isinstance(layout, W.QGridLayout):
                for i, weight in self.cols.items():
                    layout.setColumnStretch(i, weight)
                for i, weight in self.rows.items():
                    layout.setRowStretch(i, weight)
        return layout

    def pack(self, side="top", expand=False, fill=None, **kw):
        if isinstance(self, Scrollbar):
            return
        box = self.master.layout(W.QHBoxLayout if side in ("left", "right") else W.QVBoxLayout)
        if isinstance(box, W.QGridLayout):
            box.addWidget(self.q, box.rowCount(), 0)
        else:
            box.addWidget(self.q, int(expand))
        self.q.show()

    def pack_forget(self):
        self.q.hide()

    def place(self, **kw):
        self.pack()

    def grid(self, row=0, column=0, rowspan=1, columnspan=1, sticky="", **kw):
        if isinstance(self, Scrollbar):
            return
        box = self.master.layout(W.QGridLayout)
        if isinstance(box, W.QGridLayout):
            box.addWidget(self.q, row, column, rowspan, columnspan)
        else:
            box.addWidget(self.q)

    def rowconfigure(self, i, weight=0, **kw):
        for row in i if isinstance(i, (tuple, list)) else [i]:
            self.rows[row] = weight
            if isinstance(self.q.layout(), W.QGridLayout):
                self.q.layout().setRowStretch(row, weight)

    def columnconfigure(self, i, weight=0, **kw):
        for col in i if isinstance(i, (tuple, list)) else [i]:
            self.cols[col] = weight
            if isinstance(self.q.layout(), W.QGridLayout):
                self.q.layout().setColumnStretch(col, weight)

    def bind(self, event, callback, add=None):
        if add != "+":
            self.bindings[event] = []
        self.bindings.setdefault(event, []).append(callback)

    def fire(self, name, **args):
        if self.dead:
            return False
        event = SimpleNamespace(widget=self, width=self.q.width(), height=self.q.height(), **args)
        for callback in self.bindings.get(name, []):
            if callback(event) == "break":
                return True
        return False

    def eventFilter(self, obj, event):
        if self.dead:
            return False
        kind = event.type()
        E = C.QEvent.Type
        if kind == E.Close and self.close_handler:
            event.ignore()
            self.close_handler()
            return True
        if kind == E.Resize and "<Configure>" in self.bindings:
            self.after(0, lambda: self.fire("<Configure>"))
        for typ, name in ((E.Enter, "<Enter>"), (E.Leave, "<Leave>"),
                          (E.FocusIn, "<FocusIn>"), (E.FocusOut, "<FocusOut>")):
            if kind == typ:
                return self.fire(name)
        if kind in (E.MouseButtonPress, E.MouseButtonDblClick, E.MouseMove, E.Wheel):
            pos = event.position().toPoint()
            g = event.globalPosition().toPoint()
            args = dict(x=pos.x(), y=pos.y(), x_root=g.x(), y_root=g.y(),
                        state=int(bool(event.modifiers() & Qt.ShiftModifier)), num=1)
            if kind == E.Wheel:
                return self.fire("<MouseWheel>", delta=event.angleDelta().y(), **args)
            if kind == E.MouseMove:
                return self.fire("<B1-Motion>", **args) if event.buttons() & Qt.LeftButton else False
            if kind == E.MouseButtonDblClick:
                return self.fire("<Double-1>", **args)
            if event.button() == Qt.RightButton:
                return self.fire("<Button-3>", **args)
            return self.fire("<ButtonPress-1>", **args) or self.fire("<Button-1>", **args)
        if kind == E.KeyPress:
            name = G.QKeySequence(event.key()).toString()
            name = {"Esc": "Escape", "?": "question", "+": "plus", "-": "minus",
                    "=": "equal", "Enter": "Return"}.get(name, name)
            ctrl = bool(event.modifiers() & Qt.ControlModifier)
            shift = bool(event.modifiers() & Qt.ShiftModifier)
            if ctrl and shift and name in ("Tab", "Backtab"):
                return self.fire("<Control-Shift-Tab>", state=1)
            for key in ([f"<Control-Key-{name}>", f"<Control-{name}>"] if ctrl else
                        [f"<{name}>", f"<Key-{name}>", f"<KeyPress-{event.text()}>", f"<{event.text()}>"]):
                if self.fire(key, keysym=name, state=int(shift)):
                    return True
        return False

    close_handler = None

    def protocol(self, name, fn):
        self.close_handler = fn

    def after(self, delay, fn):
        timer = C.QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: None if self.dead else fn())
        timer.timeout.connect(timer.deleteLater)
        timer.start(delay)
        return timer

    def after_cancel(self, timer):
        try:
            timer.stop()
            timer.deleteLater()
        except RuntimeError:
            pass

    def destroy(self):
        if self.dead:
            return
        self.dead = True
        for child in list(self.children):
            child.destroy()
        if self.master and self in self.master.children:
            self.master.children.remove(self)
        if self in windows:
            windows.remove(self)
            if not windows:
                app.quit()
        self.q.hide()
        self.q.deleteLater()

    def winfo_children(self):
        return list(self.children)

    def winfo_exists(self):
        return not self.dead

    def winfo_width(self):
        return self.q.width()

    def winfo_height(self):
        return self.q.height()

    def winfo_ismapped(self):
        return self.q.isVisible()

    def focus_set(self):
        self.q.setFocus()

    def update(self):
        app.processEvents()

    update_idletasks = update

    def yview(self, *args):
        return self.q.verticalScrollBar()


class Tk(Control):
    def __init__(self, master=None, **kw):
        global app
        app = W.QApplication.instance() or W.QApplication([])
        if not windows:
            app.setStyle("Fusion")
            app.setStyleSheet(STYLE)
        super().__init__(master, **kw)
        windows.append(self)
        self.q.resize(1100, 760)

    def title(self, text):
        self.q.setWindowTitle(tr(text))

    def geometry(self, spec):
        match = re.match(r"(\d+)x(\d+)", spec)
        if match:
            self.q.resize(*map(int, match.groups()))

    def minsize(self, w, h):
        self.q.setMinimumSize(w, h)

    def resizable(self, x, y):
        self.q.setSizePolicy(W.QSizePolicy.Preferred, W.QSizePolicy.Preferred)

    def mainloop(self):
        self.q.show()
        return app.exec()

    def quit(self):
        app.quit()

    def lift(self):
        self.q.raise_()
        self.q.activateWindow()


class Toplevel(Tk):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self.after(0, self.q.show)

    def transient(self, parent):
        self.q.setParent(parent.q, Qt.Window)

    def grab_set(self):
        self.q.setWindowModality(Qt.ApplicationModal)


class Frame(Control):
    pass


class LabelFrame(Frame):
    widget = W.QGroupBox


class Label(Control):
    widget = W.QLabel

    def setup(self, kw):
        self.q.setTextFormat(Qt.PlainText)
        self.q.setWordWrap(bool(kw.get("wraplength")))
        self.q.setSizePolicy(W.QSizePolicy.Ignored if kw.get("wraplength") else W.QSizePolicy.Preferred,
                             W.QSizePolicy.Preferred)

    def set(self, text):
        self.q.setText(str(text))


class Button(Control):
    widget = W.QPushButton

    def setup(self, kw):
        self.q.clicked.connect(self.invoke)


class Checkbutton(Button):
    widget = W.QCheckBox

    def invoke(self, checked=False):
        self.changed(self.options.get("value", checked))
        super().invoke()

    def set(self, value):
        self.q.setChecked(value == self.options["value"] if "value" in self.options else bool(value))


class Radiobutton(Checkbutton):
    widget = W.QRadioButton

    def setup(self, kw):
        self.q.setAutoExclusive(False)
        super().setup(kw)

    def invoke(self, checked=False):
        super().invoke(checked)
        self.sync()


class Entry(Control):
    widget = W.QLineEdit

    def setup(self, kw):
        self.q.textEdited.connect(self.changed)

    def set(self, value):
        self.q.setText(str(value))

    def get(self):
        return self.q.text()

    def delete(self, *args):
        self.q.clear()
        self.changed("")

    def insert(self, index, text):
        self.set(text)
        self.changed(str(text))


class Combobox(Control):
    widget = W.QComboBox

    def setup(self, kw):
        self.q.setEditable(kw.get("state") != "readonly")
        self.q.activated.connect(self.chosen)
        self.q.editTextChanged.connect(self.changed)
        self.q.setSizeAdjustPolicy(W.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.q.setMinimumContentsLength(min(kw.get("width", 14), 26))

    def chosen(self, index):
        self.changed(self.get())
        self.fire("<<ComboboxSelected>>")

    def get(self):
        return self.q.currentText()

    def current(self, i=None):
        if i is not None:
            self.q.setCurrentIndex(i)
            self.changed(self.get())
        return self.q.currentIndex()

    def set(self, value):
        with C.QSignalBlocker(self.q):
            self.q.setCurrentIndex(self.q.findText(str(value)))
            if self.q.isEditable():
                self.q.setEditText(str(value))


class Text(Control):
    widget = W.QPlainTextEdit

    def setup(self, kw):
        self.q.setMinimumHeight(44)
        self.q.setTabChangesFocus(True)

    def delete(self, *args):
        self.q.clear()

    def insert(self, index, text, *tags):
        self.q.moveCursor(G.QTextCursor.End)
        fmt = G.QTextCharFormat()
        if "title" in tags:
            fmt.setFontWeight(G.QFont.Bold)
            fmt.setForeground(G.QColor("#74dfd1"))
        self.q.textCursor().insertText(str(text), fmt)

    def see(self, index):
        self.q.ensureCursorVisible()


class Progressbar(Control):
    widget = W.QProgressBar

    def configure(self, **kw):
        self.q.setTextVisible(False)
        self.q.setRange(0, 0 if kw.get("mode") == "indeterminate" else 1000)
        if "value" in kw:
            self.q.setValue(round(kw["value"] * 1000))

    def start(self, delay):
        self.q.setRange(0, 0)

    def stop(self):
        self.q.setRange(0, 1000)


class Scale(Control):
    widget = W.QSlider

    def setup(self, kw):
        self.lo, self.hi = kw["from_"], kw["to"]
        self.q.setOrientation(Qt.Horizontal)
        self.q.setRange(0, 10000)
        self.q.valueChanged.connect(lambda i: self.command(self.lo + (self.hi-self.lo)*i/10000))

    def set(self, value):
        with C.QSignalBlocker(self.q):
            self.q.setValue(round(10000*(value-self.lo)/(self.hi-self.lo)))


class Separator(Control):
    widget = W.QFrame

    def setup(self, kw):
        self.q.setFrameShape(W.QFrame.VLine if kw.get("orient") == "vertical" else W.QFrame.HLine)


class Scrollbar(Control):
    # The corresponding native view already owns its scroll bars.
    def set(self, *args):
        pass


class PanedWindow(Control):
    widget = W.QSplitter

    def setup(self, kw):
        self.q.setOrientation(Qt.Vertical if kw.get("orient") == "vertical" else Qt.Horizontal)
        self.weights = []

    def add(self, child, weight=1):
        self.q.addWidget(child.q)
        self.weights.append(weight)
        self.q.setSizes([1000 * w for w in self.weights])

    def sashpos(self, i, x):
        self.q.setSizes([x, max(1, self.q.width()-x)])


class Notebook(Control):
    widget = W.QTabWidget

    def setup(self, kw):
        self.q.currentChanged.connect(lambda i: self.after(0, lambda: self.fire("<<NotebookTabChanged>>")))

    def add(self, child, text):
        self.q.addTab(child.q, tr(text))

    def index(self, item):
        return item if isinstance(item, int) else self.q.indexOf(item.q)

    def select(self, item=None):
        if item is not None:
            self.q.setCurrentIndex(self.index(item))
        return self.q.currentIndex()

    def tab(self, item, **kw):
        if "text" in kw:
            self.q.setTabText(self.index(item), tr(kw["text"]))
        if "state" in kw:
            self.q.setTabEnabled(self.index(item), kw["state"] != "disabled")


class Treeview(Control):
    widget = W.QTreeWidget

    def setup(self, kw):
        self.items = {}
        self.tags = {}
        self.counter = 0
        self.columns = list(kw.get("columns", ()))
        if "tree" in kw.get("show", "tree headings"):
            self.columns.insert(0, "#0")
        self.q.setColumnCount(len(self.columns))
        self.q.setHeaderLabels([""] * len(self.columns))
        self.q.setRootIsDecorated("#0" in self.columns)
        self.q.setHeaderHidden("headings" not in kw.get("show", "tree headings"))
        self.q.setSelectionMode(W.QAbstractItemView.SingleSelection if kw.get("selectmode") == "browse"
                                else W.QAbstractItemView.ExtendedSelection)
        self.q.viewport().installEventFilter(self)
        self.q.itemSelectionChanged.connect(self.notify)
        self.q.header().setStretchLastSection(False)
        self.q.setUniformRowHeights(True)
        self.q.setMinimumHeight(65)
        self.pending = False

    def notify(self):
        if not self.pending:
            self.pending = True
            self.after(0, self.dispatch)

    def dispatch(self):
        self.pending = False
        self.fire("<<TreeviewSelect>>")

    def heading(self, key, text, **kw):
        self.q.headerItem().setText(self.columns.index(key), tr(text))

    def column(self, key, width=100, stretch=True, **kw):
        i = self.columns.index(key)
        self.q.setColumnWidth(i, width)
        if stretch:
            self.q.header().setSectionResizeMode(i, W.QHeaderView.Stretch)

    def tag_configure(self, key, **options):
        self.tags[key] = options

    def insert(self, parent, index, iid=None, **kw):
        self.counter += 1
        key = str(iid) if iid is not None else f"I{self.counter}"
        item = W.QTreeWidgetItem(self.items[str(parent)] if parent else self.q)
        item.setData(0, Qt.UserRole, key)
        self.items[key] = item
        self.item(key, **kw)
        return key

    def item(self, key, option=None, **kw):
        it = self.items[str(key)]
        offset = int("#0" in self.columns)
        if "text" in kw:
            it.setText(0, str(kw["text"]))
        if "open" in kw:
            it.setExpanded(kw["open"])
        for i, value in enumerate(kw.get("values", ())):
            it.setText(i + offset, str(value))
        for tag in kw.get("tags", ()):
            style = self.tags.get(tag, {})
            if "foreground" in style:
                it.setForeground(0, G.QColor(style["foreground"]))
        if option:
            return {"open": it.isExpanded(), "text": it.text(0),
                    "values": tuple(it.text(i) for i in range(offset, len(self.columns)))}[option]

    def get_children(self, key=""):
        it = self.items[str(key)] if key else self.q.invisibleRootItem()
        return tuple(self.key_of(it.child(i)) for i in range(it.childCount()))

    def delete(self, *keys):
        for key in keys:
            if str(key) not in self.items:
                continue
            self.delete(*self.get_children(key))
            it = self.items.pop(str(key))
            (it.parent() or self.q.invisibleRootItem()).removeChild(it)

    def exists(self, key):
        return str(key) in self.items

    def key_of(self, it):
        return it.data(0, Qt.UserRole) if it else ""

    def selection(self):
        return tuple(self.key_of(it) for it in self.q.selectedItems())

    def selection_set(self, keys):
        with C.QSignalBlocker(self.q):
            self.q.clearSelection()
            for key in keys if isinstance(keys, (tuple, list)) else [keys]:
                if self.exists(key):
                    self.items[str(key)].setSelected(True)
        self.notify()

    def focus(self, key=None):
        if key is not None and self.exists(key):
            self.q.setCurrentItem(self.items[str(key)], 0, C.QItemSelectionModel.NoUpdate)
        return self.key_of(self.q.currentItem())

    def next(self, key):
        return self.key_of(self.q.itemBelow(self.items[key])) if key in self.items else ""

    def prev(self, key):
        return self.key_of(self.q.itemAbove(self.items[key])) if key in self.items else ""

    def see(self, key):
        if self.exists(key):
            self.q.scrollToItem(self.items[str(key)])

    def identify_row(self, y):
        return self.key_of(self.q.itemAt(5, y))

    def identify_column(self, x):
        return "#" + str(self.q.columnAt(x) + int("#0" not in self.columns))


class Canvas(Control):
    widget = W.QGraphicsView

    def setup(self, kw):
        self.scene = W.QGraphicsScene(self.q)
        self.q.setScene(self.scene)
        self.q.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.q.viewport().installEventFilter(self)
        self.q.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.q.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.q.setRenderHint(G.QPainter.Antialiasing)
        self.q.setSceneRect(0, 0, 1, 1)
        self.q.setMinimumSize(90, 60)

    def create_window(self, pos, window, **kw):
        self.q.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.q.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        proxy = self.scene.addWidget(window.q)
        proxy.geometryChanged.connect(lambda: self.q.setSceneRect(self.scene.itemsBoundingRect()) if not self.dead else None)
        self.q.setSceneRect(self.scene.itemsBoundingRect())
        return proxy

    def itemconfigure(self, proxy, width):
        proxy.setMinimumWidth(max(1, width - 24))

    def bbox(self, key):
        return self.scene.itemsBoundingRect()

    def bind_all(self, *args):
        # QGraphicsView handles scrolling itself.
        self.q.setInteractive(True)

    def unbind_all(self, *args):
        self.q.setInteractive(True)

    def delete(self, tag):
        if tag == "all":
            self.scene.clear()
        elif isinstance(tag, W.QGraphicsItem):
            self.scene.removeItem(tag)
        else:
            for item in self.scene.items():
                if item.data(0) == tag:
                    self.scene.removeItem(item)

    def position(self, item, x, y, anchor):
        rect = item.boundingRect()
        item.setPos(float(x) - (0 if "w" in anchor else rect.width()/2),
                    float(y) - (0 if "n" in anchor else rect.height()/2))
        return item

    def create_image(self, x, y, image, anchor="", **kw):
        return self.position(self.scene.addPixmap(image), x, y, anchor)

    def create_text(self, x, y, text, fill="white", anchor="", **kw):
        item = self.scene.addText(text)
        item.setDefaultTextColor(G.QColor(fill))
        if kw.get("width", 0) > 0:
            item.setTextWidth(kw["width"])
        return self.position(item, x, y, anchor)

    def create_rectangle(self, x, y, x1, y1, fill="", outline="white", **kw):
        return self.scene.addRect(x, y, x1-x, y1-y, G.QPen(G.QColor(outline or "transparent")),
                                  G.QBrush(G.QColor(fill or "transparent")))

    def create_line(self, *coords, fill="white", width=1, tags="", dash=None, **kw):
        path = G.QPainterPath()
        path.moveTo(*coords[:2])
        for i in range(2, len(coords), 2):
            path.lineTo(*coords[i:i+2])
        pen = G.QPen(G.QColor(fill), width)
        if dash:
            pen.setStyle(Qt.DashLine)
        self.scene.addPath(path, pen).setData(0, tags)

    def create_polygon(self, *coords, outline, fill="", **kw):
        self.create_line(*coords, *coords[:2], fill=outline, **kw)


class Menu(Control):
    widget = W.QMenu

    def add_command(self, label, command):
        self.q.addAction(label, command)

    def tk_popup(self, x, y):
        self.q.exec(C.QPoint(x, y))

    def grab_release(self):
        self.destroy()


def parent_of(parent=None):
    return parent.q if parent else W.QApplication.activeWindow()


def dialog(fn, parent=None, title="", initialdir="", initialfile="", filetypes=(), **kw):
    import os
    filters = ";;".join(f"{tr(name)} ({pattern})" for name, pattern in filetypes)
    path = os.path.join(initialdir or "", initialfile or "")
    if fn == "askdirectory":
        return W.QFileDialog.getExistingDirectory(parent_of(parent), tr(title), path)
    method = {"askopenfilename": W.QFileDialog.getOpenFileName, "askopenfilenames": W.QFileDialog.getOpenFileNames,
              "asksaveasfilename": W.QFileDialog.getSaveFileName}[fn]
    result = method(parent_of(parent), tr(title), path, filters)[0]
    if fn == "asksaveasfilename" and result and not os.path.splitext(result)[1]:
        result += kw.get("defaultextension", "")
    return result


def askstring(title, prompt, parent=None, initialvalue="", **kw):
    text, ok = W.QInputDialog.getText(parent_of(parent), tr(title), tr(prompt), text=initialvalue)
    return text if ok else None


def message(kind, title, message, parent=None, **kw):
    box = W.QMessageBox
    args = parent_of(parent), tr(title), tr(message)
    if kind.startswith("ask"):
        buttons = box.Yes | box.No
        if kind == "askyesnocancel":
            buttons |= box.Cancel
        result = box.question(*args, buttons, box.No)
        return None if result == box.Cancel else result == box.Yes
    return {"showinfo": box.information, "showerror": box.critical, "showwarning": box.warning}[kind](*args)


filedialog = SimpleNamespace(**{key: partial(dialog, key) for key in
                              ("askdirectory", "askopenfilename", "askopenfilenames", "asksaveasfilename")})
simpledialog = SimpleNamespace(askstring=askstring)
messagebox = SimpleNamespace(**{key: partial(message, key) for key in
                              ("askyesno", "askyesnocancel", "showerror", "showinfo", "showwarning")})
ttk = sys.modules[__name__]


class Style:
    def lookup(self, name, key):
        return {"background": "#161e29", "foreground": "#e0e9f4"}.get(key)


standard_style = Style


def match_theme_to_siril(root, siril):
    root.q.setStyleSheet(STYLE)


def create_tooltip(control, text):
    control.q.setToolTip(text)

