## Context

Distortion depends on camera, lens, focal length, focus and filter. After undistortion two images differ only by rotation (a homography). Siril ≥ 1.4 accepts SIP distortion via `register -disto=file`.

## Goals / Non-Goals

**Goals:** reusable profiles, joint multi-image fit, SIP `.wcs` + Hugin a/b/c, quality metrics, portable storage.

**Non-Goals:** fisheye models (see `wfpppp-stage2-fisheye`), per-panel solving as a source of distortion.

## Decisions

- **Profile instead of per-panel solve.** A per-panel solve is only a control (deviation in px). Alternative (solve per panel) rejected: unstable with few stars and wide field.
- **Lens model in `lensmodel`, fit in `profile_fit`, checks in `profile_check`.** Keeps the core testable without Siril.
- **Storage as plain JSON + folders** so the folder can be copied between machines.

## Risks / Trade-offs

- Siril may reject the self-generated `.wcs` → fallback: undistort images in Python (tracked in `wfpppp-first-real-run`).
- Extreme wide-angle (Laowa 10 mm, ~120°): SIP order and edge accuracy uncertain.
- Profile measured at infinity does not fit close focus.
