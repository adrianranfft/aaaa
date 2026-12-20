## Context

`ssss/app_ssss.py` has three inputs. The "PPPP-Panel" branch loads registered frames from step 300, the uncropped stack, the solve WCS (shifted by the stack crop) and the sky mask, re-runs PPPP steps if frames were auto-deleted (`_ensure_registered`), and writes an extra master in stack crop geometry. PPPP opens SSSS through `_open_meteors`.

What persists today after a run:
- RAW: `meteors/work/state.json` (fingerprint, per-batch trails, shape, FWHM) and `meteors/work/crops/`. Re-running with an identical fingerprint skips finished batches, but `BatchRun.trails()` re-classifies through `M.finish`, so the manual selection is lost.
- FITS folder: only `<name>_spuren.csv`; the median comparison image exists only in memory.
- Paths and parameters are not stored per run.

The panel requirements live in the unarchived change `meteors-tool` (capability `meteor-detection`); `openspec/specs/` holds only `tool-layout`.

## Goals / Non-Goals

**Goals:**
- Remove the panel input, the stack-crop master and the PPPP → SSSS button/import.
- Reopen a run with all settings and the reviewed selection, without detection, across sessions and after moving the folder.

**Non-Goals:**
- Importing old runs that have no `ssss_project.json` (they can be detected again; RAW resume keeps it fast).
- Merging a new detection with an old selection (matching trails across runs).
- Several runs per input folder; one folder = one project.

## Decisions

- **Project location = output folder** `<input>/meteors/ssss_project.json`. The output folder already exists per input, so there is no separate project dialog or naming step. Alternative: a freely placed project file – rejected, one more path to manage and break.
- **Store the full trail list in the project**, not only the selection. Reopening then shows exactly what was reviewed, independent of later changes to classification code. Alternative: recompute trails from `state.json` and apply selection by trail id – rejected, ids and classes can change when the code changes.
- **Relative paths**: `input` is stored as `".."` when the output folder lies in the input folder (the normal case); frame files, `extra.crop`, `extra.preview` and the reference frame are stored relative to the project file when they lie below the input folder, otherwise absolute.
- **New module `ssss/project.py`** without tkinter: `save(path, data)` (atomic: write `.tmp`, `os.replace`), `load(path)` (version check, path resolution), `find(folder)` (folder, `meteors/`, or the file itself). Keeps the core testable without Siril and UI. Format: `{"version": 1, "created_with": ..., "input": {...}, "params": {...}, "batch": {...}, "master": {...}, "frames": [...], "trails": [...]}`; trails via `dataclasses.asdict`.
- **FITS comparison image**: when SSSS computes the median, it writes it to `meteors/work/ref.fit` and stores the path; on reopening, cutouts use it. Without it (deleted) SSSS recomputes the median on first preview. Alternative: always recompute – rejected, slow for large folders.
- **RAW reopen**: a `BatchRun` is constructed from the stored settings (no `run()`), so `source(frame)` and the crop folder work for previews, `meteor_frames` and masters. Its `state.json` is loaded but trails come from the project.
- **Saving hooks**: after `_detect`/`_detect_raw` finish, inside the existing debounced `_sync_now` (selection), on master-mode/reference change, and after `_master`. One `_save_project()` method builds the dict from the window state.
- **Recent projects**: list of absolute project paths in the SSSS config (`U.load_config`/`save_config`, key `ssss_recent`, max 10, most recent first, missing files dropped when the list is shown).
- **UI**: the former PPPP row becomes "SSSS-Projekt" with a read-only combobox (recent projects) and "Öffnen …". It is not a radio option: opening sets the radio to the stored input type. "Wählen …" for a folder calls `project.find` and asks to open an existing project.
- **Removal**: `MeteorWindow(top, siril)` only; `_open_project`, `_panel`, `_ensure_registered`, the project branch of `_inputs`, `self.crop` and the crop export go. `pppp/app_pppp.py` drops the "SSSS …" button and `_open_meteors`; `tests/test_layout.py` drops `("pppp", "ssss.app_ssss")` from `ALLOWED_CROSS`.
- **meteors-tool archive**: when `meteors-tool` is archived, its requirements "Input sources", "Meteor master per panel" and "Use as separate layer" must be reduced to folder inputs or removed. Archive this change after `meteors-tool`.

## Risks / Trade-offs

- [Loss of panorama integration (no stack-crop master for Hugin)] → Accepted by the user; the registered sky master remains.
- [Large project files: 2000 frames with many candidates] → Trails are small (a few hundred bytes); even 20 000 candidates stay in the single-digit MB range. Saving is debounced.
- [Project and `state.json` drift apart after a re-detection is cancelled] → The project is only rewritten after a successful detection; a cancelled run leaves the previous project intact.
- [Frames deleted or moved outside the input folder] → List still opens; previews show "Bild fehlt"; masters needing frames report the missing files.
- [Untested with real data] → Project save/load gets unit tests; the UI flow is checked manually.
