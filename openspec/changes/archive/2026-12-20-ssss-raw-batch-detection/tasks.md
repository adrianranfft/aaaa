## 1. Plate scale and FWHM

- [x] 1.1 Add `plate_scale(path)` in `ssss/meteors.py`: FITS `XPIXSZ × XBINNING / FOCALLEN` → `camera_info` → 35 mm-equivalent fallback; returns arcsec/px and its source, or None
- [x] 1.2 Extend `aaaa_common/exif.py::camera_info` with the 35 mm-equivalent pixel-size fallback (FocalLengthIn35mmFilm / FocalLength)
- [x] 1.3 Add `series_fwhm(seq_path or ref_lum)`: median FWHM from the Siril `.seq` registration lines, fallback measurement with `stars.detect_stars` + Gaussian width
- [x] 1.4 Tests: scale 44.8″/px for XPIXSZ 4.34 / FOCALLEN 20; EXIF fallback 4.34 µm for 8288 px; FWHM parsed from a sample `.seq`; FWHM measured on synthetic stars within 10 %

## 2. Detection filters

- [x] 2.1 Extend `Params` with `width_factor` (3.0), `max_width` (None = auto), `min_length_deg` (None), `bg_block` (None = auto); compute effective pixel limits in one helper and log them
- [x] 2.2 Reject components wider than the effective max width in `_components`; count rejections per reason for the log
- [x] 2.3 Validity mask (frame and reference empty/non-finite, eroded) applied in `detect_frame`
- [x] 2.4 Large-scale background removal of the difference image before thresholding
- [x] 2.5 Tests: synthetic cloud band + thin trail (band rejected, trail found); zero-filled wedge after shift (no border trail); wide blob rejected and 8 px trail kept at FWHM 2.46; min length in degrees converted correctly
- [x] 2.6 Re-run the existing `test_detect_classify_master` unchanged and make sure it still passes

## 3. Trail crops and crop-based master

- [x] 3.1 `save_trail_crop(trail, frame, ref, out_dir)`: float32 FITS of the difference in the trail mask's bounding box with `XOFF`, `YOFF`, `FULLW`, `FULLH`
- [x] 3.2 `build_master_from_crops(trails, crop_dir, shape, out_path, header)` and `cutout_from_crop(trail, crop_dir)`
- [x] 3.3 Tests: master from crops equals the existing frame-based master on the synthetic series; reclassified trail included without re-reading frames

## 4. Batch pipeline (`ssss/raw_batch.py`)

- [x] 4.1 Input scan: list RAW files, group by camera model and image size via `camera_info`, stop with a group list if there is more than one group
- [x] 4.2 Batch planning: sort by DATE-OBS/name, owned ranges of N, overlap M, merge a last batch < 5 frames, choose the middle frame as global reference
- [x] 4.3 Work folder layout and `state.json` (file list with size/mtime, conversion/registration parameters, reference, per-batch status and trails); invalidate on input/parameter change
- [x] 4.4 Per batch: link (or copy) reference + batch RAWs into `work/batch_###/in/`, Siril `convert -debayer`, `setref 1`, `register` through `SirilRunner`/`siril_cmds` (add missing commands there)
- [x] 4.5 Per batch: median reference (strip-wise), detection for owned frames only, trail crops, append trails to state, delete the batch folder
- [x] 4.6 Cancel (`Cancelled` from the runner) leaves finished batches intact; a failed registration marks the batch failed and continues; summary at the end
- [x] 4.7 Tests with `DryRunner` and synthetic FITS injected as "registered" output: batch plan (427/40/4, 43/40/4), ownership (overlap frame reported once), resume skips finished batches, originals unchanged (size/mtime), only one batch folder on disk at a time

## 5. UI (`ssss/app_ssss.py`, `aaaa_common/i18n.py`)

- [x] 5.1 Third input option "Ordner mit RAW-Dateien" with batch size and overlap fields
- [x] 5.2 New detection settings: width factor, manual max width, minimum length in degrees; show FWHM, scale and effective limits after loading
- [x] 5.3 Batch progress (batch x/y, frame) and resume prompt when a valid `state.json` exists
- [x] 5.4 List cutouts and "Meteor-Master erstellen" use the crops for batch runs
- [x] 5.5 All new UI texts German with English translation in `i18n.py`

## 7. Reference frame and meteor frames folder

- [x] 7.1 `BatchRun` chooses the reference by star count over up to 12 candidates of the middle half (convert once, count stars, cache in `work/reference.json`, fallback middle frame, log counts)
- [x] 7.2 `meteors.export_frames(trails, source_of, dst)`: hard link / copy of the source images of selected trails into `meteors/meteor_frames/`, add-only
- [x] 7.3 UI: export after detection (all input types) and again when building the master; log the number of files
- [x] 7.4 Tests: reference choice skips a frame without stars and uses the cache; export adds files, keeps existing ones, originals unchanged
- [x] 7.5 Real-data check: reference choice on the Z 7II night (1795 frames) and first batches register → moved to `real-data-verification` 6.3

## 8. Fixed tripod without registration

- [x] 8.1 `BatchRun(register=False)` default: convert only, batch median in camera geometry, no reference frame; registration as option
- [x] 8.2 FWHM on single frames: minor axis in `measure_fwhm`, median of three frames per batch
- [x] 8.3 UI checkbox "Registrieren" (off by default) with tooltip, texts DE/EN
- [x] 8.4 Tests: default mode without registration (resume, overlap, mismatch, originals), register mode, reference choice with registration
- [x] 8.6 FWHM by per-star elliptical Gaussian fit with offset (isolated stars, minor axis); default k = 5; regression test on a bright noisy sky
- [x] 8.5 Real-data run of the whole Z 7II night (1795 frames) without registration: batches, trails, meteor frames folder → moved to `real-data-verification` 6.4

## 6. Verification

- [x] 6.1 Run all tests in `tests/`
- [x] 6.2 Real-data check on the Z 7II Geminids series (10 frames): report candidates before/after the filters and how many of the 11 known meteors remain (do not claim more than was measured)
- [x] 6.3 Real-data batch run on a block of the Z5 II series directly from NEF; report disk peak, run time and found trails
