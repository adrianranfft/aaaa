## Why

The first meteor master from a fixed-tripod batch run is built in camera geometry: every crop stays where the meteor was in its own frame. Over a night the sky rotates by tens of degrees, so the meteors appear scattered across the image instead of pointing back to the radiant. That master is only useful for tracked exposures (or as a foreground composite). A classic meteor-shower composite needs every meteor moved to its sky position in one reference frame.

## What Changes

- "Meteor-Master erstellen" offers two modes:
  1. **Unregistriert** (camera geometry, today's behaviour): for tracked exposures or a foreground composite.
  2. **Registriert** (sky geometry): every selected trail crop is warped into the geometry of one reference frame, so the meteors converge on the radiant.
- For the registered mode, every frame with a selected trail is plate-solved through Siril (`siril_adapter`, `platesolve` with distortion). Its RAW is converted again; a file in `meteor_frames/` is used if present. The WCS per frame is cached, so re-selecting trails costs no new solve.
- A **reference frame** (default: the solved hit frame with the most stars near the middle of the night; user can choose another one) is also solved; its debayered image is the background of the registered master.
- Crop pixel → sky (frame WCS) → reference pixel (reference WCS), bilinear, max-combined into the canvas.
- Fallback when solving fails: the WCS of the nearest solved frame, shifted by the sidereal rotation between the exposure times (exact for a fixed camera). Frames that cannot be aligned are listed in the log and skipped.
- With the WCS, the existing radiant assignment can run on batch results.
- Output files `meteor_master_unregistriert.fits` and `meteor_master_registriert.fits`; originals are never touched.

## Capabilities

### New Capabilities
- `meteor-registered-master`: master mode choice, per-frame plate solving with cache, reference frame, crop warping into sky geometry, fallback and skip reporting, radiant assignment from per-frame WCS.

### Modified Capabilities
<!-- The crop-based master (unarchived change ssss-raw-batch-detection) stays as the "unregistriert" mode unchanged. -->

## Impact

- Code: new `ssss/sky_master.py` (solve, cache, warp), `ssss/meteors.py` (master mode, radiant from per-frame WCS), `ssss/app_ssss.py` (mode choice, reference choice, progress), `aaaa_common/siril_cmds.py` (only if a solve variant is missing), `aaaa_common/i18n.py`.
- Runtime: one conversion + plate solve per hit frame (roughly 10–60 s each); cached.
- Disk: `work/wcs/*.json`, reference image `work/sky_ref.fit`.
- Needs astrometric catalogue access in Siril (local or online), as for PPPP.
