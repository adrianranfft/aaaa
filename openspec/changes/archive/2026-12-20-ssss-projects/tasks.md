## 1. Remove the PPPP coupling

- [x] 1.1 SSSS: remove the "PPPP-Panel" radio button, panel combobox and "Projekt öffnen …" (PPPP project); default input "folder"
- [x] 1.2 SSSS: remove `_open_project`, `_panel`, `_ensure_registered` and the project branch of `_inputs`
- [x] 1.3 SSSS: `MeteorWindow(top, siril)` only; drop `panel` from the language-switch state
- [x] 1.4 SSSS: remove `self.crop` and the cropped master export in `_master`
- [x] 1.5 PPPP: remove the "SSSS …" button and `_open_meteors`
- [x] 1.6 `tests/test_layout.py`: drop `("pppp", "ssss.app_ssss")` from `ALLOWED_CROSS`

## 2. Project file (core, no UI)

- [x] 2.1 New `ssss/project.py`: `save` (atomic), `load` (version check, relative → absolute paths), `find` (file, folder, `meteors/`)
- [x] 2.2 Relative path handling for input, frames, solved image, reference frame, `extra.crop`, `extra.preview`
- [x] 2.3 Tests in `tests/test_ssss_project.py`: round trip incl. selection, moved folder, newer version rejected, atomic save keeps the old file on error, `find` variants

## 3. Saving from the window

- [x] 3.1 `_save_project()` builds the project dict from the window state (input, params, batch, master mode, reference, frames, trails)
- [x] 3.2 FITS input: write the median comparison image to `meteors/work/ref.fit` and store its path
- [x] 3.3 Call `_save_project()` after detection (FITS and RAW), in `_sync_now`, on master mode/reference change and after `_master`
- [x] 3.4 Maintain the recent list (`ssss_recent`, max 10) in the config

## 4. Opening

- [x] 4.1 Input row "SSSS-Projekt": combobox with recent projects (missing ones dropped) and "Öffnen …"
- [x] 4.2 `_open_ssss_project(path)`: restore all fields, set the input radio, rebuild `files`/`ref`/`batch`, show the list with selection, no detection
- [x] 4.3 Missing frames or crops: previews show a notice instead of an error
- [x] 4.4 Folder choice ("Wählen …") offers to open an existing project in `<folder>/meteors/`
- [x] 4.5 "Erkennen" in an opened project with trails asks for confirmation before replacing the list

## 5. Texts and docs

- [x] 5.1 Help text (step 1 and a section "Projekt"), tooltips; German texts with English in `aaaa_common/i18n.py`; remove unused strings
- [x] 5.2 Update the SSSS description in `README.md`

## 6. Verification

- [x] 6.1 Grep for leftovers (`"project"` source, `PPPP-Panel`, `meteor_master_crop`, `_open_meteors`)
- [x] 6.2 Run all tests in `tests/`
