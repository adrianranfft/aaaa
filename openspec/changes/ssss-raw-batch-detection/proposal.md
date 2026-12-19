## Why

The first real-data run of SSSS (2026-12-14, Nikon Z 7II, 20 mm, fixed tripod, Geminids, 10 registered frames) found 11 of 12 real meteors but also 96 false positives. They came from changing clouds, empty borders after registration (the sky rotates on a fixed tripod), the moving foreground after star registration and residuals of bright stars. In addition, SSSS only accepts registered FITS. A full night (e.g. 427 frames from a Z5 II) would need about 125 GB of converted and registered FITS before detection can start.

## What Changes

- **Width filter from the optics:** trails wider than `1 + k × star FWHM` are rejected. The FWHM is measured from the images (Siril registration data or own star measurement), `k` is adjustable (default 5, calibrated to a Gaussian-fit FWHM), and a manual maximum width overrides it. In the validation run, width ≤ 8 px and length ≥ 80 px kept exactly the 11 real meteors.
- **Plate scale:** taken from the FITS header (`XPIXSZ × XBINNING`, `FOCALLEN`), with a fallback from EXIF (`FocalLengthIn35mmFilm / FocalLength` → sensor width → pixel size). It allows an optional **minimum length in degrees**.
- **Validity mask:** pixels that are empty in a registered frame or in the reference are not evaluated, so registration borders produce no trails.
- **Large-scale background removal** of the difference image before thresholding, against clouds and gradients.
- **New input "RAW folder":** SSSS converts and registers camera RAW files itself through Siril, **in batches**. Per batch it converts with debayer, registers against one common reference frame of the whole series, detects with a local reference, keeps the results and deletes the batch's intermediate FITS. Only one batch is on disk at a time. The run can be resumed after cancellation.
- For a fixed tripod (default) the frames are **not registered**: the batch median keeps the still foreground and removes the moving stars. A full night could not be registered against one reference, and registration turned the tree line into false trails. Registration stays available as an option for tracked exposures; then the common reference frame is chosen by star count.
- Frames with selected meteors are placed in `meteors/meteor_frames/` (hard link or copy) so they can be found and processed further.
- Per trail, the full-resolution difference crop is stored before a batch is deleted. Result list cutouts and the meteor master are built from these crops, so no full frames are kept and reselecting trails needs no new conversion.

## Capabilities

### New Capabilities
- `meteor-detection-filters`: plate scale, FWHM-based width filter, minimum length in degrees, validity mask and background removal for the SSSS detection.
- `meteor-raw-batch`: RAW folder input with batch conversion, common-reference registration, per-batch detection, cleanup, resume, and list/master from stored trail crops.

### Modified Capabilities
<!-- `meteor-detection` exists only in the unarchived change `meteors-tool`, not yet in openspec/specs/. The new requirements are therefore added as separate capabilities; they extend, not replace, the meteor-detection requirements. -->

## Impact

- Code: `ssss/meteors.py` (filters, masks, scale), new module `ssss/raw_batch.py` (batch pipeline), `ssss/app_ssss.py` (input option, batch size, width factor, minimum length in degrees, progress/resume), `aaaa_common/siril_cmds.py` / `siril_adapter.py` (only if commands are missing; all Siril calls stay in the adapter), `aaaa_common/exif.py` (fallback pixel size), `aaaa_common/i18n.py` (new UI texts DE/EN).
- Tests: new tests in `tests/test_meteors.py` and `tests/test_meteor_batch.py` with synthetic data and `DryRunner`, without Siril.
- Disk: work folder under the output folder, sized for one batch (about 40 × 150–280 MB) plus kept hit frames.
- Depends on the behaviour described in the unarchived change `meteors-tool` (spec `meteor-detection`).
