"""Siril-Stacking für Windows, mit Python 3.10+ und Tkinter.

Datei per Doppelklick oder mit "py Siril-Stacking.pyw" öffnen.
Siril 1.4 installieren. Community-Skripte in Siril unter Einstellungen >
Skripte über das Online-Repository laden. Die Anwendung selbst arbeitet offline.

Als Panelordner den Ordner oberhalb von lights, darks, biases und flats wählen.
Für Standardläufe liegen Ergebnisse und Log in einem neuen Unterordner.
Eigene .ssf-Skripte laufen direkt im gewählten Ordner mit ihrer eigenen Logik.
"""

import os
import queue
import shutil
import subprocess
import tempfile
import threading
import tkinter as tk
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


@dataclass(frozen=True)
class Mode:
    script_name: str
    folders: tuple[str, ...]


MODES = {
    "Ohne DBF · nur Lights": Mode(
        "OSC_Preprocessing_WithoutDBF.ssf", ("lights",)
    ),
    "Mit DBF · Darks, Bias und Flats": Mode(
        "OSC_Preprocessing.ssf", ("lights", "darks", "biases", "flats")
    ),
    "Mit Flats und Bias · ohne Darks": Mode(
        "OSC_Preprocessing_WithoutDark.ssf", ("lights", "biases", "flats")
    ),
    "Ohne Flats · nur Darks zur Kalibrierung": Mode(
        "OSC_Preprocessing_WithoutFlat.ssf", ("lights", "darks")
    ),
    "Eigenes Siril-Skript (.ssf)": Mode("", ()),
}
FRAME_EXTENSIONS = {
    ".nef", ".nrw", ".fit", ".fits", ".fts", ".dng",
    ".cr2", ".cr3", ".arw", ".raf", ".orf", ".rw2",
}


def env_path(name: str) -> Path | None:
    value = os.environ.get(name)
    return Path(value) if value else None


def default_cli() -> str:
    for key in ("ProgramW6432", "ProgramFiles"):
        base = env_path(key)
        if base:
            for candidate in (base / "Siril/bin/siril-cli.exe", base / "Siril/siril-cli.exe"):
                if candidate.is_file():
                    return str(candidate)
    return shutil.which("siril-cli") or ""


def find_script(script_name: str, cli: Path) -> Path | None:
    folders = [cli.parent / "scripts", cli.parent.parent / "scripts"]
    for key, relative in (
        ("LOCALAPPDATA", "siril-scripts/preprocessing"),
        ("APPDATA", "siril/scripts"),
    ):
        base = env_path(key)
        if base:
            folders.append(base / relative)
    return next(
        (folder / script_name for folder in folders if (folder / script_name).is_file()),
        None,
    )


def frame_sources(project: Path, mode: Mode) -> dict[str, list[Path]]:
    sources = {}
    for folder in mode.folders:
        directory = project / folder
        if not directory.is_dir():
            raise ValueError(f"Der benötigte Ordner fehlt: {directory}")
        files = sorted(
            path for path in directory.iterdir()
            if path.is_file() and path.suffix.lower() in FRAME_EXTENSIONS
        )
        minimum = 2 if folder == "lights" else 1
        if len(files) < minimum:
            raise ValueError(f"{directory} braucht mindestens {minimum} passende Bilddatei(en).")
        sources[folder] = files
    return sources


def prepare_frames(run_dir: Path, sources: dict[str, list[Path]]) -> None:
    for folder, files in sources.items():
        target = run_dir / folder
        target.mkdir()
        for source in files:
            try:
                os.link(source, target / source.name)
            except OSError:
                shutil.copy2(source, target / source.name)


def run_siril(
    cli: Path, script: Path, project: Path, sources: dict[str, list[Path]],
    events: queue.Queue,
) -> None:
    try:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        session = Path(tempfile.mkdtemp(prefix=f"Siril-{stamp}-", dir=project))
        log_path = session / "siril.log"
        events.put(("folder", session))
        work_dir = session if sources else project
        with log_path.open("w", encoding="utf-8", buffering=1) as log:
            def report(line: str) -> None:
                log.write(line + "\n")
                events.put(("line", line))

            try:
                report(f"Skript: {script}")
                report(f"Arbeitsordner: {work_dir}")
                if sources:
                    report("Bereite Eingabedateien vor …")
                    prepare_frames(session, sources)
                with subprocess.Popen(
                    [str(cli), "-d", str(work_dir), "-s", str(script)],
                    cwd=work_dir,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                ) as process:
                    assert process.stdout is not None
                    for line in process.stdout:
                        report(line.rstrip())
                    exit_code = process.wait()
                report(f"Siril-Rückgabecode: {exit_code}")
                if exit_code:
                    events.put(("done", f"Siril meldet einen Fehler ({exit_code}). Siehe Log."))
                    return
                if not sources:
                    events.put(("done", "Eigenes Skript beendet. Ausgaben stehen im Arbeitsordner laut Skript."))
                    return
                results = sorted(
                    path.name for path in session.glob("result*")
                    if path.is_file() and path.suffix.lower() in {".fit", ".fits", ".fts"}
                )
                if results:
                    events.put(("done", "Fertig · " + ", ".join(results)))
                else:
                    events.put(("done", "Siril beendet. Keine result*.fit(s)-Datei gefunden. Siehe Log."))
            except OSError as error:
                report(f"Fehler: {error}")
                events.put(("done", "Lauf fehlgeschlagen. Siehe Log."))
    except OSError as error:
        events.put(("done", f"Laufordner oder Log konnte nicht erstellt werden: {error}"))


class StackingApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.cli = tk.StringVar(value=default_cli())
        self.project = tk.StringVar()
        self.mode = tk.StringVar(value=next(iter(MODES)))
        self.script = tk.StringVar()
        self.status = tk.StringVar(value="Panelordner auswählen und Kalibrierung festlegen.")
        self.events = queue.Queue()
        self.session = None
        self.running = False

        root.title("Siril-Stacking")
        root.geometry("860x580")
        root.minsize(630, 400)
        root.protocol("WM_DELETE_WINDOW", self.close)
        panel = ttk.Frame(root, padding=16)
        panel.pack(fill="both", expand=True)
        panel.columnconfigure(1, weight=1)
        panel.rowconfigure(7, weight=1)

        self.path_row(panel, 0, "Siril-CLI", self.cli, self.choose_cli)
        self.path_row(panel, 1, "Panelordner", self.project, self.choose_project)
        ttk.Label(panel, text="Kalibrierung").grid(row=2, column=0, sticky="w")
        mode_control = ttk.Combobox(
            panel, textvariable=self.mode, values=list(MODES), state="readonly"
        )
        mode_control.grid(row=2, column=1, columnspan=2, sticky="ew", pady=5)
        self.path_row(panel, 3, "Skriptdatei", self.script, self.choose_script)
        self.hint = ttk.Label(panel, text="", wraplength=600)
        self.hint.grid(row=4, column=1, columnspan=2, sticky="w", pady=(2, 10))
        mode_control.bind("<<ComboboxSelected>>", self.mode_changed)
        self.mode_changed()

        actions = ttk.Frame(panel)
        actions.grid(row=5, column=1, columnspan=2, sticky="w")
        self.start_button = ttk.Button(actions, text="Siril starten", command=self.start)
        self.start_button.pack(side="left")
        self.folder_button = ttk.Button(
            actions, text="Laufordner öffnen", command=self.open_folder, state="disabled"
        )
        self.folder_button.pack(side="left", padx=8)
        ttk.Label(panel, textvariable=self.status, wraplength=740).grid(
            row=6, column=0, columnspan=3, sticky="w", pady=(10, 5)
        )
        self.log = tk.Text(panel, height=10, wrap="word", state="disabled")
        self.log.grid(row=7, column=0, columnspan=2, sticky="nsew")
        scrollbar = ttk.Scrollbar(panel, orient="vertical", command=self.log.yview)
        scrollbar.grid(row=7, column=2, sticky="ns")
        self.log.configure(yscrollcommand=scrollbar.set)
        root.after(100, self.poll_events)

    def path_row(self, panel, row, label, variable, choose) -> None:
        ttk.Label(panel, text=label).grid(row=row, column=0, sticky="w", padx=(0, 10))
        ttk.Entry(panel, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=5)
        ttk.Button(panel, text="Auswählen…", command=choose).grid(
            row=row, column=2, sticky="ew", padx=(8, 0)
        )

    def choose_cli(self) -> None:
        path = filedialog.askopenfilename(
            title="Siril-CLI auswählen", filetypes=[("Windows-Programm", "*.exe"), ("Alle", "*")]
        )
        if path:
            self.cli.set(path)

    def choose_project(self) -> None:
        path = filedialog.askdirectory(title="Ordner oberhalb von lights auswählen")
        if path:
            self.project.set(path)

    def choose_script(self) -> None:
        path = filedialog.askopenfilename(
            title="Siril-Skript auswählen", filetypes=[("Siril-Skript", "*.ssf")]
        )
        if path:
            self.script.set(path)

    def mode_changed(self, _event=None) -> None:
        self.script.set("")
        mode = MODES[self.mode.get()]
        if mode.folders:
            self.hint.configure(
                text=f"Ordner: {', '.join(mode.folders)}. Skriptdatei leer lassen für {mode.script_name}"
            )
        else:
            self.hint.configure(text="Eigene .ssf auswählen. Sie läuft direkt im Panelordner.")

    def start(self) -> None:
        try:
            cli_text = self.cli.get().strip()
            project_text = self.project.get().strip()
            if not cli_text or not Path(cli_text).is_file():
                raise ValueError("Bitte siril-cli.exe aus der Siril-Installation auswählen.")
            if not project_text or not Path(project_text).is_dir():
                raise ValueError("Bitte einen vorhandenen Panelordner auswählen.")
            cli, project = Path(cli_text).resolve(), Path(project_text).resolve()
            mode = MODES[self.mode.get()]
            script_text = self.script.get().strip()
            script = Path(script_text).resolve() if script_text else None
            if script is None and mode.script_name:
                script = find_script(mode.script_name, cli)
            if script is None or not script.is_file() or script.suffix.lower() != ".ssf":
                raise ValueError(
                    f"Skript fehlt: {mode.script_name or 'eigene .ssf-Datei'}. "
                    "Community-Skripte in Siril laden oder Skriptdatei auswählen."
                )
            if mode.script_name and script.name.casefold() != mode.script_name.casefold():
                raise ValueError("Diese Skriptdatei passt nicht zur Auswahl. Für eigene Dateien den Modus wechseln.")
            sources = frame_sources(project, mode)
        except (ValueError, OSError) as error:
            messagebox.showerror("Siril-Stacking", str(error))
            return

        self.running = True
        self.session = None
        self.start_button.configure(state="disabled")
        self.folder_button.configure(state="disabled")
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        self.status.set("Siril-Lauf wird vorbereitet …")
        threading.Thread(
            target=run_siril, args=(cli, script, project, sources, self.events), daemon=True
        ).start()

    def poll_events(self) -> None:
        lines = []
        for _ in range(300):
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "line":
                lines.append(value)
            elif kind == "folder":
                self.session = value
                self.folder_button.configure(state="normal")
                self.status.set(f"Siril läuft · {value.name}")
            elif kind == "done":
                self.running = False
                self.start_button.configure(state="normal")
                self.status.set(value)
        if lines:
            self.log.configure(state="normal")
            self.log.insert("end", "\n".join(lines) + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
        self.root.after(100, self.poll_events)

    def open_folder(self) -> None:
        if self.session is not None:
            try:
                os.startfile(str(self.session))
            except (OSError, AttributeError) as error:
                messagebox.showerror("Laufordner", str(error))

    def close(self) -> None:
        if self.running:
            messagebox.showinfo("Siril-Stacking", "Siril läuft noch. Warte, bis der Lauf beendet ist.")
        else:
            self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    StackingApp(window)
    window.mainloop()
