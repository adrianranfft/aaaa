## Context

`LensModel` maps a camera ray v to normalised coordinates n = (vx/vz, P·vy/vz), distorts n radially (k1–k3) and tangentially (p1, p2) and scales by f around (cx, cy). `fit_profile` starts from the solved WCS of each frame (full-frame blind solve in Siril), matches Hipparcos stars with shrinking radii and fits all frames jointly. Full-frame solving fails for fisheyes; SSSS solves a binned centre crop instead (`ssss-fisheye-solve`).

## Goals / Non-Goals

**Goals:** measure and store fisheye profiles in DDDD; one function that turns any profile plus a camera rotation into a FITS WCS that astropy can evaluate over the whole frame.

**Non-Goals:** reprojection before stacking, Hugin fisheye parameters, Siril `-disto` for fisheyes (all stay in `wfpppp-stage2-fisheye`).

## Decisions

- **Fisheye model = equidistant + radial polynomial in ψ.** n = ψ·(vx, P·vy)/ρ with ψ = atan2(ρ, vz), ρ = √(vx²+vy²); then the existing `distort_norm`. Equidistant, equisolid and stereographic lenses differ only in the ψ³ term, so k1 absorbs them. Visible: ψ < 100°. Alternative: separate projection types per fisheye kind – more choices for the user, no gain in accuracy.
- **Rays back:** `pix_to_vec` = undistort, then for fisheye (sin ψ·n/ψ, cos ψ), for rectilinear (n, 1) normalised. Used by `init_from_wcs` (start rotation) and the ZPN conversion.
- **ZPN WCS.** ZPN maps the angle from the reference point to R = Σ PV2_m ψ^m (degrees, ψ in radians). Fisheye profile: PV2_1 = 1, PV2_3 = k1, PV2_5 = k2, PV2_7 = k3 – exact. Rectilinear profile: the radial function r(ψ)/f is sampled up to the corner angle and fitted with odd powers up to ψ^19; the fit error in pixels is returned. CRPIX = principal point, CRVAL = sky direction of the optical axis. The CD matrix is found numerically: sky positions of pixels around the principal point (from the model and the rotation) are projected with a ZPN WCS with CD = identity and the linear map pixel offset → intermediate coordinates is fitted. This covers rotation and mirror parity without hand-written sign conventions. Tangential terms are not represented (small; logged by the caller if non-zero).
- **Crop solver shared in `aaaa_common/crop_solve.py`.** Binning, crop boxes, crop↔frame transform, solving one crop through Siril (hint or blind), the row-flip guard, and `local_solution` (sky position and CD at the frame centre). SSSS and DDDD import it.
- **DDDD fisheye measurement.** Frames are converted with Siril; each frame's centre crop is solved; the frame is written as FITS with an ARC (ZPN, PV2_1 = 1) start WCS. `fit_profile(projection="fisheye")` starts the rotation from the central 30 % only and runs passes with growing reach and terms: (radius 8 px, reach 35 %, k1), (8, 60 %, k1–k2), (6, 100 %, requested terms), (4, 100 %), (3, 100 %); reach = share of the largest radius from the principal point inside which predicted stars are matched. Rectilinear measurement keeps its schedule.
- **Catalogue cone.** Radius limit raised from 90° to 180° (fisheye fields exceed 90° from their centre).
- **Storage.** `save_profile` writes `distortion.wcs` only when a SIP fit exists; fisheye quality has no SIP/Hugin entries. `pano.py` skips Hugin parameters of fisheye profiles with a log line.
- **Default store root** `profiles.default_store_root()` = configured `profile_root`, else `profiles/` in the project root – so tools other than PPPP find the same store.

## Risks / Trade-offs

- [Passes with growing reach may lock onto wrong stars at the edges] → narrow radii, robust loss and outlier clipping as for rectilinear profiles; coverage grid shows gaps.
- [Polynomial fit of tan ψ for wide rectilinear lenses] → error reported; degree up to 19 keeps it below 0.1 px up to 60° from the axis.
- [Hipparcos to 7.5 mag at ~60″/px gives few stars per frame] → several frames, tilted as for rectilinear profiles.
