## Why

The registered meteor master shows the sky as it stood at the time of the reference frame. On a fixed tripod the sky turns while the foreground stays. A meteor that was above the horizon at 02:00 in the rising east lands, in the geometry of the 00:03 reference frame, on the hill. In the 2026-12-14 Z7II master five Geminids (DSC_4757, 4761, 4804, 4960, 5136) were over the sky in their own frame and land on the foreground in the master. One of them (DSC_4960) has its own plate solve, so the cause is geometry, not the WCS.

A single fisheye image should hide such trails behind the foreground. For the panorama (FFFF master split, Hugin/PTGui) the master is only the sky layer: the landscape comes from the panorama panels, so the sky behind the reference foreground should be filled from frames at other times, and the foreground should become a mask.

## What Changes

- **Sky mask** of a frame: automatic (star density per block, refined to pixel level at the silhouette by brightness), stored as a PNG next to the master's working data; a PNG placed by the user takes precedence.
- New master setting **Foreground** in step 4 of SSSS, with technical keys:
  - `keep`: as before, trails also over the foreground (default, unchanged behaviour);
  - `clip`: trails are hidden behind the foreground of the reference frame (single image);
  - `fill`: the sky behind the reference foreground is filled from other frames of the night, the foreground becomes transparent; the TIF gets an alpha channel and a mask PNG is written (panorama).
- **Sky fill**: fill frames are spread over the night; each is warped through its WCS into the reference geometry; only its own sky counts, at least a minimum distance from its own horizon (refraction); the brightness is matched to the reference sky; overlapping fill frames are blended.
- Settings are stored in the SSSS project; the log names the mask source, the sky share, the fill frames and the share that stayed empty.
- FFFF (change `ffff-fisheye-facets`) takes the master's sky mask into the facet masks.

## Capabilities

### New Capabilities
- `meteor-sky-fill`: sky mask, foreground modes `keep` / `clip` / `fill` of the registered master, sky fill from other frames, mask output, project settings.

### Modified Capabilities
- (none; the master's default behaviour stays the same. The facet mask addition is part of the open change `ffff-fisheye-facets`.)

## Impact

- New module `ssss/sky_fill.py` (mask, refinement, fill, matching; numpy/scipy, no Siril).
- `ssss/sky_master.py`: `build_sky_master` gets the foreground mode; `SkySolver` converts fill frames through `siril_adapter`/Siril commands.
- `ssss/app_ssss.py`: foreground KeyCombo and fill settings in step 4; `ssss/project.py`: storage; `aaaa_common/imgops.py`: TIFF with alpha; i18n texts.
- Tests in `tests/`.
- Runtime: `fill` converts and warps a few full frames (default 6), so a fill master takes minutes longer; `keep` and `clip` add at most the mask of one frame.
