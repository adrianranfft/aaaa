"""Shared GUI building blocks: colours, tooltip, form fields, log, background worker."""

from __future__ import annotations

import json
import os
import queue
import threading
import traceback
from aaaa_common import desktop
if desktop.qt:
    from aaaa_common import qt_controls as tk
else:
    import tkinter as tk
if desktop.qt:
    from aaaa_common.qt_controls import ttk
else:
    from tkinter import ttk

from aaaa_common.i18n import _, tr

# colours as in the mock-ups (dark, Siril-like)
BG = "#17191c"
PANEL = "#202327"
FIELD = "#1c1f23"
BORDER = "#33373d"
TEXT = "#e7e9ec"
MUTED = "#a7adb5"
ACCENT = "#2f6fbf"
OK = "#8fd3aa"
WARN = "#f0c48a"
ERR = "#f2a19b"


# =============================================================================
# app configuration (per computer)
# =============================================================================

APP_DIR = "siril-pppp"
# earlier names of the configuration folder, newest first: "WFPPPP" (0.2) and "PanelStack" (up to 0.1)
OLD_APP_DIRS = ("siril-wfpppp", "siril-panelstack")


def config_path():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    p = os.path.join(base, APP_DIR, "config.json")
    if not os.path.isfile(p):
        for old_dir in OLD_APP_DIRS:
            old = os.path.join(base, old_dir, "config.json")
            if os.path.isfile(old):
                # take over the settings from an earlier name; the old folder stays untouched
                os.makedirs(os.path.dirname(p), exist_ok=True)
                import shutil
                shutil.copy2(old, p)
                break
    return p


def work_root():
    """
    Local work folder for large intermediate files – deliberately NOT in the profile folder,
    which often lies in OneDrive/Nextcloud and would otherwise sync gigabytes.
    """
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("TEMP") or os.path.join(os.path.expanduser("~"), ".cache")
    d = os.path.join(base, APP_DIR, "arbeit")
    os.makedirs(d, exist_ok=True)
    return d


def load_config():
    try:
        with open(config_path(), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_config(cfg):
    p = config_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=2, ensure_ascii=False)


# =============================================================================
# style
# =============================================================================

def apply_style(root):
    if desktop.qt:
        return
    root.configure(bg=BG)
    st = ttk.Style(root)
    try:
        st.theme_use("clam")
    except tk.TclError:
        pass
    st.configure(".", background=PANEL, foreground=TEXT, fieldbackground=FIELD,
                 bordercolor=BORDER, lightcolor=PANEL, darkcolor=PANEL, troughcolor=FIELD,
                 selectbackground=ACCENT, selectforeground="#ffffff", insertcolor=TEXT)
    st.configure("TFrame", background=PANEL)
    st.configure("Bg.TFrame", background=BG)
    st.configure("TLabel", background=PANEL, foreground=TEXT)
    st.configure("Muted.TLabel", foreground=MUTED)
    st.configure("Title.TLabel", font=("", 13, "bold"))
    st.configure("Ok.TLabel", foreground=OK)
    st.configure("Warn.TLabel", foreground=WARN)
    st.configure("Err.TLabel", foreground=ERR)
    st.configure("Help.TLabel", foreground=TEXT)
    st.configure("TLabelframe", background=PANEL, bordercolor=BORDER)
    st.configure("TLabelframe.Label", background=PANEL, foreground=TEXT, font=("", 10, "bold"))
    st.configure("TButton", background="#2a2e33", foreground=TEXT, bordercolor="#3d424a", padding=(10, 4))
    st.map("TButton", background=[("active", "#353a40"), ("disabled", "#23262a")],
           foreground=[("disabled", "#6b7280")])
    st.configure("Accent.TButton", background=ACCENT, foreground="#ffffff", bordercolor="#4b8fe0")
    st.map("Accent.TButton", background=[("active", "#3a7ed4"), ("disabled", "#2a3a50")])
    st.configure("Danger.TButton", background="#2e2222", foreground=ERR, bordercolor="#5a3434")
    st.configure("Warn.TButton", background="#2e2620", foreground=WARN, bordercolor="#6b4b2a")
    for w in ("TCheckbutton", "TRadiobutton"):
        st.configure(w, background=PANEL, foreground=TEXT, indicatorbackground=FIELD,
                     indicatorforeground="#ffffff", indicatorrelief="flat", indicatormargin=(0, 0, 6, 0))
        st.map(w, background=[("active", PANEL)],
               indicatorbackground=[("disabled", "#2a2e33"), ("selected", ACCENT), ("pressed", "#3a7ed4"),
                                    ("!selected", FIELD)],
               indicatorforeground=[("selected", "#ffffff"), ("!selected", FIELD)])
    st.configure("TEntry", fieldbackground=FIELD, foreground=TEXT)
    st.configure("TCombobox", fieldbackground=FIELD, foreground=TEXT, arrowcolor=TEXT)
    st.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", TEXT)])
    st.configure("TNotebook", background=BG, bordercolor=BORDER)
    st.configure("TNotebook.Tab", background="#202327", foreground=MUTED, padding=(14, 6))
    st.map("TNotebook.Tab", background=[("selected", "#2a2e33")], foreground=[("selected", "#ffffff")])
    st.configure("Treeview", background=FIELD, fieldbackground=FIELD, foreground=TEXT, rowheight=24,
                 bordercolor=BORDER)
    st.configure("Treeview.Heading", background="#2a2e33", foreground=MUTED)
    st.map("Treeview", background=[("selected", "#243246")], foreground=[("selected", "#ffffff")])
    st.configure("Horizontal.TProgressbar", background="#4f9bff", troughcolor=FIELD)
    root.option_add("*TCombobox*Listbox.background", FIELD)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    return st


# =============================================================================
# tooltip (help on mouse-over)
# =============================================================================

class Tooltip:
    def __init__(self, widget, text, delay=450, width=380):
        self.w, self.text, self.delay, self.width = widget, text, delay, width
        if desktop.qt:
            widget.q.setToolTip(tr(text))
            return
        self.tip = None
        self.job = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _e=None):
        self._cancel()
        self.job = self.w.after(self.delay, self._show)

    def _cancel(self):
        if self.job:
            self.w.after_cancel(self.job)
            self.job = None

    def _show(self):
        if self.tip or not self.text:
            return
        x = self.w.winfo_rootx() + 12
        y = self.w.winfo_rooty() + self.w.winfo_height() + 6
        self.tip = tk.Toplevel(self.w)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        tk.Label(self.tip, text=tr(self.text), justify="left", wraplength=self.width, bg="#2b3038",
                 fg=TEXT, relief="solid", borderwidth=1, padx=8, pady=6).pack()

    def _hide(self, _e=None):
        self._cancel()
        if self.tip:
            self.tip.destroy()
            self.tip = None


def tip(widget, text):
    Tooltip(widget, text)
    return widget


def help_label(parent, text, tooltip, **grid):
    """Label with help (dotted underline as in the mock-up)."""
    lab = ttk.Label(parent, text=text, cursor="question_arrow")
    if desktop.qt:
        lab.q.setToolTip(tr(tooltip))
        if grid:
            lab.grid(**grid)
        return lab
    try:
        import tkinter.font as tkfont
        f = tkfont.nametofont("TkDefaultFont").copy()
        f.configure(underline=True)
        lab.configure(font=f)
    except tk.TclError:
        pass
    Tooltip(lab, tooltip)
    if grid:
        lab.grid(**grid)
    return lab


# =============================================================================
# fields
# =============================================================================

class NumberField:
    """Number as an entry with validation (comma allowed)."""

    def __init__(self, parent, value, kind=float, lo=None, hi=None, width=8):
        self.kind, self.lo, self.hi = kind, lo, hi
        self.var = tk.StringVar(value=self._fmt(value))
        self.entry = ttk.Entry(parent, textvariable=self.var, width=width, justify="right")
        self.entry.bind("<FocusOut>", lambda _e: self.var.set(self._fmt(self.get())))

    def _fmt(self, v):
        from aaaa_common import i18n
        t = f"{v:g}" if self.kind is float else str(int(v))
        return t.replace(".", ",") if i18n.LANG == "de" else t

    def get(self, default=0):
        try:
            v = self.kind(float(self.var.get().replace(",", ".")))
        except ValueError:
            return default
        if self.lo is not None:
            v = max(self.lo, v)
        if self.hi is not None:
            v = min(self.hi, v)
        return v

    def set(self, v):
        self.var.set(self._fmt(v))


# =============================================================================
# log + progress
# =============================================================================

class KeyCombo(ttk.Combobox):
    """
    Read-only dropdown that works with technical keys (.claude/rules/dropdown-keys.md): items are
    (key, German label) pairs; only the label is shown, translated into the UI language. key() / set_key()
    never touch the shown text, so a translation can never leak into data, files or projects.
    default None (or a key not in the list) shows no selection, e.g. for action lists.
    """

    def __init__(self, parent, items, default=None, on_change=None, **kw):
        kw.setdefault("state", "readonly")
        super().__init__(parent, **kw)
        self._keys = []
        self.set_items(items, default)
        if on_change is not None:
            self.bind("<<ComboboxSelected>>", lambda _e: on_change())

    def set_items(self, items, key=None):
        items = list(items)
        self._keys = [k for k, _l in items]
        self.configure(values=[_(str(lbl)) for _k, lbl in items])
        if key in self._keys:
            self.set_key(key)
        else:
            self.set("")

    @property
    def keys(self):
        return list(self._keys)

    def key(self, default=None):
        """Key of the shown entry, or default when nothing is selected."""
        i = self.current()
        return self._keys[i] if 0 <= i < len(self._keys) else default

    def set_key(self, key):
        """Show the entry of key; an unknown key shows no selection. -> True if found"""
        if key in self._keys:
            self.current(self._keys.index(key))
            return True
        self.set("")
        return False


class LogPanel(ttk.Frame):
    def __init__(self, parent, height=8):
        super().__init__(parent)
        top = ttk.Frame(self)
        top.pack(fill="x", padx=8, pady=(6, 2))
        self.status = ttk.Label(top, text="Bereit", style="Muted.TLabel")
        self.status.pack(side="left")
        self.pb = ttk.Progressbar(self, mode="determinate", maximum=1.0)
        self.pb.pack(fill="x", padx=8, pady=(0, 4))
        self.text = tk.Text(self, height=height, bg=FIELD, fg="#b9bec5", insertbackground=TEXT,
                            relief="flat", wrap="word", font=("Consolas", 9), borderwidth=0)
        sb = ttk.Scrollbar(self, command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set, state="disabled")
        self.text.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=(0, 8))
        sb.pack(side="right", fill="y", pady=(0, 8))

    def write(self, msg):
        import time
        self.text.configure(state="normal")
        self.text.insert("end", time.strftime("%H:%M:%S  ") + msg + "\n")
        self.text.see("end")
        self.text.configure(state="disabled")

    def progress(self, msg, frac):
        self.status.configure(text=tr(msg))
        if frac is None:
            self.pb.configure(mode="indeterminate")
            self.pb.start(60)
        else:
            self.pb.stop()
            self.pb.configure(mode="determinate", value=max(0.0, min(1.0, frac)))


# =============================================================================
# background work
# =============================================================================

class Worker:
    """
    Runs a function in a thread. Log/progress reach the interface via a
    queue (tkinter is not thread-safe).
    """

    def __init__(self, root, log_panel, siril=None):
        self.root, self.logp, self.siril = root, log_panel, siril
        self.q = queue.Queue()
        self.thread = None
        self.on_done = None
        self.cancel = threading.Event()
        self.root.after(100, self._poll)

    def busy(self):
        return self.thread is not None and self.thread.is_alive()

    def log(self, msg):
        self.q.put(("log", msg))
        if self.siril is not None:
            try:
                self.siril.log(msg)
            except Exception:
                pass

    def progress(self, msg, frac):
        self.q.put(("progress", (msg, frac)))
        if self.siril is not None and frac is not None:
            try:
                self.siril.update_progress(msg, float(frac))
            except Exception:
                pass

    def start(self, fn, on_done=None, title="Arbeite …"):
        if self.busy():
            return False
        self.cancel.clear()
        self.on_done = on_done
        self.progress(title, None)

        def run():
            try:
                res = fn(self)
                self.q.put(("done", (True, res)))
            except Exception as e:  # noqa: BLE001
                from aaaa_common.siril_adapter import Cancelled
                if isinstance(e, Cancelled):
                    self.q.put(("log", _("Abgebrochen.")))
                    self.q.put(("done", (False, None)))
                else:
                    self.q.put(("log", _("FEHLER: {error}", error=e)))
                    self.q.put(("log", traceback.format_exc().strip().splitlines()[-1]))
                    self.q.put(("done", (False, e)))
        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()
        return True

    def _poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "log":
                    self.logp.write(val)
                elif kind == "progress":
                    self.logp.progress(*val)
                elif kind == "done":
                    ok, res = val
                    self.logp.progress("Fertig" if ok else "Beendet mit Fehler", 1.0 if ok else 0.0)
                    if self.siril is not None:
                        try:
                            self.siril.reset_progress()
                        except Exception:
                            pass
                    if self.on_done:
                        self.on_done(ok, res)
        except queue.Empty:
            pass
        try:
            self.root.after(100, self._poll)
        except tk.TclError:
            pass


# =============================================================================
# Siril connection
# =============================================================================

def connect_siril():
    """-> (siril | None, message). Without Siril the interface runs in dry-run mode."""
    try:
        import sirilpy as s
    except ImportError:
        return None, _("sirilpy nicht gefunden – Trockenlauf (Befehle werden nur protokolliert)")
    try:
        si = s.SirilInterface()
        si.connect()
        try:
            si.cmd("requires", "1.4.0")
        except Exception:
            return si, _("Siril-Version älter als 1.4 – bitte aktualisieren")
        return si, _("Mit Siril verbunden")
    except Exception as e:  # noqa: BLE001
        return None, _("Keine Verbindung zu Siril ({e}) – Trockenlauf", e=e)


def ensure_packages(pkgs):
    """Install missing packages via sirilpy only if they are really missing (fast start)."""
    import importlib.util
    missing = [pip for mod, pip in pkgs if importlib.util.find_spec(mod) is None]
    if not missing:
        return
    try:
        import sirilpy as s
        for p in missing:
            s.ensure_installed(p)
    except ImportError:
        raise RuntimeError("Fehlende Pakete: " + ", ".join(missing))


def open_folder(path):
    import subprocess
    import sys
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


class ScrollFrame(ttk.Frame):
    """Vertically scrollable area; build the content in .inner."""

    def __init__(self, parent, **kw):
        super().__init__(parent, **kw)
        self.canvas = tk.Canvas(self, bg=PANEL, highlightthickness=0)
        self.sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        self.canvas.configure(yscrollcommand=self.sb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.sb.pack(side="right", fill="y")
        for w in (self.canvas, self.inner):
            w.bind("<Enter>", lambda _e: self._wheel(True))
            w.bind("<Leave>", lambda _e: self._wheel(False))

    def _wheel(self, on):
        if on:
            self.canvas.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120), "units"))
            self.canvas.bind_all("<Button-4>", lambda _e: self.canvas.yview_scroll(-2, "units"))
            self.canvas.bind_all("<Button-5>", lambda _e: self.canvas.yview_scroll(2, "units"))
        else:
            for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                self.canvas.unbind_all(ev)
