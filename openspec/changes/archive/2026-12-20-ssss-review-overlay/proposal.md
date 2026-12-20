## Why

The validation on the night of 2026-12-15 (Z 7II, 1989 frames, 9 meteors confirmed by the user) found 8 of 9 meteors. The miss (DSC_6018, ~83 px) was cut by a 1° minimum length used in the test run. Most false positives were satellites seen with a gap of one frame, a dashed aircraft and clouds in the image corners. The user prefers detecting too much over too little and removing false positives by hand. Today the review only shows a small cutout around one trail, so judging a hit in context (corner, foreground, satellite series) is hard, and `meteor_frames/` only ever grows.

## What Changes

- **Recall first:** the defaults keep short meteors (pixel minimum length 25 px, minimum length in degrees off). Classification never removes a trail; satellite, aircraft and edge trails are only classified and deselected, and stay in the list.
- **Better classes:** satellite series are also recognised across a gap of one frame (constant motion), aircraft trails by periodic brightness along the trail. Both only set the class.
- **Full-frame preview with red overlay**, in addition to the existing cutout preview (unchanged). Per frame with a hit, a downscaled 8-bit preview (~2000 px wide) is stored, also in batch runs before the batch FITS are deleted. The preview shows all trails of the frame in red, the selected trail highlighted; mouse-wheel zoom and drag pan; when zoomed in, the full-resolution trail crops are drawn over the preview.
- **Deselect after the fact:** keys for the review (space = toggle trail, Shift+space = toggle whole frame, left/right = previous/next frame).
- **`meteor_frames/` synchronised:** deselected frames are removed again, but only files SSSS itself created and recorded in `meteor_frames/.ssss_manifest.json`. Anything else in the folder and all originals stay untouched.

## Capabilities

### New Capabilities
- `meteor-review`: full-frame overlay preview, preview storage, keyboard review, synchronised meteor frames folder.

### Modified Capabilities
<!-- `meteor-detection` exists only in unarchived changes; the recall-first and classification rules are added as requirements of `meteor-review`'s sibling capability below. -->
- `meteor-classification-recall` (new, extends the unarchived `meteor-detection`): recall-first defaults, gap-tolerant satellite series, aircraft by periodic brightness, classification never drops trails.

## Impact

- Code: `ssss/meteors.py` (classify, preview writer, manifest-based export/sync), `ssss/raw_batch.py` (store previews before deleting a batch), `ssss/app_ssss.py` (second preview pane, zoom/pan, keys), `aaaa_common/i18n.py`.
- Disk: about 0.3–1 MB per hit frame under `work/previews/`.
- Tests: synthetic, without Siril, in `tests/test_meteors.py` and `tests/test_meteor_batch.py`.
- Changes D9a of `ssss-raw-batch-detection` (export was add-only); the new rule deletes only manifest-listed files.
