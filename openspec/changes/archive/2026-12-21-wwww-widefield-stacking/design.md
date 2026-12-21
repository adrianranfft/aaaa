## Context

The user stacks untracked or lightly tracked wide-field frames (e.g. Viltrox 16 mm on Nikon Z5 / Z5 II). Siril's standard `OSC_Preprocessing*.ssf` scripts register without a distortion model and do not solve the stack. The hand-made `OSC_Preprocessing_WithoutDBF_RefWCS.ssf` (lights only) and `copy_ref_wcs.py` prove the wide-field approach: solve one frame with SIP, register with `-disto=file distortion.wcs`, stack with reference framing, copy the reference WCS into the stack. `Siril-Stacking.pyw` (external, `siril-cli`) shows the folder/variant handling for the four standard variants.

PPPP already has most building blocks in `aaaa_common/siril_cmds.py` (`convert`, `calibrate`, `stack_master`, `setref`, `register(disto_file=…)`, `stack`, `platesolve_blind(disto_out=…)`) and the runner abstraction in `siril_adapter` (`SirilRunner`, `DryRunner`). PPPP uses them for a project/panel model with DDDD lens profiles; WWWW needs the same commands without the project model.

## Goals / Non-Goals

**Goals:**
- One Siril Python tool covering the four standard OSC calibration variants with the wide-field reference-solve workflow.
- Reuse `siril_cmds` / `siril_adapter`; core testable with `DryRunner`.
- Selectable distortion source: solve the reference frame, or a DDDD lens profile.
- A plate-solved result without a second full solve of the stack.

**Non-Goals:**
- Mono workflows, Bayer drizzle, background extraction, Seestar variants.
- Several stack folders in one run (batch) and mosaics – that is PPPP.
- Projects, step folders, resume – WWWW is a one-shot run.
- Changing or removing `Siril-Stacking.pyw`.

## Decisions

### D1 – Separate tool WWWW, not a PPPP mode
PPPP is built around projects, panels and step folders; the user wants a quick "standard stacking but wide-field" run like the Siril scripts. A small tool in `wwww/` with its own window fits better. Alternative: a "quick stack" mode in PPPP – rejected, it would drag the project model into a one-shot workflow.

### D2 – Command sequence built in Python, not generated `.ssf`
`wwww/pipeline.py` builds the command list per variant from `siril_cmds` and runs it through a `SirilRunner`. Alternative: write a temporary `.ssf` and call `pyscript`/`siril-cli` – rejected, because the WCS copy, failure handling (solve fallback) and progress reporting need Python between the steps, and the project rule routes all Siril calls through `siril_adapter`.

Sequence (folders relative to the stack folder, working directory `process/`):
1. masters per variant (`convert` → `stack_master`; flats: `calibrate -bias` → `stack_master norm=mul`)
2. `convert light` → `calibrate light` with the variant's masters (`calibrate` builder already matches: `-cc=dark` with dark, `-cfa`, `-equalize_cfa` with flat, `-debayer`)
3. `setref pp_light <n>`
4. `load` reference → `platesolve_blind(order, nocrop=True, disto_out="distortion.wcs", focal, pixel)` → `save reference_solved` → `close` (a separate file, so the calibrated sequence is not rewritten with Siril's save bit depth)
5. `register pp_light -disto=file <file>` (no drizzle, no `-2pass`)
6. `stack r_pp_light rej 3 3 -norm=addscale -output_norm -rgb_equal -32b -out=result`
7. WCS transfer (Python, D4), copy `process/result.fit` to `result_<LIVETIME>s.fit` in the stack folder (name from the stack header, never overwriting an earlier result), `load` it

Siril commands use paths relative to the stack folder (`../masters/…`, `../process`) like the standard scripts: `siril_cmds` writes paths with spaces as `-out="…"`, and Siril takes quotes inside an option literally.

### D3 – Middle frame as default reference
The template uses frame 1. For untracked sequences the middle frame minimises the largest rotation/shift to any frame, so edge distortion between frames is smallest. The user can pick "first" or a number. PPPP uses the same default.

### D4 – WCS transfer moves to `aaaa_common/wcs_transfer.py`
The logic of `copy_ref_wcs.py` (keyword regex, size/ROWORDER checks, HISTORY) becomes a pure function `copy_wcs(ref_path, dst_path, include_sip)` using astropy, testable with synthetic FITS. `copy_ref_wcs.py` and the `.ssf` template move to `scripts/` as standalone files; the `.ssf` keeps calling the script there.

### D5 – WCS on an undistorted stack (open, decided by a real-data check)
`register -disto` resamples frames so that the lens distortion is removed (the `calibration-stacking` spec states "the stack is undistorted afterwards"). If that holds, the reference frame's SIP terms describe distortion that is no longer in the stack, and copying them (as the template does) gives a WCS that is wrong toward the edges. Two options:
- (a) copy the linear WCS only (CRVAL/CRPIX/CD), drop SIP;
- (b) copy everything including SIP (template behaviour).

Implementation provides `include_sip` and a UI choice „SIP übernehmen“, default **off** (option a) because Siril's documentation of `-disto` describes distortion correction. A real-data task checks it: compare catalogue star positions over the stack field with both WCS variants (or against a fresh solve of the stack) and fix the default accordingly. Until then the behaviour is not claimed as verified.

### D6 – DDDD profile as alternative distortion source
With „Objektivprofil (DDDD)“, the profile's `.wcs` (from `profiles.find(...)["_wcs"]`) is the `-disto=file` input; the reference frame is still solved (without `-disto=` output) to obtain the stack WCS. Solve failure then only means "no WCS", not "no stack".

### D7 – UI
One window (`wwww/app_wwww.py`) built with `ui_common` and `i18n`: stack folder, variant combobox (preselected from folders), distortion source, focal length / pixel size as optional overrides (0 = automatic, reset when the folder changes, preview of the detected values in the hint line), reference frame, SIP order, „SIP übernehmen“, start/cancel, log view, progress. Settings are stored in the shared config under a `wwww` key. Runs in a worker thread like the other tools.

### D8 – Automatic image scale at run time
The scale is resolved after calibration, from the calibrated reference frame, because only then is the true image size known: without `rawpy`, `exif.camera_info` takes the size of the largest EXIF image, which for NEFs is a 160 × 120 preview (measured on the user's Z 5 test data: 224 µm instead of 5.94 µm). `wwww/scale.resolve_scale(light, ref_fits, store, focal, pixel)` applies the source order of the spec and a plausibility range, and returns values plus their sources for the log. The pixel-size block of `camera_info` moves into a public helper `exif.pixel_from_tags(tags, model, long_side)` so both use the same rules. Unknown scale → `platesolve_blind` without focal/pixel (`-blindres`): slower but no user input. Alternative: always let Siril read `FOCALLEN`/`XPIXSZ` itself – rejected as the only path, because whether Siril fills them from NEFs is unverified; it is one of the sources instead.

## Risks / Trade-offs

- [D5 unknown: SIP on an undistorted stack] → default without SIP, explicit real-data task, option to switch.
- [Reference solve fails (clouds, foreground, too few stars)] → clear log message; with DDDD profile the stack still runs; user can choose another reference frame.
- [Siril 1.4 `-disto=image` fails] → always use `-disto=file` (as found in the template).
- [Same image size but different framing by a future Siril default] → explicit framing option in `stack`/`register` if Siril offers it; size and ROWORDER check before the transfer.
- [Large `process/` folders] → same as the standard scripts; optional cleanup can come later.
- [Overlap with PPPP] → shared code only in `aaaa_common`; WWWW does not import `pppp/`.

## Migration Plan

New tool, nothing to migrate. Move `OSC_Preprocessing_WithoutDBF_RefWCS.ssf` and `copy_ref_wcs.py` into `scripts/`; rollback = delete `wwww/` and the launcher.

## Open Questions

- D5: SIP or not on the stack – decided by the real-data check.
- Does `register -disto` keep the reference frame's pixel grid unchanged (same CRPIX)? Checked in the same real-data task.
