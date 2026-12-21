## 1. Naming and layout

- [x] 1.1 Add WWWW (Widefield WCS Workflow Wizard) to `.claude/rules/tool-naming.md` and the tool list in `CLAUDE.md`
- [x] 1.2 Create `wwww/__init__.py` and the root launcher `WWWW_Widefield_WCS_Workflow_Wizard.py` (same pattern as the TTTT launcher)
- [x] 1.3 Extend the layout/dependency tests so `wwww/` imports only from `aaaa_common/` and itself

## 2. WCS transfer in shared code

- [x] 2.1 Create `aaaa_common/wcs_transfer.py` with `copy_wcs(ref_path, dst_path, include_sip)` from the logic of `copy_ref_wcs.py` (keyword regex, NAXIS/ROWORDER checks, remove old WCS, HISTORY line)
- [x] 2.2 Tests with synthetic FITS: linear-only copy, copy with SIP, size mismatch, ROWORDER mismatch, unsolved reference
- [x] 2.3 Move `copy_ref_wcs.py` and `OSC_Preprocessing_WithoutDBF_RefWCS.ssf` into `scripts/` and adjust the comment that says where the script must live

## 3. Pipeline

- [x] 3.1 Create `wwww/pipeline.py`: variant table (UI label, required folders), folder check and variant preselection
- [x] 3.2 Build masters and calibrate lights per variant from `siril_cmds` (bias/dark `stack_master`, flats calibrated with bias and `norm=mul`, lights `calibrate`)
- [x] 3.3 Reference frame choice (middle default, first, number) and `setref`
- [x] 3.4 Reference solve with `platesolve_blind(order, nocrop, disto_out, focal, pixel)`, save as `reference_solved.fit`; stop on failure for „Referenzbild lösen“, continue with warning for „Objektivprofil (DDDD)“
- [x] 3.5 Registration with `-disto=file`, stack with the spec options (no drizzle, framing, crop, mirrorx); add missing options to `siril_cmds` if needed
- [x] 3.6 WCS transfer via `wcs_transfer.copy_wcs`, copy to `result_<LIVETIME>s.fit` and load it, write log file in the stack folder
- [x] 3.7 Cancel between commands and progress reporting through the runner
- [x] 3.8 DryRunner tests: command order and options for all four variants, both distortion sources, solve-failure paths, folder check messages

## 4. UI

- [x] 4.1 Create `wwww/app_wwww.py`: stack folder, variant (preselected), distortion source and profile, focal length / pixel size (from DDDD profile or EXIF), reference frame, SIP order, „SIP übernehmen“, start/cancel, progress, log
- [x] 4.2 German UI texts with English translations in `aaaa_common/i18n.py`
- [x] 4.3 Store settings in the shared config under `wwww`; worker thread like the other tools
- [x] 4.4 Window title "WWWW – Widefield WCS Workflow Wizard"

## 5. Docs and checks

- [x] 5.1 README: WWWW section (folders, variants, prerequisites: local Astrometry.net, Siril ≥ 1.4)
- [x] 5.2 Run all tests in `tests/`
- [x] 5.3 Add real-data checks to `real-data-verification`: one run per variant; D5 check (catalogue star positions over the stack field with and without SIP, CRPIX unchanged after `register -disto`); set the „SIP übernehmen“ default from the result
- [x] 5.4 `openspec validate wwww-widefield-stacking`

## 6. Automatic image scale

- [x] 6.1 Move the pixel-size rules of `exif.camera_info` into public `exif.pixel_from_tags(tags, model, long_side)`; `camera_info` uses it unchanged
- [x] 6.2 `wwww/scale.resolve_scale`: source order and plausibility as in the spec, image size from the calibrated reference, sources for the log; replaces `guess_scale`
- [x] 6.3 Pipeline: resolve the scale after calibration, log values and sources, blind-scale solve (`-blindres`) when unknown; `check()` no longer refuses a missing scale; DDDD store passed in
- [x] 6.4 UI: fields „Brennweite (mm, 0 = auto)“ / „Pixelgröße (µm, 0 = auto)“, reset to 0 on folder change, preview of detected values in the hint
- [x] 6.5 Tests: source order, Z 5 sensor-width case, implausible preview size, unknown scale → `-blindres`, manual override of one value
- [x] 6.6 Run all tests and `openspec validate wwww-widefield-stacking`
