## Context

Batch runs (`ssss/raw_batch.py`) work in camera geometry without registration and keep only difference crops per trail (`XOFF`, `YOFF`, `FULLW`, `FULLH`). `build_master_from_crops` max-combines them into a canvas of the frame size. Siril can plate-solve (`siril_cmds.platesolve_blind`, distortion as SIP), and `astropy.wcs` is already a dependency. Registering a whole fixed-tripod night against one reference failed earlier (sky rotation plus lens distortion too large for one homography); a plate solve per frame with distortion avoids that.

## Goals / Non-Goals

**Goals:** a master in which all meteors are at their sky position in one reference frame; the existing master unchanged as a mode; cached work so changing the selection is cheap.

**Non-Goals:** no star-aligned stack of the whole night; no foreground blending (sky/foreground split) – the reference image is the background as it is; no new detection.

## Decisions

### D1 Two modes
Radio choice next to "Meteor-Master erstellen": "unregistriert" (today, default for FITS input that is already registered) and "registriert" (default for RAW batch runs without registration). Both can be built from the same selection; output names carry the mode.

### D2 Per-frame plate solve with cache
For every frame with a selected trail: if `work/wcs/<stem>.json` exists and matches the source size/mtime, use it. Otherwise link the RAW into `work/solve/`, Siril `convert -debayer`, load, `platesolve` (blind with focal length and pixel size from the plate-scale chain, SIP order 3), read the WCS header from the solved FITS, store it as JSON, delete the FITS. Runs through `SirilRunner`, cancellable, progress per frame.

### D3 Reference frame
Default: among the solved hit frames, the one with the most stars within the middle half of the night (time). The user can choose any frame of the series (file dialog on the RAW folder); it is solved the same way. Its debayered, solved FITS is kept as `work/sky_ref.fit` and is the canvas and background.

### D4 Warping crops
For each crop pixel grid (x, y in the full frame): `sky = wcs_f.all_pix2world`, `ref = wcs_ref.all_world2pix`. Because the crop is small, the mapping is evaluated on a coarse grid (every 8 px) and interpolated, then the crop is resampled into the bounding box of its target with `scipy.ndimage.map_coordinates` (order 1) using the inverse mapping (target pixel → sky → frame pixel). Values are max-combined (as today) into a canvas of the reference size and added on top of the background (`max(background, background + warped)`, same as the unregistered master's composition).

### D5 Fallback by sidereal time
On a fixed tripod the camera is fixed to the Earth, so the mapping pixel → (hour angle, declination) is the same for every frame of the night; only the right ascension at a pixel grows with sidereal time (α = LST − HA). For a zenithal projection (TAN with SIP), adding Δα = 360°/86164.09 s × Δt to `CRVAL1` rotates the whole mapping about the celestial pole by exactly that amount, distortion included. A frame that cannot be solved therefore gets the WCS of the nearest solved frame (by DATE-OBS), shifted by the time difference. This needs no star matching and also works on cloudy frames. Without any solved frame or without times, the frame is skipped and listed. *Replaces the planned star homography:* simpler, no Siril call, and exact for a fixed camera. Not valid for tracked exposures – those use the unregistered mode anyway.

### D6 Radiant from per-frame WCS
`classify` accepts a per-trail WCS (`wcs_of(frame)`), so the radiant distance and the shower assignment also work for batch results once frames are solved.

### D7 Module
New `ssss/sky_master.py`: `solve_frames(...)`, `pick_reference(...)`, `warp_crop(crop, wcs_f, wcs_ref, shape)`, `build_sky_master(...)`. Pure functions take WCS objects so they are testable with synthetic WCS without Siril.

## Risks / Trade-offs

- [Wide field 20 mm, strong distortion → blind solve fails] → focal length and pixel size are passed as hints; SIP order 3; the DDDD lens profile can be applied later (non-goal now); fallback D5.
- [Cloudy hit frames have few stars] → fallback, otherwise skipped and listed.
- [Run time ~1 min per hit frame] → cache; progress and cancel.
- [Foreground at the edge of the warped crops] → crops are difference images, foreground is ~0 there; nothing to blend.
