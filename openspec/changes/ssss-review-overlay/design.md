## Context

SSSS lists trails (one row per trail) with a selection checkbox, a class and a cutout preview built from the stored difference crops. Batch runs delete the converted FITS after each batch, so the full frame is not available later. `export_frames` adds hard links/copies of selected frames to `meteors/meteor_frames/` and never deletes. `classify` already keeps every trail and only `finish` sets `selected = cls == "meteor"`; satellites are detected only with a collinear trail in frame ±1.

## Goals / Non-Goals

**Goals:** judge each hit in the full frame; deselect quickly with the keyboard; keep `meteor_frames/` equal to the selection without ever risking an original; fewer meteor-class false positives without losing recall.

**Non-Goals:** no new detection thresholds; no editing of trail geometry; no star-aligned preview.

## Decisions

### D1 Recall first
Defaults stay `min_length = 25 px`, `min_length_deg = 0`. Classes only steer the default selection. The validation shows that a 1° limit loses short bright meteors (~83 px at 44.8″/px).

### D2 Satellite series with a gap
A trail is "satellit" if a collinear trail exists in frame ±1, or in frame ±2 when frame ±1 has none and the trail centre moved along the line by 1–4 trail lengths (a satellite moves about one trail length per frame; a static residual does not move). Collinearity uses the existing `_collinear` tolerances (4°, 25 px). Checked on the 2026-12-15 sets: 6004/6006 and 6035/6037/6039 become satellites, all detected confirmed meteors stay meteors.

### D3 Aircraft by periodic brightness
Besides `segments >= 3`, the brightness profile along the trail axis (from the stored crop) is checked for periodic gaps: autocorrelation peak > 0.5 at a lag of 10–200 px with ≥ 3 periods → "flugzeug". Only sets the class.

### D4 Preview images
`meteors.save_preview(frame, path, width=2000)`: luminance, downscaled by block mean, asinh stretch from percentiles 1/99.9, 8-bit PNG, with the scale factor in a sidecar entry of the trail (`extra["preview"]`, `extra["preview_scale"]`). Written for frames with at least one trail: in batch runs before the batch folder is deleted, for FITS input on demand when first shown. Stored in `work/previews/<stem>.png` (FITS input: `meteors/previews/`). PNG via Pillow, which the UI already uses.

### D5 Overlay pane
A second canvas below the existing cutout preview (vertical split, both resizable). It draws the preview, then for every trail of the frame a red polyline/box around the trail (selected row: bright red, width 2; other trails: dim red; deselected trails dashed). Zoom with the mouse wheel around the cursor (1×–32× of fit), pan by dragging. From a display scale ≥ 1 preview px per screen px, the trail crops (full resolution) are drawn at their offsets, so detail is real, not upscaled.

### D6 Keyboard-only review (Lightroom-like)
The list keeps the focus; Up/Down use the Treeview's own navigation, and both previews follow the active row. X toggles the selection (Space as alias), Shift+X the whole frame, P/U set/clear explicitly, Left/Right jump between frames with trails, +/−/0 zoom the overlay. Optional auto-advance after X/P/U (off by default, so a toggle never silently moves on). Keys are bound to the list and the overlay canvas only, so typing in entry fields is unaffected. A short help line under the list shows the keys. Lightroom's X means "reject"; here X toggles, because most rows start selected (meteor) or deselected (other classes) and the user corrects in both directions.

### D8 Language selector
Same combobox as in PPPP (`LANGUAGES`, `i18n.set_language`), stored as `language` in the shared `config.json`; the window is rebuilt, the current trail list and selection are kept.

### D7 Manifest-based meteor frames folder
`export_frames` writes `meteor_frames/.ssss_manifest.json`: `{name: {source, size, mtime, inode/file-id}}` for files it created. `sync_frames(trails, source_of, dst)` adds selected frames and removes manifest entries whose frame is no longer selected, but only if the file still matches the recorded size/mtime and is not the source path itself; otherwise it is left and logged. Files not in the manifest are never touched. Sync runs after detection, on selection changes (debounced) and when the master is built. Replaces the add-only rule of D9a in `ssss-raw-batch-detection`. A hard link deleted in `meteor_frames/` leaves the original intact.

## Risks / Trade-offs

- [Deleting in a folder next to originals] → only manifest entries, path checked to be inside `meteor_frames/`, never equal to the source path; tests cover foreign files and moved files.
- [Preview storage] → ~0.5 MB per hit frame; with hundreds of hits still small.
- [Autocorrelation on faint trails is noisy] → only used when the trail SNR is high enough; otherwise no class change.
