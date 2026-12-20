## Why

Plate solving the hit frames for the registered meteor master fails for wide-angle and fisheye frames: Siril solves the full frame with the EXIF focal length, astrometry.net cannot fit a 100°+ field with TAN+SIP, and every failure costs the full CPU limit (300 s). Tests on the Geminids nights 2026-12-13/14/15 showed: the full frame never solved (16 mm rectilinear and fisheye), but a 2×2-binned centre crop (~25 % of the width) solved in 3–6 s for all tested frames.

A first version chose between two fixed projections (TAN/ARC). The real Siril check (2026-12-20) showed that a 16 mm rectilinear lens with strong barrel distortion lies between them and was labelled fisheye, and that a blind first solve takes minutes. Exact geometry belongs to DDDD lens profiles.

## What Changes

- New solve strategy in `SkySolver`: luminance 2×2-binned, centre crop, plate solve of the crop through Siril, result turned into a full-frame WCS (shared crop solver from `dddd-fisheye-profiles`).
- **Lens geometry, in this order:**
  1. a matching DDDD profile (camera from EXIF; lens from the lens file's DDDD lens or from EXIF; same image size): full-frame ZPN WCS from the profile and the rotation found from the crop;
  2. otherwise a measured radial coefficient: once per folder an off-centre crop is solved and one ZPN coefficient c3 (R = ψ + c3·ψ³) is fitted; stored in the lens file, the label normal/Fisheye is derived from it; a log line recommends a DDDD profile;
  3. if that test crop does not solve: the user projection of the lens file (fisheye = equidistant, normal = TAN), else TAN.
- **Faster start:** scale hint from the DDDD profile, the lens file (user focal length, measured scale) or the EXIF focal length and pixel size of the converted frame; the blind solve is only the retry when a hint fails, and a scale measured this way replaces the failing hint for the next frames.
- Solve cache: records keep the crop solution; when the lens geometry of the folder changes (new profile, measured c3), the frame WCS is rebuilt without solving again. Old failures are retried.
- SSSS window: new field "Objektiv (DDDD)" (automatic from EXIF, or a lens from the DDDD equipment list), stored in the lens file.
- Time fill: a frame is not derived across a jump in camera pointing.
- Reference image `sky_ref.fit`: full converted frame with the new WCS in the header.

## Capabilities

### New Capabilities
- `ssss-fisheye-solve`: centre-crop solving, lens geometry from DDDD profile or measured coefficient, hint order, jump-aware time fill.

### Modified Capabilities

## Impact

- `ssss/sky_master.py`, `ssss/app_ssss.py`, `aaaa_common/lens_sidecar.py` (DDDD lens reference, measured c3), `aaaa_common/i18n.py`, tests `tests/test_sky_master.py`.
- Depends on `lens-sidecar` and `dddd-fisheye-profiles`.
- Not verified with a full SSSS run on real data yet.
