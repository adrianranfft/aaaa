## Why

DDDD can only measure rectilinear lenses: the camera model is a pinhole with Brown distortion (r = f·tan ψ · (1 + k1 r² …)), which cannot describe fields of 90° and more from the axis. Fisheye lenses (e.g. TTArtisan 11 mm on the Z7II) are hidden from the new-profile form and show the status "Stufe 2". SSSS needs exact fisheye geometry to align meteor trails at the image edges, and DDDD is the place where lens geometry is measured and kept.

## What Changes

- `LensModel` gets the projection `fisheye`: ideal coordinates are equidistant (r = f·ψ), the existing radial terms k1–k3 (and optional tangential terms) act on ψ (Kannala–Brandt form). Rectilinear profiles stay unchanged.
- Every profile (rectilinear or fisheye) can be turned into a standard FITS WCS with the zenithal polynomial projection `ZPN` for a given camera rotation: exact for fisheye profiles, a fitted polynomial for rectilinear ones. Other tools (SSSS) use this to map full frames.
- Fisheye measurement in DDDD: NEF/TIFF frames are solved on a 2×2-binned centre crop (shared crop solver moved from SSSS to `aaaa_common`), star matching grows outwards from the centre over several passes, and the radial terms are added step by step.
- Fisheye profiles store the model only: no SIP file (Siril `-disto` cannot describe fisheyes) and no Hugin parameters; PPPP skips them for Hugin with a log line. Their status is "ok" like rectilinear profiles.
- The DDDD new-profile form offers fisheye lenses; the result shows "—" for SIP and Hugin.

## Capabilities

### New Capabilities
- `dddd-fisheye-profiles`: fisheye lens model, its measurement in DDDD, profile storage without SIP, ZPN WCS from any profile.

### Modified Capabilities

## Impact

- `aaaa_common/lensmodel.py` (projection, rays, ZPN), new `aaaa_common/crop_solve.py` (crop solver shared by SSSS and DDDD), `aaaa_common/profiles.py` (save without SIP, default store root), `aaaa_common/stars.py` (catalogue radius > 90°), `dddd/profile_fit.py`, `dddd/app_dddd.py`, `pppp/pano.py` (skip fisheye for Hugin), `aaaa_common/i18n.py`, tests.
- Takes over tasks 1.1/1.2 (model and fit) of `wfpppp-stage2-fisheye`; reprojection before stacking and Hugin fisheye stay there.
- Not verified with a real DDDD fisheye measurement yet.
