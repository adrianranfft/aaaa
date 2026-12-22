## 1. Shower membership and filter (core, no UI)

- [x] 1.1 `meteors.on_radiant(t, p)` and `meteors.master_suffix(shower)` (file-safe shower name) (D3, D5)
- [x] 1.2 `sky_master.sky_master(..., keep=None)`: call `keep(trails, wcs_of)` after the WCS per hit frame is known and before warping; return value unchanged (D4)
- [x] 1.3 Tests `tests/test_shower_filter.py`: on_radiant after assign_radiant (inside / outside tolerance / pointing through the radiant / no WCS); keep hook in sky_master with a fake solver gets the WCS map and limits the warped trails; suffix

## 2. Radiant check module

- [x] 2.1 `ssss/radiant_check.py`: `geometry(...)` with segments, sampled great-circle extensions, radiant pixel, distances, membership, WCS kind, summary (D6)
- [x] 2.2 `render(master_path, geo, out_jpg, max_width=2000)` with strided memmap read and PIL drawing; `save_meta` / `load_meta` for `<stem>_radiantkontrolle.json`
- [x] 2.3 `wcs_kinds(out_dir, frames)`: solved / derived per frame from `sky/frames.json` or the solve cache
- [x] 2.4 Tests `tests/test_radiant_check.py`: synthetic WCS, trail through the radiant (≈0°, member) and one at 30° (off); radiant outside the image → None; render writes a JPG of the expected width from a small FITS

## 3. Step tabs in the SSSS window

- [x] 3.1 Split `_build` into `_build_input`, `_build_detect`, `_build_review`, `_build_master`, `_build_check` inside a step `ttk.Notebook`; header above, log below; widget attribute names unchanged (D1, D2)
- [x] 3.2 Move shower and radiant tolerance into tab 4; add the checkbox "Nur Spuren des Stroms" and the buttons "Meteor-Master erstellen" / "Abbrechen"
- [x] 3.3 `_update_steps()` with unlock rules and hint line; call it after input change, detection, project open, master build; Strg+1…5
- [x] 3.4 Switch to tab 3 after a detection and to tab 5 after a registered master; keep the active step over a language switch
- [x] 3.5 Master job: `keep` hook with radiant assignment and filter, log of used / off-radiant / without WCS; unregistered filter with WCS map or solved image, message without any WCS; file names with shower suffix
- [x] 3.6 After a registered master: geometry, render, meta JSON inside the job; tab 5 shows image, summary and list; double-click jumps to the trail in tab 3

## 4. Project, texts, help

- [x] 4.1 Project: `master.filter`, `master.last`, `step`; defaults for older files; restore on open (tab 5 from the stored check image and meta)
- [x] 4.2 New UI texts with English translations in `i18n.py`; help window text describes the five steps
- [x] 4.3 Tests for the project round trip of the new keys and the defaults of an older file

## 4b. Own master file name

- [x] 4b.1 `meteors.master_stem(...)` with cleaning and automatic fallback; tests
- [x] 4b.2 Field "Dateiname" with preview in tab 4; overwrite question for a given name; used for `.fit`, `.tif` and check files
- [x] 4b.3 Project key `master.name` (save, open, language switch); `project.master_settings` returns it; test

## 4c. Master file format

- [x] 4c.1 `imgops.write_tiff(path, data, depth)`: orientation, 16-bit scaling, 32-bit float, grey / RGB; tests
- [x] 4c.2 Format and depth selectors in tab 4 (depth disabled for FIT), preview of all files; overwrite question checks every file to be written
- [x] 4c.3 Master job: FIT to the final path or to `work/master_tmp.fit` (TIF only), TIF by SSSS (no Siril savetif), radiant check from the FIT before it is removed; `master.last` = kept main file; tab 5 accepts a TIF master
- [x] 4c.4 Project keys `master.format`, `master.depth` (save, open, language switch, defaults); test

## 4d. Fixes from the first real run (2026-12-13 Z 7II, English UI)

- [x] 4d.1 Shower key instead of the translated list entry (radiant assignment, filter, file name, project, "Nur Strom"); translated names in stored projects mapped back; tests
- [x] 4d.2 No master when the filter leaves no trail (message)
- [x] 4d.3 `ui_common.KeyCombo` (keys, translated labels) for every SSSS dropdown: language, recent projects, strictness, class change, plate-solve plan, format, TIF depth, projection, DDDD lens, shower; project rule `.claude/rules/dropdown-keys.md`; tests

## 4e. Recording data in the registered master

- [x] 4e.1 `sky_master.master_header(ref_hdr, ref_wcs, ref_name, n_trails)` and its use in `build_sky_master`; the solver keeps the reference header; tests (kept / dropped keywords, PLTSOLVD, no scaling)
- [ ] 4e.2 Ask the user to check in Siril that the registered master counts as solved (e.g. star annotation)

## 5. Wrap-up

- [x] 5.1 Run all tests in `tests/`
- [x] 5.2 Start SSSS, open the 2026-12-14 Z 7II project and check tabs, unlock, tab 5 (from the stored master); state that the filtered master on real data is not yet verified unless the user ran it
  - Done as a window smoke test (Tk, no Siril): unlock states, hint line, tab 5 from the stored master with check files created by `radiant_check` (154 of 173 in the shower, median solved 1.1° / derived 1.3°), double-click to the review, language switch. Not run: a new registered master with the filter on real data (needs Siril).
- [ ] 5.4 Ask the user to build the registered master with "Nur Spuren des Stroms" in SSSS and check log and tab 5
- [x] 5.3 `openspec validate ssss-workflow-steps`
