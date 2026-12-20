## Why

SSSS can read a PPPP panel as input, but a panel holds only 10–50 frames (a few minutes of sky) and yields roughly 0–2 meteors. Real meteor work, e.g. a Geminid night with more than 2000 frames, is a fixed-tripod time-lapse series that never goes through PPPP and is handled by the RAW-folder input. What is missing instead: a run cannot be reopened. Reviewing 2000 frames takes several sessions, but input paths, parameters and the user's manual selection are lost when the window closes (a RAW re-run with identical settings reloads the batches, but re-classifies the trails and resets the selection).

## What Changes

- **BREAKING** SSSS no longer offers the input "PPPP-Panel": radio button, panel list and project loading are removed. This includes regenerating registered frames through the PPPP pipeline, stack/solve/sky mask from the project, and the master in the stack's crop (`…_meteor_master_crop.fit`).
- **BREAKING** The button "SSSS …" in PPPP is removed; PPPP no longer imports SSSS. SSSS is opened only through its own launcher.
- New **SSSS project**: each run is saved as `ssss_project.json` in its output folder `<input>/meteors/`. It holds input type and path, optional solved image, detection and batch parameters, master mode and reference frame, and the full trail list including the user's selection.
- The project is saved automatically after detection, after selection changes and after creating a master.
- The input section gets a row "SSSS-Projekt" with a list of recently used projects and a button "Öffnen …". Opening restores all settings and the trail list with its selection, without running the detection again.
- Choosing an input folder that already holds a project offers to open it.
- Running "Erkennen" in an opened project asks for confirmation before the reviewed list is replaced.
- SSSS keeps two inputs: "Ordner mit registrierten FITS" and "Ordner mit RAW-Dateien". The default input is the FITS folder.

## Capabilities

### New Capabilities
- `meteor-input-sources`: SSSS inputs are folders only (registered FITS or RAW); no PPPP project input, no stack-crop master; SSSS is not opened from PPPP.
- `ssss-project`: saving a run as an SSSS project, automatic saving, reopening with settings and selection, recent projects, re-detection inside an opened project.

### Modified Capabilities
- `tool-layout`: the cross-tool import allowance shrinks to PPPP → DDDD; PPPP → SSSS is no longer allowed.
<!-- The meteor-detection capability exists only in the unarchived change meteors-tool. Its requirements
     "Input sources", "Meteor master per panel" and "Use as separate layer" (panel parts) are superseded; see design.md. -->

## Impact

- Code: `ssss/app_ssss.py` (input section, project save/open, removal of the panel branch, constructor), new `ssss/project.py` (project file read/write, no tkinter), `pppp/app_pppp.py` (button and `_open_meteors` removed), `tests/test_layout.py` (allowance), `aaaa_common/i18n.py`, `README.md`.
- Data: new file `meteors/ssss_project.json`; FITS-folder runs additionally keep their comparison image in `meteors/work/ref.fit`.
- Existing `meteors/` folders in PPPP projects are left untouched.
