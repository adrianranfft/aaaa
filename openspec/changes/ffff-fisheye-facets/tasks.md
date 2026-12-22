## 1. Name and structure

- [ ] 1.1 Add FFFF – Fisheye Facet Flattening Facility to `.claude/rules/tool-naming.md`, `CLAUDE.md` and `README.md`
- [ ] 1.2 Package `ffff/`, launcher `FFFF_Fisheye_Facet_Flattening_Facility.py`, `python -m ffff` entry

## 2. Geometry and mapping (core, no Siril)

- [ ] 2.1 `ffff/geometry.py`: facet camera, rotation R = Ry·Rx·Rz, projection through `LensModel` / ZPN c3 / approximate equidistant (D2)
- [ ] 2.2 `ffff/mapping.py`: inverse maps, validity mask with interpolation margin, resampler (cv2 if available, else numpy bicubic, tiled), map cache by hash (D3)
- [ ] 2.3 Tests: centre facet without mirroring; yaw/pitch/roll signs; ray round trip < 1e-5 rad; great circle straight within 1 px; overlapping facets agree; invalid pixels 0 and never NaN; 16-bit and float kept

## 3. Layout, preview, export

- [ ] 3.1 `ffff/layout.py`: JSON load/save, validation with German messages, 5-facet start layout, coverage 0/1/2+
- [ ] 3.2 Preview PNG with real facet borders, ids and coverage; test: border matches mask edge within 2 px
- [ ] 3.3 `ffff/export.py`: TIFF/FITS per facet, masks once, manifest JSONL, temp file + rename, resume by layout hash; tests for resume and layout change
- [ ] 3.4 CLI `preview` / `split` with `--dry-run` / `--resume` and exit codes 0/1/2/130

## 4. FFFF app

- [ ] 4.1 `ffff/app_ffff.py`: tkinter window "FFFF – Fisheye Facet Flattening Facility", pick image/folder, layout editor (table of facets), preview, start/cancel, log; German texts with English in `i18n.py`
- [ ] 4.2 Smoke test of the app without Siril (and do not leave entries in the user's config)

## 5. SSSS use A – master split

- [ ] 5.0 Grid layout from a full-frame-equivalent focal length (presets 14–50 mm, free value, default 24 mm), facet size from the master's central scale (D5b); test: 24 mm → 73.7° × 53.1°
- [ ] 5.1 Facet TAN WCS derived from the master WCS, with the grid check < 0.5 master px (D4); test with a synthetic ZPN master
- [ ] 5.2 Option `facets.master` in the project, a checkbox and a focal-length choice (mm with angles shown) in SSSS (off by default); after the registered master, write `meteors/facets/` and log facets, coverage and meteors that cross facet borders
- [ ] 5.3 Test: option off writes exactly the same files as before
- [ ] 5.4 Facet masks take over the master's sky mask (`<stem>_himmelsmaske.png`, change `ssss-sky-fill`): AND with the validity mask, alpha in the facet TIFF, facets without sky skipped, sky share logged; tests with and without mask

## 6. SSSS use B – facet solve

- [ ] 6.1 Before building: measure on 2026-12-14 Z7II whether facets solve frames of the gap (`DSC_4816`–`DSC_4898`), with a small script via SSSS in Siril (the user runs it); record the result in design.md. If facets do not help, stop use B and report
- [ ] 6.2 Fallback in `SkySolver`: 30° facet grid at full resolution, centre first, stop at 3 solved facets ≥ 40° apart; joint rotation fit, drop disagreeing facets, at least 2 facets without a profile; cache `method="facet"`, `facet=<id>` (D5)
- [ ] 6.3 Tests: facet WCS and centre-crop WCS of the same synthetic frame agree within the setup tolerance; foreground facets fail and the rest solves; one false facet is dropped; a single facet without a profile is not enough; option off leaves solver and plan unchanged
- [ ] 6.4 Option `facets.solve` in project and UI (off by default)

## 7. Check and finish

- [ ] 7.1 Run all tests in `tests/`
- [ ] 7.2 Real data: master split of 2026-12-14 opened in Hugin by the user; facet solve rerun of the master, then `replan` and the radiant check (confirmed meteors without WCS before: 12)
- [ ] 7.3 `openspec validate ffff-fisheye-facets`; real-data claims only as far as checked
