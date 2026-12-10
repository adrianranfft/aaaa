## Context

Stage 2 items are independent enhancements built on a working Stage 1. Order should follow value and risk.

## Goals / Non-Goals

**Goals:** better noise, stars and multi-layer workflows; broader export.

**Non-Goals:** fisheye (`wfpppp-stage2-fisheye`).

## Decisions

- **Panorama stacking last**, since it replaces the per-panel stack intermediate and has the highest cost.
- **Same StarBeautifier parameters for all panels** to keep star look consistent.
- **Keep star separation interchangeable.**

## Risks / Trade-offs

- StarXTerminator probably only available in PixInsight.
- Placement of star glow (per panel vs panorama) still undecided.
- Neighbour-panel merging causes a noise gradient at edges.

## Decisions (user, 2026-12-10)

- **Star processing runs per panel** with a preview dialog: tune on one panel, preview the others with ◀ ▶, apply to marked/all panels, then fine-tune per panel. This mirrors the background dialog of Stage 1. A brightness normalization from common stars is a precondition.
- **GraXpert denoising** sits between color (600) and export (700) and is switchable.

## Open Questions

None; the questions of this change are decided.
