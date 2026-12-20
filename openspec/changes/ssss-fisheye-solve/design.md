## Context

`SkySolver.solve` converted the hit RAWs and ran `platesolve -localasnet` on the full frame with the FITS focal length. Real-data tests (scratch, 2026-12-20): full frames never solved; binned centre crops solved in 3–6 s; the fisheye centre scale is ~63″/px (≈14 mm effective at 4.34 µm), not 20 mm (EXIF) nor 11 mm (nominal). A TAN/ARC choice classified a 16 mm rectilinear lens with barrel distortion as fisheye (TAN 112 px, ARC 44 px off at 28°), and the blind first solve of that folder took ~15 min.

## Goals / Non-Goals

**Goals:** fast and reliable solving of wide-angle and fisheye hit frames; exact geometry when a DDDD profile exists; a good one-parameter approximation otherwise; no full-frame solve attempts.

**Non-Goals:** measuring full lens profiles inside SSSS (DDDD does that); solving every frame of a night; changing the detection.

## Decisions

- **Crop solving** comes from `aaaa_common/crop_solve.py` (binning, crop box, Siril solve with hint or blind, flip guard). Crop FITS carry `AAAABIN`, `AAAAX0`, `AAAAY0`, DATE-OBS.
- **Cache record (method 3):** `crop_wcs` (text, binned crop pixels), `box`, `shape`, `geometry` (key of the lens geometry used) and the frame `wcs`. `_cached` rebuilds the frame WCS from `crop_wcs` when the folder's current geometry key differs – no Siril call. Records of earlier methods that failed are retried; earlier method-2 records are solved again.
- **Geometry per folder** (`_geometry`), cached per run:
  1. **DDDD profile.** Store from `profiles.default_store_root()`. Camera via EXIF model (RAW EXIF or FITS `INSTRUME`); lens via the lens file key `lens` (DDDD lens id or name), else an equipment lens whose `exif_lens` equals the EXIF lens. A profile counts only if camera and lens are both identified and its size equals the converted frame. Key `profile:<id>:<created>`. Frame WCS: sample pixels in the inner half of the crop, sky positions from the crop WCS, camera rays from the profile, Kabsch rotation, then `lensmodel.zpn_wcs`.
  2. **Measured c3** in the lens file (`measured.zpn_c3`). Key `zpn:<c3>`. Frame WCS: centre solution (sky position and CD at the frame centre) with `ZPN`, PV2_1 = 1, PV2_3 = c3. ZPN and TAN share the zenithal conventions and both have unit slope at the reference point, so the CD of the local linear solution carries over.
  3. **User projection** (`fisheye` → c3 = 0, i.e. equidistant; `rectilinear` → TAN), else TAN. Key `user:<p>` / `tan`.
- **Measuring c3.** Only when no profile and no measured c3 exist: an off-centre crop (centre at +0.5 × half width, scale hint 0.85 × centre scale) is solved once per folder (two tries). Siril fits each crop linearly with a free offset, so over the crop's stars the mean residual of that linear solution is zero; off-axis the distortion shifts a single centre point, so c3 is the value for which the model built from the centre solution puts the test crop's grid (sky positions from its solution) on its pixels on average (radial component, bisection over −0.3 … 0.6). The centre CD is corrected for the linear fit of the centre crop: `tan_fit_factor(c3, half side)` = f_fit/f_true for a uniform pixel grid. Synthetic Z7/Z5 frames: c3 within 0.007, frame error 1–4 px in the central 60 %, up to ~45 px in the corners of a fisheye. Label: c3 ≥ 0.1 → normal (ideal rectilinear ≈ 1/3, barrel distortion lowers it), else Fisheye (equidistant 0, equisolid −1/24, stereographic 1/12). Recorded in the lens file with the label.
- **Scale hint order:** scale found by a blind retry in this run → DDDD profile (206265/f) → lens file (user focal with pixel size, measured scale) → converted frame header (`FOCALLEN`, `XPIXSZ`) → none. A hinted solve that fails is retried blind once while no frame of the folder has been solved; a blind success then becomes the folder's hint for this run.
- **Hint to Siril:** pixel size 10 µm and focal length `206.265 × 10 / scale_binned`.
- **"Kein DDDD-Profil" log:** once per folder when geometry 2 or 3 is used: names camera/lens and says the edges are approximated.
- **UI:** "Objektiv (DDDD)" combobox next to focal length and projection; values "automatisch (EXIF)" + lens names of the DDDD equipment; stores the lens id in the lens file.
- **Jump check in `fill_by_time`:** unchanged (pointing of the reference pixel without sidereal rotation; > 2° → no time fill).

## Risks / Trade-offs

- [c3 from one test point extrapolates to the corners] → good to tens of pixels at the edges; the log recommends a DDDD profile for exact edges.
- [Wrong DDDD lens chosen by the user] → the hinted solve fails and is retried blind; the WCS still uses the chosen profile – the lens choice is the user's responsibility, logged with profile id.
- [Astrometry CPU limit (300 s) for failing hinted solves] → only the first frame of a folder can pay it; afterwards the measured scale is used.
