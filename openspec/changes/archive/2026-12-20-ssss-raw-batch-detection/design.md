## Context

SSSS (`ssss/meteors.py`, `ssss/app_ssss.py`) detects trails in difference images (frame − median reference) of registered FITS. The first real-data run (Z 7II, 20 mm, 10 frames, fixed tripod) showed good recall (11 of 12 meteors) but 96 false positives. They came from clouds, registration borders, moving foreground and bright-star residuals. Real meteors were 3.5–8.0 px wide at a star FWHM of 2.46 px; false positives were mostly 10–600 px wide.

Today the user must convert and register a whole night in Siril first. For 427 Z5 II frames that is about 125 GB. Siril is the only compute engine for conversion and registration (`siril_adapter`, `siril_cmds`), and the core must stay testable without Siril (`DryRunner`). `aaaa_common/exif.py::camera_info` already provides camera model, image size and pixel size (EXIF focal plane resolution or a sensor table).

## Goals / Non-Goals

**Goals:**
- Remove most false positives with filters that adapt to the optics instead of fixed pixel values.
- Run detection directly on a RAW folder, with disk use bounded by one batch.
- One common geometry for all trails and the master.
- Resume after cancel or crash.

**Non-Goals:**
- No own RAW decoding or registration in Python (Siril does both).
- No lens-distortion correction (DDDD profile) in the batch registration for now; this can be added later through the existing `disto_file` option.
- No automatic horizon detection; the existing sky mask / solved image stays the way to mask the foreground.
- No change to classification rules or radiant assignment.

## Decisions

### D1 Width limit from FWHM, not from camera data
The trail width is set by optics, focus and debayering, not by pixel size or focal length (a meteor is a point source). Therefore `max_width = 1 + k × FWHM` (default k = 5, which gives 8.5 px for a single-frame FWHM of 1.5 px). *Recalibration after the full-night run:* the first own measurement (moments of the clipped patch, window doubled when > 3.5 px) ran to ~16 px in 54 of 91 batches on a bright or noisy sky, so clouds up to 50 px wide passed. It is replaced by a per-star elliptical Gaussian fit with offset on isolated stars (minor axis), stable at 1.3–1.7 px over the night. That value is smaller than the clipped moments (~2.2–2.5 px), so k was raised from 3 to 5 to keep the validated limit of ~8.5 px. FWHM source: the Siril registration data of the sequence (median of the per-frame FWHM in the `.seq` R lines); otherwise `stars.detect_stars` on the reference image with a Gaussian fit. *Alternative:* a fixed pixel limit – rejected, it breaks with other lenses, binning or focus.

### D2 Plate scale chain
`XPIXSZ × XBINNING / FOCALLEN` from the FITS header (Siril writes them on convert) → `camera_info` → 35 mm equivalent focal length. The scale is used only for length settings in degrees and for logging, never for the width filter.

### D3 Background removal before thresholding
Two stages: (1) difference image minus a coarse background, median over blocks (`stars.background`, block ≥ max(64, 16 × max_width)) with bilinear upsampling, against gradients; (2) a white top-hat on the smoothed difference (minus a grey opening with a window of max(9, 2.5 × max_width) px), which removes everything wider than the window – cloud detail at the 20–100 px scale that the block grid cannot model – and keeps thin trails. The top-hat is only active when a width limit exists. *Reason for stage 2 (found in the real-data check):* with blocks alone, a bright meteor inside a cloud field merged with cloud pixels into one 39 px wide component and was rejected by the width limit; with the top-hat it is found at 5.6 px width. Cost on 45 MP frames: a few seconds per frame.

### D3a Median ignores empty pixels
Registered frames contain zero-filled borders. The median reference treats 0 as "no data" (nanmedian) and is set to 0 (invalid) where fewer than 3 frames have data. Otherwise the reference is darkened near the coverage edge and that edge shows up as a trail. The outer image border (erode width) is always excluded, and the classification's edge margin is at least that width.

### D4 Validity mask
`valid = any(frame ≠ 0) & any(ref ≠ 0) & finite`, eroded by `max(3, 2 × max_width)` px. This is cheap and catches Siril's zero-filled borders after registration.

### D5 Batching with ownership and overlap
Frames are sorted by DATE-OBS / file name. Batch b *owns* frames [b·N, (b+1)·N) and additionally loads M overlap frames on each side for the median. Only trails of owned frames are reported, so every frame appears once. A last batch shorter than 5 frames is merged into the previous one.

### D6 Common reference via a shared reference frame
The global reference RAW (default: the middle frame) is linked as the first file of every batch. Siril registers the batch with `setref <seq> 1`, so every batch ends up in the reference frame's geometry. The reference frame's own output is discarded unless the frame is owned by that batch. *Alternative:* register all batches without a common reference and align afterwards – this would add a second interpolation and break comparability of coordinates.

### D6a Reference frame chosen by star count
The first full-night run (1795 Z 7II frames) failed in every batch: the middle frame DSC_2123 had only 2 stars (clouds), and Siril aborts registration when the reference has too few stars. Therefore up to 12 candidates from the middle half of the series are converted once (debayered, in `work/refpick/`), stars are counted with `stars.detect_stars` on a 2×2-binned luminance, and the frame with the most stars wins. The middle half keeps the reference near the middle of the night, so the sky rotation to the first and last frames stays small. The choice is cached in `work/reference.json` keyed by the input file names. *Alternative:* Siril's `-2pass` best-frame choice – per batch only, so it would break the common geometry.

### D6b Fixed tripod: no registration (default)
The second full-night run (reference by star count, DSC_2494) still failed in 61 of 64 batches: Siril found plenty of stars but could not match frames hours away from the reference (20 mm, fixed tripod: sky rotation and lens distortion too different for one homography). In the batches that did register, 13 of 16 trails were the tree line at the horizon: after aligning on the stars, the foreground moves, and its edge shows up in the difference image. Both problems disappear without registration: the foreground stays still, and the stars, which move about 3–4 px per frame, vanish in the median of a ~24-frame batch; the stars of the frame itself remain as short round residuals that the elongation and length limits reject. Test on frames 1220–1284: all 3 known meteors plus 1 new one found, no tree-line trail; remaining false positives were all ≥ 9.4 px wide and are removed once the FWHM is measured across the slightly trailed stars (minor axis, median of three frames). Registration stays available as an option for tracked exposures (D6/D6a). Without registration the conversion is the only Siril step per batch, which also roughly halves the run time and disk peak. Consequence: coordinates, crops and master are in camera geometry – the master is the classic "all meteors of the night over the foreground"; star-aligned composites and radiant assignment need a solved image in the same geometry and are out of scope here.

### D7 Batch input through links
The batch's RAW files are linked into `work/batch_###/in/` (hard link via `os.link`; copy if the link fails, e.g. on another drive). Siril `convert` converts everything in its folder, so a separate input folder per batch is required. Originals are never touched; the links are deleted with the batch.

### D8 State and resume
`work/state.json` holds the input file list (names, sizes, mtimes), the parameters that affect conversion and registration, the reference frame, and per batch `done` with its trails. If the file list or those parameters change, the state is invalid and the run starts over (with a confirmation in the UI). Detection-only parameters (sigma, width factor) do not invalidate conversion, but finished batches must be re-detected – so only kept hit frames can be re-detected cheaply. For simplicity a change of detection parameters restarts detection for all batches.

### D9 Trail crops instead of kept frames
The master needs only `clip(frame − ref, 0)` inside each trail mask. So right after detecting a batch, SSSS writes per trail a float32 FITS crop of the difference (bounding box of the trail mask, all channels) to `work/crops/` with its offset (`XOFF`, `YOFF`) and the frame size in the header. Then all FITS of the batch are deleted. `build_master` gets a crop-based variant that max-combines the crops of the selected trails into a canvas of the reference size; the cutouts in the list come from the same crops. A meteor of 300 px needs a crop of a few MB, so a night with hundreds of candidates still fits easily. *Alternative:* keep the full registered hit frames – rejected, it costs 150–550 MB per frame and still needs the batch reference.

### D9a Folder with meteor frames
`meteors.export_frames(trails, source_of, dst)` links (hard link, copy as fallback, same helper as D7) the source image of every frame with a selected trail into `meteors/meteor_frames/`. It only adds files; it never deletes, because a hard link and the original are indistinguishable for the user and deleting must never be able to hit an original. It runs after detection and again when the master is built, so later selection changes are picked up. It is not a detection parameter and therefore not part of the run fingerprint (D8).

### D10 Module layout
New `ssss/raw_batch.py` with a `BatchRun` class (planning, Siril steps through `SirilRunner`, state, cleanup). It calls the existing `meteors.detect_frame` and the new filters. `app_ssss.py` only adds the input option, settings and progress. Siril commands come from `siril_cmds`; missing ones (e.g. `setref`) are added there.

## Risks / Trade-offs

- [Siril fails to register a batch (too few stars, clouds)] → Log the batch as failed, keep going with the next one, and report the failed batches at the end. The user can rerun only those.
- [Median over 40 + 2·4 frames of 45 MP RGB needs a lot of RAM] → Strip-wise median as today (`strip_rows`); memory per strip ≈ frames × width × rows × 4 B.
- [Fixed tripod: foreground moves in registered frames] → The validity mask does not solve this. Remaining foreground residuals are filtered by the width limit (they are usually wide); the sky mask stays as a stronger option.
- [Width limit removes very bright fireballs with a wide halo] → k is adjustable, the manual override exists, and the log shows how many candidates the width limit removed.
- [Hard links on OneDrive folders] → Fallback to copy; the work folder lives under the output folder, which the user can place outside OneDrive.
- [Overlap frames converted twice] → Accepted: 2·M/N extra conversion work (20 % at N = 40, M = 4).

## Open Questions

- Default batch size: 40 is a guess for 16–32 GB RAM; adjust after the first full-night run.
- Should the master also be available per batch reference (better local background) instead of the global one? Decide after the first master from a batch run.
