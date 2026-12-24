## Why

The registered meteor master always contains the reference sky with stars, sky glow and foreground. To put the meteors into another image (a separately processed deep sky stack, a panorama, a different night), the user has to cut them out by hand. A layer that holds only the meteors on pure black, with the reference frame's WCS in the header, can be laid over any image with *Screen* or *Add*, or registered by its WCS, without manual masking.

The trail layer today cannot simply be written on black: each trail is a difference crop (frame − reference) cut out with a hard binary mask and clipped at 0. On the sky this hides well; on black it shows a band of clipped noise with a hard edge, a background offset where the sky brightness changed, and star residues inside the mask. The meteor-only layer needs an exactly clean transition from meteor to black.

## What Changes

- New master setting **Content** in step 4 of SSSS (registered master only), with technical keys:
  - `composite`: sky with meteors, as before (default, unchanged behaviour);
  - `meteors`: only the meteor layer on black;
  - `both`: both files from the same run (one plate solve, one warp).
- **Clean meteor layer** per trail: local background removed, noise and point-like residues suppressed by a smooth signal gate, a smooth geometric envelope around the trail; outside the envelope the value is exactly 0. Every factor is continuous, so there is no step at the transition, and warping and combining keep it smooth.
- The meteor-only file has the reference size, the reference WCS (including SIP terms) and the usual master header, plus a keyword that marks it as a meteor layer. FIT and TIF follow the existing format and depth settings; the background is exactly 0 in both.
- New setting **TIF stretch** for the meteor-only TIF, with technical keys `linear` (default) and `asinh`. `asinh` is a curve with f(0) = 0 and no black-point clipping, so black stays exactly 0 and the soft edge stays soft; it makes the layer usable with *Screen* over an already stretched image. The FIT is always linear; the composite TIF is not affected.
- The foreground modes still apply to the meteor layer: `clip` hides trails behind the reference foreground, `fill` keeps trails where the filled sky covers them; no sky image is written into the meteor-only file.
- The setting is stored in the SSSS project; the log names the meteor-only file.

## Capabilities

### New Capabilities
- `meteor-only-master`: content setting of the registered master, clean meteor layer (background, gate, envelope, exact black), meteor-only output file with WCS, optional asinh stretch of its TIF, project storage.

### Modified Capabilities
- (none; with the default `composite` the master files stay exactly the same.)

## Impact

- New module `ssss/meteor_layer.py`: clean layer of one trail crop (numpy/scipy, no Siril, testable).
- `ssss/sky_master.py`: `build_sky_master` / `sky_master` get the content setting and write the meteor-only file next to the composite.
- `ssss/app_ssss.py`: content KeyCombo in step 4, file names, overwrite check, TIF writing; `ssss/project.py`: storage; `aaaa_common/i18n.py`: texts.
- Tests: `tests/test_meteor_layer.py` (synthetic trails), project settings, file naming.
- Not affected: unregistered master, detection, Siril calls.
