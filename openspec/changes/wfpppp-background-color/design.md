## Context

Siril offers polynomial and RBF background extraction; GraXpert is available through Siril's script mechanism. SPCC needs correct sensor/filter names.

## Goals / Non-Goals

**Goals:** consistent panels, user-tunable mild removal, reliable color.

**Non-Goals:** GraXpert denoising and StarXTerminator (open items).

## Decisions

- **Mild per panel, strong at panorama** to avoid overlap brightness jumps.
- **Sample points only in sky** via star-density mask.
- **SPCC mandatory** as its own step, factors reused for foreground.

## Risks / Trade-offs

- Sample point orientation via `set_bgsamples` (y-axis direction) and `subsky -existing` unverified.
- SPCC naming (Z5 astromod, CLS-CCD) and local Gaia catalog unverified.
